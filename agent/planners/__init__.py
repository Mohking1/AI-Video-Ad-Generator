"""
Agent Planners - Dynamic segment planning using LLMs.

This module provides different planning strategies for generating
video ad segment plans based on product, audience, and creative direction.
"""

import os
import sys
from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Dict, Any
from dataclasses import dataclass, field

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))


@dataclass
class PlannerSegment:
    """
    Segment definition from planner (not the same as agent.models.Segment).
    
    This is the planner's output format, which gets converted to
    agent.models.Segment by the agent core.
    """
    segment_id: str  # Unique identifier (lowercase_underscore)
    segment_type: str  # hook, problem, solution, feature, benefit, social_proof, context, cta, tutorial, testimonial
    script: str  # Narration text
    duration: float  # Duration in seconds
    sequence_number: int = 0  # Order in final video
    media_requirements: Dict[str, Any] = field(default_factory=dict)  # visual_style, audio_style, etc.
    requires_lip_sync: bool = False  # AI decision: does this segment need lip-sync?
    lip_sync_reason: str = "Not specified"  # AI reasoning for lip-sync decision


@dataclass
class PlannerConfig:
    """Configuration for a planner."""
    temperature: float = 0.7
    max_tokens: int = 4096
    max_retries: int = 3
    retry_delay_sec: int = 2
    fallback_to_default: bool = True
    target_duration: float = 20.0  # Total ad duration in seconds


class BasePlanner(ABC):
    """Abstract base class for all planners."""
    
    def __init__(self, config: PlannerConfig = None):
        self.config = config or PlannerConfig()
    
    @abstractmethod
    def plan(
        self,
        product: str,
        audience: str,
        tone: str,
        additional_context: Dict[str, Any] = None
    ) -> List[PlannerSegment]:
        """
        Generate a list of segments for the video ad.
        
        Args:
            product: Product name or description
            audience: Target audience description
            tone: Creative tone (professional, casual, energetic, etc.)
            additional_context: Optional additional information
        
        Returns:
            List of PlannerSegment objects with scripts and durations
        """
        pass
    
    def get_default_plan(self, product: str, target_duration: float = 20.0) -> List[PlannerSegment]:
        """
        Fallback plan if dynamic planning fails.
        
        This provides a safe default structure with 5-second segments
        (required by Kling video generation model).
        
        For 20s ad: 4 segments × 5s each
        For 15s ad: 3 segments × 5s each
        For 25s ad: 5 segments × 5s each
        """
        # Calculate number of 5-second segments needed
        num_segments = int(target_duration / 5.0)
        num_segments = max(2, min(num_segments, 6))  # Clamp to 2-6 segments
        
        segment_types = [
            ("hook", "Introducing {product} - the solution you've been waiting for!", "dynamic", "energetic"),
            ("solution", "{product} solves your biggest challenges with ease.", "product_focus", "confident"),
            ("context", "Join thousands who trust {product} every day.", "social_proof", "trustworthy"),
            ("cta", "Get {product} today - limited time offer!", "urgent", "exciting"),
            ("benefit", "Experience the difference with {product}.", "lifestyle", "inspirational"),
            ("feature", "Discover what makes {product} special.", "informative", "professional")
        ]
        
        segments = []
        for i in range(num_segments):
            seg_type, script_template, visual, audio = segment_types[i % len(segment_types)]
            
            segments.append(
                PlannerSegment(
                    segment_id=f"{seg_type}_{i}" if i > 0 and seg_type == segment_types[i % len(segment_types)][0] else seg_type,
                    segment_type=seg_type,
                    script=script_template.format(product=product),
                    duration=5.0,  # MUST be 5.0s for video generation
                    sequence_number=i,
                    media_requirements={
                        "visual_style": visual,
                        "audio_style": audio
                    }
                )
            )
        
        return segments


__all__ = [
    "BasePlanner",
    "PlannerConfig",
    "PlannerSegment"
]
