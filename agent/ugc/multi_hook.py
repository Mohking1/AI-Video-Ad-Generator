"""
Performance UGC Multi-Hook Engine.
Generates 1 shared core body + 3 high-impact opening hooks (Pain Point, Curiosity, Social Proof)
to export 3 complete ready-to-test ad variants for social media performance marketing.
"""

from dataclasses import dataclass
from enum import Enum


class HookType(Enum):
    PAIN_POINT = "pain_point"  # "If you struggle with X, stop scrolling..."
    CURIOSITY = "curiosity"  # "The one secret dermatologists won't tell you..."
    SOCIAL_PROOF = "social_proof"  # "Why 50,000+ people switched to this..."


@dataclass
class HookPlan:
    hook_type: HookType
    title: str
    script: str
    visual_prompt: str
    duration: float = 3.0


@dataclass
class AdVariantPlan:
    variant_id: str
    hook: HookPlan
    body_script: str
    body_visual_prompt: str
    cta_script: str
    cta_text: str
    aspect_ratio: str = "9:16"
    target_duration: float = 20.0


class MultiHookGenerator:
    """Plans and generates 3 distinct high-converting opening hooks."""

    def __init__(self, gemini_client=None):
        self.gemini_client = gemini_client

    def plan_hooks(
        self,
        product_type: str,
        brand_message: str = "",
        target_audience: str = "Young professionals",
        language: str = "english",
    ) -> list[HookPlan]:
        """
        Generate 3 distinct hook variations tailored to the product and audience.
        """
        # If Gemini client is available and configured, use AI prompt; otherwise use smart templates
        if self.gemini_client:
            try:
                prompt = f"""You are a top-tier TikTok and Meta performance ad copywriter.
Generate 3 distinct high-converting 3-second opening hooks for a commercial video ad:

Product: {product_type}
Brand Message: {brand_message}
Audience: {target_audience}
Language: {language.upper()}

Generate exactly 3 hooks:
1. PAIN_POINT: Direct problem-focused callout.
2. CURIOSITY: Unconventional insight or secret.
3. SOCIAL_PROOF: Impressive user result or volume claim.

For each, provide:
- Hook Script (in {language.upper()}, 8-12 words, spoken in 3 seconds)
- Visual Description (in ENGLISH, close-up creator holding product or gesture)

Return valid JSON:
{{
  "hooks": [
    {{"type": "pain_point", "title": "Pain Point Hook", "script": "...", "visual": "..."}},
    {{"type": "curiosity", "title": "Curiosity Gap", "script": "...", "visual": "..."}},
    {{"type": "social_proof", "title": "Social Proof", "script": "...", "visual": "..."}}
  ]
}}
"""
                resp = self.gemini_client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
                import json

                text = resp.text.strip()
                if "```json" in text:
                    text = text.split("```json")[1].split("```")[0].strip()
                elif "```" in text:
                    text = text.split("```")[1].split("```")[0].strip()
                data = json.loads(text)

                hooks = []
                type_map = {
                    "pain_point": HookType.PAIN_POINT,
                    "curiosity": HookType.CURIOSITY,
                    "social_proof": HookType.SOCIAL_PROOF,
                }
                for h in data["hooks"]:
                    ht = type_map.get(h["type"], HookType.PAIN_POINT)
                    hooks.append(
                        HookPlan(
                            hook_type=ht,
                            title=h.get("title", ht.value),
                            script=h.get("script", ""),
                            visual_prompt=h.get("visual", "creator looking at camera with product"),
                            duration=3.0,
                        )
                    )
                if len(hooks) == 3:
                    return hooks
            except Exception as e:
                print(f"Gemini hook generation fallback ({e}): using structured template engine")

        # Deterministic high-converting template engine
        return [
            HookPlan(
                hook_type=HookType.PAIN_POINT,
                title="Pain Point Hook",
                script=f"Stop scrolling if you're tired of dealing with bad {product_type.lower()} results!",
                visual_prompt=f"Frustrated creator holding {product_type.lower()}, close-up authentic portrait, direct eye contact",
                duration=3.0,
            ),
            HookPlan(
                hook_type=HookType.CURIOSITY,
                title="Curiosity Gap",
                script=f"The secret reason why everyone is switching to this new {product_type.lower()}.",
                visual_prompt=f"Excited creator leaning in to camera showing {product_type.lower()}, modern studio lighting",
                duration=3.0,
            ),
            HookPlan(
                hook_type=HookType.SOCIAL_PROOF,
                title="Social Proof",
                script=f"Over 50,000 people upgraded to this {product_type.lower()} this month alone!",
                visual_prompt=f"Smiling confident creator holding up {product_type.lower()} with celebratory gesture",
                duration=3.0,
            ),
        ]
