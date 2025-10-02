from typing import Optional
from ..tools import replicate_wrapper as rep, elevenlabs
from ..config import ShotConfig, ProductInfo, CharacterInfo
import tempfile
import subprocess
import os


class AvatarInteractionShot:
    """Creates avatar-product interaction shots with minimal motion.

    This implementation generates an image of the character with the product
    and converts it to a subtle motion video, optionally with narration.
    """

    def __call__(self, cfg: ShotConfig, product: ProductInfo, character: CharacterInfo) -> Optional[str]:
        print(f"Generating avatar interaction shot: {cfg.content[:50] if cfg.content else 'No content'}...")
        
        # Generate image of character with product
        visual_desc = cfg.visual_settings.get('description', '')
        prompt = f"{character.description} using {product.product_type} naturally, {visual_desc}, hands visible, product clearly shown, professional lighting, 16:9 aspect ratio"
        
        print("Generating character-product interaction image...")
        image_input = [character.character_image_path] if character.character_image_path and os.path.exists(character.character_image_path) else None
        imgs = rep.seedream_text2image(prompt, aspect_ratio="16:9", max_images=1, image_input=image_input)
        if not imgs:
            print("Failed to generate interaction image")
            return None
            
        start_img = imgs[0]
        print(f"Generated image: {start_img}")
        
        # Convert to subtle motion video
        motion_prompt = "very subtle motion, gentle breathing, minimal head movement, natural and realistic, product stays perfectly in frame"
        
        print("Converting to video with subtle motion...")
        video_path = rep.kling_text2video(motion_prompt, start_image=start_img, duration=5)
        if not video_path:
            print("Failed to generate interaction video")
            return None
            
        print(f"Generated video: {video_path}")
        
        # Add audio if content is provided
        if cfg.content and cfg.content.strip():
            print("Generating narration audio...")
            audio_path = elevenlabs.tts(cfg.content)
            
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
