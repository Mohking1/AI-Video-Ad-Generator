"""
FastAPI Server for Commercial Video Ad Generation.
Provides REST API endpoints for single ad generation and multi-hook A/B variant generation.
"""

import tempfile
import traceback

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from agent.core import Agent

load_dotenv()

app = FastAPI(
    title="AI Commercial Video Ad Studio API",
    description="REST API for generating professional video ads and multi-hook A/B variants using AI",
    version="2.0.0",
)


class AdRequest(BaseModel):
    language: str = "English"
    ad_format: str = "Vertical (9:16) - Mobile/Social Media"
    product_type: str
    brand_message: str = ""
    target_audience: str = "Young professionals"
    character_description: str = ""
    tone: str = "professional"


class MultiHookAdRequest(BaseModel):
    product_type: str
    brand_message: str = ""
    target_audience: str = "Young professionals"
    language: str = "english"
    ad_format: str = "9:16"


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "ai-video-ad-studio-api", "version": "2.0.0"}


@app.post("/generate-multi-hook-ad")
async def generate_multi_hook_ad(
    product_type: str = Form(...),
    brand_message: str = Form(""),
    target_audience: str = Form("Young professionals"),
    language: str = Form("english"),
    ad_format: str = Form("9:16"),
    character_image: UploadFile | None = File(None),
    product_image: UploadFile | None = File(None),
):
    """
    Generate 3 distinct commercial ad variants (Pain Point, Curiosity, Social Proof)
    with 4-track audio-visual compilation.
    """
    char_path = None
    prod_path = None

    try:
        if character_image:
            char_tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            char_tmp.write(await character_image.read())
            char_tmp.close()
            char_path = char_tmp.name

        if product_image:
            prod_tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            prod_tmp.write(await product_image.read())
            prod_tmp.close()
            prod_path = prod_tmp.name

        agent = Agent()
        job = agent.create_job(
            product_type=product_type,
            brand_message=brand_message,
            target_audience=target_audience,
            language=language.lower(),
            ad_format=ad_format,
            character_image_path=char_path,
            product_image_path=prod_path,
            generate_multi_hooks=True,
        )

        result = agent.execute_job(job)

        variants_data = []
        for v in result.variants:
            variants_data.append(
                {
                    "variant_id": v.variant_id,
                    "name": v.name,
                    "hook_type": v.hook_type,
                    "output_path": v.output_path,
                    "duration": v.duration,
                    "cost": v.cost,
                }
            )

        return {
            "status": "success",
            "job_id": result.job_id,
            "variants_count": len(result.variants),
            "variants": variants_data,
            "total_cost": result.total_cost,
            "primary_video_path": result.variants[0].output_path if result.variants else None,
        }

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/generate-ad")
async def generate_ad(
    language: str = Form("English"),
    ad_format: str = Form("Vertical (9:16) - Mobile/Social Media"),
    product_type: str = Form(...),
    brand_message: str = Form(""),
    target_audience: str = Form("Young professionals"),
    character_description: str = Form(""),
    character_image: UploadFile | None = File(None),
    product_image: UploadFile | None = File(None),
):
    """
    Standard single ad generation endpoint.
    """
    char_path = None
    prod_path = None

    try:
        if character_image:
            char_tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            char_tmp.write(await character_image.read())
            char_tmp.close()
            char_path = char_tmp.name

        if product_image:
            prod_tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            prod_tmp.write(await product_image.read())
            prod_tmp.close()
            prod_path = prod_tmp.name

        agent = Agent()
        fmt = "9:16" if "Vertical" in ad_format or "9:16" in ad_format else "16:9"
        job = agent.create_job(
            product_type=product_type,
            brand_message=brand_message,
            target_audience=target_audience,
            language=language.lower(),
            ad_format=fmt,
            character_image_path=char_path,
            product_image_path=prod_path,
            generate_multi_hooks=False,
        )

        result = agent.execute_job(job)

        if result.variants:
            final_path = result.variants[0].output_path
            headers = {"X-Cost-Summary": str(result.total_cost), "X-Variant-Count": str(len(result.variants))}
            return FileResponse(path=final_path, media_type="video/mp4", filename="generated_ad.mp4", headers=headers)
        else:
            raise HTTPException(status_code=500, detail="No video generated")

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
