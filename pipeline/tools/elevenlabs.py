import os, tempfile
from elevenlabs.client import ElevenLabs
from typing import Optional

def get_client():
    api_key = os.getenv("ELEVENLABS_API_KEY")
    if not api_key:
        return None
    return ElevenLabs(api_key=api_key)

def tts(text: str, voice_id: str = None) -> Optional[str]:
    """Generate text-to-speech audio using ElevenLabs API."""
    client = get_client()
    if not client:
        print("Warning: ELEVENLABS_API_KEY not found, skipping TTS")
        return None
    
    if voice_id is None:
        voice_id = "JBFqnCBsd6RMkjVDRZzb"  # Default to George
    
    try:
        audio = client.text_to_speech.convert(
            text=text,
            voice_id=voice_id,
            model_id="eleven_multilingual_v2",
            output_format="mp3_44100_128"
        )
        
        tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
        # Convert audio generator to bytes if needed
        if hasattr(audio, '__iter__'):
            for chunk in audio:
                tmp.write(chunk)
        else:
            tmp.write(audio)
        tmp.close()
        return tmp.name
    except Exception as e:
        print(f"Error generating TTS: {e}")
        return None
    client = get_client()
    if not client:
        print("Warning: ELEVENLABS_API_KEY not found, skipping TTS")
        return None
    
    try:
        audio = client.text_to_speech.convert(
            text=text,
            voice_id=voice_id,
            model_id="eleven_multilingual_v2",
            output_format="mp3_44100_128"
        )
        
        tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
        # Convert audio generator to bytes if needed
        if hasattr(audio, '__iter__'):
            for chunk in audio:
                tmp.write(chunk)
        else:
            tmp.write(audio)
        tmp.close()
        return tmp.name
    except Exception as e:
        print(f"Error generating TTS: {e}")
        return None