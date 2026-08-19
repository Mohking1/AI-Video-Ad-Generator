import os

from .base import (
    BaseLipSyncProvider,
    BaseTTSProvider,
    BaseVideoProvider,
    ProviderResult,
    WordTimestamp,
)
from .elevenlabs_provider import ElevenLabsTTSProvider
from .fal_provider import FalVideoProvider
from .mock_provider import MockLipSyncProvider, MockTTSProvider, MockVideoProvider
from .replicate_provider import ReplicateVideoProvider

__all__ = [
    "BaseLipSyncProvider",
    "BaseTTSProvider",
    "BaseVideoProvider",
    "ElevenLabsTTSProvider",
    "FalVideoProvider",
    "MockLipSyncProvider",
    "MockTTSProvider",
    "MockVideoProvider",
    "ProviderResult",
    "ProviderRouter",
    "ReplicateVideoProvider",
    "WordTimestamp",
    "get_provider_router",
]


class ProviderRouter:
    """Routes requests to active provider based on environment/config."""

    def __init__(self, force_mock: bool = False):
        self.force_mock = force_mock

    def get_video_provider(self, preferred_backend: str | None = None) -> BaseVideoProvider:
        if self.force_mock:
            return MockVideoProvider()

        if preferred_backend == "fal" and (os.getenv("FAL_KEY") or os.getenv("FAL_API_KEY")):
            return FalVideoProvider()
        elif os.getenv("REPLICATE_API_TOKEN"):
            return ReplicateVideoProvider()
        elif os.getenv("FAL_KEY") or os.getenv("FAL_API_KEY"):
            return FalVideoProvider()
        else:
            return MockVideoProvider()

    def get_tts_provider(self) -> BaseTTSProvider:
        if self.force_mock:
            return MockTTSProvider()

        if os.getenv("ELEVENLABS_API_KEY"):
            return ElevenLabsTTSProvider()
        else:
            return MockTTSProvider()

    def get_lipsync_provider(self) -> BaseLipSyncProvider:
        return MockLipSyncProvider()


_GLOBAL_ROUTER = ProviderRouter()


def get_provider_router(force_mock: bool = False) -> ProviderRouter:
    if force_mock:
        return ProviderRouter(force_mock=True)
    return _GLOBAL_ROUTER
