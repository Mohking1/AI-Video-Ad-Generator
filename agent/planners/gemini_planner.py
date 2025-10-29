"""
Gemini-based dynamic planner for video ad segments.

Uses Google's Gemini 2.5 Pro to generate custom segment plans
based on product, audience, and creative direction.
"""

import os
import sys
import json
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
from PIL import Image

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None
    types = None

from agent.planners import BasePlanner, PlannerConfig, PlannerSegment


PLANNING_PROMPT_TEMPLATE = """You are an expert video ad creative director. Generate a segment plan for a {duration}-second video advertisement.

**Product**: {product}
**Target Audience**: {audience}
**Creative Tone**: {tone}
**Format**: {format_description}
{additional_context}

**Requirements**:
1. Total duration MUST be exactly {duration} seconds (±0.5s tolerance)
2. Create 2-6 segments (flexible structure based on creative needs)
3. Each segment needs:
   - segment_id: unique identifier (lowercase_underscore)
   - segment_type: one of [hook, problem, solution, feature, benefit, social_proof, context, cta, tutorial, testimonial, ugc_pip, broll]
   - script: engaging narration text (10-25 words, conversational)
   - duration: segment duration in seconds - **MUST be exactly 5.0 seconds** (video generation model constraint)
   - sequence_number: order in final video (0-indexed)
   - media_requirements: object with visual_style and audio_style
   - requires_lip_sync: boolean - decide if lip-sync beneficial for this segment
   - lip_sync_reason: string - brief explanation of lip-sync decision
   - use_ugc_pip: boolean - use UGC Picture-in-Picture (avatar overlay on product video) - only if you think it fits
   - use_broll: string or null - If user provided B-roll assets and you analyzed them, specify which B-roll to use here (e.g., "broll_1", "broll_2") or null

**CRITICAL VIDEO CONSTRAINT**: Each video segment MUST be exactly 5.0 seconds because the AI video generation model (Kling) only outputs 5-second clips. Plan accordingly:
- For 20s ad: Use exactly 4 segments of 5.0s each
- For 15s ad: Use exactly 3 segments of 5.0s each
- For 25s ad: Use exactly 5 segments of 5.0s each

**ASPECT RATIO GUIDANCE**:
{aspect_ratio_guidance}

**UGC PIP (Picture-in-Picture) GUIDANCE**:
- **What**: Overlay a small speaking avatar video on top of product video (UGC/creator style)
- **When to use**: Trendy social media ads, creator-style content, testimonial-like delivery
- **How it works**: Background shows product, small overlay shows person speaking
- **Requirements**: Character image must be provided by user
- **Effect**: Modern, authentic, TikTok/Instagram Reels style
- **Set use_ugc_pip: true** if this fits the segment

**B-ROLL GUIDANCE**:
- **What**: User-provided video/image clips to insert into the ad
- **When to use**: If user uploaded B-roll assets AND you can see them above (via vision)
- **How to use**: Analyze the B-roll images above, understand what they show, then decide which segments should use them
- **Specification**: Set use_broll to the asset ID (e.g., "broll_abc123") based on the filenames/descriptions you see above
- **Effect**: Adds authenticity, shows real product usage, provides variety
- **Important**: Only use B-roll if you actually SEE the images above and they fit the segment creatively

**LIP-SYNC DECISION GUIDANCE** (AI decides when beneficial):
You have access to an AI lip-sync tool ($0.50/video) that synchronizes mouth movements with audio. Decide when to use it:
- **Use lip-sync when**: Segment shows a person speaking/presenting (spokesperson, testimonial, host, avatar)
- **Skip lip-sync when**: Product-only shots, text overlays, lifestyle B-roll, motion graphics, no visible speaker
- **Reasoning**: Explain why this segment needs/doesn't need lip-sync (e.g., "spokesperson delivering pitch" vs "product showcase")

Examples:
- Spokesperson introducing product → requires_lip_sync: true, reason: "Close-up of spokesperson delivering brand message"
- Product floating in space → requires_lip_sync: false, reason: "Product-only shot with no speaker"
- Customer testimonial → requires_lip_sync: true, reason: "Customer speaking directly to camera"
- Feature demo with voiceover → requires_lip_sync: false, reason: "Screen recording with off-screen narration"
- UGC creator-style → use_ugc_pip: true, requires_lip_sync: true, reason: "Creator speaking while showing product"

**Visual Styles**: dynamic, informative, social_proof, urgent, cinematic, minimal, product_focus, lifestyle, comparison, tutorial
**Audio Styles**: energetic, confident, trustworthy, exciting, calm, professional, playful, dramatic, inspirational

**Creative Guidelines**:
- Hook in first 2-3 seconds (capture attention immediately)
- Build narrative flow (don't jump randomly)
- End with clear CTA (call-to-action)
- Scripts should sound natural when spoken
- Consider pacing (vary segment durations for rhythm)

**Output Format** (JSON only, no markdown):
{{
  "segments": [
    {{
      "segment_id": "hook",
      "segment_type": "hook",
      "script": "Ever feel like your mornings are chaos?",
      "duration": 5.0,
      "sequence_number": 0,
      "media_requirements": {{
        "visual_style": "dynamic",
        "audio_style": "energetic"
      }},
      "requires_lip_sync": false,
      "lip_sync_reason": "Fast-paced montage with voiceover, no visible speaker",
      "use_ugc_pip": false,
      "use_broll": null
    }},
    {{
      "segment_id": "solution_ugc",
      "segment_type": "ugc_pip",
      "script": "Introducing SmartBrew - perfect coffee in 60 seconds.",
      "duration": 5.0,
      "sequence_number": 1,
      "media_requirements": {{
        "visual_style": "product_focus",
        "audio_style": "confident"
      }},
      "requires_lip_sync": true,
      "lip_sync_reason": "UGC creator-style presentation with person speaking",
      "use_ugc_pip": true,
      "use_broll": null
    }},
    {{
      "segment_id": "demo_broll",
      "segment_type": "broll",
      "script": "Just one touch and you're done.",
      "duration": 5.0,
      "sequence_number": 2,
      "media_requirements": {{
        "visual_style": "tutorial",
        "audio_style": "calm"
      }},
      "requires_lip_sync": false,
      "lip_sync_reason": "Using user's B-roll footage, voiceover only",
      "use_ugc_pip": false,
      "use_broll": "broll_abc123"
    }},
    ...
  ],
  "creative_rationale": "Brief explanation of the structure choice"
}}

Generate the plan now:"""


class GeminiPlanner(BasePlanner):
    """Dynamic segment planner using Gemini 2.5 Pro."""
    
    def __init__(self, config: PlannerConfig = None, api_key: str = None):
        super().__init__(config)
        
        # Get API key
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "Gemini API key required. Set GEMINI_API_KEY environment variable "
                "or pass api_key parameter."
            )
        
        # Check if Gemini SDK available
        if genai is None:
            raise ImportError(
                "google-genai package required. "
                "Install: pip install google-genai"
            )
        
        # Initialize Gemini client (NEW SDK pattern)
        self.client = genai.Client(api_key=self.api_key)
    
    def plan(
        self,
        product: str,
        audience: str,
        tone: str,
        additional_context: Dict[str, Any] = None,
        image_files: Optional[List[Dict[str, str]]] = None
    ) -> List[PlannerSegment]:
        """
        Generate segment plan using Gemini (with vision if images provided).
        
        Args:
            product: Product name/description
            audience: Target audience
            tone: Creative tone
            additional_context: Optional additional info (should include ad_format)
            image_files: Optional list of image files for Gemini to analyze visually
                         Format: [{'path': str, 'type': str, 'description': str, 'filename': str}, ...]
        
        Returns:
            List of PlannerSegment objects
        """
        # Extract ad_format from additional_context
        ad_format = additional_context.get("ad_format", "16:9") if additional_context else "16:9"
        
        # Build format description
        if ad_format == "9:16":
            format_description = "9:16 Vertical (Mobile/TikTok/Instagram Stories/Reels)"
            aspect_ratio_guidance = """• **Vertical Composition**: Design for mobile viewing
• **Tight Framing**: Center subject, use close-ups
• **Text Placement**: Safe zones at top/bottom (avoid edges)
• **Face Priority**: Keep faces centered and large
• **Action**: Vertical movement works well
• **Examples**: Product held in hand, person speaking to camera, vertical product showcase"""
        elif ad_format == "1:1":
            format_description = "1:1 Square (Instagram Feed/Facebook)"
            aspect_ratio_guidance = """• **Square Composition**: Balanced, centered framing
• **Flexible**: Works on both mobile and desktop
• **Subject Centered**: Keep main focus in center
• **Clean Borders**: Avoid important elements at edges
• **Examples**: Product on table, centered spokesperson, balanced lifestyle shots"""
        else:  # 16:9
            format_description = "16:9 Horizontal (Desktop/YouTube/TV)"
            aspect_ratio_guidance = """• **Horizontal Composition**: Use rule of thirds
• **Wide Shots**: Landscape views, context scenes
• **Text Placement**: Lower thirds for captions
• **Cinematic**: More dramatic, professional feel
• **Action**: Horizontal panning, wide product displays
• **Examples**: Product in environment, spokesperson with background, lifestyle scenes"""
        
        # Build additional context string
        context_str = ""
        if additional_context:
            context_str = "\n**Additional Context**:\n"
            for key, value in additional_context.items():
                # Skip ad_format since we've already processed it
                if key != "ad_format":
                    context_str += f"- {key}: {value}\n"
        
        prompt = PLANNING_PROMPT_TEMPLATE.format(
            product=product,
            audience=audience,
            tone=tone,
            duration=self.config.target_duration,
            format_description=format_description,
            aspect_ratio_guidance=aspect_ratio_guidance,
            additional_context=context_str
        )
        
        # Try with retries
        for attempt in range(self.config.max_retries):
            try:
                # Prepare content for Gemini (text + images for vision)
                content_parts = []
                
                # Add images if provided (for Gemini Vision)
                if image_files:
                    for img_file in image_files:
                        try:
                            # Load image as PIL Image (NEW SDK: direct PIL Image support)
                            print(f"📸 Loading {img_file['type']} image for Gemini Vision: {img_file.get('filename', 'asset')}")
                            pil_image = Image.open(img_file['path'])
                            
                            # Add PIL image directly (NEW SDK supports this)
                            content_parts.append(pil_image)
                            
                            # Add description as context
                            content_parts.append(
                                f"\n**{img_file['type'].upper()} IMAGE**: {img_file['description']}\n"
                                f"Filename: {img_file.get('filename', 'N/A')}\n"
                                "Please analyze this image visually and use it in your planning.\n"
                            )
                        except Exception as img_err:
                            print(f"⚠️ Could not load image {img_file.get('filename')}: {img_err}")
                            # Continue without this image
                
                # Add the main prompt
                content_parts.append(prompt)
                
                # Call Gemini (with vision if images were added) - NEW SDK pattern
                response = self.client.models.generate_content(
                    model='gemini-2.5-pro',
                    contents=content_parts if len(content_parts) > 1 else prompt,
                    config=types.GenerateContentConfig(
                        temperature=self.config.temperature,
                        max_output_tokens=self.config.max_tokens,
                    )
                )
                
                # Extract token usage for cost calculation
                token_usage = {
                    "prompt_tokens": getattr(response.usage_metadata, 'prompt_token_count', 0),
                    "output_tokens": getattr(response.usage_metadata, 'candidates_token_count', 0),
                    "thinking_tokens": getattr(response.usage_metadata, 'thoughts_token_count', 0),
                    "total_tokens": getattr(response.usage_metadata, 'total_token_count', 0)
                }
                
                # Parse response
                segments = self._parse_response(response.text)
                
                # Validate plan
                if self._validate_plan(segments):
                    # Store token usage in first segment metadata (for cost tracking)
                    if segments and hasattr(segments[0], '__dict__'):
                        segments[0].__dict__['_gemini_token_usage'] = token_usage
                    return segments
                else:
                    print(f"⚠️ Plan validation failed (attempt {attempt + 1}/{self.config.max_retries})")
                    if attempt < self.config.max_retries - 1:
                        time.sleep(self.config.retry_delay_sec)
            
            except Exception as e:
                print(f"⚠️ Gemini error (attempt {attempt + 1}/{self.config.max_retries}): {e}")
                if attempt < self.config.max_retries - 1:
                    time.sleep(self.config.retry_delay_sec)
        
        # Fallback to default plan
        if self.config.fallback_to_default:
            print(f"⚠️ Falling back to default plan for '{product}'")
            return self.get_default_plan(product, self.config.target_duration)
        else:
            raise RuntimeError(f"Failed to generate valid plan after {self.config.max_retries} attempts")
    
    def _parse_response(self, response_text: str) -> List[PlannerSegment]:
        """
        Parse Gemini JSON response into PlannerSegment objects.
        
        Args:
            response_text: Raw Gemini response
        
        Returns:
            List of PlannerSegment objects
        """
        # Clean response (remove markdown code blocks if present)
        text = response_text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()
        
        # Parse JSON
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON response from Gemini: {e}")
        
        # Extract segments
        if "segments" not in data:
            raise ValueError("Response missing 'segments' field")
        
        segments = []
        for idx, seg_data in enumerate(data["segments"]):
            # Validate required fields
            required = ["segment_id", "segment_type", "script", "duration"]
            for field in required:
                if field not in seg_data:
                    raise ValueError(f"Segment {idx} missing required field: {field}")
            
            # Create PlannerSegment object with lip-sync decision
            segment = PlannerSegment(
                segment_id=seg_data["segment_id"],
                segment_type=seg_data["segment_type"],
                script=seg_data["script"],
                duration=float(seg_data["duration"]),
                sequence_number=seg_data.get("sequence_number", idx),
                media_requirements=seg_data.get("media_requirements", {}),
                requires_lip_sync=seg_data.get("requires_lip_sync", False),
                lip_sync_reason=seg_data.get("lip_sync_reason", "Not specified")
            )
            segments.append(segment)
        
        # Sort by sequence number
        segments.sort(key=lambda s: s.sequence_number)
        
        return segments
    
    def _validate_plan(self, segments: List[PlannerSegment]) -> bool:
        """
        Validate that the plan meets requirements.
        
        Args:
            segments: List of segments to validate
        
        Returns:
            True if valid, False otherwise
        """
        # Must have at least 2 segments
        if len(segments) < 2:
            print(f"❌ Validation failed: Only {len(segments)} segments (need at least 2)")
            return False
        
        # Must have at most 6 segments
        if len(segments) > 6:
            print(f"❌ Validation failed: {len(segments)} segments (max 6)")
            return False
        
        # Total duration must be close to target
        total_duration = sum(s.duration for s in segments)
        tolerance = 0.5
        if abs(total_duration - self.config.target_duration) > tolerance:
            print(f"❌ Validation failed: Total duration {total_duration}s (target {self.config.target_duration}s ±{tolerance}s)")
            return False
        
        # CRITICAL: Each segment must be exactly 5.0s (Kling video generation constraint)
        for seg in segments:
            if seg.duration != 5.0:
                print(f"❌ Validation failed: Segment '{seg.segment_id}' duration {seg.duration}s (MUST be exactly 5.0s for video generation)")
                return False
        
        # Must have unique segment IDs
        segment_ids = [s.segment_id for s in segments]
        if len(segment_ids) != len(set(segment_ids)):
            print(f"❌ Validation failed: Duplicate segment IDs")
            return False
        
        # Sequence numbers must be 0-indexed and consecutive
        expected_sequence = list(range(len(segments)))
        actual_sequence = sorted([s.sequence_number for s in segments])
        if expected_sequence != actual_sequence:
            print(f"❌ Validation failed: Sequence numbers not consecutive: {actual_sequence}")
            return False
        
        return True


__all__ = ["GeminiPlanner"]
