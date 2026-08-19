import os
import tempfile

import requests

from .base import BaseVideoProvider, ProviderResult


class FalVideoProvider(BaseVideoProvider):
    def __init__(self, endpoint: str = "fal-ai/kling-video/v1.6/standard/text-to-video"):
        self.endpoint = endpoint
        self.api_key = os.getenv("FAL_KEY") or os.getenv("FAL_API_KEY")

    def generate_video(
        self,
        prompt: str,
        start_image: str | None = None,
        duration: float = 5.0,
        aspect_ratio: str = "9:16",
        mode: str = "standard",
    ) -> ProviderResult:
        if not self.api_key:
            return ProviderResult(
                success=False,
                error="FAL_KEY is not set",
                error_code="missing_api_key",
            )

        try:
            import fal_client

            arguments = {
                "prompt": prompt,
                "aspect_ratio": aspect_ratio,
                "duration": int(duration),
            }

            if start_image and os.path.exists(start_image):
                url = fal_client.upload_file(start_image)
                arguments["image_url"] = url
                endpoint = self.endpoint.replace("text-to-video", "image-to-video")
            else:
                endpoint = self.endpoint

            handler = fal_client.submit(endpoint, arguments=arguments)
            result = handler.get()

            video_url = None
            if "video" in result and "url" in result["video"]:
                video_url = result["video"]["url"]
            elif "url" in result:
                video_url = result["url"]

            if not video_url:
                return ProviderResult(success=False, error="No video URL in response", error_code="empty_response")

            with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
                resp = requests.get(video_url, timeout=60)
                tmp.write(resp.content)
                output_path = tmp.name

            return ProviderResult(
                success=True,
                media_path=output_path,
                duration=duration,
                cost=round(duration * 0.04, 4),
                metadata={"provider": "fal_ai", "endpoint": endpoint, "url": video_url},
            )

        except Exception as e:
            return ProviderResult(
                success=False,
                error=str(e),
                error_code="fal_api_error",
            )
