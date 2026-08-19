"""
Timeline Manifest AST - Structured data model for 4-track commercial video rendering.
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class VideoClipSegment:
    """Individual visual segment in Track 1."""

    path: str
    duration: float
    transition_after: str | None = None  # "fade", "whip_right", "none"
    overlay_image: str | None = None  # e.g., product image badge or avatar bubble
    overlay_position: str = "bottom-right"  # "top-left", "top-right", "bottom-right", "bottom-left"
    overlay_scale: float = 0.25  # 25% of viewport width
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class AudioHit:
    """Sound effect or cue trigger in Track 3."""

    path: str
    timestamp: float  # in seconds
    volume: float = 0.8


@dataclass
class SubtitleWord:
    """Word timing for Track 4."""

    word: str
    start: float
    end: float


@dataclass
class TimelineManifest:
    """Complete 4-track video timeline representation."""

    aspect_ratio: str = "9:16"  # "9:16", "16:9", "1:1"
    clips: list[VideoClipSegment] = field(default_factory=list)
    voiceover_path: str | None = None
    background_music_path: str | None = None
    background_music_enabled: bool = True
    background_music_volume: float = 0.18
    sfx_hits: list[AudioHit] = field(default_factory=list)
    sfx_enabled: bool = True
    subtitles: list[SubtitleWord] = field(default_factory=list)
    subtitles_enabled: bool = True
    subtitle_style: str = "tiktok_yellow"  # "tiktok_yellow", "minimal_white", "bold_stroke"
    cta_text: str | None = None
    cta_badge_path: str | None = None

    @property
    def total_duration(self) -> float:
        return sum(c.duration for c in self.clips)
