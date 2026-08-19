import os
import tempfile
import time

import replicate
import requests
from dotenv import load_dotenv

load_dotenv()

# Import cost tracker
try:
    from ..cost_tracker import get_tracker

    COST_TRACKING_ENABLED = True
except ImportError:
    COST_TRACKING_ENABLED = False
    print("⚠️ Cost tracking not available in replicate_wrapper")


def get_client():
    """Get replicate client with proper error handling."""
    token = os.getenv("REPLICATE_API_TOKEN")
    if not token:
        print("ERROR: REPLICATE_API_TOKEN not found in environment")
        print(f"Available env vars: {[k for k in os.environ.keys() if 'API' in k or 'KEY' in k]}")
        return None
    print(f"✓ REPLICATE_API_TOKEN found (length: {len(token)})")
    os.environ["REPLICATE_API_TOKEN"] = token
    return replicate


def kling_text2video(
    prompt: str,
    start_image: str | None = None,
    duration: int = 5,
    mode: str = "standard",
    negative_prompt: str = "",
    end_image: str | None = None,
) -> str | None:
    """Generate video using Kling model on Replicate."""
    print("\n=== Kling Text2Video Called ===")
    print(f"Prompt: {prompt[:100]}...")
    print(f"Start image: {start_image}")
    print(f"Duration: {duration}")

    client = get_client()
    if not client:
        print("ERROR: Failed to get Replicate client")
        return None

    try:
        input_dict = {"prompt": prompt, "mode": mode, "duration": duration, "negative_prompt": negative_prompt}

        # Add images if provided - need to pass file objects properly
        files_to_close = []
        if start_image and os.path.exists(start_image):
            start_file = open(start_image, "rb")
            input_dict["start_image"] = start_file
            files_to_close.append(start_file)
        elif start_image:
            input_dict["start_image"] = start_image

        if end_image and mode == "pro":
            if os.path.exists(end_image):
                end_file = open(end_image, "rb")
                input_dict["end_image"] = end_file
                files_to_close.append(end_file)
            else:
                input_dict["end_image"] = end_image

        try:
            print("Starting Kling video generation (this may take 3-4 minutes)...")
            out = replicate.run("kwaivgi/kling-v2.1", input=input_dict, timeout=300)
            print("Kling video generation completed successfully")
        finally:
            # Close any file handles we opened
            for f in files_to_close:
                f.close()

        # Handle the output properly - Replicate returns a list of FileOutput objects
        try:
            # Get the first video file from the output list
            if isinstance(out, list) and len(out) > 0:
                video_output = out[0]  # Get first video
            else:
                video_output = out

            # Create temporary file to save the video
            tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)

            # Download the video content using the url() method
            if hasattr(video_output, "url") and callable(video_output.url):
                # Use the url() method to get download URL
                video_url = video_output.url()
                print(f"Downloading video from: {video_url}")

                # Retry logic for network errors
                max_retries = 3
                for attempt in range(max_retries):
                    try:
                        resp = requests.get(video_url, timeout=300)
                        if resp.status_code == 200:
                            tmp.write(resp.content)
                            print("Video downloaded successfully")
                            break
                        else:
                            print(f"Failed to download video: {resp.status_code}")
                            if attempt < max_retries - 1:
                                wait_time = (2**attempt) + (attempt * 0.5)  # Exponential backoff with jitter
                                print(f"Retrying in {wait_time:.1f}s...")
                                time.sleep(wait_time)
                            else:
                                tmp.close()
                                return None
                    except (requests.exceptions.RequestException, OSError) as e:
                        print(f"Network error on attempt {attempt + 1}/{max_retries}: {e}")
                        if attempt < max_retries - 1:
                            wait_time = (2**attempt) + (attempt * 0.5)
                            print(f"Retrying in {wait_time:.1f}s...")
                            time.sleep(wait_time)
                        else:
                            tmp.close()
                            raise
            elif hasattr(video_output, "read"):
                # It's a file-like object, read the content directly
                content = video_output.read()
                tmp.write(content)
                print("Video content read successfully")
            else:
                # Fallback: treat as URL string
                video_url = str(video_output)
                print(f"Downloading video from URL: {video_url}")

                # Retry logic for network errors
                max_retries = 3
                for attempt in range(max_retries):
                    try:
                        resp = requests.get(video_url, timeout=300)
                        if resp.status_code == 200:
                            tmp.write(resp.content)
                            break
                        else:
                            print(f"Failed to download video: {resp.status_code}")
                            if attempt < max_retries - 1:
                                wait_time = (2**attempt) + (attempt * 0.5)
                                print(f"Retrying in {wait_time:.1f}s...")
                                time.sleep(wait_time)
                            else:
                                tmp.close()
                                return None
                    except (requests.exceptions.RequestException, OSError) as e:
                        print(f"Network error on attempt {attempt + 1}/{max_retries}: {e}")
                        if attempt < max_retries - 1:
                            wait_time = (2**attempt) + (attempt * 0.5)
                            print(f"Retrying in {wait_time:.1f}s...")
                            time.sleep(wait_time)
                        else:
                            tmp.close()
                            raise

            tmp.close()
            print(f"Video saved to: {tmp.name}")

            # Track cost
            if COST_TRACKING_ENABLED:
                tracker = get_tracker()
                tracker.add_kling_video(duration=duration, metadata={"prompt": prompt[:50]})

            return tmp.name

        except Exception as e:
            print(f"Error processing video output: {e}")
            return None

    except Exception as e:
        print(f"Error generating video with Kling: {e}")
        return None


def autocaption(
    video_file_input: str,
    font: str = "Poppins/Poppins-ExtraBold.ttf",
    color: str = "white",
    kerning: float = -5,
    opacity: float = 0,
    MaxChars: int = 20,
    fontsize: float = 7,
    translate: bool = False,
    output_video: bool = True,
    stroke_color: str = "black",
    stroke_width: float = 2.6,
    right_to_left: bool = False,
    subs_position: str = "bottom75",
    highlight_color: str = "yellow",
    output_transcript: bool = True,
    transcript_file_input: str | None = None,
) -> list[str]:
    """Add auto captions to video using Replicate."""
    client = get_client()
    if not client:
        return []

    try:
        input_dict = {
            "video_file_input": open(video_file_input, "rb") if os.path.exists(video_file_input) else video_file_input,
            "font": font,
            "color": color,
            "kerning": kerning,
            "opacity": opacity,
            "MaxChars": MaxChars,
            "fontsize": fontsize,
            "translate": translate,
            "output_video": output_video,
            "stroke_color": stroke_color,
            "stroke_width": stroke_width,
            "right_to_left": right_to_left,
            "subs_position": subs_position,
            "highlight_color": highlight_color,
            "output_transcript": output_transcript,
        }
        if transcript_file_input:
            input_dict["transcript_file_input"] = transcript_file_input

        out = replicate.run(
            "fictions-ai/autocaption:18a45ff0d95feb4449d192bbdc06b4a6df168fa33def76dfc51b78ae224b599b", input=input_dict
        )

        result_files = []
        outputs = out if isinstance(out, list) else [out]

        for index, item in enumerate(outputs):
            try:
                if hasattr(item, "url"):
                    url = item.url()
                else:
                    url = str(item)

                resp = requests.get(url, timeout=60)
                if resp.status_code == 200:
                    tmp = tempfile.NamedTemporaryFile(suffix=f"_caption_{index}.mp4", delete=False)
                    tmp.write(resp.content)
                    tmp.close()
                    result_files.append(tmp.name)
            except Exception as e:
                print(f"Error processing captioned video {index}: {e}")
                continue

        return result_files

    except Exception as e:
        print(f"Error adding captions to video: {e}")
        return []


def seedream_text2image(
    prompt: str,
    aspect_ratio: str = "16:9",
    size: str = "2K",
    width: int = 2048,
    height: int = 2048,
    max_images: int = 1,
    image_input: list | None = None,
    sequential_image_generation: str = "disabled",
) -> list[str]:
    """Generate images using SeedDream model on Replicate."""
    print("\n=== SeedDream Text2Image Called ===")
    print(f"Prompt: {prompt[:100]}...")
    print(f"Aspect ratio: {aspect_ratio}")

    client = get_client()
    if not client:
        print("ERROR: Failed to get Replicate client")
        return []

    try:
        input_dict = {
            "prompt": prompt,
            "aspect_ratio": aspect_ratio,
            "size": size,
            "width": width,
            "height": height,
            "max_images": max_images,
            "sequential_image_generation": sequential_image_generation,
        }

        # Handle image_input - convert local paths to file objects
        files_to_close = []
        if image_input:
            processed_images = []
            for img_path in image_input:
                if isinstance(img_path, str) and os.path.exists(img_path):
                    # Local file - open as file object
                    img_file = open(img_path, "rb")
                    processed_images.append(img_file)
                    files_to_close.append(img_file)
                else:
                    # Already a URL or file object
                    processed_images.append(img_path)

            if processed_images:
                input_dict["image_input"] = processed_images

        try:
            print("Starting SeedDream image generation...")
            out = replicate.run("bytedance/seedream-4", input=input_dict)
            result_files = []

            # Handle different output formats
            if isinstance(out, list):
                outputs = out
            else:
                outputs = [out]

            for index, item in enumerate(outputs):
                try:
                    # Handle different response formats from Replicate
                    if hasattr(item, "url") and callable(item.url):
                        url = item.url()
                    elif hasattr(item, "url") and not callable(item.url):
                        url = item.url
                    elif isinstance(item, str):
                        url = item
                    else:
                        url = str(item)

                    print(f"Downloading image {index} from: {url}")

                    # Retry logic for network errors
                    max_retries = 3
                    for attempt in range(max_retries):
                        try:
                            resp = requests.get(url, timeout=60)
                            if resp.status_code == 200:
                                tmp = tempfile.NamedTemporaryFile(suffix=f"_{index}.jpg", delete=False)
                                tmp.write(resp.content)
                                tmp.close()
                                result_files.append(tmp.name)
                                print(f"Successfully saved image {index}: {tmp.name}")
                                break
                            else:
                                print(f"Failed to download image {index}: HTTP {resp.status_code}")
                                if attempt < max_retries - 1:
                                    wait_time = (2**attempt) + (attempt * 0.5)
                                    print(f"Retrying in {wait_time:.1f}s...")
                                    time.sleep(wait_time)
                        except (requests.exceptions.RequestException, OSError) as e:
                            print(f"Network error on attempt {attempt + 1}/{max_retries}: {e}")
                            if attempt < max_retries - 1:
                                wait_time = (2**attempt) + (attempt * 0.5)
                                print(f"Retrying in {wait_time:.1f}s...")
                                time.sleep(wait_time)
                            else:
                                break
                except Exception as e:
                    print(f"Error processing image {index}: {e}")
                    continue

            # Track cost
            if COST_TRACKING_ENABLED and result_files:
                tracker = get_tracker()
                tracker.add_seedream_image(count=len(result_files), metadata={"prompt": prompt[:50]})

            return result_files
        finally:
            # Close any file handles we opened
            for f in files_to_close:
                try:
                    f.close()
                except Exception:
                    pass

    except Exception as e:
        print(f"Error generating images with SeedDream: {e}")
        return []


def whisper_transcribe(audio_path: str, language: str = "auto", transcription: str = "srt") -> str | None:
    """Transcribe audio using OpenAI Whisper on Replicate."""
    client = get_client()
    if not client:
        return None

    try:
        input_dict = {
            "audio": audio_path if audio_path.startswith("http") else open(audio_path, "rb"),
            "language": language,
            "transcription": transcription,
        }

        print("Starting Whisper transcription...")
        out = replicate.run(
            "openai/whisper:8099696689d249cf8b122d833c36ac3f75505c666a395ca40ef26f68e7d3d16e", input=input_dict
        )

        if transcription == "srt":
            # Whisper returns a dict with 'transcription' field containing SRT text
            if isinstance(out, dict) and "transcription" in out:
                return out["transcription"]
            # Fallback: try to convert to string
            return str(out)
        else:
            # For other formats, return as is
            return out

    except Exception as e:
        print(f"Error transcribing audio with Whisper: {e}")
        return None
