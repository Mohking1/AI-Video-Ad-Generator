import os, tempfile
from elevenlabs.client import ElevenLabs
from typing import Optional

client = ElevenLabs(api_key=os.getenv("ELEVENLABS_API_KEY"))

def tts(text: str) -> Optional[str]:
    if not client:
        return None
    audio = client.text_to_speech.convert(text=text, voice_id="JBFqnCBsd6RMkjVDRZzb", model_id="eleven_multilingual_v2", output_format="mp3_44100_128")
    tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
    tmp.write(audio)
    tmp.close()
    return tmp.name