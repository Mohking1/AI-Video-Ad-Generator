from typing import Optional
from ..tools import replicate_wrapper as rep, elevenlabs
from ..tools.audio_utils import validate_and_adjust_audio
from ..config import ShotConfig, ProductInfo, CharacterInfo
import tempfile
import subprocess
import os
from google import genai


class ProductNarrationShot:
    """Generates product-focused background narration shots using Kling and ElevenLabs."""

    def __call__(self, cfg: ShotConfig, product: ProductInfo, character: CharacterInfo) -> Optional[str]:
        if not cfg.content.strip():
            print("Warning: No content provided for product narration shot")
            return None
            
        print(f"Generating product narration shot: {cfg.content[:50]}...")
        
        # First generate a starting image using SeedDream or use provided product image
        aspect_ratio = cfg.aspect_ratio  # Use the aspect ratio from config
        
        # Always use SeedDream to enhance/generate product image for proper background and composition
        # Use enhanced image prompt if available, otherwise build from description
        image_prompt = cfg.visual_settings.get('image_prompt')
        
        if not image_prompt or not image_prompt.strip():
            # Fallback to building prompt from description
            print("Using default image prompt construction...")
            visual_desc = cfg.visual_settings.get('description', '')
            if aspect_ratio == "9:16":
                composition_hint = "vertical composition, product centered, portrait orientation"
            else:
                composition_hint = "horizontal composition, landscape orientation"
            
            image_prompt = f"{product.product_type} product showcase, {visual_desc}, {composition_hint}, professional studio lighting, clean background, commercial photography style"
        else:
            # Use enhanced prompt and add product context
            image_prompt = f"{product.product_type}, {image_prompt}, commercial photography style"
        
        print(f"Generating starting image for product video (aspect ratio: {aspect_ratio})...")
        print(f"Image prompt: {image_prompt}")
        
        # Use product image as reference if provided, otherwise generate from scratch
        image_input = None
        if product.product_image_path and os.path.exists(product.product_image_path):
            image_input = [product.product_image_path]
            print(f"Using product image as reference: {product.product_image_path}")
        
        start_images = rep.seedream_text2image(
            image_prompt, 
            aspect_ratio=aspect_ratio, 
            max_images=1,
            image_input=image_input
        )
        if not start_images:
            print("Failed to generate starting image")
            return None
        
        start_image = start_images[0]
        print(f"Generated starting image: {start_image}")
        should_cleanup_image = True
        
        # Now generate video from the starting image
        # Use enhanced video prompt if available, otherwise use static/minimal motion default
        video_prompt = cfg.visual_settings.get('video_prompt')
        if not video_prompt or not video_prompt.strip():
            video_prompt = "static shot, minimal movement, subtle lighting changes, no panning, no zooming, professional commercial style, product stays centered"
        
        print("Generating product video from starting image...")
        print(f"Video prompt: {video_prompt}")
        video_path = rep.kling_text2video(video_prompt, start_image=start_image, duration=5)
        if not video_path:
            print("Failed to generate product video")
            return None
        
        print(f"Generated video: {video_path}")
        
        # Generate TTS audio with duration validation
        print("Generating narration audio with duration validation...")
        voice_id = cfg.voice_settings.get('voice_id')
        
        # Get Gemini client for text adjustment if needed
        gemini_client = None
        try:
            api_key = os.getenv("GEMINI_API_KEY")
            if api_key:
                gemini_client = genai.Client(api_key=api_key)
        except Exception as e:
            print(f"Could not initialize Gemini for text adjustment: {e}")
        
        # Validate and adjust audio duration
        audio_path, final_text = validate_and_adjust_audio(
            text=cfg.content,
            tts_function=elevenlabs.tts,
            voice_id=voice_id,
            target_min=4.0,
            target_max=4.98,
            max_attempts=2,
            gemini_client=gemini_client,
            language=cfg.language
        )
        
        if not audio_path:
            print("Warning: Failed to generate audio, returning video without narration")
            return video_path
        
        if final_text != cfg.content:
            print(f"Text was adjusted for duration: '{final_text}'")
        
        print(f"Generated audio: {audio_path}")
        
        # Combine video and audio using FFmpeg
        print("Combining video and audio...")
        try:
            output_path = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name
            # Convert output path to forward slashes for FFmpeg compatibility
            output_path_forward = output_path.replace('\\', '/')
            
            # Use FFmpeg to combine video and audio, matching the shorter duration
            cmd = [
                'ffmpeg', '-y',
                '-i', video_path,
                '-i', audio_path,
                '-c:v', 'copy',
                '-c:a', 'aac',
                '-shortest',  # Match the shorter duration
                '-avoid_negative_ts', 'make_zero',
                output_path_forward
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode == 0:
                print(f"Successfully combined video and audio: {output_path}")
                # Clean up intermediate temp files
                if should_cleanup_image:
                    try:
                        os.remove(start_image)
                    except OSError:
                        pass
                try:
                    os.remove(video_path)
                except OSError:
                    pass
                try:
                    os.remove(audio_path)
                except OSError:
                    pass
                return output_path
            else:
                print(f"FFmpeg error: {result.stderr}")
                print("Returning video without audio")
                # Clean up intermediate temp files
                if should_cleanup_image:
                    try:
                        os.remove(start_image)
                    except OSError:
                        pass
                try:
                    os.remove(audio_path)
                except OSError:
                    pass
                return video_path
                
        except Exception as e:
            print(f"Error combining video and audio: {e}")
            print("Returning video without audio")
            # Clean up intermediate temp files
            if should_cleanup_image:
                try:
                    os.remove(start_image)
                except OSError:
                    pass
            try:
                os.remove(audio_path)
            except OSError:
                pass
            return video_path