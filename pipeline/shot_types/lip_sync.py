from typing import Optional
from ..tools import elevenlabs, replicate_wrapper as rep
from ..config import ShotConfig, ProductInfo, CharacterInfo
import os
from sync import Sync
from sync.common import Audio, GenerationOptions, Video


class LipSyncShot:
    """Generates a lip-synced avatar talking head video.

    Uses Kling (via Replicate wrapper) to generate a base video, ElevenLabs
    to synthesize speech, and Sync SDK to produce the final talking head
    video. Returns path to an MP4 file or None on failure.
    """

    def __call__(self, cfg: ShotConfig, product: ProductInfo, character: CharacterInfo) -> Optional[str]:
        if not cfg.content.strip():
            print("Warning: No content provided for lip sync shot")
            return None
            
        print(f"Generating lip sync shot: {cfg.content[:50]}...")
        
        # Generate or use character image for lip sync
        if character.character_image_path and os.path.exists(character.character_image_path):
            start_image = character.character_image_path
            print(f"Using provided character image: {start_image}")
            should_cleanup_image = False
        else:
            # Generate character image for lip sync
            visual_desc = cfg.visual_settings.get('description', '')
            image_prompt = f"{character.description}, professional headshot, close-up face, neutral expression ready to speak, {visual_desc}, studio lighting, high quality portrait"
            
            print("Generating character image for lip sync...")
            char_images = rep.seedream_text2image(image_prompt, aspect_ratio="16:9", max_images=1)
            if not char_images:
                print("Failed to generate character image")
                return None
                
            start_image = char_images[0]
            print(f"Generated character image: {start_image}")
            should_cleanup_image = True
        
        # Generate video of the character talking
        video_prompt = f"{character.description}, professional talking head video, close-up, speaking naturally, mouth moving, studio lighting, high quality, realistic lip movements"
        
        print("Generating character video...")
        video_path = rep.kling_text2video(video_prompt, start_image=start_image, duration=5)  # Generate a 5-second video
        if not video_path:
            print("Failed to generate character video")
            return None
            
        print(f"Generated video: {video_path}")
        
        # Generate TTS audio
        print("Generating speech audio...")
        voice_tone = cfg.voice_settings.get('tone', 'professional')
        # You could map voice_tone to different voice IDs if needed
        audio_path = elevenlabs.tts(cfg.content)
        if not audio_path:
            print("Failed to generate speech audio")
            return None
            
        print(f"Generated audio: {audio_path}")
        
        # Generate lip-synced video using Sync
        print("Creating lip-synced video...")
        
        # Validate input files
        if not os.path.exists(video_path):
            print(f"Video file does not exist: {video_path}")
            return None
        if not os.path.exists(audio_path):
            print(f"Audio file does not exist: {audio_path}")
            return None
            
        # Check file sizes
        video_size = os.path.getsize(video_path)
        audio_size = os.path.getsize(audio_path)
        print(f"Video size: {video_size} bytes, Audio size: {audio_size} bytes")
        
        if video_size == 0:
            print("Video file is empty")
            return None
        if audio_size == 0:
            print("Audio file is empty")
            return None
        
        # Use Sync SDK for lip sync
        try:
            sync = Sync()
            
            # Open files for upload
            video_file = open(video_path, 'rb')
            audio_file = open(audio_path, 'rb')
            try:
                generation = sync.generations.create_with_files(
                    model="lipsync-2",
                    video=video_file,
                    audio=audio_file,
                )
                
                # Poll for completion
                import time
                job_id = generation.id
                while generation.status not in ['COMPLETED', 'FAILED', 'REJECTED']:
                    print(f"Polling lip sync status: {generation.status}")
                    time.sleep(10)
                    generation = sync.generations.get(job_id)
                
                if generation.status == 'COMPLETED':
                    output_url = generation.output_url
                    if output_url:
                        # Download the result
                        import requests
                        import tempfile
                        resp = requests.get(output_url)
                        if resp.status_code == 200:
                            tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
                            tmp.write(resp.content)
                            tmp.close()
                            result = tmp.name
                            print(f"Lip sync completed: {result}")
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
                            return result
                        else:
                            print(f"Failed to download lip sync result: {resp.status_code}")
                    else:
                        print("No output URL from Sync generation")
                else:
                    print(f"Sync generation failed: {generation.status}, error: {generation.error}, error_code: {getattr(generation, 'error_code', None)}")
            finally:
                video_file.close()
                audio_file.close()
                
        except Exception as e:
            print(f"Error during lip sync: {e}")
            
        # Clean up intermediate temp files on failure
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
        return None
