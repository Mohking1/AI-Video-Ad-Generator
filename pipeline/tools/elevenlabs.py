import os
import tempfile
import time

from elevenlabs.client import ElevenLabs

# Import cost tracker
try:
    from ..cost_tracker import get_tracker

    COST_TRACKING_ENABLED = True
except ImportError:
    COST_TRACKING_ENABLED = False
    print("⚠️ Cost tracking not available in elevenlabs")


def get_client():
    api_key = os.getenv("ELEVENLABS_API_KEY")
    if not api_key:
        print("ERROR: ELEVENLABS_API_KEY not found in environment")
        print(f"Available env vars: {[k for k in os.environ.keys() if 'API' in k or 'KEY' in k]}")
        return None
    print(f"✓ ELEVENLABS_API_KEY found (length: {len(api_key)})")
    return ElevenLabs(api_key=api_key)


def tts(text: str, voice_id: str = None, language: str = "english") -> str | None:
    """Generate text-to-speech audio using ElevenLabs API."""
    print("\n=== ElevenLabs TTS Called ===")
    print(f"Text: {text[:100]}...")
    print(f"Voice ID: {voice_id}")

    client = get_client()
    if not client:
        print("WARNING: ELEVENLABS_API_KEY not found, skipping TTS")
        return None

    if voice_id is None:
        voice_id = "JBFqnCBsd6RMkjVDRZzb"  # Default to George
    else:
        # Sanitize voice_id: Gemini or other components sometimes return a
        # name+id combination (e.g. "Sarah-EXAVITQu4vr4xnSDxMaL") or include
        # the id in parentheses. ElevenLabs expects only the alphanumeric id.
        import re

        # If voice_id already looks like a pure alphanumeric id, keep it.
        if not re.fullmatch(r"[A-Za-z0-9]+", voice_id):
            # Try to extract an id in parentheses: "Name (ID)"
            m = re.search(r"\(([A-Za-z0-9]+)\)", voice_id)
            if m:
                voice_id = m.group(1)
            else:
                # Fallback: take the last alphanumeric token of length>=6
                m2 = re.search(r"([A-Za-z0-9]{6,})$", voice_id)
                if m2:
                    extracted = m2.group(1)
                    print(f"Sanitized voice_id '{voice_id}' -> '{extracted}'")
                    voice_id = extracted
                else:
                    print(f"Warning: could not sanitize voice_id '{voice_id}', using as-is")

    try:
        # Prepare request parameters
        request_params = {
            "voice_id": voice_id,
            "text": text,
            "model_id": "eleven_multilingual_v2",
            "output_format": "mp3_44100_128",
        }

        # Add language code for non-English
        if language.lower() == "hindi":
            request_params["language_code"] = "hi"

        # Retry logic for network errors
        max_retries = 3
        audio = None
        for attempt in range(max_retries):
            try:
                audio = client.text_to_speech.convert(**request_params)
                break  # Success
            except Exception as e:
                error_str = str(e).lower()
                # Check if it's a network error
                if "temporary failure" in error_str or "name resolution" in error_str or "connection" in error_str:
                    print(f"Network error on attempt {attempt + 1}/{max_retries}: {e}")
                    if attempt < max_retries - 1:
                        wait_time = (2**attempt) + (attempt * 0.5)
                        print(f"Retrying in {wait_time:.1f}s...")
                        time.sleep(wait_time)
                    else:
                        raise
                else:
                    # Non-network error, don't retry
                    raise

        if audio is None:
            print("Error generating TTS: No audio returned after retries")
            return None

        tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
        # Convert audio generator to bytes if needed
        if hasattr(audio, "__iter__"):
            for chunk in audio:
                tmp.write(chunk)
        else:
            tmp.write(audio)
        tmp.close()

        # Track cost (character-based)
        if COST_TRACKING_ENABLED:
            tracker = get_tracker()
            char_count = len(text)
            tracker.add_elevenlabs_tts(text_length=char_count, metadata={"text": text[:50], "voice": voice_id})

        return tmp.name
    except Exception as e:
        error_str = str(e).lower()
        # Check if it's a quota/billing error - these should not be retried
        if "quota" in error_str or "credits" in error_str or "exceeded" in error_str or "billing" in error_str:
            print(f"ElevenLabs quota exceeded: {e}")
            raise RuntimeError("ElevenLabs quota exceeded - please add credits to your account") from e
        print(f"Error generating TTS: {e}")
        return None
