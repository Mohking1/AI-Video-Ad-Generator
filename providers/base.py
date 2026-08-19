from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class WordTimestamp:
    word: str
    start: float
    end: float


@dataclass
class ProviderResult:
    success: bool
    media_path: str | None = None
    duration: float | None = None
    cost: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)
    word_timestamps: list[WordTimestamp] = field(default_factory=list)
    error: str | None = None
    error_code: str | None = None


class BaseVideoProvider(ABC):
    @abstractmethod
    def generate_video(
        self,
        prompt: str,
        start_image: str | None = None,
        duration: float = 5.0,
        aspect_ratio: str = "9:16",
        mode: str = "standard",
    ) -> ProviderResult:
        pass


class BaseTTSProvider(ABC):
    @abstractmethod
    def synthesize_speech(
        self,
        text: str,
        voice_id: str | None = None,
        language: str = "english",
    ) -> ProviderResult:
        pass


class BaseLipSyncProvider(ABC):
    @abstractmethod
    def sync_lips(
        self,
        video_path: str,
        audio_path: str,
    ) -> ProviderResult:
        pass
