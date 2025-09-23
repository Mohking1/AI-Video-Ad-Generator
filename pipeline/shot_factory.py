from __future__ import annotations
from typing import Optional
from .config import ShotConfig, ProductInfo, CharacterInfo
from .shot_types.lip_sync import LipSyncShot as _Lip
from .shot_types.product_narration import ProductNarrationShot as _Prod
from .shot_types.text_overlay import TextOverlayShot as _Text
from .shot_types.avatar_interaction import AvatarInteractionShot as _Interact
from .shot_types.ugc_pip import UgcPipShot as _Ugc


# Maintain backward-compatible class names that delegate to the modular
# implementations. This keeps imports used elsewhere working while keeping
# logic split across multiple files.
class LipSyncShot(_Lip):
    pass


class ProductNarrationShot(_Prod):
    pass


class TextOverlayShot(_Text):
    pass


class AvatarInteractionShot(_Interact):
    pass


class UgcpipShot(_Ugc):
    pass