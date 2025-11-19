"""
FastAPI server for the legacy video ad generation pipeline.

Provides REST API endpoints for creating video ads programmatically.
"""

import os
import tempfile
import traceback
from typing import Optional, Dict, Any
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
import uvicorn

from dotenv import load_dotenv
from moviepy import VideoFileClip, concatenate_videoclips

from pipeline import Coordinator, ProductInfo, CharacterInfo, AdFormat
from pipeline.cost_tracker import get_tracker, reset_tracker

load_dotenv()

app = FastAPI(
    title="AI Video Ad Generator API",
    description="REST API for generating video advertisements using AI",
    version="1.0.0"
)

# Check for required environment variables
required_vars = ["GEMINI_API_KEY", "REPLICATE_API_TOKEN"]
missing_vars = [var for var in required_vars if not os.getenv(var)]
if missing_vars:
    raise RuntimeError(f"Missing required environment variables: {', '.join(missing_vars)}")

class AdRequest(BaseModel):
    """Request model for ad generation."""
    language: str = "English"
    ad_format: str = "Horizontal (16:9) - Desktop/TV"
    product_type: str
    brand_message: str = ""
    target_audience: str = "Young professionals"
    character_description: str = ""
    tone: str = "professional"

class AdResponse(BaseModel):
    """Response model for ad generation."""
    status: str
    message: str
    video_url: Optional[str] = None
    cost_summary: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

def process_ad_generation(
    language: str,
    ad_format_choice: str,
    product_type: str,
    brand: str,
    audience: str,
    character: str,
    character_image_path: Optional[str] = None,
    product_image_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Core ad generation logic extracted from the Streamlit app.
    """
    try:
        # Reset cost tracker for new generation
        reset_tracker()
        cost_tracker = get_tracker()

        # Determine ad format
        ad_format = AdFormat.VERTICAL if "Vertical" in ad_format_choice else AdFormat.HORIZONTAL

        # Initialize coordinator and create product/character info
        coord = Coordinator(language=language.lower())
        product = ProductInfo(product_type, brand, audience, product_image_path, ad_format)
        char_description = character if character.strip() else "person in image"
        char = CharacterInfo(char_description, character_image_path=character_image_path)

        # Generate storyboard
        shots = coord.storyboard(product, char)

        # Generate video clips
        clips = []
        failed_shots = []

        from pipeline.shot_factory import (
            LipSyncShot, ProductNarrationShot, TextOverlayShot,
            AvatarInteractionShot, UgcpipShot,
        )

        factory_map = {
            "lip_sync_avatar": LipSyncShot(),
            "product_narration": ProductNarrationShot(),
            "text_overlay": TextOverlayShot(),
            "avatar_interaction": AvatarInteractionShot(),
            "ugc_pip": UgcpipShot(),
        }

        for idx, shot in enumerate(shots, 1):
            shot_name = shot.shot_type.value
            try:
                factory = factory_map.get(shot_name)
                if not factory:
                    failed_shots.append(idx)
                    continue

                path = factory(shot, product, char)

                if path and os.path.exists(path):
                    try:
                        clip = VideoFileClip(path)

                        # Validate clip
                        if clip.duration <= 0:
                            failed_shots.append(idx)
                            clip.close()
                            continue

                        # Validate audio if present
                        if clip.audio is not None:
                            try:
                                test_frame = clip.audio.get_frame(0)
                                if test_frame is None or len(test_frame) == 0:
                                    clip = clip.without_audio()
                            except Exception:
                                clip = clip.without_audio()

                        # Ensure clip is exactly 5 seconds
                        if clip.duration > 5:
                            clip = clip.subclipped(0, 5)
                        elif clip.duration < 5:
                            pass  # Keep as-is

                        if clip.duration <= 0:
                            failed_shots.append(idx)
                            clip.close()
                            continue

                        clips.append(clip)

                    except Exception as e:
                        failed_shots.append(idx)
                        continue
                else:
                    failed_shots.append(idx)
                    continue
            except Exception:
                failed_shots.append(idx)
                continue

        if clips:
            # Combine multiple clips
            try:
                final_video = concatenate_videoclips(clips, method="compose")

                if final_video.duration <= 0:
                    raise ValueError("Combined video has invalid duration")

                # Create temporary file for the final video
                output_path = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name

                # Write video file
                try:
                    final_video.write_videofile(
                        output_path,
                        codec="libx264",
                        audio_codec="aac",
                        logger=None,
                        fps=24,
                        threads=1,
                        preset="veryslow"
                    )
                except Exception:
                    # Fallback without audio
                    if final_video.audio is not None:
                        final_video_no_audio = final_video.without_audio()
                        final_video_no_audio.write_videofile(
                            output_path,
                            codec="libx264",
                            logger=None,
                            fps=24,
                            threads=1
                        )
                        final_video_no_audio.close()
                    else:
                        raise

                # Clean up clips
                for clip in clips:
                    clip.close()
                final_video.close()

                # Get cost summary
                cost_summary = cost_tracker.get_summary()

                return {
                    "success": True,
                    "output_path": output_path,
                    "cost_summary": cost_summary,
                    "failed_shots": len(failed_shots),
                    "total_shots": len(shots)
                }

            except Exception as e:
                return {
                    "success": False,
                    "error": f"Error combining videos: {str(e)}"
                }
        else:
            return {
                "success": False,
                "error": "No video clips were successfully generated"
            }

    except Exception as e:
        return {
            "success": False,
            "error": f"An error occurred: {str(e)}"
        }

    finally:
        # Clean up uploaded images
        for path in [character_image_path, product_image_path]:
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass

@app.post("/generate-ad", response_model=AdResponse)
async def generate_ad(
    language: str = Form("English"),
    ad_format: str = Form("Horizontal (16:9) - Desktop/TV"),
    product_type: str = Form(...),
    brand_message: str = Form(""),
    target_audience: str = Form("Young professionals"),
    character_description: str = Form(""),
    character_image: Optional[UploadFile] = File(None),
    product_image: Optional[UploadFile] = File(None)
):
    """
    Generate a video advertisement.

    Parameters:
    - language: "English" or "Hindi"
    - ad_format: "Horizontal (16:9) - Desktop/TV" or "Vertical (9:16) - Mobile/Social Media"
    - product_type: Type of product (required)
    - brand_message: Brand messaging
    - target_audience: Target audience
    - character_description: Character description (optional if image provided)
    - character_image: Character image file (optional)
    - product_image: Product image file (optional)
    """

    if not product_type:
        raise HTTPException(status_code=400, detail="product_type is required")

    if not character_description and not character_image:
        raise HTTPException(status_code=400, detail="Either character_description or character_image must be provided")

    # Save uploaded images to temp files
    character_image_path = None
    product_image_path = None

    try:
        if character_image:
            char_temp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            char_temp.write(await character_image.read())
            char_temp.close()
            character_image_path = char_temp.name

        if product_image:
            prod_temp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            prod_temp.write(await product_image.read())
            prod_temp.close()
            product_image_path = prod_temp.name

        # Process the ad generation
        result = process_ad_generation(
            language=language,
            ad_format_choice=ad_format,
            product_type=product_type,
            brand=brand_message,
            audience=target_audience,
            character=character_description,
            character_image_path=character_image_path,
            product_image_path=product_image_path
        )

        if result["success"]:
            # Return file response
            return FileResponse(
                path=result["output_path"],
                media_type="video/mp4",
                filename=f"{product_type.replace(' ', '_')}_ad.mp4",
                headers={
                    "X-Cost-Summary": str(result.get("cost_summary", {})),
                    "X-Failed-Shots": str(result.get("failed_shots", 0)),
                    "X-Total-Shots": str(result.get("total_shots", 0))
                }
            )
        else:
            raise HTTPException(status_code=500, detail=result["error"])

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "video-ad-api"}

@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "message": "AI Video Ad Generator API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)