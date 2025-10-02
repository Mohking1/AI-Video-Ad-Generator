from typing import Optional
from ..config import ShotConfig, ProductInfo, CharacterInfo
from .lip_sync import LipSyncShot
from ..tools import replicate_wrapper as rep
import tempfile
import subprocess
import os


class UgcPipShot:
    """Creates a UGC-style picture-in-picture shot.

    Generates a base product video and overlays a smaller avatar video
    in the corner using FFmpeg for proper PiP composition.
    """

    def __call__(self, cfg: ShotConfig, product: ProductInfo, character: CharacterInfo) -> Optional[str]:
        if not cfg.content.strip():
            print("Warning: No content provided for UGC PiP shot")
            return None
            
        print(f"Generating UGC PiP shot: {cfg.content[:50]}...")
        
        # First generate base product image or use provided
        visual_desc = cfg.visual_settings.get('description', '')
        if product.product_image_path and os.path.exists(product.product_image_path):
            product_image = product.product_image_path
            print(f"Using provided product image: {product_image}")
            should_cleanup_product_image = False
        else:
            product_image_prompt = f"Product showcase of {product.product_type}, {visual_desc}, clean studio background, product-centric framing, professional commercial photography"
            
            print("Generating base product image...")
            product_images = rep.seedream_text2image(product_image_prompt, aspect_ratio="16:9", max_images=1)
            if not product_images:
                print("Failed to generate base product image")
                return None
                
            product_image = product_images[0]
            print(f"Generated product image: {product_image}")
            should_cleanup_product_image = True
        
        # Generate base product video from image
        video_prompt = "slow elegant motion, gentle camera movement, product showcase style, professional commercial"
        print("Generating base product video from image...")
        base_video = rep.kling_text2video(video_prompt, start_image=product_image, duration=5)
        if not base_video:
            print("Failed to generate base product video")
            return None
            
        print(f"Generated base video: {base_video}")
        
        # Generate avatar PiP video using LipSyncShot
        print("Generating avatar PiP...")
        pip_video = LipSyncShot()(cfg, product, character)
        if not pip_video:
            print("Failed to generate avatar PiP, returning base video only")
            return base_video
            
        print(f"Generated PiP video: {pip_video}")
        
        # Composite the videos using FFmpeg
        print("Compositing PiP overlay...")
        try:
            output_path = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name
            # Convert output path to forward slashes for FFmpeg compatibility
            output_path_forward = output_path.replace('\\', '/')
            
            # Create PiP overlay with the avatar in the bottom-right corner
            cmd = [
                'ffmpeg', '-y',
                '-i', base_video,    # Main video (background)
                '-i', pip_video,     # PiP video (overlay)
                '-filter_complex', 
                '[1:v]scale=320:240[pip];[0:v][pip]overlay=W-w-20:H-h-20[outv]',  # Scale PiP to 320x240 and position in bottom-right
                '-map', '[outv]',
                '-map', '1:a',       # Use audio from the PiP (avatar speaking)
                '-c:v', 'libx264',
                '-c:a', 'aac',
                '-t', '5',
                output_path_forward
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0:
                print(f"Successfully created UGC PiP video: {output_path}")
                # Clean up intermediate temp files
                if should_cleanup_product_image:
                    try:
                        os.remove(product_image)
                    except OSError:
                        pass
                try:
                    os.remove(base_video)
                except OSError:
                    pass
                try:
                    os.remove(pip_video)
                except OSError:
                    pass
                return output_path
            else:
                print(f"FFmpeg PiP composition error: {result.stderr}")
                print("Returning base video without PiP overlay")
                # Clean up intermediate temp files
                if should_cleanup_product_image:
                    try:
                        os.remove(product_image)
                    except OSError:
                        pass
                try:
                    os.remove(pip_video)
                except OSError:
                    pass
                return base_video
                
        except Exception as e:
            print(f"Error compositing PiP video: {e}")
            print("Returning base video without PiP overlay")
            # Clean up intermediate temp files
            if should_cleanup_product_image:
                try:
                    os.remove(product_image)
                except OSError:
                    pass
            try:
                os.remove(pip_video)
            except OSError:
                pass
            return base_video