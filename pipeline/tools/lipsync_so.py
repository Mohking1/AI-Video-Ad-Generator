import os, requests, tempfile, time
from typing import Optional

API_KEY = os.getenv("LIPSYNC_API_KEY")
BASE = "https://api.sync.so/v2"

def lip_sync(image_path: str, audio_path: str) -> Optional[str]:
    if not API_KEY:
        return None

    def upload_file(file_path: str) -> Optional[str]:
        with open(file_path, "rb") as f:
            resp = requests.post("https://file.io", files={"file": f}, timeout=60)
        if resp.status_code == 200:
            data = resp.json()
            return data.get("link")
        return None

    video_url = upload_file(image_path)
    audio_url = upload_file(audio_path)
    if not video_url or not audio_url:
        return None

    data = {
        "model": "lipsync-2",
        "input": [
            {"type": "video", "url": video_url},
            {"type": "audio", "url": audio_url}
        ],
        "outputFileName": "lipsync_output"
    }

    resp = requests.post(
        f"{BASE}/generate",
        headers={"x-api-key": API_KEY},
        json=data,
        timeout=120,
    )
    if resp.status_code != 200:
        return None

    job = resp.json()
    job_id = job.get("id")
    if not job_id:
        return None

    while True:
        resp = requests.get(
            f"{BASE}/generate/{job_id}",
            headers={"x-api-key": API_KEY},
            timeout=60
        )
        if resp.status_code == 200:
            job = resp.json()
            status = job.get("status")
            if status == "COMPLETED":
                output_url = job.get("outputUrl")
                if output_url:
                    resp = requests.get(output_url, timeout=120)
                    if resp.status_code == 200:
                        tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
                        tmp.write(resp.content)
                        tmp.close()
                        return tmp.name
                return None
            elif status == "FAILED":
                return None
        time.sleep(5)