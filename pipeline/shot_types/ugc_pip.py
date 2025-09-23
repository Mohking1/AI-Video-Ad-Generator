from typing import Optional
from ..config import ShotConfig, ProductInfo, CharacterInfo
from .lip_sync import LipSyncShot
from ..tools import replicate_wrapper as rep


class UgcPipShot:
    """Creates a UGC-style picture-in-picture shot.

    Generates a base product video (Kling) and an avatar PiP using LipSyncShot.
    For now returns the base video path; compositing should be implemented by
    a dedicated video compositor (keeps single-responsibility).
    """

    def __call__(self, cfg: ShotConfig, product: ProductInfo, character: CharacterInfo) -> Optional[str]:
        # Base layer: product showcase via Kling
        base = rep.kling_text2video(
            f"Product showcase of {product.product_type}, clean studio background, product-centric framing, slow elegant motion, Indian market",
            start_image=None,
            duration=5,
        )
        if not base:
            return None

        # Avatar PiP generation (we create but do not composite here)
        avatar_path = LipSyncShot()(cfg, product, character)

        # TODO: implement compositor that overlays avatar_path onto base and returns composed mp4.
        # For now return base video to keep pipeline functional.
        return base
