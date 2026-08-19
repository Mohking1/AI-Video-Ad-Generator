import subprocess
import tempfile

from .base import (
    BaseLipSyncProvider,
    BaseTTSProvider,
    BaseVideoProvider,
    ProviderResult,
    WordTimestamp,
)


class MockVideoProvider(BaseVideoProvider):
    def generate_video(
        self,
        prompt: str,
        start_image: str | None = None,
        duration: float = 5.0,
        aspect_ratio: str = "9:16",
        mode: str = "standard",
    ) -> ProviderResult:
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
            output_path = tmp.name

        if aspect_ratio == "9:16":
            width, height = 720, 1280
        elif aspect_ratio == "1:1":
            width, height = 720, 720
        else:
            width, height = 1280, 720

        cmd = [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"smptebars=size={width}x{height}:rate=24:duration={duration}",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            output_path,
        ]

        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        return ProviderResult(
            success=True,
            media_path=output_path,
            duration=float(duration),
            cost=0.001,
            metadata={"provider": "mock", "prompt": prompt, "aspect_ratio": aspect_ratio},
        )


class MockTTSProvider(BaseTTSProvider):
    def synthesize_speech(
        self,
        text: str,
        voice_id: str | None = None,
        language: str = "english",
    ) -> ProviderResult:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            output_path = tmp.name

        words = text.strip().split()
        word_count = max(len(words), 1)
        duration = max(1.5, word_count / 2.5)

        cmd = [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=440:duration={duration}",
            "-af",
            "volume=0.4",
            output_path,
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        word_timestamps: list[WordTimestamp] = []
        time_per_word = duration / word_count
        current_time = 0.0
        for w in words:
            end_time = min(duration, current_time + time_per_word)
            word_timestamps.append(WordTimestamp(word=w, start=round(current_time, 2), end=round(end_time, 2)))
            current_time = end_time

        return ProviderResult(
            success=True,
            media_path=output_path,
            duration=round(duration, 2),
            cost=0.0005,
            word_timestamps=word_timestamps,
            metadata={"provider": "mock", "text": text, "language": language},
        )


class MockLipSyncProvider(BaseLipSyncProvider):
    def sync_lips(
        self,
        video_path: str,
        audio_path: str,
    ) -> ProviderResult:
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
            output_path = tmp.name

        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            video_path,
            "-i",
            audio_path,
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-shortest",
            output_path,
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        return ProviderResult(
            success=True,
            media_path=output_path,
            cost=0.002,
            metadata={"provider": "mock_lipsync"},
        )
