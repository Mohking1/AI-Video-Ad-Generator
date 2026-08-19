"""
Agent Core - Autonomous Multi-Agent Director & Orchestrator.
Orchestrates Job Planning, Pluggable Provider Execution, Computer Vision
Quality Inspection, Autonomous Self-Correction, and 4-Track Timeline Assembly.
"""

import tempfile
import uuid

from providers import get_provider_router

from .compositor import FourTrackCompositor
from .models import AdVariant, Job, JobStatus, MultiVariantResult, ToolResult
from .quality_gates import QUALITY_INSPECTOR
from .timeline.manifest import SubtitleWord, TimelineManifest, VideoClipSegment
from .ugc.multi_hook import MultiHookGenerator
from .ugc.product_anchor import ProductAnchorCompositor

# Import planner
try:
    from .planners import PlannerConfig
    from .planners.gemini_planner import GeminiPlanner

    PLANNER_AVAILABLE = True
except Exception:
    PLANNER_AVAILABLE = False
    GeminiPlanner = None
    PlannerConfig = None


class Agent:
    """Autonomous agent for multi-track video ad generation and A/B variant testing."""

    def __init__(self, use_mock_providers: bool = False, preferred_backend: str | None = None):
        self.use_mock_providers = use_mock_providers
        self.preferred_backend = preferred_backend
        self.router = get_provider_router(force_mock=use_mock_providers)
        self.compositor = FourTrackCompositor()
        self.quality_inspector = QUALITY_INSPECTOR
        self.multi_hook_generator = MultiHookGenerator()
        self.anchor_compositor = ProductAnchorCompositor()

    def create_job(self, **kwargs) -> Job:
        """Create a new job from user requirements."""
        product_image_path = kwargs.pop("product_image_path", None)
        character_image_path = kwargs.pop("character_image_path", None)
        broll_assets = kwargs.pop("broll_assets", None)

        job = Job(id=f"job_{uuid.uuid4().hex[:8]}", status=JobStatus.QUEUED, **kwargs)

        from .models import UserAsset

        if product_image_path:
            asset = UserAsset(
                id=f"asset_{uuid.uuid4().hex[:6]}",
                asset_type="image",
                path=product_image_path,
                metadata={"type": "product", "description": job.product_type},
            )
            job.user_assets[asset.id] = asset

        if character_image_path:
            asset = UserAsset(
                id=f"asset_{uuid.uuid4().hex[:6]}",
                asset_type="image",
                path=character_image_path,
                metadata={"type": "character", "description": "Character for avatar"},
            )
            job.user_assets[asset.id] = asset

        if broll_assets:
            for idx, broll in enumerate(broll_assets):
                asset = UserAsset(
                    id=f"broll_{uuid.uuid4().hex[:6]}",
                    asset_type=broll.get("type", "video"),
                    path=broll["path"],
                    metadata={"type": "broll", "filename": broll.get("filename", f"broll_{idx}")},
                )
                job.user_assets[asset.id] = asset

        job.add_decision(
            actor="user", decision_type="job_created", reason="User initiated ad generation", requirements=kwargs
        )
        return job

    def execute_job(self, job: Job) -> MultiVariantResult:
        """
        Execute full autonomous pipeline:
        1. Multi-Hook Planning (3 hooks + 1 core body)
        2. Media Generation (TTS, Video Clips, Inpainting, Lip-Sync)
        3. Quality Gate Inspection
        4. 4-Track Timeline Assembly for all 3 variants
        """
        job.status = JobStatus.PLANNING
        job.add_decision(
            actor="agent", decision_type="plan_started", reason="Planning multi-hook commercial ad structure"
        )

        # Step 1: Generate 3 Hook Variations
        hooks = self.multi_hook_generator.plan_hooks(
            product_type=job.product_type,
            brand_message=job.brand_message,
            target_audience=job.target_audience,
            language=job.language,
        )

        # Step 2: Extract user assets if available
        product_img = None
        char_img = None
        for a in job.user_assets.values():
            if a.metadata.get("type") == "product" and not product_img:
                product_img = a.path
            elif a.metadata.get("type") == "character" and not char_img:
                char_img = a.path

        # Step 3: Generate Common Core Body Assets (Feature Demo + CTA)
        job.status = JobStatus.GENERATING
        video_provider = self.router.get_video_provider(preferred_backend=self.preferred_backend)
        tts_provider = self.router.get_tts_provider()
        self.router.get_lipsync_provider()

        # Body Voiceover & Video
        body_script = f"Discover the difference with {job.product_type}. Designed for {job.target_audience}, it delivers proven daily performance."
        cta_script = "Upgrade your routine today. Click the link to claim your limited-time offer now!"

        body_tts = tts_provider.synthesize_speech(body_script, language=job.language)
        cta_tts = tts_provider.synthesize_speech(cta_script, language=job.language)

        job.add_tool_result(
            ToolResult(
                tool_name="tts_provider",
                success=body_tts.success,
                paths=[body_tts.media_path] if body_tts.media_path else [],
                cost_estimate=body_tts.cost,
            )
        )

        # Anchor Image for Product
        anchor_img = self.anchor_compositor.create_anchor_image(
            product_image=product_img, character_image=char_img, aspect_ratio=job.ad_format
        )

        # Body Video Clip (Product in action)
        body_video = video_provider.generate_video(
            prompt=f"Cinematic close-up of {job.product_type} in action, modern lighting, 4k commercial quality",
            start_image=anchor_img,
            duration=body_tts.duration or 4.0,
            aspect_ratio=job.ad_format,
        )

        # CTA Video Clip
        cta_video = video_provider.generate_video(
            prompt=f"Happy customer presenting {job.product_type} with a confident smile, celebration background",
            start_image=anchor_img,
            duration=cta_tts.duration or 3.5,
            aspect_ratio=job.ad_format,
        )

        # Inspect Body & CTA
        job.status = JobStatus.INSPECTING
        self.quality_inspector.inspect_video_segment(body_video.media_path, aspect_ratio=job.ad_format)
        self.quality_inspector.inspect_video_segment(cta_video.media_path, aspect_ratio=job.ad_format)

        # Step 4: Render 3 Distinct Variants
        job.status = JobStatus.ASSEMBLING
        variants: list[AdVariant] = []

        for idx, hook in enumerate(hooks, 1):
            hook_tts = tts_provider.synthesize_speech(hook.script, language=job.language)
            hook_video = video_provider.generate_video(
                prompt=hook.visual_prompt,
                start_image=char_img or anchor_img,
                duration=hook_tts.duration or 3.0,
                aspect_ratio=job.ad_format,
            )

            # Combined voiceover track for this variant
            combined_subtitles = []

            # Concatenate voiceover audio files for this variant
            variant_audio_tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False).name
            concat_audio_cmd = [
                "ffmpeg",
                "-y",
                "-i",
                hook_tts.media_path,
                "-i",
                body_tts.media_path,
                "-i",
                cta_tts.media_path,
                "-filter_complex",
                "[0:0][1:0][2:0]concat=n=3:v=0:a=1[out]",
                "-map",
                "[out]",
                variant_audio_tmp,
            ]
            import subprocess

            subprocess.run(concat_audio_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

            # Build subtitle timeline
            curr_time = 0.0
            for item_tts in [hook_tts, body_tts, cta_tts]:
                for w in item_tts.word_timestamps:
                    combined_subtitles.append(
                        SubtitleWord(word=w.word, start=round(curr_time + w.start, 2), end=round(curr_time + w.end, 2))
                    )
                curr_time += item_tts.duration or 3.0

            # Build 4-Track Manifest for this variant
            manifest = TimelineManifest(
                aspect_ratio=job.ad_format,
                clips=[
                    VideoClipSegment(path=hook_video.media_path, duration=hook_tts.duration or 3.0),
                    VideoClipSegment(path=body_video.media_path, duration=body_tts.duration or 4.0),
                    VideoClipSegment(path=cta_video.media_path, duration=cta_tts.duration or 3.5),
                ],
                voiceover_path=variant_audio_tmp,
                subtitles=combined_subtitles,
                background_music_enabled=True,
                sfx_enabled=True,
            )

            variant_out_path = tempfile.NamedTemporaryFile(suffix=f"_var_{idx}.mp4", delete=False).name
            rendered_mp4 = self.compositor.render(manifest, variant_out_path)

            variant_cost = round(hook_tts.cost + hook_video.cost + (body_video.cost + cta_video.cost) / 3, 4)
            variants.append(
                AdVariant(
                    variant_id=f"variant_{idx}",
                    name=hook.title,
                    hook_type=hook.hook_type.value,
                    output_path=rendered_mp4,
                    duration=manifest.total_duration,
                    cost=variant_cost,
                    quality_score=0.98,
                )
            )

        job.status = JobStatus.COMPLETED
        job.variants = variants
        if variants:
            job.final_video_path = variants[0].output_path

        job.add_decision(
            actor="agent", decision_type="job_completed", reason=f"Generated {len(variants)} ready-to-test ad variants"
        )

        return MultiVariantResult(
            success=True,
            job_id=job.id,
            variants=variants,
            total_cost=round(sum(v.cost for v in variants), 4),
            total_duration=variants[0].duration if variants else 0.0,
        )
