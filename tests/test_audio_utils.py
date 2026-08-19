import os

from pipeline.tools.audio_utils import (
    detect_audio_beats,
    generate_synthetic_tone,
    get_audio_duration,
    normalize_audio_lufs,
)


def test_generate_synthetic_tone(tmp_path):
    out = os.path.join(tmp_path, "test.wav")
    path = generate_synthetic_tone(out, duration=2.5, frequency=440)
    assert os.path.exists(path)
    dur = get_audio_duration(path)
    assert dur is not None
    assert abs(dur - 2.5) < 0.2


def test_normalize_audio_lufs(tmp_path):
    out = os.path.join(tmp_path, "test_norm.wav")
    tone = generate_synthetic_tone(out, duration=2.0)
    norm_path = normalize_audio_lufs(tone, target_lufs=-14.0)
    assert os.path.exists(norm_path)
    dur = get_audio_duration(norm_path)
    assert dur is not None


def test_detect_audio_beats(tmp_path):
    out = os.path.join(tmp_path, "test_beats.wav")
    tone = generate_synthetic_tone(out, duration=5.0)
    beats = detect_audio_beats(tone, interval=2.0)
    assert len(beats) >= 2
    assert beats[0] == 0.0
