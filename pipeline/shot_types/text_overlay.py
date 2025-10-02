from typing import Optional
from ..tools import replicate_wrapper as rep, elevenlabs
from ..config import ShotConfig, ProductInfo, CharacterInfo
import tempfile
import subprocess
import os


class TextOverlayShot:
    """Generates a text-overlay video segment.

    Creates a background video and overlays text using FFmpeg for better control.
    """

    def __call__(self, cfg: ShotConfig, product: ProductInfo, character: CharacterInfo) -> Optional[str]:
        if not cfg.content.strip():
            print("Warning: No content provided for text overlay shot")
            return None

        print(f"Generating captioned text overlay shot: {cfg.content[:50]}...")

        # Generate background image
        visual_desc = cfg.visual_settings.get('description', '')
        image_prompt = f"Background for {product.product_type} text overlay, {visual_desc}, clean minimal design, soft gradients, professional, abstract background"
        print("Generating background image...")
        bg_images = rep.seedream_text2image(image_prompt, aspect_ratio="16:9", max_images=1)
        if not bg_images:
            print("Failed to generate background image")
            return None
        bg_image = bg_images[0]
        print(f"Generated background image: {bg_image}")

        # Generate background video from image
        video_prompt = "subtle motion, gentle movement, soft animation, minimal changes"
        print("Generating background video from image...")
        bg_video = rep.kling_text2video(video_prompt, start_image=bg_image, duration=5)
        if not bg_video:
            print("Failed to generate background video")
            return None
        print(f"Generated background: {bg_video}")

        # Generate TTS audio
        print("Generating text-to-speech...")
        audio_path = elevenlabs.tts(cfg.content)
        if not audio_path:
            print("Failed to generate audio, cannot create captions")
            return None
        
        # Transcribe audio to get timed captions
        print("Transcribing audio for captions...")
        srt_content = rep.whisper_transcribe(audio_path, transcription="srt")
        if not srt_content:
            print("Failed to transcribe audio, falling back to simple captions")
            srt_content = f"1\n00:00:00,000 --> 00:00:05,000\n{cfg.content.strip()}\n"

        # Create video with captions
        try:
            output_path = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name
            # Create SRT file in CWD and write content (ffmpeg subtitles filter parses basename better on Windows)
            srt_fp = os.path.join(os.getcwd(), f"captions_{next(tempfile._get_candidate_names())}.srt")
            with open(srt_fp, 'w', encoding='utf-8') as srt_file:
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

            output_path_forward = output_path.replace('\\', '/')
            # Use basename for FFmpeg subtitles filter to avoid Windows path parsing issues
            # FFmpeg treats colons as option separators, so drive letters (E:) cause problems
            srt_basename = os.path.basename(srt_fp)
            srt_dir = os.path.dirname(srt_fp)

            cmd = [
                'ffmpeg', '-y',
                '-i', bg_video,
            ]
            if audio_path:
                cmd.extend(['-i', audio_path])
            # Add subtitles filter
            cmd.extend([
                '-vf', f'subtitles={srt_basename}',
                '-c:v', 'libx264',
                '-c:a', 'aac' if audio_path else '-an',
                '-t', '5',
                output_path_forward
            ])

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
