from typing import Optional
from ..tools import replicate_wrapper as rep, elevenlabs
from ..config import ShotConfig, ProductInfo, CharacterInfo


class ProductNarrationShot:
    """Generates product-focused background narration shots using Kling and ElevenLabs."""

    def __call__(self, cfg: ShotConfig, product: ProductInfo, character: CharacterInfo) -> Optional[str]:
        prompt = f"{product.product_type} product video, demonstration and feature highlights, {cfg.visual_settings.get('description','')}, gentle camera moves"
        # generate TTS
        aud = elevenlabs.tts(cfg.content)
        video = rep.kling_text2video(prompt, start_image=None, duration=5)
        # For strict synchronization more advanced logic would be required.
        # Return the generated video; downstream steps can mux audio if needed.
        return video
