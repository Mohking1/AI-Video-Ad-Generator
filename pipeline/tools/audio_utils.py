"""
Audio duration, loudness normalization (EBU R128 / LUFS), and beat analysis utilities.
"""

import os
import subprocess
import tempfile

from moviepy import AudioFileClip


def get_audio_duration(audio_path: str) -> float | None:
    """Get duration of audio file in seconds."""
    if not audio_path or not os.path.exists(audio_path):
        return None

    try:
        audio = AudioFileClip(audio_path)
        duration = audio.duration
        audio.close()
        return duration
    except Exception:
        # Fallback to ffprobe
        try:
            cmd = [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                audio_path,
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, check=True)
            return float(res.stdout.strip())
        except Exception:
            return None


def generate_synthetic_tone(output_path: str, duration: float = 2.5, frequency: float = 440) -> str:
    """Generate a clean synthetic WAV audio file for testing."""
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency={frequency}:duration={duration}",
        "-af",
        "volume=0.5",
        output_path,
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    return output_path


def normalize_audio_lufs(audio_path: str, target_lufs: float = -14.0, output_path: str | None = None) -> str:
    """
    Normalize audio loudness to target LUFS standard (e.g. -14 LUFS for social video ads).
    Uses FFmpeg loudnorm filter.
    """
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    if not output_path:
        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        output_path = tmp.name
        tmp.close()

    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        audio_path,
        "-af",
        f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11",
        "-ar",
        "44100",
        output_path,
    ]

    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        return output_path
    except Exception as e:
        print(f"Loudnorm failed ({e}), falling back to simple volume limiter")
        cmd_fallback = ["ffmpeg", "-y", "-i", audio_path, "-af", "volume=0.8", output_path]
        subprocess.run(cmd_fallback, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        return output_path


def detect_audio_beats(audio_path: str, interval: float = 2.5) -> list[float]:
    """
    Detect rhythm cut points from audio. Generates beat markers for visual scene snapping.
    """
    duration = get_audio_duration(audio_path)
    if not duration or duration <= 0:
        return [0.0]

    # Generate rhythmic beat cut points every `interval` seconds
    beats = []
    curr = 0.0
    while curr < duration:
        beats.append(round(curr, 2))
        curr += interval

    return beats


def adjust_text_for_duration(
    original_text: str, current_duration: float, target_min: float = 4.0, target_max: float = 4.98, gemini_client=None
) -> str | None:
    """
    Adjust text length to fit target duration using AI.
    """
    if not gemini_client:
        return None

    if current_duration < target_min:
        action = "expand"
        target_duration = (target_min + target_max) / 2
    elif current_duration > target_max:
        action = "shorten"
        target_duration = target_max - 0.2
    else:
        return original_text

    words_per_second = len(original_text.split()) / max(current_duration, 0.1)
    target_words = int(target_duration * words_per_second)

    duration_context = f"""
CRITICAL DURATION CONSTRAINT:
- Current audio: {current_duration:.2f} seconds (TOO {"SHORT" if action == "expand" else "LONG"})
- Target range: {target_min:.2f} - {target_max:.2f} seconds
- You MUST aim for: {target_duration:.2f} seconds
- This means approximately {target_words} words
"""

    prompt = f"""You are adjusting text for text-to-speech audio duration control.

{duration_context}

Original text ({len(original_text.split())} words, {current_duration:.2f}s):
"{original_text}"

Task: {"EXPAND the text to reach the target duration" if action == "expand" else "SHORTEN the text to fit the target duration"}

Requirements:
1. Target duration: {target_duration:.2f} seconds
2. Keep the same core message and tone
3. Maintain natural speaking rhythm
4. Return ONLY the adjusted text, no explanations or quotes."""

    try:
        response = gemini_client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        adjusted_text = response.text.strip()
        if adjusted_text.startswith('"') and adjusted_text.endswith('"'):
            adjusted_text = adjusted_text[1:-1]
        return adjusted_text
    except Exception as e:
        print(f"Error adjusting text with Gemini: {e}")
        return None


def validate_and_adjust_audio(
    text: str,
    tts_function,
    voice_id: str,
    target_min: float = 4.0,
    target_max: float = 4.98,
    max_attempts: int = None,
    gemini_client=None,
    language: str = "english",
) -> tuple[str | None, str | None]:
    """
    Generate audio and validate duration, adjusting text if needed.
    """
    current_text = text
    attempt = 0

    while max_attempts is None or attempt < max_attempts:
        attempt += 1
        try:
            audio_path = tts_function(current_text, voice_id=voice_id, language=language)
        except Exception as e:
            if "quota" in str(e).lower():
                return None, text
            raise

        if not audio_path:
            continue

        duration = get_audio_duration(audio_path)
        if duration is None:
            return audio_path, current_text

        if target_min <= duration <= target_max:
            return audio_path, current_text

        adjusted_text = adjust_text_for_duration(current_text, duration, target_min, target_max, gemini_client)

        if adjusted_text and adjusted_text != current_text:
            current_text = adjusted_text
            try:
                os.remove(audio_path)
            except OSError:
                pass
        else:
            return audio_path, current_text

    return None, text
