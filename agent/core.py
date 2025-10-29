"""
Agent Core - The autonomous orchestration logic.

The Agent coordinates the entire ad generation process:
1. Planning - Convert user requirements into segments
2. Execution - Generate artifacts using tools
3. Inspection - Validate quality and decide on retries
4. Assembly - Combine segments into final video
"""

import os
import uuid
from typing import List, Optional, Dict, Any
from datetime import datetime

from .models import (
    Job, Segment, ToolResult, QualityCheck, Decision,
    JobStatus, SegmentRole, SegmentStatus, ArtifactType
)
from .capabilities import CAPABILITY_REGISTRY, ModelName
from .quality_gates import QUALITY_INSPECTOR
from .tools.registry import TOOL_REGISTRY

# Import planner (optional - gracefully handle if not configured)
try:
    from .planners.gemini_planner import GeminiPlanner
    from .planners import PlannerConfig
    PLANNER_AVAILABLE = True
except Exception as e:
    PLANNER_AVAILABLE = False
    GeminiPlanner = None
    PlannerConfig = None


class Agent:
    """Autonomous agent for video ad generation."""
    
    def __init__(
        self,
        tools_registry=None,
        capabilities_registry=None,
        use_gemini_planner: bool = True,
        planner_config = None
    ):
        """
        Initialize agent.
        
        Args:
            tools_registry: ToolRegistry instance (uses global if not provided)
            capabilities_registry: CapabilityRegistry instance (uses global if not provided)
            use_gemini_planner: If True, use Gemini for dynamic planning (requires GEMINI_API_KEY)
            planner_config: PlannerConfig for Gemini planner
        """
        self.tools = tools_registry or TOOL_REGISTRY
        self.capabilities = capabilities_registry or CAPABILITY_REGISTRY
        self.quality_inspector = QUALITY_INSPECTOR
        
        # Initialize planner
        self.planner = None
        if use_gemini_planner and PLANNER_AVAILABLE:
            try:
                config = planner_config or PlannerConfig()
                self.planner = GeminiPlanner(config=config)
                print("✓ Gemini planner initialized")
            except Exception as e:
                print(f"⚠️ Could not initialize Gemini planner: {e}")
                print("  Falling back to default planning")
        else:
            if not PLANNER_AVAILABLE:
                print("⚠️ Gemini planner not available (missing dependencies or API key)")
            print("  Using default hardcoded planning")
    
    def create_job(self, **kwargs) -> Job:
        """
        Create a new job from user requirements.
        
        Args:
            product_type: Type of product
            brand_message: Brand messaging
            target_audience: Target audience
            language: Language ("english" or "hindi")
            ad_format: "16:9" or "9:16"
            tone: Tone of the ad
            max_cost_hint: Maximum cost limit
            product_image_path: Optional path to product image
            character_image_path: Optional path to character/person image
            broll_assets: Optional list of B-roll assets [{path, filename, type}, ...]
        
        Returns:
            Job instance
        """
        # Extract image paths and B-roll before creating job
        product_image_path = kwargs.pop('product_image_path', None)
        character_image_path = kwargs.pop('character_image_path', None)
        broll_assets = kwargs.pop('broll_assets', None)
        
        job = Job(
            id=f"job_{uuid.uuid4().hex[:8]}",
            status=JobStatus.QUEUED,
            **kwargs
        )
        
        # Add user assets if provided
        from .models import UserAsset
        
        if product_image_path:
            asset = UserAsset(
                id=f"asset_{uuid.uuid4().hex[:6]}",
                asset_type="image",
                path=product_image_path,
                metadata={"type": "product", "description": job.product_type}
            )
            job.user_assets[asset.id] = asset
            print(f"✓ Added product image asset: {asset.id}")
        
        if character_image_path:
            asset = UserAsset(
                id=f"asset_{uuid.uuid4().hex[:6]}",
                asset_type="image",
                path=character_image_path,
                metadata={"type": "character", "description": "Character/person for lip-sync"}
            )
            job.user_assets[asset.id] = asset
            print(f"✓ Added character image asset: {asset.id}")
        
        # Add B-roll assets
        if broll_assets:
            for idx, broll in enumerate(broll_assets):
                asset = UserAsset(
                    id=f"broll_{uuid.uuid4().hex[:6]}",
                    asset_type=broll['type'],  # 'image' or 'video'
                    path=broll['path'],
                    metadata={
                        "type": "broll",
                        "description": f"B-roll {idx+1}: {broll['filename']}",
                        "filename": broll['filename']
                    }
                )
                job.user_assets[asset.id] = asset
                print(f"✓ Added B-roll asset {idx+1}: {asset.id} ({broll['filename']})")
        
        job.add_decision(
            actor="user",
            decision_type="job_created",
            reason="User initiated ad generation",
            requirements=kwargs,
            assets_provided={
                "product_image": product_image_path is not None,
                "character_image": character_image_path is not None,
                "broll_count": len(broll_assets) if broll_assets else 0
            }
        )
        
        return job
    
    def plan_segments(self, job: Job) -> List[Segment]:
        """
        Create segment plan from job requirements.
        
        Uses Gemini planner if available, otherwise falls back to hardcoded strategy.
        
        Hardcoded strategy (fallback):
        - Hook (3-5s): Attention-grabbing opening
        - Solution (5-7s): Product demonstration
        - Context (4-6s): Problem/benefit explanation
        - CTA (3-5s): Call to action
        
        Args:
            job: Job to plan
        
        Returns:
            List of Segment instances
        """
        job.status = JobStatus.PLANNING
        
        # Try Gemini planner first
        if self.planner:
            try:
                print(f"🤖 Planning with Gemini for: {job.product_type}")
                
                # Build additional context
                additional_context = {
                    "brand_message": job.brand_message,
                    "ad_format": job.ad_format,
                    "language": job.language
                }
                if job.max_cost_hint:
                    additional_context["budget_constraint"] = f"${job.max_cost_hint} max"
                
                # Add asset availability info
                has_product_image = any(a.metadata.get("type") == "product" for a in job.user_assets.values())
                has_character_image = any(a.metadata.get("type") == "character" for a in job.user_assets.values())
                broll_assets = [a for a in job.user_assets.values() if a.metadata.get("type") == "broll"]
                
                if has_product_image or has_character_image or broll_assets:
                    asset_info = {}
                    if has_product_image:
                        asset_info["product_image"] = "✓ Available (will be used as reference for image generation)"
                    if has_character_image:
                        asset_info["character_image"] = "✓ Available (will be used for lip-sync segments)"
                    if broll_assets:
                        asset_info["broll_assets"] = f"✓ {len(broll_assets)} B-roll asset(s) available - Gemini will analyze these visually"
                    
                    additional_context["user_provided_assets"] = asset_info
                
                # Collect image paths for Gemini Vision
                image_files_for_gemini = []
                for asset in job.user_assets.values():
                    # Send all image-type assets to Gemini for visual analysis
                    if asset.asset_type == "image" and os.path.exists(asset.path):
                        image_files_for_gemini.append({
                            'path': asset.path,
                            'type': asset.metadata.get("type"),
                            'description': asset.metadata.get("description", ""),
                            'filename': asset.metadata.get("filename", "")
                        })
                
                # Call Gemini planner (with vision if images available)
                segments = self.planner.plan(
                    product=job.product_type,
                    audience=job.target_audience,
                    tone=job.tone,
                    additional_context=additional_context,
                    image_files=image_files_for_gemini if image_files_for_gemini else None
                )
                
                # Extract token usage from first segment (if available)
                gemini_token_usage = None
                if segments and hasattr(segments[0], '__dict__') and '_gemini_token_usage' in segments[0].__dict__:
                    gemini_token_usage = segments[0].__dict__.pop('_gemini_token_usage')
                
                    # Calculate cost based on token usage
                    gemini_pro_capability = self.capabilities.get_capability(ModelName.GEMINI_PRO)
                    if gemini_pro_capability and gemini_token_usage:
                        input_cost = (gemini_token_usage['prompt_tokens'] / 1_000_000) * (gemini_pro_capability.cost_per_input_token * 1_000_000)
                        output_cost = (gemini_token_usage['output_tokens'] / 1_000_000) * (gemini_pro_capability.cost_per_output_token * 1_000_000)
                        total_gemini_cost = input_cost + output_cost
                        
                        print(f"💰 Gemini 2.5 Pro tokens: {gemini_token_usage['prompt_tokens']} input, {gemini_token_usage['output_tokens']} output")
                        print(f"   Cost: ${total_gemini_cost:.6f}")
                        
                        # Store in job metadata
                        if not hasattr(job, 'gemini_cost'):
                            job.__dict__['gemini_cost'] = 0.0
                        job.__dict__['gemini_cost'] += total_gemini_cost
                
                # Convert to agent Segment format with IDs
                converted_segments = []
                for seg in segments:
                    # Map segment_type to SegmentRole
                    role_mapping = {
                        "hook": SegmentRole.HOOK,
                        "problem": SegmentRole.CONTEXT,
                        "solution": SegmentRole.SOLUTION,
                        "feature": SegmentRole.SOLUTION,
                        "benefit": SegmentRole.SOLUTION,
                        "social_proof": SegmentRole.CONTEXT,
                        "context": SegmentRole.CONTEXT,
                        "cta": SegmentRole.CTA,
                        "tutorial": SegmentRole.SOLUTION,
                        "testimonial": SegmentRole.CONTEXT
                    }
                    role = role_mapping.get(seg.segment_type, SegmentRole.CONTEXT)
                    
                    converted_seg = Segment(
                        id=f"seg_{uuid.uuid4().hex[:8]}",
                        role=role,
                        desired_duration=seg.duration,
                        min_duration=max(1.0, seg.duration - 1.0),
                        max_duration=seg.duration + 1.0,
                        language=job.language,
                        status=SegmentStatus.PLANNED,
                        text=seg.script,  # Use Gemini-generated script
                        requires_lip_sync=seg.requires_lip_sync,  # Gemini's decision
                        lip_sync_reason=seg.lip_sync_reason  # Gemini's reasoning
                    )
                    converted_segments.append(converted_seg)
                
                job.add_decision(
                    actor="gemini_planner",
                    decision_type="plan_created",
                    reason=f"Gemini created {len(segments)} segments for ~{sum(s.duration for s in segments):.1f}s ad",
                    segments=[s.id for s in converted_segments]
                )
                
                return converted_segments
            
            except Exception as e:
                print(f"⚠️ Gemini planning failed: {e}")
                print("  Falling back to default planning")
        
        # Fallback: Simple hardcoded plan
        print(f"📋 Using default plan for: {job.product_type}")
        segments = [
            Segment(
                id=f"seg_{uuid.uuid4().hex[:8]}",
                role=SegmentRole.HOOK,
                desired_duration=4.0,
                min_duration=3.0,
                max_duration=5.0,
                language=job.language,
                status=SegmentStatus.PLANNED
            ),
            Segment(
                id=f"seg_{uuid.uuid4().hex[:8]}",
                role=SegmentRole.SOLUTION,
                desired_duration=6.0,
                min_duration=5.0,
                max_duration=7.0,
                language=job.language,
                status=SegmentStatus.PLANNED
            ),
            Segment(
                id=f"seg_{uuid.uuid4().hex[:8]}",
                role=SegmentRole.CONTEXT,
                desired_duration=5.0,
                min_duration=4.0,
                max_duration=6.0,
                language=job.language,
                status=SegmentStatus.PLANNED
            ),
            Segment(
                id=f"seg_{uuid.uuid4().hex[:8]}",
                role=SegmentRole.CTA,
                desired_duration=4.0,
                min_duration=3.0,
                max_duration=5.0,
                language=job.language,
                status=SegmentStatus.PLANNED
            )
        ]
        
        # Add text based on role (simple templates for PoC)
        segment_text_templates = {
            SegmentRole.HOOK: f"Discover the secret to {job.product_type} success",
            SegmentRole.SOLUTION: f"Our {job.product_type} transforms your routine with proven results",
            SegmentRole.CONTEXT: f"Join thousands who trust {job.product_type} for real results",
            SegmentRole.CTA: f"Try {job.product_type} today and see the difference"
        }
        
        for segment in segments:
            segment.text = segment_text_templates.get(segment.role, "")
        
        job.add_decision(
            actor="agent",
            decision_type="plan_created",
            reason=f"Created {len(segments)} segments for ~{sum(s.desired_duration for s in segments)}s ad",
            segments=[s.id for s in segments]
        )
        
        return segments
    
    def execute_segment(self, job: Job, segment: Segment) -> bool:
        """
        Execute a segment: generate all required artifacts.
        
        Strategy:
        1. Generate TTS audio
        2. Generate or use provided image
        3. Generate video from image
        4. Apply lip-sync if Gemini decided it's beneficial (autonomous tool decision)
        5. Combine video and audio with overlay
        6. Inspect all artifacts for quality
        7. Retry if quality checks fail (up to max_retries)
        
        Args:
            job: Parent job
            segment: Segment to execute
        
        Returns:
            True if segment completed successfully, False otherwise
        """
        segment.status = SegmentStatus.IN_PROGRESS
        
        try:
            # Step 1: Generate TTS audio
            print(f"Generating TTS for segment {segment.id}...")
            
            # Select voice based on language and tone
            voice_id = self._select_voice(job.language, job.tone)
            
            # Initialize Gemini client for text adjustment (if needed)
            gemini_client = None
            if PLANNER_AVAILABLE:
                try:
                    from google import genai
                    api_key = os.getenv("GEMINI_API_KEY")
                    if api_key:
                        gemini_client = genai.Client(api_key=api_key)
                except Exception:
                    pass
            
            tts_result = self.tools.call(
                "tts_tool",
                text=segment.text,
                voice_id=voice_id,
                language=job.language,
                target_duration=segment.desired_duration,  # Should be 5.0s
                require_min_duration=True,  # Enforce duration validation
                gemini_client=gemini_client  # For text adjustment if needed
            )
            
            job.add_tool_result(tts_result)
            
            if not tts_result.success:
                print(f"TTS failed: {tts_result.error}")
                segment.status = SegmentStatus.FAILED
                return False
            
            audio_path = tts_result.paths[0]
            segment.generated_artifacts.append(tts_result)
            
            # Step 2: Generate or use image
            print(f"Generating image for segment {segment.id}...")
            
            # Build image prompt
            image_prompt = self._build_image_prompt(job, segment)
            
            # Check if user provided product/character image
            reference_images = self._get_reference_images(job, segment)
            
            image_result = self.tools.call(
                "image_gen_tool",
                prompt=image_prompt,
                aspect_ratio=job.ad_format,
                max_images=1,
                reference_images=reference_images
            )
            
            job.add_tool_result(image_result)
            
            if not image_result.success:
                print(f"Image generation failed: {image_result.error}")
                segment.status = SegmentStatus.FAILED
                return False
            
            image_path = image_result.paths[0]
            segment.generated_artifacts.append(image_result)
            
            # Step 3: Generate video from image
            print(f"Generating video for segment {segment.id}...")
            
            video_prompt = self._build_video_prompt(job, segment)
            
            video_result = self.tools.call(
                "video_from_image_tool",
                prompt=video_prompt,
                start_image=image_path,
                duration=segment.desired_duration or 5.0
            )
            
            job.add_tool_result(video_result)
            
            if not video_result.success:
                print(f"Video generation failed: {video_result.error}")
                # Try to recover with fallback
                return self._handle_video_failure(job, segment, image_path, audio_path)
            
            video_path = video_result.paths[0]
            segment.generated_artifacts.append(video_result)
            
            # Step 4: Apply lip-sync if Gemini decided it's beneficial
            if segment.requires_lip_sync:
                print(f"🎭 Applying lip-sync for segment {segment.id}...")
                print(f"   Reason: {segment.lip_sync_reason}")
                
                lip_sync_result = self.tools.call(
                    "lip_sync_tool",
                    video_path=video_path,
                    audio_path=audio_path
                )
                
                job.add_tool_result(lip_sync_result)
                job.add_decision(
                    actor="gemini_planner",
                    decision_type="tool_selection",
                    reason=f"Lip-sync applied: {segment.lip_sync_reason}",
                    segment_id=segment.id,
                    tool="lip_sync_tool"
                )
                
                if lip_sync_result.success:
                    # Use lip-synced video instead of original
                    video_path = lip_sync_result.paths[0]
                    segment.generated_artifacts.append(lip_sync_result)
                    print(f"   ✓ Lip-sync successful")
                else:
                    print(f"   ⚠️ Lip-sync failed: {lip_sync_result.error}")
                    print(f"   Continuing with original video")
                    job.add_decision(
                        actor="agent",
                        decision_type="fallback",
                        reason=f"Lip-sync failed, using original video: {lip_sync_result.error}",
                        segment_id=segment.id
                    )
            else:
                print(f"⏭️ Skipping lip-sync for segment {segment.id}")
                print(f"   Reason: {segment.lip_sync_reason}")
                job.add_decision(
                    actor="gemini_planner",
                    decision_type="tool_selection",
                    reason=f"Lip-sync skipped: {segment.lip_sync_reason}",
                    segment_id=segment.id,
                    tool="none"
                )
            
            # Step 5: Combine video and audio
            print(f"Combining video and audio for segment {segment.id}...")
            
            combined_result = self.tools.call(
                "overlay_audio_tool",
                video_path=video_path,
                audio_path=audio_path,
                replace=True
            )
            
            job.add_tool_result(combined_result)
            
            if not combined_result.success:
                print(f"Audio overlay failed: {combined_result.error}")
                segment.status = SegmentStatus.FAILED
                return False
            
            final_path = combined_result.paths[0]
            segment.generated_artifacts.append(combined_result)
            
            # Step 6: Inspect quality
            print(f"Inspecting segment {segment.id}...")
            
            inspect_result = self.tools.call(
                "inspect_artifact_tool",
                artifact_path=final_path,
                artifact_type="video",
                min_duration=segment.min_duration,
                max_duration=segment.max_duration,
                target_duration=segment.desired_duration
            )
            
            job.add_tool_result(inspect_result)
            
            # Extract quality checks from metadata
            if inspect_result.metadata and "checks" in inspect_result.metadata:
                for check_dict in inspect_result.metadata["checks"]:
                    check = QualityCheck(
                        check_name=check_dict["check_name"],
                        passed=check_dict["passed"],
                        score=check_dict.get("score"),
                        issues=check_dict.get("issues", []),
                        metadata=check_dict.get("metadata", {})
                    )
                    segment.quality_checks.append(check)
            
            if not inspect_result.success:
                print(f"Quality checks failed: {inspect_result.error}")
                
                # Decide: retry or accept
                if segment.retry_count < segment.max_retries:
                    print(f"Retrying segment {segment.id} (attempt {segment.retry_count + 1})")
                    segment.retry_count += 1
                    segment.status = SegmentStatus.RETRYING
                    return self.execute_segment(job, segment)  # Retry
                else:
                    print(f"Max retries reached for segment {segment.id}, accepting degraded quality")
                    segment.status = SegmentStatus.DONE  # Accept degraded
                    job.add_decision(
                        actor="agent",
                        decision_type="accept_degraded",
                        reason=f"Quality checks failed but max retries reached",
                        segment_id=segment.id,
                        issues=inspect_result.error
                    )
                    return True
            
            # Success!
            segment.status = SegmentStatus.DONE
            print(f"✓ Segment {segment.id} completed successfully")
            
            job.add_decision(
                actor="agent",
                decision_type="segment_completed",
                reason=f"Segment generated and passed quality checks",
                segment_id=segment.id
            )
            
            return True
        
        except Exception as e:
            print(f"Exception executing segment {segment.id}: {e}")
            segment.status = SegmentStatus.FAILED
            return False
    
    def assemble_final_video(self, job: Job) -> Optional[str]:
        """
        Assemble all segments into final video.
        
        Args:
            job: Job with completed segments
        
        Returns:
            Path to final video, or None if failed
        """
        job.status = JobStatus.ASSEMBLING
        
        try:
            # Collect all segment videos (last artifact of each segment)
            video_paths = []
            for segment in job.segments:
                if segment.status != SegmentStatus.DONE:
                    print(f"Skipping incomplete segment {segment.id}")
                    continue
                
                # Get final video artifact
                final_artifact = None
                for artifact in reversed(segment.generated_artifacts):
                    if artifact.artifact_type == ArtifactType.VIDEO and artifact.success:
                        final_artifact = artifact
                        break
                
                if final_artifact and final_artifact.paths:
                    video_paths.append(final_artifact.paths[0])
            
            if not video_paths:
                print("No video segments to assemble")
                job.status = JobStatus.FAILED
                return None
            
            print(f"Assembling {len(video_paths)} segments...")
            
            # Concatenate videos
            concat_result = self.tools.call(
                "concat_videos_tool",
                video_paths=video_paths,
                method="compose"
            )
            
            job.add_tool_result(concat_result)
            
            if not concat_result.success:
                print(f"Concatenation failed: {concat_result.error}")
                job.status = JobStatus.FAILED
                return None
            
            draft_path = concat_result.paths[0]
            
            # Transcode to final format
            print("Transcoding to final format...")
            
            transcode_result = self.tools.call(
                "transcode_tool",
                input_path=draft_path,
                preset="1080p" if job.ad_format == "16:9" else "720p",
                fps=24,
                bitrate="2M"
            )
            
            job.add_tool_result(transcode_result)
            
            if not transcode_result.success:
                print(f"Transcode failed: {transcode_result.error}")
                # Use draft version
                final_path = draft_path
            else:
                final_path = transcode_result.paths[0]
            
            # Final inspection
            print("Inspecting final video...")
            
            final_inspect = self.tools.call(
                "inspect_artifact_tool",
                artifact_path=final_path,
                artifact_type="video",
                min_duration=15.0,  # Expect ~20s total
                max_duration=30.0
            )
            
            job.add_tool_result(final_inspect)
            
            job.final_video_path = final_path
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.now()
            
            job.add_decision(
                actor="agent",
                decision_type="job_completed",
                reason=f"Final video assembled from {len(video_paths)} segments",
                final_path=final_path,
                total_cost=job.total_cost,
                duration=transcode_result.duration if transcode_result.success else None
            )
            
            print(f"✓ Job completed! Final video: {final_path}")
            print(f"Total cost: ${job.total_cost:.2f}")
            
            return final_path
        
        except Exception as e:
            print(f"Exception assembling final video: {e}")
            job.status = JobStatus.FAILED
            return None
    
    # Helper methods
    
    def _select_voice(self, language: str, tone: str) -> str:
        """
        Select appropriate voice ID based on language and tone.
        
        Full voice inventory matching non-agent workflow.
        """
        voices = {
            "english": {
                # Professional Narration
                "professional": "pNInz6obpgDQGcFmaJgB",  # Adam - Deep, middle-aged American male
                "authoritative": "Xb7hH8MSUJpSbSDYk0k2",  # Alice - Confident British female
                "news": "onwK4e9ZLuTAKqWW03F9",          # Daniel - Deep British male (news presenter)
                "clear": "VR6AewLTigWG4xSOukaG",         # Arnold - Crisp American male
                "rich": "nPczCjzI2devNBz1zQrb",          # Brian - Deep American male
                "wellrounded": "29vD33N1CtxCmqQRPOHJ",   # Drew - Well-rounded American male
                
                # Energetic/Excited
                "energetic": "bVMeCyTHy58xNoL34h3p",     # Jeremy - Excited American-Irish male
                "excited": "bVMeCyTHy58xNoL34h3p",       # Jeremy
                "gaming": "ODq5zmih8GrVes37Dizd",        # Patrick - Shouty American male
                
                # Conversational/Casual
                "casual": "IKne3meq5aSn9XLyUdCD",        # Charlie - Casual Australian male
                "conversational": "iP95p4xoKVk53GoZ742B", # Chris - Casual American male
                "friendly": "EXAVITQu4vr4xnSDxMaL",      # Sarah - Soft young American female
                "pleasant": "pMsXgVXv3BLzUgSXRplE",      # Serena - Pleasant American female
                "versatile": "jsCqWAovK2LkecY7zXl4",     # Freya - Versatile young American female
                "warm": "XrExE9yKIg1WjnnlVkGX",          # Matilda - Warm young American female
                
                # Character Voices
                "character": "N2lVS1w4EtoT3dr4eOWO",     # Callum - Hoarse American male
                "luxury": "XB0fDUnXU5powFXDhCwa",        # Charlotte - Seductive English-Swedish female
                "intense": "2EiwWnXFnvU5JabPnv8n",       # Clyde - War veteran character
                "storytelling": "D38z5RcWu1voky8WS1ja",  # Fin - Old Irish sailor
                "raspy": "JBFqnCBsd6RMkjVDRZzb",         # George - Raspy British male
                "mystical": "z9fAnlkpzviPz146aGWa",      # Glinda - Witch character
                "anxious": "SOYHLrjzK2X1ezoPC6cr",       # Harry - Anxious young American male
                "weathered": "t0jbNlBVZ17f02VDIeMI",     # Jessie - Raspy old American male
                "unique": "yoZ06aMxZJJ28mfd3POQ",        # Sam - Raspy young American male
                
                # Calm/Wellness
                "calm": "LcfcDJNUP1GQjkzn1xUU",          # Emily - Calm young American female
                "meditation": "GBv7mTt0atIp3Br8iCZE",    # Thomas - Calm young American male
                "wellness": "LcfcDJNUP1GQjkzn1xUU",      # Emily
                "whisper": "piTKgcLEGmPE4e6mEKli",       # Nicole - Whispering young American female
                "asmr": "g5CIjZEefAph4nQFvHAz",          # Ethan - Young American male (ASMR)
                
                # Children's/Family
                "family": "ThT5KcBeYPX3keUQqHPh",       # Dorothy - Pleasant young British female
                "childish": "jBpfuIE2acCO8z3wKNLl",      # Gigi - Childish young American female
                "playful": "zrHiDhphv9ZnVXBqCLjz",       # Mimi - Childish English-Swedish female
                
                # Popular/Social Media
                "social": "uxKr2vlA4hYgXZR1oPRT",        # Natasha - Valley Girl (6B+ characters generated)
                "viral": "uxKr2vlA4hYgXZR1oPRT",         # Natasha
                "youtube": "uxKr2vlA4hYgXZR1oPRT"        # Natasha
            },
            "hindi": {
                # Professional Narration
                "professional": "41GfRGR5eeQ7QaI6290n",  # Shera - Informative brand voice
                "news": "HSdLdxNgP1KF3yQK3IkB",          # Vidya - Famous news anchor
                "bfsi": "kPcRQMEs2TKYhSh4wbLD",          # Kumud - Professional BFSI voice
                "authoritative": "HSdLdxNgP1KF3yQK3IkB", # Vidya
                "banking": "kPcRQMEs2TKYhSh4wbLD",       # Kumud
                
                # Energetic/Excited
                "energetic": "N2al4jd45e882svx17SU",     # Aakash Aryan - Most famous Hindi AI voice
                "excited": "N2al4jd45e882svx17SU",       # Aakash
                "social": "N2al4jd45e882svx17SU",        # Aakash
                "friendly": "cy8APH2iOLWD2g1zeaZn",      # Yash M - Warm & friendly
                "youthful": "FmBhnvP58BK0vz65OOj7",      # Viraj - Energetic & clear
                
                # Conversational/Casual
                "casual": "0FZiOcKjnEowx6MA1W5v",        # Laila - Warm youthful female
                "conversational": "0FZiOcKjnEowx6MA1W5v", # Laila
                "storytelling": "c6bExSiHfx47LERqW2VK",  # Rhea - Late night storyteller
                "smooth": "BupS2QlyIIAUXuG8K2eb",        # Vedant A - Smooth narration
                "laidback": "c6bExSiHfx47LERqW2VK",      # Rhea
                
                # Customer Service
                "support": "broqrJkktxd1CclKTudW",       # Anika - Customer care voice
                "customer": "p9aflnsbBe1o0aDeQa97",      # Kanika - Customer service
                "ivr": "KKgHPEa32cUf930vw7QR",           # Gaurav - IVR systems
                
                # Storytelling
                "suspense": "q6lbiuyq6L1H58xIpLAN",      # Vikram - Suspenseful content
                "audiobook": "KSsyodh37PbfWy29kPtx",     # Kishan - Engaging audiobooks
                "narrative": "KSsyodh37PbfWy29kPtx"      # Kishan
            }
        }
        
        # Get voice for language and tone, with fallback to professional
        lang_voices = voices.get(language.lower(), voices["english"])
        return lang_voices.get(tone.lower(), lang_voices.get("professional", "pNInz6obpgDQGcFmaJgB"))
    
    def _build_image_prompt(self, job: Job, segment: Segment) -> str:
        """Build image generation prompt for a segment."""
        # Simple template for PoC
        role_prompts = {
            SegmentRole.HOOK: f"Professional {job.product_type} advertisement, attention-grabbing composition",
            SegmentRole.SOLUTION: f"{job.product_type} product showcase, professional lighting, commercial photography",
            SegmentRole.CONTEXT: f"Person using {job.product_type}, lifestyle shot, natural setting",
            SegmentRole.CTA: f"{job.product_type} with clear call-to-action visual, bold composition"
        }
        
        base_prompt = role_prompts.get(segment.role, f"Professional {job.product_type} advertisement")
        
        # Add format awareness
        if job.ad_format == "9:16":
            format_hint = "vertical composition, mobile-friendly framing, centered subject"
        else:
            format_hint = "horizontal composition, landscape orientation, rule of thirds"
        
        return f"{base_prompt}, {format_hint}, studio lighting, high quality, commercial style"
    
    def _build_video_prompt(self, job: Job, segment: Segment) -> str:
        """Build video generation prompt for a segment."""
        # Conservative motion hints for AI video generation
        return "gentle camera movement, slow zoom, minimal subject motion, professional commercial style"
    
    def _get_reference_images(self, job: Job, segment: Segment) -> Optional[List[str]]:
        """
        Get reference images from user assets based on segment role.
        
        Returns product image for product-focused segments,
        character image for lip-sync segments.
        """
        if not job.user_assets:
            return None
        
        reference_images = []
        
        # For lip-sync segments or segments with visible person, use character image
        if segment.requires_lip_sync or segment.role in [SegmentRole.AVATAR, SegmentRole.TESTIMONIAL]:
            for asset in job.user_assets.values():
                if asset.asset_type == "image" and asset.metadata.get("type") == "character":
                    reference_images.append(asset.path)
                    print(f"  Using character image as reference: {asset.id}")
                    break
        
        # For product-focused segments, use product image
        if segment.role in [SegmentRole.PRODUCT, SegmentRole.SOLUTION, SegmentRole.HOOK, SegmentRole.CTA]:
            for asset in job.user_assets.values():
                if asset.asset_type == "image" and asset.metadata.get("type") == "product":
                    reference_images.append(asset.path)
                    print(f"  Using product image as reference: {asset.id}")
                    break
        
        # If no role-specific match, use product image as default
        if not reference_images:
            for asset in job.user_assets.values():
                if asset.asset_type == "image" and asset.metadata.get("type") == "product":
                    reference_images.append(asset.path)
                    print(f"  Using product image as default reference: {asset.id}")
                    break
        
        return reference_images if reference_images else None
    
    def _handle_video_failure(self, job: Job, segment: Segment, 
                             image_path: str, audio_path: str) -> bool:
        """Handle video generation failure with fallback strategy."""
        print(f"Attempting fallback for segment {segment.id}...")
        
        # Fallback: use static image + audio
        # This would combine the image with audio using ffmpeg
        # For PoC, we'll just fail gracefully
        
        segment.status = SegmentStatus.FAILED
        job.add_decision(
            actor="agent",
            decision_type="fallback_failed",
            reason="Video generation failed and no fallback available",
            segment_id=segment.id
        )
        
        return False
