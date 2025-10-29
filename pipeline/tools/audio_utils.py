"""
Audio duration utilities for ensuring speech fits within video duration constraints.
"""
import os
from typing import Optional, Tuple
from moviepy import AudioFileClip
from google import genai


def get_audio_duration(audio_path: str) -> Optional[float]:
    """Get duration of audio file in seconds."""
    if not audio_path or not os.path.exists(audio_path):
        return None
    
    try:
        audio = AudioFileClip(audio_path)
        duration = audio.duration
        audio.close()
        return duration
    except Exception as e:
        print(f"Error getting audio duration: {e}")
        return None


def adjust_text_for_duration(
    original_text: str, 
    current_duration: float, 
    target_min: float = 4.0, 
    target_max: float = 4.98,
    gemini_client = None
) -> Optional[str]:
    """
    Adjust text length to fit target duration using AI.
    
    Args:
        original_text: The original text that was too long/short
        current_duration: Current audio duration in seconds
        target_min: Minimum acceptable duration (default 4.0s)
        target_max: Maximum acceptable duration (default 4.98s)
        gemini_client: Gemini client instance for text adjustment
    
    Returns:
        Adjusted text or None if adjustment fails
    """
    if not gemini_client:
        return None
    
    # Calculate if we need to shorten or lengthen
    if current_duration < target_min:
        action = "expand"
        target_duration = (target_min + target_max) / 2  # Aim for middle
    elif current_duration > target_max:
        action = "shorten"
        target_duration = target_max - 0.2  # Aim slightly under max
    else:
        return original_text  # Already in range
    
    # Calculate target word count (assuming ~3 words per second for natural speech)
    words_per_second = len(original_text.split()) / current_duration
    target_words = int(target_duration * words_per_second)
    
    prompt = f"""Adjust this text for a {target_duration:.1f} second voice-over (target: {target_words} words).

Original text ({len(original_text.split())} words, {current_duration:.1f}s): "{original_text}"

Task: {"Add more detail and descriptive words" if action == "expand" else "Make it more concise while keeping the core message"}

Requirements:
- Target length: approximately {target_words} words
- Keep the same core message and tone
- Maintain natural speaking rhythm
- {"Elaborate with more descriptive language" if action == "expand" else "Remove filler words and be direct"}

Return ONLY the adjusted text, no explanations."""

    try:
        response = gemini_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )
        
        # Extract token usage
        token_usage = {
            "prompt_tokens": getattr(response.usage_metadata, 'prompt_token_count', 0),
            "output_tokens": getattr(response.usage_metadata, 'candidates_token_count', 0),
            "total_tokens": getattr(response.usage_metadata, 'total_token_count', 0)
        }
        print(f"   Gemini Flash tokens: {token_usage['prompt_tokens']} input, {token_usage['output_tokens']} output")
        
        adjusted_text = response.text.strip()
        # Remove quotes if Gemini wrapped the response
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
    max_attempts: int = 2,
    gemini_client = None,
    language: str = "english"
) -> Tuple[Optional[str], Optional[str]]:
    """
    Generate audio and validate duration, adjusting text if needed.
    
    Args:
        text: Original text to synthesize
        tts_function: Function to call for TTS (e.g., elevenlabs.tts)
        voice_id: Voice ID to use
        target_min: Minimum acceptable duration
        target_max: Maximum acceptable duration
        max_attempts: Maximum number of regeneration attempts
        gemini_client: Gemini client for text adjustment
    
    Returns:
        Tuple of (final_audio_path, final_text_used)
    """
    current_text = text
    
    for attempt in range(max_attempts):
        # Generate audio
        audio_path = tts_function(current_text, voice_id=voice_id, language=language)
        if not audio_path:
            print(f"TTS generation failed on attempt {attempt + 1}")
            continue
        
        # Check duration
        duration = get_audio_duration(audio_path)
        if duration is None:
            print(f"Could not determine audio duration on attempt {attempt + 1}")
            # Return the audio anyway, might still work
            return audio_path, current_text
        
        print(f"Attempt {attempt + 1}: Audio duration {duration:.2f}s (target: {target_min}-{target_max}s)")
        
        # Check if duration is acceptable
        if target_min <= duration <= target_max:
            print(f"✓ Audio duration {duration:.2f}s is within acceptable range")
            return audio_path, current_text
        
        # Duration out of range - try to adjust
        if attempt < max_attempts - 1:  # Don't adjust on last attempt
            print(f"⚠ Duration {duration:.2f}s out of range, adjusting text...")
            adjusted_text = adjust_text_for_duration(
                current_text, 
                duration, 
                target_min, 
                target_max,
                gemini_client
            )
            
            if adjusted_text and adjusted_text != current_text:
                print(f"Adjusted text: '{adjusted_text}'")
                current_text = adjusted_text
                # Clean up the audio that didn't work
                try:
                    os.remove(audio_path)
                except OSError:
                    pass
            else:
                print("Could not adjust text, using current audio")
                return audio_path, current_text
        else:
            # Last attempt - use what we have
            if duration < target_min:
                print(f"⚠ Audio is short ({duration:.2f}s), but using it (silence will pad to {target_max}s)")
            else:
                print(f"⚠ Audio is long ({duration:.2f}s), will be trimmed to {target_max}s")
            return audio_path, current_text
    
    # All attempts failed
    print("All TTS attempts failed")
    return None, text


def stretch_audio_to_duration(audio_path: str, target_duration: float = 4.98) -> Optional[str]:
    """
    Stretch audio to target duration using time-stretching (preserves pitch).
    Use this as a last resort for short audio.
    
    Args:
        audio_path: Path to audio file
        target_duration: Target duration in seconds
    
    Returns:
        Path to stretched audio file or None
    """
    try:
        from moviepy import AudioFileClip
        import tempfile
        
        audio = AudioFileClip(audio_path)
        original_duration = audio.duration
        
        if original_duration >= target_duration:
            audio.close()
            return audio_path  # No need to stretch
        
        # Calculate stretch factor
        stretch_factor = target_duration / original_duration
        
        # Only stretch if factor is reasonable (< 1.3x to avoid weird audio)
        if stretch_factor > 1.3:
            print(f"⚠ Stretch factor {stretch_factor:.2f}x too high, will use silence padding instead")
            audio.close()
            return audio_path
        
        # Use ffmpeg to stretch audio with atempo filter
        output_path = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False).name
        
        import subprocess
        cmd = [
            'ffmpeg', '-y',
            '-i', audio_path,
            '-filter:a', f'atempo={1/stretch_factor}',  # atempo is inverse of stretch
            '-vn',
            output_path
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            audio.close()
            print(f"✓ Audio stretched from {original_duration:.2f}s to ~{target_duration:.2f}s")
            return output_path
        else:
            print(f"FFmpeg stretch failed: {result.stderr}")
            audio.close()
            return audio_path
            
    except Exception as e:
        print(f"Error stretching audio: {e}")
        return audio_path
