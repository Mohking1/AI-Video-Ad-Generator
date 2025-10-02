import json, os
from google import genai
from typing import List
from .config import ShotConfig, ShotType, ProductInfo, CharacterInfo

class Coordinator:
    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY environment variable is required")
        self.client = genai.Client(api_key=api_key)

    def storyboard(self, product: ProductInfo, character: CharacterInfo) -> List[ShotConfig]:
        prompt = f"""
        You are a 20-second commercial video director. Create exactly 4 shots (5 seconds each).

        SHOT TYPES AND THEIR PURPOSES:
        - lip_sync_avatar: Speaking character/spokesperson delivering key messages (use for introductions, testimonials, main messaging). Character appears natural and confident, lip sync will handle mouth movements
        - product_narration: Product-focused shots with voice-over (use for product demonstrations, features, benefits)
        - text_overlay: Text messages over background visuals (use for key points, statistics, calls-to-action, problem statements like "tired people")
        - avatar_interaction: Character using/holding the product (use for showing product usage, relatability)
        - ugc_pip: Product showcase with small speaking avatar in corner (use for authentic testimonials while showing product)

        IMPORTANT GUIDELINES:
        - Use "text_overlay" for showing problems, emotions, or situations (like tired people, stress, before/after states)
        - Use "ugc_pip" only when you want both product showcase AND speaking testimonial simultaneously
        - Use "lip_sync_avatar" for direct spokesperson messaging
        - Use "product_narration" for pure product focus with voice-over
        - Use "avatar_interaction" for showing realistic product usage

        Product: {product.product_type}
        Audience: {product.target_audience}
        Brand message: {product.brand_message}
        Character: {character.description}
        {"Character image provided: Use this as reference for character appearance in visual shots." if character.character_image_path else ""}
        {"Product image provided: Use this as reference for product appearance in visual shots." if product.product_image_path else ""}

        Create a coherent story that follows a logical flow (problem → solution → benefit → call-to-action).

        Return JSON:
        {{
          "shots": [
            {{"shot_number":1, "shot_type":"...", "content":"...", "visual_description":"...", "voice_tone":"..."}},
            {{"shot_number":2, "shot_type":"...", "content":"...", "visual_description":"...", "voice_tone":"..."}},
            {{"shot_number":3, "shot_type":"...", "content":"...", "visual_description":"...", "voice_tone":"..."}},
            {{"shot_number":4, "shot_type":"...", "content":"...", "visual_description":"...", "voice_tone":"..."}}
          ]
        }}
"""
        try:
            resp = self.client.models.generate_content(
                model="gemini-2.5-flash", 
                contents=prompt
            )
            # Clean up the response text to extract JSON
            response_text = resp.text.strip()
            # Handle potential markdown code blocks
            if "```json" in response_text:
                start = response_text.find("```json") + 7
                end = response_text.find("```", start)
                response_text = response_text[start:end].strip()
            elif "```" in response_text:
                start = response_text.find("```") + 3
                end = response_text.find("```", start)
                response_text = response_text[start:end].strip()
            
            data = json.loads(response_text)
        except (json.JSONDecodeError, Exception) as e:
            print(f"Error parsing storyboard response: {e}")
            # Fallback to a logical default storyboard
            data = {
                "shots": [
                    {"shot_number": 1, "shot_type": "text_overlay", "content": f"Are you struggling with {product.product_type} issues?", "visual_description": "Problem visualization showing frustration or need", "voice_tone": "empathetic"},
                    {"shot_number": 2, "shot_type": "lip_sync_avatar", "content": f"Introducing {product.brand_message or 'our solution'}", "visual_description": "Professional spokesperson speaking confidently", "voice_tone": "confident"},
                    {"shot_number": 3, "shot_type": "product_narration", "content": f"See how {product.product_type} transforms your experience", "visual_description": "Product demonstration and benefits", "voice_tone": "informative"},
                    {"shot_number": 4, "shot_type": "avatar_interaction", "content": "Experience the difference for yourself today!", "visual_description": "Person successfully using the product", "voice_tone": "enthusiastic"}
                ]
            }
        return [
            ShotConfig(
                shot_type=ShotType(s["shot_type"]),
                content=s["content"],
                voice_settings={"tone": s.get("voice_tone", "neutral")},
                visual_settings={"description": s.get("visual_description", "")},
            )
            for s in data["shots"]
        ]