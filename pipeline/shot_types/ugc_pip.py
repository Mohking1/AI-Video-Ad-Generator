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
        base_aspect_ratio = cfg.aspect_ratio  # Use the base aspect ratio from config
        
        # Always use SeedDream to enhance/generate product image for proper background
        # Use enhanced image prompt if available for base product
        image_prompt = cfg.visual_settings.get('image_prompt')
        
        if not image_prompt or not image_prompt.strip():
            # Fallback to building prompt from description
            print("Using default image prompt construction...")
            visual_desc = cfg.visual_settings.get('description', '')
            
            # Adjust prompt based on aspect ratio
            if base_aspect_ratio == "9:16":
                composition_hint = "vertical composition, portrait orientation, product centered"
            else:
                composition_hint = "horizontal composition, landscape orientation"
            
            product_image_prompt = f"Product showcase of {product.product_type}, {visual_desc}, {composition_hint}, clean studio background, product-centric framing, professional commercial photography"
        else:
            # Use enhanced prompt with product context
            product_image_prompt = f"{product.product_type}, {image_prompt}, product showcase style"
        
        print(f"Generating base product image (aspect ratio: {base_aspect_ratio})...")
        print(f"Product image prompt: {product_image_prompt}")
        
        # Use product image as reference if provided
        image_input = None
        if product.product_image_path and os.path.exists(product.product_image_path):
            image_input = [product.product_image_path]
            print(f"Using product image as reference: {product.product_image_path}")
        
        product_images = rep.seedream_text2image(
            product_image_prompt, 
            aspect_ratio=base_aspect_ratio, 
            max_images=1,
            image_input=image_input
        )
        if not product_images:
            print("Failed to generate base product image")
            return None
            
        product_image = product_images[0]
        print(f"Generated product image: {product_image}")
        should_cleanup_product_image = True
        
        # Generate base product video from image
        # Use enhanced video prompt if available, default to static/minimal motion
        video_prompt = cfg.visual_settings.get('video_prompt')
        if not video_prompt or not video_prompt.strip():
            video_prompt = "static shot, minimal movement, subtle lighting changes, no panning, no zooming, product showcase style, professional commercial"
        
        print("Generating base product video from image...")
        print(f"Base video prompt: {video_prompt}")
        base_video = rep.kling_text2video(video_prompt, start_image=product_image, duration=5)
        if not base_video:
            print("Failed to generate base product video")
            return None
            
        print(f"Generated base video: {base_video}")
        
        # Generate avatar PiP video using LipSyncShot with PORTRAIT aspect ratio
        # This prevents stretching when overlaying on the base video
        print("Generating avatar PiP with portrait aspect ratio...")
        
        # Create a modified config for the PiP with portrait aspect ratio
        pip_cfg = ShotConfig(
            shot_type=cfg.shot_type,
            duration=cfg.duration,
            content=cfg.content,
            voice_settings=cfg.voice_settings.copy(),
            visual_settings=cfg.visual_settings.copy(),
            aspect_ratio="9:16"  # Always use portrait for PiP avatar to avoid stretching
        )
        
        pip_video = LipSyncShot()(pip_cfg, product, character)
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
            
            # Calculate PiP dimensions based on base video aspect ratio
            # For 16:9 base: make PiP smaller (280x498 for 9:16 portrait)
            # For 9:16 base: make PiP proportionally smaller
            if base_aspect_ratio == "9:16":
                pip_width = 180
                pip_height = 320
                padding = 15
            else:
                pip_width = 280
                pip_height = 498
                padding = 20
            
            # Create PiP overlay with the avatar in the bottom-right corner
            # Using scale to maintain aspect ratio without stretching
            cmd = [
                'ffmpeg', '-y',
                '-i', base_video,    # Main video (background)
                '-i', pip_video,     # PiP video (overlay - portrait 9:16)
                '-filter_complex', 
                f'[1:v]scale={pip_width}:{pip_height}:force_original_aspect_ratio=decrease,pad={pip_width}:{pip_height}:(ow-iw)/2:(oh-ih)/2[pip];[0:v][pip]overlay=W-w-{padding}:H-h-{padding}[outv]',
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