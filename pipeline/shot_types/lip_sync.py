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
        prompt = f"{character.description}, close-up talking head, {cfg.visual_settings.get('description','')}, studio lighting"
        imgs = rep.seedream_text2image(prompt, aspect_ratio="16:9", max_images=1)
        if not imgs:
            return None
        img = imgs[0]
        # TTS audio
        aud = elevenlabs.tts(cfg.content)
        if not aud:
            return None
        # lip sync (image + audio -> video)
        return lipsync_so.lip_sync(img, aud)
