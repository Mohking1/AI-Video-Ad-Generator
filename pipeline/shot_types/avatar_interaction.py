from typing import Optional
from ..tools import replicate_wrapper as rep, elevenlabs
from ..tools.audio_utils import validate_and_adjust_audio
from ..config import ShotConfig, ProductInfo, CharacterInfo
import tempfile
import subprocess
import os
from google import genai


class AvatarInteractionShot:
    """Creates avatar-product interaction shots with minimal motion.

    This implementation generates an image of the character with the product
    and converts it to a subtle motion video, optionally with narration.
    """

    def __call__(self, cfg: ShotConfig, product: ProductInfo, character: CharacterInfo) -> Optional[str]:
        print(f"Generating avatar interaction shot: {cfg.content[:50] if cfg.content else 'No content'}...")
        
        # Generate image of character with product
        aspect_ratio = cfg.aspect_ratio  # Use the aspect ratio from config
        
        # Use enhanced image prompt if available, otherwise build from description
        image_prompt = cfg.visual_settings.get('image_prompt')
        
        if not image_prompt or not image_prompt.strip():
            # Fallback to building prompt from description
            print("Using default image prompt construction...")
            visual_desc = cfg.visual_settings.get('description', '')
            
            # Adjust prompt based on aspect ratio
            if aspect_ratio == "9:16":
                composition_hint = "vertical framing, portrait orientation, character centered"
            else:
                composition_hint = "horizontal framing, landscape orientation"
            
            image_prompt = f"{character.description} using {product.product_type} naturally, {visual_desc}, {composition_hint}, hands visible, product clearly shown, professional lighting"
        else:
            # Use enhanced prompt - only add character description if meaningful
            if character.description and character.description.lower() != "person in image":
                image_prompt = f"{character.description}, {product.product_type}, {image_prompt}"
            else:
                image_prompt = f"person, {product.product_type}, {image_prompt}"
        
        print(f"Generating character-product interaction image (aspect ratio: {aspect_ratio})...")
        print(f"Image prompt: {image_prompt}")
        
        # Use both character and product images as reference if available
        image_input = []
        if character.character_image_path and os.path.exists(character.character_image_path):
            image_input.append(character.character_image_path)
            print(f"Using character image as reference: {character.character_image_path}")
        if product.product_image_path and os.path.exists(product.product_image_path):
            image_input.append(product.product_image_path)
            print(f"Using product image as reference: {product.product_image_path}")
        
        # Only pass image_input if we have references
        image_input = image_input if image_input else None
        
        imgs = rep.seedream_text2image(image_prompt, aspect_ratio=aspect_ratio, max_images=1, image_input=image_input)
        if not imgs:
            print("Failed to generate interaction image")
            return None
            
        start_img = imgs[0]
        print(f"Generated image: {start_img}")
        
        # Convert to subtle motion video
        # Use enhanced video prompt if available, default to static/minimal motion
        video_prompt = cfg.visual_settings.get('video_prompt')
        if not video_prompt or not video_prompt.strip():
            video_prompt = "very subtle motion, gentle breathing, minimal head movement, natural and realistic, product stays perfectly in frame, no panning, no zooming, static camera"
        
        print("Converting to video with subtle motion...")
        print(f"Video prompt: {video_prompt}")
        video_path = rep.kling_text2video(video_prompt, start_image=start_img, duration=5)
        if not video_path:
            print("Failed to generate interaction video")
            return None
            
        print(f"Generated video: {video_path}")
        
        # Add audio if content is provided
        if cfg.content and cfg.content.strip():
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
            
            if final_text != cfg.content:
                print(f"Text was adjusted for duration: '{final_text}'")
            
            if audio_path:
                print("Combining video with narration...")
                try:
                    output_path = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name
                    # Convert output path to forward slashes for FFmpeg compatibility
                    output_path_forward = output_path.replace('\\', '/')
                    
                    cmd = [
                        'ffmpeg', '-y',
                        '-i', video_path,
                        '-i', audio_path,
                        '-c:v', 'copy',
                        '-c:a', 'aac',
                        '-shortest',
                        '-avoid_negative_ts', 'make_zero',
                        output_path_forward
                    ]
                    
                    result = subprocess.run(cmd, capture_output=True, text=True)
                    if result.returncode == 0:
                        print(f"Successfully added narration: {output_path}")
                        # Clean up intermediate temp files
                        try:
                            os.remove(start_img)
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
                        print("Returning video without narration")
                        # Clean up intermediate temp files
                        try:
                            os.remove(start_img)
                        except OSError:
                            pass
                        try:
                            os.remove(audio_path)
                        except OSError:
                            pass
                        return video_path
                        
                except Exception as e:
                    print(f"Error adding narration: {e}")
                    print("Returning video without narration")
                    # Clean up intermediate temp files
                    try:
                        os.remove(start_img)
                    except OSError:
                        pass
                    try:
                        os.remove(audio_path)
                    except OSError:
                        pass
                    return video_path
            else:
                print("Failed to generate narration, returning video only")
                # Clean up intermediate temp files
                try:
                    os.remove(start_img)
                except OSError:
                    pass
                return video_path
        else:
            print("No content provided, returning video without narration")
            # Clean up intermediate temp files
            try:
                os.remove(start_img)
            except OSError:
                pass
            return video_path
