from agent.quality_gates import QUALITY_INSPECTOR, LoudnessGate, MotionBlurGate
from providers.mock_provider import MockTTSProvider, MockVideoProvider


def test_motion_blur_gate():
    video = MockVideoProvider().generate_video("sharp video", duration=2.0).media_path
    gate = MotionBlurGate()
    check = gate.check(video)
    assert check.passed is True
    assert check.score >= 0.0


def test_loudness_gate():
    audio = MockTTSProvider().synthesize_speech("Voiceover test").media_path
    gate = LoudnessGate()
    check = gate.check(audio)
    assert check.passed is True


def test_quality_inspector_composite():
    video = MockVideoProvider().generate_video("test video", duration=2.0).media_path
    results = QUALITY_INSPECTOR.inspect_video_segment(video, aspect_ratio="9:16")
    assert len(results) >= 3
    assert all(r.passed for r in results)
