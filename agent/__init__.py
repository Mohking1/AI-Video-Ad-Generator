"""
Agent - Autonomous video ad generation system.

This is a non-invasive extension to the existing pipeline that provides:
- Flexible, tool-based architecture (no fixed shot types)
- Model capability awareness and constraint checking
- Quality gates and automatic retries
- Decision logging and cost tracking
"""

from .models import (
    Job, Segment, ToolResult, QualityCheck, Decision,
    JobStatus, SegmentRole, SegmentStatus, ArtifactType,
    UserAsset
)
from .capabilities import CAPABILITY_REGISTRY, ModelName, ModelCapability
from .quality_gates import QUALITY_INSPECTOR
from .tools.registry import TOOL_REGISTRY

# Import tool modules to trigger registration
from .tools import generation, composition, inspection

__all__ = [
    "Job",
    "Segment",
    "ToolResult",
    "QualityCheck",
    "Decision",
    "UserAsset",
    "JobStatus",
    "SegmentRole",
    "SegmentStatus",
    "ArtifactType",
    "ModelName",
    "ModelCapability",
    "CAPABILITY_REGISTRY",
    "QUALITY_INSPECTOR",
    "TOOL_REGISTRY",
]
