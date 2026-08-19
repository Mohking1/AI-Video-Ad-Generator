import os
import subprocess
import tempfile

from google import genai

from ..config import CharacterInfo, ProductInfo, ShotConfig
from ..tools import elevenlabs
from ..tools import replicate_wrapper as rep
from ..tools.audio_utils import validate_and_adjust_audio


class TextOverlayShot:
    """Generates a text-overlay video segment.

    Creates a background video and overlays text using FFmpeg for better control.
    """

    def __call__(self, cfg: ShotConfig, product: ProductInfo, character: CharacterInfo) -> str | None:
        if not cfg.content.strip():
            print("Warning: No content provided for text overlay shot")
            return None

        print(f"Generating captioned text overlay shot: {cfg.content[:50]}...")

        # Generate background image
        aspect_ratio = cfg.aspect_ratio  # Use the aspect ratio from config

        # Use enhanced image prompt if available, otherwise build from description
        image_prompt = cfg.visual_settings.get("image_prompt")

        if not image_prompt or not image_prompt.strip():
            # Fallback to building prompt from description
            print("Using default image prompt construction...")
            visual_desc = cfg.visual_settings.get("description", "")

            # Adjust prompt based on aspect ratio
            if aspect_ratio == "9:16":
                composition_hint = "vertical composition, portrait orientation, centered design"
            else:
                composition_hint = "horizontal composition, landscape orientation"

            image_prompt = f"Background for {product.product_type} text overlay, {visual_desc}, {composition_hint}, clean minimal design, soft gradients, professional, abstract background"
        else:
            # Use enhanced prompt (already optimized for text overlay)
            image_prompt = f"{image_prompt}, text overlay friendly background"

        print(f"Generating background image (aspect ratio: {aspect_ratio})...")
        print(f"Image prompt: {image_prompt}")

        # Use product image as reference if provided, otherwise generate from scratch
        image_input = None
        if product.product_image_path and os.path.exists(product.product_image_path):
            image_input = [product.product_image_path]
            print(f"Using product image as reference: {product.product_image_path}")

        bg_images = rep.seedream_text2image(
            image_prompt, aspect_ratio=aspect_ratio, max_images=1, image_input=image_input
        )
        if not bg_images:
            print("Failed to generate background image")
            return None
        bg_image = bg_images[0]
        print(f"Generated background image: {bg_image}")

        # Generate background video from image
        # Use enhanced video prompt if available, default to static/minimal motion
        video_prompt = cfg.visual_settings.get("video_prompt")
        if not video_prompt or not video_prompt.strip():
            video_prompt = (
                "static shot, very subtle motion, gentle breathing effect, minimal changes, no panning, no zooming"
            )

        print("Generating background video from image...")
        print(f"Video prompt: {video_prompt}")
        bg_video = rep.kling_text2video(video_prompt, start_image=bg_image, duration=5)
        if not bg_video:
            print("Failed to generate background video")
            return None
        print(f"Generated background: {bg_video}")

        # Generate TTS audio with duration validation
        print("Generating text-to-speech with duration validation...")
        voice_id = cfg.voice_settings.get("voice_id")

        # Get Gemini client for text adjustment if needed
        gemini_client = None
        try:
            api_key = os.getenv("GEMINI_API_KEY")
            if api_key:
                gemini_client = genai.Client(api_key=api_key)
        except Exception as e:
            print(f"Could not initialize Gemini for text adjustment: {e}")

        # Validate and adjust audio duration
        audio_path, final_text = validate_and_adjust_audio(
            text=cfg.content,
            tts_function=elevenlabs.tts,
            voice_id=voice_id,
            target_min=4.0,
            target_max=4.98,
            max_attempts=None,  # Infinite retry until success
            gemini_client=gemini_client,
            language=cfg.language,
        )

        if not audio_path:
            print("Failed to generate audio, cannot create captions")
            return None

        if final_text != cfg.content:
            print(f"Text was adjusted for duration: '{final_text}'")

        # Transcribe audio to get timed captions
        print("Transcribing audio for captions...")
        srt_content = rep.whisper_transcribe(audio_path, transcription="srt")
        if not srt_content:
            print("Failed to transcribe audio, falling back to simple captions")
            srt_content = f"1\n00:00:00,000 --> 00:00:05,000\n{final_text.strip()}\n"

        # Create video with captions
        try:
            output_path = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name
            # Create SRT file in CWD and write content (ffmpeg subtitles filter parses basename better on Windows)
            srt_fp = os.path.join(os.getcwd(), f"captions_{next(tempfile._get_candidate_names())}.srt")
            with open(srt_fp, "w", encoding="utf-8") as srt_file:
                srt_file.write(srt_content)

            # Validate input files exist and are readable
            if not os.path.exists(bg_video):
                print(f"Background video file does not exist: {bg_video}")
                return None
            if not os.access(bg_video, os.R_OK):
                print(f"Background video file is not readable: {bg_video}")
                return None
            if audio_path and not os.path.exists(audio_path):
                print(f"Audio file does not exist: {audio_path}")
                audio_path = None
            if audio_path and not os.access(audio_path, os.R_OK):
                print(f"Audio file is not readable: {audio_path}")
                audio_path = None

            output_path_forward = output_path.replace("\\", "/")
            # Use basename for FFmpeg subtitles filter to avoid Windows path parsing issues
            srt_basename = os.path.basename(srt_fp)
            srt_dir = os.path.dirname(srt_fp)

            cmd = [
                "ffmpeg",
                "-y",
                "-i",
                bg_video,
            ]
            if audio_path:
                cmd.extend(["-i", audio_path])
            # Add subtitles filter
            cmd.extend(
                [
                    "-vf",
                    f"subtitles={srt_basename}",
                    "-c:v",
                    "libx264",
                    "-c:a",
                    "aac" if audio_path else "-an",
                    "-t",
                    "5",
                    output_path_forward,
                ]
            )

            print("Adding captions as subtitles...")
            print(f"SRT file path: {srt_fp}")
            print(f"FFmpeg command: {' '.join(cmd)}")
            # Set working directory to SRT file location so FFmpeg can find it by basename
            result = subprocess.run(cmd, capture_output=True, text=True, cwd=srt_dir)

            if result.returncode == 0:
                print(f"Successfully created captioned video: {output_path}")
                # Clean up intermediate temp files
                try:
                    os.remove(bg_image)
                except OSError:
                    pass
                try:
                    os.remove(bg_video)
                except OSError:
                    pass
                try:
                    os.remove(srt_fp)
                except OSError:
                    pass
                if audio_path:
                    try:
                        os.remove(audio_path)
                    except OSError:
                        pass
                return output_path
            else:
                print(f"FFmpeg error: {result.stderr}")
                print("Returning background video without captions")
                # Clean up intermediate temp files
                try:
                    os.remove(bg_image)
                except OSError:
                    pass
                try:
                    os.remove(bg_video)
                except OSError:
                    pass
                try:
                    os.remove(srt_fp)
                except OSError:
                    pass
                if audio_path:
                    try:
                        os.remove(audio_path)
                    except OSError:
                        pass
                return bg_video
        except Exception as e:
            print(f"Error creating captioned video: {e}")
            print("Returning background video without captions")
            # Clean up intermediate temp files
            try:
                os.remove(bg_image)
            except OSError:
                pass
            try:
                os.remove(srt_fp)
            except OSError:
                pass
            if audio_path:
                try:
                    os.remove(audio_path)
                except OSError:
                    pass
            return bg_video
