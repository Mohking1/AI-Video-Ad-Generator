from typing import Optional
from ..tools import replicate_wrapper as rep, elevenlabs
from ..config import ShotConfig, ProductInfo, CharacterInfo


class TextOverlayShot:
    """Generates a karaoke-style text-overlay segment.

    Produces TTS via ElevenLabs and sends the audio to Autocaption to get
    captioned video assets. Returns path to the produced video or None.
    """

    def __call__(self, cfg: ShotConfig, product: ProductInfo, character: CharacterInfo) -> Optional[str]:
        aud = elevenlabs.tts(cfg.content)
        if not aud:
            return None
        # Autocaption expects a video input; we send a tiny blank video via Kling
        # or rely on Autocaption to create on top of a placeholder. Here we
        # create a minimal product background via Kling then apply autocaption.
        bg = rep.kling_text2video(f"Text overlay background for {product.product_type}, subtle motion, soft gradients", start_image=None, duration=5)
        if not bg:
            return None
        results = rep.autocaption(aud, transcript_file_input=None)
        # return the first autocaptioned file if present
        return results[0] if results else bg
