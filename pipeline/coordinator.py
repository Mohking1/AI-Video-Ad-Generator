import json
import os

from google import genai

from .config import AdFormat, CharacterInfo, ProductInfo, ShotConfig, ShotType


class Coordinator:
    def __init__(self, language: str = "english"):
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY environment variable is required")
        print(f"✓ GEMINI_API_KEY found (length: {len(api_key)})")
        self.client = genai.Client(api_key=api_key)
        self.language = language

    def _extract_voice_id(self, voice_id_str: str) -> str:
        """
        Extract just the voice ID from a string that may contain name and ID.

        """
        import re

        if not voice_id_str:
            return ""
        s = voice_id_str.strip()

        # 1) Look for pattern: (ID) at the end of the string -> Name (ID)
        match = re.search(r"\(([A-Za-z0-9]+)\)$", s)
        if match:
            return match.group(1)

        # 2) Look for hyphenated form: Name-ID or Name-IDextra (take trailing token)
        # e.g. 'Sarah-EXAVITQu4vr4xnSDxMaL' -> 'EXAVITQu4vr4xnSDxMaL'
        if "-" in s:
            parts = s.rsplit("-", 1)
            if len(parts) == 2 and re.fullmatch(r"[A-Za-z0-9]{6,}", parts[1]):
                return parts[1]

        # 3) Fallback: take trailing alphanumeric token of reasonable length
        m = re.search(r"([A-Za-z0-9]{6,})$", s)
        if m:
            return m.group(1)

        # 4) As a last resort return the original stripped string
        return s

    def storyboard(self, product: ProductInfo, character: CharacterInfo) -> list[ShotConfig]:
        """
        Generate storyboard and enhance visual prompts.

        Returns:
            List of ShotConfig with enhanced visual_settings that include:
            - description: Original description
            - image_prompt: Enhanced prompt for image generation
            - video_prompt: Enhanced prompt for video generation
            - technical_notes: Shot-specific guidance
        """
        voice_inventory = """
VOICE INVENTORY:
Professional Narration:
- Adam (pNInz6obpgDQGcFmaJgB) - Deep, middle-aged American male ideal for professional narration
- Alice (Xb7hH8MSUJpSbSDYk0k2) - Confident, middle-aged British female perfect for authoritative news-style ads
- Arnold (VR6AewLTigWG4xSOukaG) - Crisp, middle-aged American male great for clear, engaging narration
- Brian (nPczCjzI2devNBz1zQrb) - Deep, middle-aged American male offering rich professional narration
- Daniel (onwK4e9ZLuTAKqWW03F9) - Deep, middle-aged British male excellent for news presenter roles
- Drew (29vD33N1CtxCmqQRPOHJ) - Well-rounded, middle-aged American male suitable for news and general content

Energetic/Excited:
- Jeremy (bVMeCyTHy58xNoL34h3p) - Excited, young American-Irish male ideal for energetic narration
- Patrick (ODq5zmih8GrVes37Dizd) - Shouty, middle-aged American male great for energetic video game characters

Conversational/Casual:
- Charlie (IKne3meq5aSn9XLyUdCD) - Casual, middle-aged Australian male ideal for friendly conversational content
- Chris (iP95p4xoKVk53GoZ742B) - Casual, middle-aged American male great for relatable, everyday products
- Sarah (EXAVITQu4vr4xnSDxMaL) - Soft, young American female great for gentle, friendly delivery
- Serena (pMsXgVXv3BLzUgSXRplE) - Pleasant, middle-aged American female perfect for interactive content
- Freya (jsCqWAovK2LkecY7zXl4) - Versatile, young American female for general applications
- Matilda (XrExE9yKIg1WjnnlVkGX) - Warm, young American female perfect for friendly audiobook narration

Character Voices:
- Callum (N2lVS1w4EtoT3dr4eOWO) - Hoarse, middle-aged American male adding character for rugged brands
- Charlotte (XB0fDUnXU5powFXDhCwa) - Seductive, middle-aged English-Swedish female perfect for luxury brand allure
- Clyde (2EiwWnXFnvU5JabPnv8n) - War veteran character, middle-aged American male suitable for intense action products
- Fin (D38z5RcWu1voky8WS1ja) - Old Irish male with sailor character, great for authentic storytelling
- George (JBFqnCBsd6RMkjVDRZzb) - Raspy, middle-aged British male offering distinctive narration
- Glinda (z9fAnlkpzviPz146aGWa) - Witch character, middle-aged American female ideal for fantasy/mystical products
- Harry (SOYHLrjzK2X1ezoPC6cr) - Anxious, young American male perfect for nervous or tense scenarios
- Jessie (t0jbNlBVZ17f02VDIeMI) - Raspy, old American male perfect for weathered characters
- Lily (pFZP5JQG7iQjIQuC4Bku) - Raspy, middle-aged British female offering unique character narration
- Sam (yoZ06aMxZJJ28mfd3POQ) - Raspy, young American male offering unique, edgy narration

Calm/Wellness:
- Emily (LcfcDJNUP1GQjkzn1xUU) - Calm, young American female perfect for wellness and relaxation content
- Thomas (GBv7mTt0atIp3Br8iCZE) - Calm, young American male ideal for meditation and wellness ads
- Nicole (piTKgcLEGmPE4e6mEKli) - Whispering, young American female perfect for intimate ASMR-style content
- Ethan (g5CIjZEefAph4nQFvHAz) - Young American male specifically suited for ASMR and intimate wellness content

Children's/Family:
- Dorothy (ThT5KcBeYPX3keUQqHPh) - Pleasant, young British female ideal for family and children's products
- Gigi (jBpfuIE2acCO8z3wKNLl) - Childish, young American female perfect for playful children's content
- Mimi (zrHiDhphv9ZnVXBqCLjz) - Childish, young English-Swedish female ideal for cute, playful animation

Popular/Social Media:
- Natasha - Valley Girl (uxKr2vlA4hYgXZR1oPRT) - The most popular ElevenLabs voice with over 6 billion characters generated, energetic and attention-grabbing for social media and YouTube reels
""" + (
            """
HINDI VOICES:
Professional Narration:
- Shera - Informative Brand Voice (41GfRGR5eeQ7QaI6290n) - Natural, informative narration perfect for UGC-style ads and brand messaging
- Vidya - Famous News Anchor (HSdLdxNgP1KF3yQK3IkB) - Authoritative delivery for serious commercial content and news reading
- Kumud – Professional BFSI (kPcRQMEs2TKYhSh4wbLD) - Voice-trained on banking datasets, perfect for financial product advertisements

Energetic/Excited:
- Aakash Aryan (N2al4jd45e882svx17SU) - Most famous Hindi AI voice, energetic and engaging delivery for social media
- Yash M - Warm & Friendly (cy8APH2iOLWD2g1zeaZn) - Energetic male voice ideal for advertisements and social media presence
- Viraj - Energetic & Clear (FmBhnvP58BK0vz65OOj7) - Youthful, energetic narrator with strong language command

Conversational/Casual:
- Laila (0FZiOcKjnEowx6MA1W5v) - Warm, youthful female voice with soft tone and smooth delivery for advertisements
- Rhea - Late Night Storyteller (c6bExSiHfx47LERqW2VK) - Young female voice with velvety, laid-back cadence for casual UGC content
- Vedant A (BupS2QlyIIAUXuG8K2eb) - Smooth narration voice for engaging content

Customer Service:
- Anika (broqrJkktxd1CclKTudW) - Hindi version of popular customer care voice, optimized for professional communication
- Kanika (p9aflnsbBe1o0aDeQa97) - Female voice designed specifically for customer service interactions
- Gaurav (KKgHPEa32cUf930vw7QR) - Optimized for support interactions and IVR systems

Storytelling:
- Vikram (q6lbiuyq6L1H58xIpLAN) - For suspenseful content and engaging storytelling
- Kishan (KSsyodh37PbfWy29kPtx) - For engaging audiobooks and narrative content
"""
            if self.language.lower() == "hindi"
            else ""
        )
        prompt = f"""You are an expert commercial director creating a 20-second ad (4 shots × 5 seconds).

PRODUCT: {product.product_type} | AUDIENCE: {product.target_audience} | FORMAT: {"9:16 Vertical (Mobile)" if product.ad_format == AdFormat.VERTICAL else "16:9 Horizontal (Desktop)"}
BRAND MESSAGE: {product.brand_message}
CHARACTER: {character.description}
LANGUAGE: {self.language.upper()}
{"✓ Character image available" if character.character_image_path else ""}{"✓ Product image available" if product.product_image_path else ""}

IMPORTANT: Generate content as follows:
- Shot content (spoken narration/dialogue) and text overlay text: MUST be in {self.language.upper()}
- Visual descriptions: MUST be in ENGLISH (these are used for AI image/video generation)
- All other instructions and prompts: Keep in English

NARRATIVE ARC (follow this sequence):
1. HOOK - Grab attention (problem/question/bold claim)
2. CONTEXT - Establish problem or introduce solution
3. SOLUTION - Show product benefit/usage
4. CALL-TO-ACTION - Clear next step

SHOT TYPES:
• lip_sync: Speaking character (for spokesperson, testimonials, direct messages), make sure video shows clear lip movements mention this explicitly.
• product_narration: Product with voice-over (for demos, features, benefits)
• text_overlay: Product video with on-screen captions (for emphasis on key points, highlights specs, and reinforces CTAs)
• avatar_interaction: Character using product (for usage demonstration)
• ugc_pip: Product video + small avatar corner overlay (for authentic testimonials)

AI VIDEO GENERATION CONSTRAINTS - Design shots within these limits:

WORKS:
• Subjects centered and mostly static
• Slow camera movements (gentle zoom/pan)
• Products on surfaces, not moving
• Close-up and medium shots
• Subtle gestures and facial expressions
• Minimal background motion

FAILS:
• Fast movement or action sequences
• Subjects leaving/entering frame
• Complex interactions (drinking, pouring, eating)
• Handheld shaky footage
• Multiple moving elements

WORKAROUNDS:
❌ "drinking from bottle" → ✓ "holding bottle near face, smiling"
❌ "pouring liquid" → ✓ "filled glass next to product bottle"
❌ "applying cream to face" → ✓ "holding jar, finger touching cheek gently"
❌ "walking while holding product" → ✓ "standing with product, camera slowly zooms"

VISUAL DESCRIPTIONS (be precise, MUST be in ENGLISH):
• Exact framing: close-up/medium/wide shot
• Subject position: centered, left/right third
• Lighting: soft/dramatic/studio/natural
• Composition: {"vertical portrait framing, tight crops" if product.ad_format == AdFormat.VERTICAL else "horizontal landscape, rule of thirds"}
• Keep under 20 words per description

AUDIO DURATION REQUIREMENTS:
Each shot is 5 seconds. Speech must be 4.0-4.98 seconds when spoken.
• Aim for 12-18 words per shot (comfortable speaking pace)
• Avoid long sentences that rush delivery
• Text_overlay shots can be shorter (visual + brief narration)
• Product_narration and lip_sync need fuller content (15-18 words)

VOICES (select matching voice_id):
{voice_inventory}

Return valid JSON only (no markdown):
{{
  "shots": [
    {{"shot_number":1, "shot_type":"lip_sync|product_narration|text_overlay|avatar_interaction|ugc_pip", "content":"exact spoken/displayed text in {self.language.upper()}", "visual_description":"precise framing and composition <20 words in ENGLISH", "voice_tone":"professional|casual|energetic|calm", "voice_id":"ID_from_above"}},
    {{"shot_number":2, "shot_type":"...", "content":"...", "visual_description":"...", "voice_tone":"...", "voice_id":"..."}},
    {{"shot_number":3, "shot_type":"...", "content":"...", "visual_description":"...", "voice_tone":"...", "voice_id":"..."}},
    {{"shot_number":4, "shot_type":"...", "content":"...", "visual_description":"...", "voice_tone":"...", "voice_id":"..."}}
  ]
}}
"""
        try:
            resp = self.client.models.generate_content(model="gemini-2.5-pro", contents=prompt)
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

            # Map Gemini shot types to our enum values
            shot_type_mapping = {
                "lip_sync": "lip_sync_avatar",
                "product_narration": "product_narration",
                "text_overlay": "text_overlay",
                "avatar_interaction": "avatar_interaction",
                "ugc_pip": "ugc_pip",
            }

            for s in data["shots"]:
                s["shot_type"] = shot_type_mapping.get(s["shot_type"], s["shot_type"])

        except (json.JSONDecodeError, Exception) as e:
            print(f"Error parsing storyboard response: {e}")

        # Determine base aspect ratio based on ad format
        base_aspect_ratio = "9:16" if product.ad_format == AdFormat.VERTICAL else "16:9"

        shots = [
            ShotConfig(
                shot_type=ShotType(s["shot_type"]),
                content=s["content"],
                voice_settings={
                    "tone": s.get("voice_tone", "neutral"),
                    "voice_id": self._extract_voice_id(s.get("voice_id", "JBFqnCBsd6RMkjVDRZzb")),
                },
                visual_settings={"description": s.get("visual_description", "")},
                aspect_ratio=base_aspect_ratio,
                language=self.language,
            )
            for s in data["shots"]
        ]

        # Enhance visual prompts with context and technical details
        try:
            from .prompt_coordinator import VisualPromptCoordinator

            prompt_coord = VisualPromptCoordinator()
            enhanced_prompts = prompt_coord.enhance_prompts(shots, product, character)

            # Merge enhanced prompts into visual_settings
            for shot, enhanced in zip(shots, enhanced_prompts):
                shot.visual_settings.update(
                    {
                        "image_prompt": enhanced.get("image_prompt", shot.visual_settings.get("description", "")),
                        "video_prompt": enhanced.get("video_prompt", "gentle camera movement"),
                        "technical_notes": enhanced.get("technical_notes", ""),
                    }
                )
                print(f"Enhanced {shot.shot_type.value}: {enhanced.get('image_prompt', '')[:60]}...")
        except Exception as e:
            print(f"Warning: Could not enhance prompts: {e}")
        return shots
