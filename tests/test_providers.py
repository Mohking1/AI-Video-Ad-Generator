import os

from providers import get_provider_router
from providers.mock_provider import MockLipSyncProvider, MockTTSProvider, MockVideoProvider


def test_mock_video_provider():
    provider = MockVideoProvider()
    result = provider.generate_video("test prompt", aspect_ratio="9:16", duration=2.0)
    assert result.success is True
    assert result.media_path is not None
    assert os.path.exists(result.media_path)
    assert result.duration == 2.0
    assert result.metadata["aspect_ratio"] == "9:16"


def test_mock_tts_provider():
    provider = MockTTSProvider()
    result = provider.synthesize_speech("Hello world, this is a test ad.", language="english")
    assert result.success is True
    assert result.media_path is not None
    assert os.path.exists(result.media_path)
    assert result.duration > 0
    assert len(result.word_timestamps) > 0


def test_mock_lipsync_provider():
    video = MockVideoProvider().generate_video("person speaking", duration=2.0).media_path
    audio = MockTTSProvider().synthesize_speech("Test speech").media_path
    provider = MockLipSyncProvider()
    result = provider.sync_lips(video, audio)
    assert result.success is True
    assert result.media_path is not None
    assert os.path.exists(result.media_path)


def test_provider_router():
    router = get_provider_router(force_mock=True)
    assert router.get_video_provider() is not None
    assert router.get_tts_provider() is not None
    assert router.get_lipsync_provider() is not None
