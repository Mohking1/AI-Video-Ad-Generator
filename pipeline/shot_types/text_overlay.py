from typing import Optional
from ..tools import replicate_wrapper as rep, elevenlabs
from ..config import ShotConfig, ProductInfo, CharacterInfo
import tempfile
import subprocess
import os


class TextOverlayShot:
    """Generates a text-overlay video segment.

    Creates a background video and overlays text using FFmpeg for better control
    and reliability than the autocaption API approach.
    """

    def __call__(self, cfg: ShotConfig, product: ProductInfo, character: CharacterInfo) -> Optional[str]:
        if not cfg.content.strip():
            print("Warning: No content provided for text overlay shot")
            return None
            
        print(f"Generating text overlay shot: {cfg.content[:50]}...")
        
        # First generate background image
        visual_desc = cfg.visual_settings.get('description', '')
        image_prompt = f"Background for {product.product_type} text overlay, {visual_desc}, clean minimal design, soft gradients, professional, abstract background"
        
        print("Generating background image...")
        bg_images = rep.seedream_text2image(image_prompt, aspect_ratio="16:9", max_images=1)
        if not bg_images:
            print("Failed to generate background image")
            return None
            
        bg_image = bg_images[0]
        print(f"Generated background image: {bg_image}")
        
        # Generate background video from image
        video_prompt = "subtle motion, gentle movement, soft animation, minimal changes"
        print("Generating background video from image...")
        bg_video = rep.kling_text2video(video_prompt, start_image=bg_image, duration=5)
        if not bg_video:
            print("Failed to generate background video")
            return None
            
        print(f"Generated background: {bg_video}")
        
        # Generate TTS audio
        print("Generating text-to-speech...")
        audio_path = elevenlabs.tts(cfg.content)
        
        # Create video with text overlay using FFmpeg
        try:
            output_path = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name
            
            # Escape text for FFmpeg
            safe_text = cfg.content.replace("'", "\\'").replace('"', '\\"')
            
            # Build FFmpeg command for text overlay
            cmd = [
                'ffmpeg', '-y',
                '-i', bg_video,
            ]
            
            if audio_path:
                cmd.extend(['-i', audio_path])
            
            # Add text overlay filter
            font_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'font', 'ARIAL.TTF')
            cmd.extend([
                '-vf', f"drawtext=text='{safe_text}':fontsize=60:fontcolor=white:fontfile='{font_path}':x=(w-text_w)/2:y=(h-text_h)/2:enable='between(t,0,5)':box=1:boxcolor=black@0.7:boxborderw=10",
                '-c:v', 'libx264',
                '-c:a', 'aac' if audio_path else '-an',
                '-t', '5',
                output_path
            ])
            
            print("Adding text overlay...")
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0:
                print(f"Successfully created text overlay video: {output_path}")
                return output_path
            else:
                print(f"FFmpeg error: {result.stderr}")
                print("Returning background video without text overlay")
                return bg_video
                
        except Exception as e:
            print(f"Error creating text overlay: {e}")
            print("Returning background video without text overlay")
            return bg_video
