"""
Visual Prompt Coordinator - Generates optimized prompts for image/video generation.

This coordinator takes the storyboard from the main Coordinator and enhances
visual descriptions with technical details, constraints, and shot-to-shot context.
"""

import os
from typing import List, Dict, Any
from google import genai
from .config import ShotConfig, ProductInfo, CharacterInfo, AdFormat


class VisualPromptCoordinator:
    """
    Enhances visual descriptions from storyboard with technical details
    for optimal image/video generation.
    """
    
    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY environment variable is required")
        self.client = genai.Client(api_key=api_key)
    
    def enhance_prompts(
        self, 
        shots: List[ShotConfig], 
        product: ProductInfo, 
        character: CharacterInfo
    ) -> List[Dict[str, str]]:
        """
        Enhance visual descriptions with technical details and context.
        
        Args:
            shots: List of shot configurations from main coordinator
            product: Product information
            character: Character information
            
        Returns:
            List of enhanced prompts (one per shot) with:
            - image_prompt: For initial image generation
            - video_prompt: For video generation from image
            - technical_notes: Additional guidance
        """
        
        # Build context about the overall ad
        ad_context = self._build_ad_context(shots, product, character)
        
        # Generate enhanced prompts for all shots at once
        enhanced_prompts = self._generate_enhanced_prompts(shots, ad_context, product, character)
        
        return enhanced_prompts
    
    def _build_ad_context(
        self, 
        shots: List[ShotConfig], 
        product: ProductInfo, 
        character: CharacterInfo
    ) -> str:
        """Build a summary of the ad for context."""
        
        shot_summary = []
        for i, shot in enumerate(shots, 1):
            shot_summary.append(
                f"Shot {i} ({shot.shot_type.value}): {shot.content[:50]}... "
                f"[{shot.visual_settings.get('description', 'N/A')[:40]}...]"
            )
        
        return "\n".join(shot_summary)
    
    def _generate_enhanced_prompts(
        self,
        shots: List[ShotConfig],
        ad_context: str,
        product: ProductInfo,
        character: CharacterInfo
    ) -> List[Dict[str, str]]:
        """
        Use Gemini to generate enhanced prompts for all shots.
        """
        
        # Prepare shot summaries
        shots_json = []
        for i, shot in enumerate(shots, 1):
            shots_json.append({
                "shot_number": i,
                "shot_type": shot.shot_type.value,
                "content": shot.content,
                "visual_description": shot.visual_settings.get('description', ''),
                "aspect_ratio": shot.aspect_ratio
            })
        
        prompt = f"""You are a visual prompt engineer for AI image/video generation. Your job is to create detailed, technical prompts that work within AI generation constraints.

PRODUCT: {product.product_type}
CHARACTER: {character.description}
FORMAT: {product.ad_format.value} ({shots[0].aspect_ratio})
{"Character reference image available" if character.character_image_path else ""}
{"Product reference image available" if product.product_image_path else ""}

OVERALL AD NARRATIVE:
{ad_context}

SHOTS TO ENHANCE:
{shots_json}

AI IMAGE/VIDEO GENERATION CONSTRAINTS (CRITICAL):
✓ Works: Static/slow-moving subjects, centered framing, gentle camera moves, minimal background
✗ Fails: Fast motion, subjects leaving frame, complex actions, multiple moving objects

TASK: For each shot, create enhanced prompts that:

1. IMAGE PROMPT (for SeedDream):
   - Specific framing: "close-up", "medium shot", "wide shot"
   - Subject position: "centered", "left third", "right third"
   - Lighting: "soft studio lighting", "dramatic side light", "natural window light"
   - Style: "commercial photography", "cinematic", "professional portrait"
   - Aspect ratio awareness: {f"vertical portrait composition, tight framing" if shots[0].aspect_ratio == "9:16" else "horizontal landscape composition, rule of thirds"}
   - Character details: Based on description, specify pose, expression, clothing
   - Product placement: Exact position and prominence
   - Background: Specific, minimal description
   - Keep focused: 25 words maximum

2. VIDEO PROMPT (for Kling):
   - ONLY describe motion and shot execution (no subject description - that's in the image)
   - Gentle, achievable movements only
   - Examples: "slow zoom in", "gentle pan right", "subtle camera rise", "minimal natural movement", DON'T ADD MOVEMENT UNLESS IT'S REALLY NECESSARY BECAUSE IT MIGHT RUIN THE SHOT.
   - Avoid: Fast actions, character movement, complex interactions, taking main subject out of frame
   - Keep concise no unnecessary flamboyant movements or instructions, keep it simple.

3. SHOT CONTINUITY:
   - Consider what came before (similar lighting/style for flow)
   - Consider what comes next (setup for transition)
   - Maintain consistent visual language across shots

4. SHOT TYPE SPECIFIC GUIDANCE:
   - lip_sync/ugc_pip: Face clearly visible, well-lit, neutral background, centered framing, ALWAYS MAKE SURE THE VIDEO PROMPT CONTAINS ABOUT LIP MOVEMENT LIKE IT'S ACTUALLY SPEAKING.
   - product_narration: Product prominent, professional setting, clean composition
   - text_overlay: Minimal visual complexity, space for text, complementary colors
   - avatar_interaction: Both character AND product visible, natural positioning (not mid-action)

Return JSON for each shot:
{{
  "shots": [
    {{
      "shot_number": 1,
      "image_prompt": "detailed image generation prompt with framing, lighting, composition (25 words max)",
      "video_prompt": "motion description only - what moves and how but keep it concise",
      "technical_notes": "specific guidance for this shot type (e.g., 'keep character centered for lip sync')"
    }},
    ...
  ]
}}

Return ONLY valid JSON, no markdown.
"""

        try:
            resp = self.client.models.generate_content(
                model="gemini-2.5-pro",
                contents=prompt
            )
            
            # Clean up response
            response_text = resp.text.strip()
            if "```json" in response_text:
                start = response_text.find("```json") + 7
                end = response_text.find("```", start)
                response_text = response_text[start:end].strip()
            elif "```" in response_text:
                start = response_text.find("```") + 3
                end = response_text.find("```", start)
                response_text = response_text[start:end].strip()
            
            import json
            data = json.loads(response_text)
            
            # Convert to list of dicts
            enhanced_prompts = []
            for shot_data in data.get("shots", []):
                enhanced_prompts.append({
                    "image_prompt": shot_data.get("image_prompt", ""),
                    "video_prompt": shot_data.get("video_prompt", ""),
                    "technical_notes": shot_data.get("technical_notes", "")
                })
            
            # If we didn't get enough prompts, fill with defaults
            while len(enhanced_prompts) < len(shots):
                enhanced_prompts.append({
                    "image_prompt": shots[len(enhanced_prompts)].visual_settings.get('description', ''),
                    "video_prompt": "gentle camera movement, subtle motion",
                    "technical_notes": "Use standard settings"
                })
            
            return enhanced_prompts
            
        except Exception as e:
            print(f"Error generating enhanced prompts: {e}")
            # Fallback to basic prompts
            return [
                {
                    "image_prompt": shot.visual_settings.get('description', ''),
                    "video_prompt": "gentle camera movement, subtle motion",
                    "technical_notes": "Use standard settings"
                }
                for shot in shots
            ]
