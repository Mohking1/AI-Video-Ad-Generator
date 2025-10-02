from typing import Optional
from ..tools import replicate_wrapper as rep, elevenlabs
from ..config import ShotConfig, ProductInfo, CharacterInfo
import tempfile
import subprocess
import os


class ProductNarrationShot:
    """Generates product-focused background narration shots using Kling and ElevenLabs."""

    def __call__(self, cfg: ShotConfig, product: ProductInfo, character: CharacterInfo) -> Optional[str]:
        if not cfg.content.strip():
            print("Warning: No content provided for product narration shot")
            return None
            
        print(f"Generating product narration shot: {cfg.content[:50]}...")
        
        # First generate a starting image using SeedDream or use provided product image
        visual_desc = cfg.visual_settings.get('description', '')
        if product.product_image_path and os.path.exists(product.product_image_path):
            start_image = product.product_image_path
            print(f"Using provided product image: {start_image}")
            should_cleanup_image = False
        else:
            image_prompt = f"{product.product_type} product showcase, {visual_desc}, professional studio lighting, clean background, commercial photography style"
            
            print("Generating starting image for product video...")
            start_images = rep.seedream_text2image(image_prompt, aspect_ratio="16:9", max_images=1)
            if not start_images:
                print("Failed to generate starting image")
                return None
            
            start_image = start_images[0]
            print(f"Generated starting image: {start_image}")
            should_cleanup_image = True
        
        # Now generate video from the starting image
        video_prompt = f"gentle camera movement, subtle zoom, professional commercial style, product demonstration, smooth motion"
        print("Generating product video from starting image...")
        video_path = rep.kling_text2video(video_prompt, start_image=start_image, duration=5)
        if not video_path:
            print("Failed to generate product video")
            return None
        
        print(f"Generated video: {video_path}")
        
        # Generate TTS audio
        print("Generating narration audio...")
        audio_path = elevenlabs.tts(cfg.content)
        if not audio_path:
            print("Warning: Failed to generate audio, returning video without narration")
            return video_path
        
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