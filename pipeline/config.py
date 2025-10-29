from __future__ import annotations
from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, Any, Optional

class ShotType(Enum):
    LIP_SYNC_AVATAR = "lip_sync_avatar"
    UGC_PIP = "ugc_pip"
    PRODUCT_NARRATION = "product_narration"
    AVATAR_INTERACTION = "avatar_interaction"
    TEXT_OVERLAY = "text_overlay"

class AdFormat(Enum):
    VERTICAL = "vertical"  # 9:16 for mobile/social media
    HORIZONTAL = "horizontal"  # 16:9 for desktop/TV

@dataclass
class ShotConfig:
    shot_type: ShotType
    duration: float = 5.0
    content: str = ""
    voice_settings: Dict[str, Any] = field(default_factory=dict)
    visual_settings: Dict[str, Any] = field(default_factory=dict)
    aspect_ratio: str = "16:9"  # Default aspect ratio for the shot
    language: str = "english"  # Language for the shot content

@dataclass
class ProductInfo:
    product_type: str
    brand_message: str = ""
    target_audience: str = "Indian consumers"
    product_image_path: Optional[str] = None
    ad_format: AdFormat = AdFormat.HORIZONTAL  # Default to horizontal

@dataclass
class CharacterInfo:
    description: str
    voice_style: str = "professional"
    character_image_path: Optional[str] = None