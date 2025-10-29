"""
Model Capabilities Registry - The agent's knowledge base.

This module defines what each external model can do, its constraints,
failure modes, and recovery strategies. The agent uses this to make
intelligent decisions about tool selection and error handling.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from enum import Enum


class ModelName(Enum):
    """Supported external models."""
    KLING = "kling"
    SEEDREAM = "seedream"
    ELEVENLABS = "elevenlabs"
    SYNC = "sync"
    GEMINI_PRO = "gemini_pro"
    GEMINI_FLASH = "gemini_flash"


@dataclass
class FailureMode:
    """Known failure pattern for a model."""
    code: str
    description: str
    causes: List[str]
    recovery_strategies: List[str]
    user_action: Optional[str] = None


@dataclass
class PromptStrategy:
    """Best practices for prompting a model."""
    dos: List[str] = field(default_factory=list)
    donts: List[str] = field(default_factory=list)
    template: Optional[str] = None
    examples: List[str] = field(default_factory=list)


@dataclass
class ModelCapability:
    """Complete capability definition for a model."""
    name: ModelName
    display_name: str
    
    # Constraints
    max_duration: Optional[float] = None
    min_duration: Optional[float] = None
    supported_aspect_ratios: List[str] = field(default_factory=list)
    supported_languages: List[str] = field(default_factory=list)
    max_prompt_length: int = 1000
    max_batch_size: int = 1
    
    # Performance
    cost_per_call: float = 0.0  # For fixed-cost APIs
    avg_latency_sec: float = 0.0
    
    # Token-based pricing (for Gemini)
    cost_per_input_token: Optional[float] = None  # Per 1M tokens
    cost_per_output_token: Optional[float] = None  # Per 1M tokens
    cost_per_thinking_token: Optional[float] = None  # For models with thinking (included in output)
    
    # Requirements
    prerequisites: Dict[str, str] = field(default_factory=dict)
    
    # Knowledge
    failure_modes: Dict[str, FailureMode] = field(default_factory=dict)
    prompt_strategy: Optional[PromptStrategy] = None
    fallback_models: List[ModelName] = field(default_factory=list)
    
    def can_handle(self, 
                   duration: Optional[float] = None,
                   aspect_ratio: Optional[str] = None,
                   language: Optional[str] = None) -> tuple[bool, List[str]]:
        """Check if this model can handle the request."""
        issues = []
        
        if duration is not None:
            if self.max_duration and duration > self.max_duration:
                issues.append(f"Duration {duration}s exceeds max {self.max_duration}s")
            if self.min_duration and duration < self.min_duration:
                issues.append(f"Duration {duration}s below min {self.min_duration}s")
        
        if aspect_ratio and self.supported_aspect_ratios:
            if aspect_ratio not in self.supported_aspect_ratios:
                issues.append(f"Aspect ratio {aspect_ratio} not supported")
        
        if language and self.supported_languages:
            if language not in self.supported_languages:
                issues.append(f"Language {language} not supported")
        
        return len(issues) == 0, issues
    
    def get_recovery_strategy(self, error_code: str) -> Optional[List[str]]:
        """Get recovery strategies for a known error."""
        if error_code in self.failure_modes:
            return self.failure_modes[error_code].recovery_strategies
        return None


class CapabilityRegistry:
    """Central registry of all model capabilities."""
    
    def __init__(self):
        self.capabilities: Dict[ModelName, ModelCapability] = {}
        self._init_capabilities()
    
    def _init_capabilities(self):
        """Initialize hardcoded capability definitions."""
        
        # ===== KLING (Video generation from image) =====
        self.capabilities[ModelName.KLING] = ModelCapability(
            name=ModelName.KLING,
            display_name="Kling AI (Video Generation)",
            max_duration=5.0,
            min_duration=1.0,
            supported_aspect_ratios=["16:9", "9:16", "1:1"],
            cost_per_call=0.25,  # $0.05/sec × 5s = $0.25 (Replicate pricing)
            avg_latency_sec=180,
            max_prompt_length=500,
            prerequisites={
                "start_image": "Required: clear, well-lit image with subject centered"
            },
            failure_modes={
                "no_movement": FailureMode(
                    code="no_movement",
                    description="Generated video is static/frozen",
                    causes=["Prompt too vague", "No motion verbs", "Conflicting constraints"],
                    recovery_strategies=[
                        "Re-prompt with explicit motion: 'camera slowly zooms in'",
                        "Reduce duration to 3s",
                        "Use different reference image with clearer subject"
                    ],
                    user_action="Provide clearer motion instruction or accept static image"
                ),
                "subject_leaves_frame": FailureMode(
                    code="subject_leaves_frame",
                    description="Subject moves out of frame",
                    causes=["Camera pan too aggressive", "Subject action outside frame"],
                    recovery_strategies=[
                        "Reduce motion hints to 'subtle' or 'minimal'",
                        "Center subject in start_image",
                        "Use 'static shot' or 'gentle zoom only'"
                    ],
                    user_action="Upload centered image or request static shot"
                ),
                "face_artifacts": FailureMode(
                    code="face_artifacts",
                    description="Face distorts or warps during video",
                    causes=["Low quality start image", "Aggressive motion over face"],
                    recovery_strategies=[
                        "Use higher resolution image (1080p+)",
                        "Reduce motion to 'minimal natural movement'",
                        "Avoid lip-sync requirements for this shot"
                    ],
                    user_action="Upload higher quality face image"
                ),
                "timeout": FailureMode(
                    code="timeout",
                    description="Generation takes too long (>10min)",
                    causes=["Server overload", "Complex prompt"],
                    recovery_strategies=[
                        "Retry after 5min delay",
                        "Simplify prompt",
                        "Fallback to static image + audio"
                    ],
                    user_action="Wait and retry or use simpler shot"
                )
            },
            prompt_strategy=PromptStrategy(
                dos=[
                    "Start with reference image (start_image parameter)",
                    "Use present tense: 'camera slowly zooms in'",
                    "Specify ONLY one primary motion",
                    "Keep prompt under 200 words",
                    "Describe framing, lighting first, then motion last"
                ],
                donts=[
                    "Don't ask for complex interactions (drinking, pouring, eating)",
                    "Don't expect subject to move outside frame",
                    "Don't ask for 360 pans or fast cuts",
                    "Don't request fast dialogue lip-sync",
                    "Don't use vague words like 'nice' or 'good'"
                ],
                template="Professional [subject] in [lighting]. [Static pose]. [One gentle motion]. [duration]s.",
                examples=[
                    "Professional woman in soft studio lighting. Close-up headshot, centered. Camera slowly zooms in. 5s.",
                    "Product bottle on white surface. Dramatic side lighting. Gentle rotation clockwise. 3s."
                ]
            ),
            fallback_models=[ModelName.SEEDREAM]  # Fallback to static image
        )
        
        # ===== SEEDREAM (Image generation) =====
        self.capabilities[ModelName.SEEDREAM] = ModelCapability(
            name=ModelName.SEEDREAM,
            display_name="SeedDream (Image Generation)",
            supported_aspect_ratios=["16:9", "9:16", "1:1", "4:3", "21:9"],
            cost_per_call=0.03,  # $0.03/image (Replicate pricing)
            avg_latency_sec=30,
            max_prompt_length=1000,
            failure_modes={
                "bad_composition": FailureMode(
                    code="bad_composition",
                    description="Image is poorly framed or subject off-center",
                    causes=["Vague prompt", "Conflicting instructions", "Aspect ratio mismatch"],
                    recovery_strategies=[
                        "Specify framing: 'centered close-up headshot'",
                        "Use reference image if available",
                        "Add composition hints for aspect ratio"
                    ],
                    user_action="Provide reference image or clearer framing instruction"
                ),
                "face_issues": FailureMode(
                    code="face_issues",
                    description="Face distorted, low-res, or multiple faces",
                    causes=["Insufficient face description", "Prompt ambiguity"],
                    recovery_strategies=[
                        "Add reference image with clear face",
                        "Use phrase 'professional headshot, single person'",
                        "Specify 'front-facing, centered, well-lit face'"
                    ],
                    user_action="Upload reference face image"
                ),
                "text_in_image": FailureMode(
                    code="text_in_image",
                    description="Generated image contains random text/letters",
                    causes=["AI hallucination"],
                    recovery_strategies=[
                        "Regenerate with different seed",
                        "Add 'no text, no letters, no words' to prompt"
                    ],
                    user_action="Regenerate or provide reference image"
                )
            },
            prompt_strategy=PromptStrategy(
                dos=[
                    "Start with subject: 'professional woman, 30s, confident'",
                    "Describe framing: 'close-up headshot, centered'",
                    "Add lighting: 'soft studio lighting, neutral background'",
                    "End with style: 'commercial photography, high quality, 4K'",
                    "Use reference image (image_input) if available"
                ],
                donts=[
                    "Don't ask for text in image",
                    "Don't use multiple conflicting art styles",
                    "Don't ask for multiple people without clear instruction",
                    "Don't specify exact clothing colors"
                ],
                template="[Subject], [framing], [lighting], [style], [aspect ratio awareness]",
                examples=[
                    "Professional woman in her 30s, confident expression. Close-up headshot, centered, vertical composition. Soft studio lighting, neutral gray background. Commercial photography style, high quality, 4K.",
                    "Premium skincare product bottle. Product centered, horizontal composition. Dramatic side lighting, clean white surface. Commercial product photography, high detail."
                ]
            )
        )
        
        # ===== ELEVENLABS (Text-to-speech) =====
        self.capabilities[ModelName.ELEVENLABS] = ModelCapability(
            name=ModelName.ELEVENLABS,
            display_name="ElevenLabs (Text-to-Speech)",
            supported_languages=["en", "hi", "es", "fr", "de", "it", "pt", "pl", "tr", "ru", "nl", "cs", "ar", "zh", "ja", "ko"],
            cost_per_call=0.0,  # Character-based pricing (see below)
            avg_latency_sec=3,
            max_prompt_length=5000,
            # Character-based pricing
            cost_per_input_token=0.00022,  # $0.00022 per character (Creator plan)
            cost_per_output_token=0.0,  # Not applicable for TTS
            prerequisites={
                "plan": "Creator plan ($5/month) - $0.00022 per character"
            },
            failure_modes={
                "duration_mismatch": FailureMode(
                    code="duration_mismatch",
                    description="Generated audio too short or too long",
                    causes=["Text too short/long", "Voice speaks fast/slow"],
                    recovery_strategies=[
                        "Adjust text length (target 12-18 words per 5s)",
                        "Use Gemini to expand/contract text",
                        "Try different voice with different pace"
                    ],
                    user_action="Approve adjusted text"
                ),
                "voice_not_found": FailureMode(
                    code="voice_not_found",
                    description="Requested voice_id doesn't exist",
                    causes=["Typo in voice_id", "Voice retired"],
                    recovery_strategies=[
                        "Use default voice for language",
                        "Pick similar voice from inventory"
                    ],
                    user_action="Select from available voices"
                ),
                "pronunciation_errors": FailureMode(
                    code="pronunciation_errors",
                    description="AI mispronounces words",
                    causes=["Uncommon words", "Product names", "Acronyms"],
                    recovery_strategies=[
                        "Use phonetic spelling",
                        "Break compound words with hyphens"
                    ],
                    user_action="Provide phonetic hint"
                )
            },
            prompt_strategy=PromptStrategy(
                dos=[
                    "Aim for 12-18 words per 5s clip",
                    "Use short sentences (under 15 words each)",
                    "For Hindi: use language_code='hi'",
                    "Use natural pauses via punctuation",
                    "Test with sample before full generation"
                ],
                donts=[
                    "Don't ask for extreme emotion shifts",
                    "Don't use unexpanded abbreviations",
                    "Don't mix languages without markers",
                    "Don't expect perfect brand name pronunciation"
                ],
                examples=[
                    "Transform your skin in just 7 days. Natural ingredients, visible results.",
                    "अब सिर्फ 7 दिनों में। प्राकृतिक तत्व, असली परिणाम।"
                ]
            )
        )
        
        # ===== SYNC SDK (Lip sync) =====
        self.capabilities[ModelName.SYNC] = ModelCapability(
            name=ModelName.SYNC,
            display_name="Sync SDK (Lip Sync)",
            max_duration=60.0,
            min_duration=1.0,
            supported_aspect_ratios=["16:9", "9:16"],
            cost_per_call=0.25,  # $0.05/sec × 5s = $0.25 (lipsync-2 standard model)
            avg_latency_sec=120,
            prerequisites={
                "video": "Must contain clear face, well-lit, front-facing, minimal background",
                "audio": "Must be clear speech, no music, duration <= video duration",
                "subscription": "Requires $5/month Sync SDK subscription (one-time charge)",
                "pro_version": "lipsync-2-pro available at $0.08325/sec for studio-grade quality"
            },
            failure_modes={
                "no_face_detected": FailureMode(
                    code="no_face_detected",
                    description="Cannot find face in video",
                    causes=["Face too small", "Poor lighting", "Profile shot", "Occluded face"],
                    recovery_strategies=[
                        "Regenerate video with better framing",
                        "Center face in frame",
                        "Improve lighting in image generation prompt"
                    ],
                    user_action="Regenerate with clearer face shot"
                ),
                "audio_too_long": FailureMode(
                    code="audio_too_long",
                    description="Audio longer than video",
                    causes=["TTS longer than video duration", "Text too long"],
                    recovery_strategies=[
                        "Trim audio to match video",
                        "Regenerate video with longer duration",
                        "Shorten text and regenerate TTS"
                    ],
                    user_action="Adjust audio or video length"
                ),
                "misaligned_mouth": FailureMode(
                    code="misaligned_mouth",
                    description="Lip-sync doesn't match audio",
                    causes=["Poor audio quality", "Unclear speech"],
                    recovery_strategies=[
                        "Retry with clearer audio",
                        "Reduce speech rate",
                        "Use simpler words"
                    ],
                    user_action="Regenerate TTS with clearer voice"
                )
            },
            prompt_strategy=PromptStrategy(
                dos=[
                    "Provide clear, front-facing video of face",
                    "Face should be 200-400 pixels wide",
                    "Ensure good lighting on face",
                    "Provide clear audio without background noise"
                ],
                donts=[
                    "Don't use profile or angled face shots",
                    "Don't use blurry video",
                    "Don't use very fast speech (>180 wpm)",
                    "Don't use audio with music/noise"
                ]
            ),
            fallback_models=[ModelName.KLING]  # Fallback to video without lip-sync
        )
        
        # ===== GEMINI PRO (Advanced reasoning) =====
        self.capabilities[ModelName.GEMINI_PRO] = ModelCapability(
            name=ModelName.GEMINI_PRO,
            display_name="Gemini 2.5 Pro (Planning & Reasoning)",
            cost_per_call=0.0,  # Token-based pricing (see below)
            cost_per_input_token=1.25 / 1_000_000,  # $1.25 per 1M tokens (prompts <= 200k)
            cost_per_output_token=10.00 / 1_000_000,  # $10.00 per 1M tokens (includes thinking)
            cost_per_thinking_token=10.00 / 1_000_000,  # Same as output (included)
            avg_latency_sec=2,
            max_prompt_length=200000,  # 200k tokens for standard pricing
            supported_languages=["en", "hi", "es", "fr", "de", "it", "pt", "ja", "ko", "zh"],
            failure_modes={
                "json_parse_error": FailureMode(
                    code="json_parse_error",
                    description="Response not valid JSON",
                    causes=["Model hallucination", "Prompt ambiguity"],
                    recovery_strategies=[
                        "Re-prompt with stricter JSON format instruction",
                        "Add example JSON in prompt",
                        "Use gemini-2.5-flash for simpler tasks"
                    ]
                ),
                "refusal": FailureMode(
                    code="refusal",
                    description="Model refuses to generate (policy violation)",
                    causes=["Request violates usage policies"],
                    recovery_strategies=[
                        "Rephrase request",
                        "Remove problematic elements"
                    ],
                    user_action="Adjust request or accept alternative"
                )
            },
            prompt_strategy=PromptStrategy(
                dos=[
                    "Include 'Return valid JSON only' in prompt",
                    "Provide clear constraints",
                    "Give examples of expected output",
                    "Use for complex reasoning tasks"
                ],
                donts=[
                    "Don't expect deterministic output",
                    "Don't ask for real-time info",
                    "Don't use for exact calculations"
                ]
            )
        )
        
        # ===== GEMINI FLASH (Fast generation) =====
        self.capabilities[ModelName.GEMINI_FLASH] = ModelCapability(
            name=ModelName.GEMINI_FLASH,
            display_name="Gemini 2.5 Flash (Fast Generation)",
            cost_per_call=0.0,  # Token-based pricing (see below)
            cost_per_input_token=0.30 / 1_000_000,  # $0.30 per 1M tokens (text/image/video)
            cost_per_output_token=2.50 / 1_000_000,  # $2.50 per 1M tokens (includes thinking)
            cost_per_thinking_token=2.50 / 1_000_000,  # Same as output (included)
            avg_latency_sec=1,
            max_prompt_length=1_000_000,  # 1M token context window
            supported_languages=["en", "hi", "es", "fr", "de", "it", "pt", "ja", "ko", "zh"],
            prompt_strategy=PromptStrategy(
                dos=[
                    "Use for simple text generation",
                    "Use for text adjustment/shortening",
                    "Faster than Pro for simple tasks"
                ]
            )
        )
    
    def get_capability(self, model: ModelName) -> Optional[ModelCapability]:
        """Get capability for a model."""
        return self.capabilities.get(model)
    
    def can_handle(self, model: ModelName, **constraints) -> tuple[bool, List[str]]:
        """Check if a model can handle constraints."""
        cap = self.get_capability(model)
        if not cap:
            return False, [f"Model {model.value} not found"]
        return cap.can_handle(**constraints)
    
    def estimate_cost(self, model: ModelName, num_calls: int = 1) -> float:
        """Estimate cost for tool calls."""
        cap = self.get_capability(model)
        if not cap:
            return 0.0
        return cap.cost_per_call * num_calls
    
    def get_fallbacks(self, model: ModelName) -> List[ModelName]:
        """Get fallback models."""
        cap = self.get_capability(model)
        if not cap:
            return []
        return cap.fallback_models
    
    def get_recovery_strategies(self, model: ModelName, error_code: str) -> List[str]:
        """Get recovery strategies for an error."""
        cap = self.get_capability(model)
        if not cap:
            return []
        return cap.get_recovery_strategy(error_code) or []
    
    def get_prompt_advice(self, model: ModelName) -> Optional[PromptStrategy]:
        """Get prompting best practices."""
        cap = self.get_capability(model)
        if not cap:
            return None
        return cap.prompt_strategy


# Global singleton
CAPABILITY_REGISTRY = CapabilityRegistry()
