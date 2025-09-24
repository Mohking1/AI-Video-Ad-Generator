from typing import Optional
from ..tools import elevenlabs, lipsync_so, replicate_wrapper as rep
from ..config import ShotConfig, ProductInfo, CharacterInfo


class LipSyncShot:
    """Generates a lip-synced avatar talking head video.

    Uses SeedDream (via Replicate wrapper) to generate a base image, ElevenLabs
    to synthesize speech, and lipsync.so to produce the final talking head
    video. Returns path to an MP4 file or None on failure.
    """

    def __call__(self, cfg: ShotConfig, product: ProductInfo, character: CharacterInfo) -> Optional[str]:
        if not cfg.content.strip():
            print("Warning: No content provided for lip sync shot")
            return None
            
        print(f"Generating lip sync shot: {cfg.content[:50]}...")
        
        # Generate image of the character
        visual_desc = cfg.visual_settings.get('description', '')
        prompt = f"{character.description}, professional headshot, close-up talking head, {visual_desc}, studio lighting, high quality"
        
        print("Generating character image...")
        imgs = rep.seedream_text2image(prompt, aspect_ratio="16:9", max_images=1)
        if not imgs:
            print("Failed to generate character image")
            return None
            
        img_path = imgs[0]
        print(f"Generated image: {img_path}")
        
        # Generate TTS audio
        print("Generating speech audio...")
        voice_tone = cfg.voice_settings.get('tone', 'professional')
        # You could map voice_tone to different voice IDs if needed
        audio_path = elevenlabs.tts(cfg.content)
        if not audio_path:
            print("Failed to generate speech audio")
            return None
            
        print(f"Generated audio: {audio_path}")
        
        # Generate lip-synced video
        print("Creating lip-synced video...")
        result = lipsync_so.lip_sync(img_path, audio_path)
        
        if result:
            print(f"Lip sync completed: {result}")
        else:
            print("Lip sync failed")
            
        return result
