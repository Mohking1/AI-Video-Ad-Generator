"""
Data models for the autonomous agent system.

These models represent the agent's understanding of:
- Jobs (user requests)
- Segments (individual parts of the ad)
- Tool results (outputs from external models)
- Quality checks, multi-hook variants, and decisions
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class JobStatus(Enum):
    """Job lifecycle states."""

    QUEUED = "queued"
    PLANNING = "planning"
    GENERATING = "generating"
    INSPECTING = "inspecting"
    ASSEMBLING = "assembling"
    COMPLETED = "completed"
    FAILED = "failed"
    WAITING_USER = "waiting_user"


class SegmentRole(Enum):
    """Semantic roles for ad segments."""

    HOOK = "hook"  # Attention-grabbing opening
    CONTEXT = "context"  # Problem/situation setup
    SOLUTION = "solution"  # Product demonstration
    CTA = "cta"  # Call to action
    AVATAR = "avatar"  # Speaking character
    PRODUCT = "product"  # Product showcase
    VOICEOVER = "voiceover"  # Narration over visuals
    B_ROLL = "b_roll"  # Supporting footage
    TESTIMONIAL = "testimonial"  # User testimonial


class SegmentStatus(Enum):
    """Segment lifecycle states."""

    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    INSPECTING = "inspecting"
    RETRYING = "retrying"
    DONE = "done"
    FAILED = "failed"


class ArtifactType(Enum):
    """Types of generated artifacts."""

    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
    REPORT = "report"
    METADATA = "metadata"


@dataclass
class UserAsset:
    """User-provided media asset."""

    id: str
    asset_type: str  # "image" | "video" | "audio"
    path: str
    metadata: dict[str, Any] = field(default_factory=dict)
    uploaded_at: datetime = field(default_factory=datetime.now)


@dataclass
class ToolResult:
    """Standardized result from any tool execution."""

    tool_name: str
    success: bool
    artifact_type: ArtifactType | None = None
    paths: list[str] = field(default_factory=list)
    duration: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    error_code: str | None = None
    timestamp: datetime = field(default_factory=datetime.now)
    cost_estimate: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "tool_name": self.tool_name,
            "success": self.success,
            "artifact_type": self.artifact_type.value if self.artifact_type else None,
            "paths": self.paths,
            "duration": self.duration,
            "metadata": self.metadata,
            "error": self.error,
            "error_code": self.error_code,
            "timestamp": self.timestamp.isoformat(),
            "cost_estimate": self.cost_estimate,
        }


@dataclass
class QualityCheck:
    """Result of a quality inspection."""

    check_name: str
    passed: bool
    score: float | None = None  # 0-1 quality score
    issues: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "check_name": self.check_name,
            "passed": self.passed,
            "score": self.score,
            "issues": self.issues,
            "metadata": self.metadata,
        }


@dataclass
class Decision:
    """Agent decision log entry."""

    timestamp: datetime
    actor: str  # "agent" | "user"
    decision_type: str  # "tool_selection" | "retry" | "fallback" | "approval"
    reason: str
    context: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp.isoformat(),
            "actor": self.actor,
            "decision_type": self.decision_type,
            "reason": self.reason,
            "context": self.context,
        }


@dataclass
class Segment:
    """A single segment of the ad."""

    id: str
    role: SegmentRole
    status: SegmentStatus = SegmentStatus.PLANNED

    # Content
    text: str | None = None
    desired_duration: float | None = None
    min_duration: float | None = None
    max_duration: float | None = None

    # Prompts
    image_prompt: str | None = None
    video_prompt: str | None = None
    technical_notes: str | None = None

    # Decisions
    requires_lip_sync: bool = False
    lip_sync_reason: str | None = None

    # Resources
    user_assets: list[str] = field(default_factory=list)
    generated_artifacts: list[ToolResult] = field(default_factory=list)

    @property
    def artifacts(self) -> list[ToolResult]:
        return self.generated_artifacts

    # Quality & Lifecycle
    quality_checks: list[QualityCheck] = field(default_factory=list)
    retry_count: int = 0
    max_retries: int = 2
    language: str = "english"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "role": self.role.value,
            "status": self.status.value,
            "text": self.text,
            "desired_duration": self.desired_duration,
            "min_duration": self.min_duration,
            "max_duration": self.max_duration,
            "image_prompt": self.image_prompt,
            "video_prompt": self.video_prompt,
            "technical_notes": self.technical_notes,
            "requires_lip_sync": self.requires_lip_sync,
            "lip_sync_reason": self.lip_sync_reason,
            "user_assets": self.user_assets,
            "generated_artifacts": [a.to_dict() for a in self.generated_artifacts],
            "quality_checks": [q.to_dict() for q in self.quality_checks],
            "retry_count": self.retry_count,
            "language": self.language,
        }


@dataclass
class AdVariant:
    """An exportable A/B test variant."""

    variant_id: str
    name: str
    hook_type: str
    output_path: str
    duration: float
    cost: float = 0.0
    quality_score: float = 1.0


@dataclass
class MultiVariantResult:
    """Collection of generated A/B test variants."""

    success: bool
    job_id: str
    variants: list[AdVariant] = field(default_factory=list)
    total_cost: float = 0.0
    total_duration: float = 0.0
    error: str | None = None


@dataclass
class Job:
    """A complete ad generation job."""

    id: str
    status: JobStatus = JobStatus.QUEUED

    # User requirements
    product_type: str = ""
    brand_message: str = ""
    target_audience: str = "consumers"
    language: str = "english"
    ad_format: str = "9:16"
    tone: str = "professional"
    max_cost_hint: float = 10.0
    generate_multi_hooks: bool = True

    # User-provided assets
    user_assets: dict[str, UserAsset] = field(default_factory=dict)

    # Generated plan
    segments: list[Segment] = field(default_factory=list)

    # All tool executions
    tool_results: list[ToolResult] = field(default_factory=list)
    decisions: list[Decision] = field(default_factory=list)

    # Tracking
    total_cost: float = 0.0
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: datetime | None = None

    # Final output
    final_video_path: str | None = None
    variants: list[AdVariant] = field(default_factory=list)

    @property
    def history(self):
        class History:
            def __init__(self, job):
                self.job = job

            @property
            def tool_calls(self):
                return self.job.tool_results

            @property
            def decisions(self):
                return self.job.decisions

        return History(self)

    @property
    def total_duration(self) -> float:
        return sum(s.desired_duration or 0.0 for s in self.segments)

    def add_decision(self, actor: str, decision_type: str, reason: str, **context):
        decision = Decision(
            timestamp=datetime.now(), actor=actor, decision_type=decision_type, reason=reason, context=context
        )
        self.decisions.append(decision)

    def add_tool_result(self, result: ToolResult):
        self.tool_results.append(result)
        self.total_cost += result.cost_estimate

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "status": self.status.value,
            "product_type": self.product_type,
            "brand_message": self.brand_message,
            "target_audience": self.target_audience,
            "language": self.language,
            "ad_format": self.ad_format,
            "tone": self.tone,
            "max_cost_hint": self.max_cost_hint,
            "user_assets": {k: v.__dict__ for k, v in self.user_assets.items()},
            "segments": [s.to_dict() for s in self.segments],
            "tool_results": [r.to_dict() for r in self.tool_results],
            "decisions": [d.to_dict() for d in self.decisions],
            "total_cost": self.total_cost,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "final_video_path": self.final_video_path,
        }
