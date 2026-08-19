import os

from agent.compositor import FourTrackCompositor
from agent.timeline.manifest import SubtitleWord, TimelineManifest, VideoClipSegment
from agent.timeline.subtitles import SubtitlesGenerator, SubtitleStyle
from providers.mock_provider import MockTTSProvider, MockVideoProvider


def test_subtitles_generation(tmp_path):
    gen = SubtitlesGenerator()
    words = [
        {"word": "Stop", "start": 0.0, "end": 0.5},
        {"word": "scrolling", "start": 0.5, "end": 1.2},
        {"word": "now!", "start": 1.2, "end": 1.8},
    ]
    ass_path = os.path.join(tmp_path, "test.ass")
    res = gen.generate_ass_file(words, ass_path, style=SubtitleStyle.TIKTOK_YELLOW)
    assert os.path.exists(res)
    with open(res, "r", encoding="utf-8") as f:
        content = f.read()
    assert "STOP" in content or "Stop" in content
    assert "SCROLLING" in content or "scrolling" in content


def test_four_track_compositor_render(tmp_path):
    v1 = MockVideoProvider().generate_video("clip 1", duration=2.0).media_path
    v2 = MockVideoProvider().generate_video("clip 2", duration=2.0).media_path
    tts_result = MockTTSProvider().synthesize_speech("Awesome smart watch product for fitness enthusiasts")

    manifest = TimelineManifest(
        aspect_ratio="9:16",
        clips=[VideoClipSegment(path=v1, duration=2.0), VideoClipSegment(path=v2, duration=2.0)],
        voiceover_path=tts_result.media_path,
        subtitles=[SubtitleWord(word=w.word, start=w.start, end=w.end) for w in tts_result.word_timestamps],
        background_music_enabled=True,
        sfx_enabled=True,
    )

    out_file = os.path.join(tmp_path, "output.mp4")
    compositor = FourTrackCompositor()
    rendered_path = compositor.render(manifest, out_file)
    assert os.path.exists(rendered_path)
    assert os.path.getsize(rendered_path) > 0
