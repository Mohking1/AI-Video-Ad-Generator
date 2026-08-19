import os
import tempfile

import requests

from .base import BaseVideoProvider, ProviderResult


class ReplicateVideoProvider(BaseVideoProvider):
    def __init__(self, model_version: str = "kwaivgi/kling-v2.1"):
        self.model_version = model_version
        self.api_token = os.getenv("REPLICATE_API_TOKEN")

    def generate_video(
        self,
        prompt: str,
        start_image: str | None = None,
        duration: float = 5.0,
        aspect_ratio: str = "9:16",
        mode: str = "standard",
    ) -> ProviderResult:
        if not self.api_token:
            return ProviderResult(
                success=False,
                error="REPLICATE_API_TOKEN is not set",
                error_code="missing_api_key",
            )

        try:
            import replicate

            client = replicate.Client(api_token=self.api_token)

            input_dict = {
                "prompt": prompt,
                "duration": int(duration),
                "mode": mode,
                "aspect_ratio": aspect_ratio,
            }

            files_to_close = []
            if start_image and os.path.exists(start_image):
                f = open(start_image, "rb")
                input_dict["start_image"] = f
                files_to_close.append(f)

            try:
                out = client.run(self.model_version, input=input_dict)
            finally:
                for f in files_to_close:
                    f.close()

            video_url = None
            if isinstance(out, list) and len(out) > 0:
                video_output = out[0]
            else:
                video_output = out

            if hasattr(video_output, "url") and callable(video_output.url):
                video_url = video_output.url()
            elif isinstance(video_output, str):
                video_url = video_output

            if not video_url:
                return ProviderResult(success=False, error="No video URL returned", error_code="empty_response")

            with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
                resp = requests.get(video_url, timeout=60)
                tmp.write(resp.content)
                output_path = tmp.name

            return ProviderResult(
                success=True,
                media_path=output_path,
                duration=duration,
                cost=round(duration * 0.05, 4),
                metadata={"provider": "replicate", "model": self.model_version, "url": video_url},
            )

        except Exception as e:
            return ProviderResult(
                success=False,
                error=str(e),
                error_code="replicate_api_error",
            )
