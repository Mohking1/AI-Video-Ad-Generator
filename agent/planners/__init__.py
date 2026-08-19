import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from agent.models import Job, SegmentRole


@dataclass
class PlannerSegment:
    role: SegmentRole
    text: str
    desired_duration: float
    image_prompt: str | None = None
    video_prompt: str | None = None
    technical_notes: str | None = None
    requires_lip_sync: bool = False
    lip_sync_reason: str | None = None
    language: str = "english"


@dataclass
class PlannerConfig:
    temperature: float = 0.7
    max_segments: int = 6
    min_segments: int = 3
    preferred_models: dict[str, str] = field(default_factory=dict)
    custom_instructions: str = ""


class BasePlanner(ABC):
    @abstractmethod
    def plan(self, job: Job, config: PlannerConfig | None = None) -> list[PlannerSegment]:
        pass
