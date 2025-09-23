import json, os
import google.genai as genai
from typing import List
from .config import ShotConfig, ShotType, ProductInfo, CharacterInfo

class Coordinator:
    def __init__(self):
        self.client = genai.Client()

    def storyboard(self, product: ProductInfo, character: CharacterInfo) -> List[ShotConfig]:
        prompt = f"""
        You are a 20-second Indian-market advert director.  
        Create exactly 4 shots (5 s each).  You may repeat shot-types freely.

        Shot-types:
        - lip_sync_avatar
        - ugc_pip  
        - product_narration
        - avatar_interaction
        - text_overlay

        Product: {product.product_type}
        Audience: {product.target_audience}
        Brand message: {product.brand_message}
        Character: {character.description}

        Return JSON:
        {{
          "shots": [
            {{"shot_number":1, "shot_type":"...", "content":"...", "visual_description":"...", "voice_tone":"..."}},
            ...
          ]
        }}
"""
        resp = self.client.models.generate_content(model="gemini-2.0-flash-exp", contents=prompt)
        data = json.loads(resp.text.strip())
        return [
            ShotConfig(
                shot_type=ShotType(s["shot_type"]),
                content=s["content"],
                voice_settings={"tone": s.get("voice_tone", "neutral")},
                visual_settings={"description": s.get("visual_description", "")},
            )
            for s in data["shots"]
        ]