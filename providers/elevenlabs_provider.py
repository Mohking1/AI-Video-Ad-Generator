import os
import tempfile

from .base import BaseTTSProvider, ProviderResult, WordTimestamp


class ElevenLabsTTSProvider(BaseTTSProvider):
    def __init__(self):
        self.api_key = os.getenv("ELEVENLABS_API_KEY")

    def synthesize_speech(
        self,
        text: str,
        voice_id: str | None = None,
        language: str = "english",
    ) -> ProviderResult:
        if not self.api_key:
            return ProviderResult(
                success=False,
                error="ELEVENLABS_API_KEY is not set",
                error_code="missing_api_key",
            )

        try:
            from elevenlabs.client import ElevenLabs

            from pipeline.tools.audio_utils import get_audio_duration

            client = ElevenLabs(api_key=self.api_key)
            chosen_voice = voice_id or (
                "pNInz6obpgDQGcFmaJgB" if language.lower() == "english" else "41GfRGR5eeQ7QaI6290n"
            )

            audio_generator = client.text_to_speech.convert(
                voice_id=chosen_voice,
                text=text,
                model_id="eleven_multilingual_v2",
                output_format="mp3_44100_128",
            )

            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
                for chunk in audio_generator:
                    tmp.write(chunk)
                output_path = tmp.name

            duration = get_audio_duration(output_path) or 3.0

            words = text.strip().split()
            word_count = max(len(words), 1)
            time_per_word = duration / word_count
            word_timestamps: list[WordTimestamp] = []
            curr = 0.0
            for w in words:
                nxt = min(duration, curr + time_per_word)
                word_timestamps.append(WordTimestamp(word=w, start=round(curr, 2), end=round(nxt, 2)))
                curr = nxt

            cost = round(len(text) * 0.00022, 5)

            return ProviderResult(
                success=True,
                media_path=output_path,
                duration=round(duration, 2),
                cost=cost,
                word_timestamps=word_timestamps,
                metadata={"provider": "elevenlabs", "voice_id": chosen_voice, "language": language},
            )

        except Exception as e:
            return ProviderResult(
                success=False,
                error=str(e),
                error_code="elevenlabs_api_error",
            )
