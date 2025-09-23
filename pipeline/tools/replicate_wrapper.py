import os, replicate, requests, tempfile
from typing import Optional
from dotenv import load_dotenv
load_dotenv()
os.environ["REPLICATE_API_TOKEN"] = os.getenv("REPLICATE_API_TOKEN", "")

def kling_text2video(
    prompt: str,
    start_image: str,
    duration: int = 5,
    mode: str = "standard",
    negative_prompt: str = "",
    end_image: Optional[str] = None
) -> Optional[str]:
    if not start_image:
        raise ValueError("start_image is required for kling-v2.1.")
    input_dict = {
        "prompt": prompt,
        "start_image": start_image,
        "mode": mode,
        "duration": duration,
        "negative_prompt": negative_prompt
    }
    if end_image and mode == "pro":
        input_dict["end_image"] = end_image
    out = replicate.run("kwaivgi/kling-v2.1", input=input_dict)
    url = str(out)
    resp = requests.get(url, timeout=60)
    if resp.status_code != 200:
        return None
    tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
    tmp.write(resp.content)
    tmp.close()
    return tmp.name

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
    transcript_file_input: str = None
) -> list:
    input_dict = {
        "video_file_input": video_file_input,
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
        "output_transcript": output_transcript
    }
    if transcript_file_input:
        input_dict["transcript_file_input"] = transcript_file_input
    out = replicate.run(
        "fictions-ai/autocaption:18a45ff0d95feb4449d192bbdc06b4a6df168fa33def76dfc51b78ae224b599b",
        input=input_dict
    )
    result_files = []
    for index, item in enumerate(out):
        url = item.url()
        resp = requests.get(url, timeout=60)
        if resp.status_code == 200:
            tmp = tempfile.NamedTemporaryFile(suffix=f"_{index}.mp4", delete=False)
            tmp.write(resp.content)
            tmp.close()
            result_files.append(tmp.name)
    return result_files

def seedream_text2image(
    prompt: str,
    aspect_ratio: str = "4:3",
    size: str = "2K",
    width: int = 2048,
    height: int = 2048,
    max_images: int = 1,
    image_input: Optional[list] = None,
    sequential_image_generation: str = "disabled"
) -> list:
    input_dict = {
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "size": size,
        "width": width,
        "height": height,
        "max_images": max_images,
        "sequential_image_generation": sequential_image_generation
    }
    if image_input:
        input_dict["image_input"] = image_input
    out = replicate.run("bytedance/seedream-4", input=input_dict)
    result_files = []
    for index, item in enumerate(out):
        url = item.url()
        resp = requests.get(url, timeout=60)
        if resp.status_code == 200:
            tmp = tempfile.NamedTemporaryFile(suffix=f"_{index}.jpg", delete=False)
            tmp.write(resp.content)
            tmp.close()
            result_files.append(tmp.name)
    return result_files