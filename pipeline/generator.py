from typing import List
from .config import ShotConfig, ShotType, ProductInfo, CharacterInfo
from .shot_factory import (
    LipSyncShot,
    ProductNarrationShot,
    TextOverlayShot,
    AvatarInteractionShot,
    UgcpipShot,
)


class PipelineGenerator:
    """High-level pipeline orchestrator.

    Responsibilities:
    - Uses Coordinator (Gemini) for storyboard planning
    - Ensures exactly 4 shots, each 5 seconds in duration
    - Dispatches shot generation to modular shot factories
    - Returns list of generated file paths (one per shot)
    """

    def __init__(self):
        # Import Coordinator lazily to avoid importing heavy or unavailable
        # dependencies (e.g., google.genai) at module import time. This lets
        # tooling import the package without having external SDKs installed.
        from .coordinator import Coordinator
        self.coordinator = Coordinator()
        # factory mapping by ShotType value
        self._factory = {
            ShotType.LIP_SYNC_AVATAR.value: LipSyncShot(),
            ShotType.PRODUCT_NARRATION.value: ProductNarrationShot(),
            ShotType.TEXT_OVERLAY.value: TextOverlayShot(),
            ShotType.AVATAR_INTERACTION.value: AvatarInteractionShot(),
            ShotType.UGC_PIP.value: UgcpipShot(),
        }

    def generate(self, product: ProductInfo, character: CharacterInfo) -> List[str]:
        shots = self.coordinator.storyboard(product, character)
        # Enforce exactly 4 shots, fill/truncate if necessary
        if len(shots) < 4:
            # repeat last shot to reach 4
            shots = shots + [shots[-1]] * (4 - len(shots))
        shots = shots[:4]

        outputs = []
        for idx, shot in enumerate(shots, start=1):
            factory = self._factory.get(shot.shot_type.value)
            if not factory:
                outputs.append("")
                continue
            path = factory(shot, product, character)
            outputs.append(path or "")

        return outputs
