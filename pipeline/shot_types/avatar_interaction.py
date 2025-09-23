from typing import Optional
from ..tools import replicate_wrapper as rep
from ..config import ShotConfig, ProductInfo, CharacterInfo


class AvatarInteractionShot:
    """Creates avatar-product interaction shots with strict motion constraints.

    This implementation instructs SeedDream to create an avatar already holding
    the product and uses Kling to convert to a short minimal-motion video.
    """

    def __call__(self, cfg: ShotConfig, product: ProductInfo, character: CharacterInfo) -> Optional[str]:
        prompt = f"{character.description} holding {product.product_type} naturally, minimal motion, hands visible, product never leaves frame"
        imgs = rep.seedream_text2image(prompt, aspect_ratio="16:9", max_images=1)
        if not imgs:
            return None
        start_img = imgs[0]
        # convert to minimal motion video via Kling
        return rep.kling_text2video("minimal motion, subtle breathing, tiny head nods only", start_image=start_img, duration=5)
