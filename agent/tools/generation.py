"""
Generation tools - Wrappers for TTS, image, and video generation.

These adapt existing pipeline tools to the agent's standardized interface.
"""

import os
import sys
from typing import Optional, List
from pathlib import Path

# Add parent directories to path for imports
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from agent.models import ToolResult, ArtifactType
from agent.capabilities import CAPABILITY_REGISTRY, ModelName
from agent.tools.registry import TOOL_REGISTRY

# Import existing pipeline tools
from pipeline.tools import elevenlabs, replicate_wrapper as rep
from pipeline.tools.audio_utils import get_audio_duration, validate_and_adjust_audio


def tts_tool(text: str, 
             voice_id: Optional[str] = None,
             language: str = "english",
             target_duration: float = 5.0,
             require_min_duration: bool = True,
             gemini_client = None) -> ToolResult:
    """
    Generate speech audio from text using ElevenLabs.
    
    IMPORTANT: For video segments, audio MUST be at least 5.0 seconds
    to match Kling video generation (which always produces 5s videos).
    If audio is shorter, the video will be cut off!
    
    Args:
        text: Text to synthesize
        voice_id: ElevenLabs voice ID
        language: Language code ("english", "hindi", etc.)
        target_duration: Target duration (default 5.0s for video compatibility)
        require_min_duration: If True, enforce minimum duration validation
        gemini_client: Gemini client for text adjustment (if needed)
    
    Returns:
        ToolResult with audio path and metadata
    """
    try:
        # Get capability info
        cap = CAPABILITY_REGISTRY.get_capability(ModelName.ELEVENLABS)
        
        # Validate language support
        lang_code = "en" if language.lower() == "english" else "hi" if language.lower() == "hindi" else language
        can_handle, issues = cap.can_handle(language=lang_code)
        
        if not can_handle:
            return ToolResult(
                tool_name="tts_tool",
                success=False,
                error=f"Language not supported: {issues}",
                error_code="unsupported_language"
            )
        
        # Use validate_and_adjust_audio for duration enforcement
        if require_min_duration:
            audio_path, final_text = validate_and_adjust_audio(
                text=text,
                tts_function=elevenlabs.tts,
                voice_id=voice_id or "default",
                target_min=4.0,  # Original range from audio_utils.py
                target_max=4.98,  # Original range from audio_utils.py
                max_attempts=2,
                gemini_client=gemini_client,
                language=language
            )
            
            if not audio_path:
                return ToolResult(
                    tool_name="tts_tool",
                    success=False,
                    error=f"TTS generation failed after validation (target: {target_duration}s)",
                    error_code="tts_validation_failed"
                )
            
            # Get final duration
            duration = get_audio_duration(audio_path)
            
            # Warn if still too short
            if duration and duration < 4.0:
                print(f"⚠️ WARNING: Audio is {duration:.2f}s, shorter than minimum 4.0s")
                print(f"   Video will be cut to {duration:.2f}s or padded with silence")
            
            return ToolResult(
                tool_name="tts_tool",
                success=True,
                artifact_type=ArtifactType.AUDIO,
                paths=[audio_path],
                duration=duration,
                metadata={
                    "text": final_text,
                    "original_text": text if final_text != text else None,
                    "voice_id": voice_id,
                    "language": language,
                    "target_duration": target_duration,
                    "adjusted": final_text != text
                },
                cost_estimate=cap.cost_per_call
            )
        
        else:
            # Simple TTS without duration validation (legacy mode)
            audio_path = elevenlabs.tts(text=text, voice_id=voice_id, language=language)
            
            if not audio_path:
                return ToolResult(
                    tool_name="tts_tool",
                    success=False,
                    error="TTS generation failed (no path returned)",
                    error_code="tts_failed"
                )
            
            # Get duration
            duration = get_audio_duration(audio_path)
            
            return ToolResult(
                tool_name="tts_tool",
                success=True,
                artifact_type=ArtifactType.AUDIO,
                paths=[audio_path],
                duration=duration,
                metadata={
                    "text": text,
                    "voice_id": voice_id,
                    "language": language,
                    "word_count": len(text.split())
                },
                cost_estimate=cap.cost_per_call
            )
    
    except Exception as e:
        return ToolResult(
            tool_name="tts_tool",
            success=False,
            error=str(e),
            error_code="exception"
        )


def image_gen_tool(prompt: str,
                   aspect_ratio: str = "16:9",
                   max_images: int = 1,
                   reference_images: Optional[List[str]] = None) -> ToolResult:
    """
    Generate images using SeedDream.
    
    Args:
        prompt: Image generation prompt
        aspect_ratio: Aspect ratio (16:9, 9:16, 1:1, etc.)
        max_images: Number of images to generate
        reference_images: Optional reference image paths
    
    Returns:
        ToolResult with image paths
    """
    try:
        # Get capability info
        cap = CAPABILITY_REGISTRY.get_capability(ModelName.SEEDREAM)
        
        # Validate aspect ratio
        can_handle, issues = cap.can_handle(aspect_ratio=aspect_ratio)
        
        if not can_handle:
            return ToolResult(
                tool_name="image_gen_tool",
                success=False,
                error=f"Invalid aspect ratio: {issues}",
                error_code="invalid_aspect_ratio"
            )
        
        # Call existing SeedDream wrapper
        image_paths = rep.seedream_text2image(
            prompt=prompt,
            aspect_ratio=aspect_ratio,
            max_images=max_images,
            image_input=reference_images
        )
        
        if not image_paths:
            return ToolResult(
                tool_name="image_gen_tool",
                success=False,
                error="Image generation failed (no images returned)",
                error_code="image_gen_failed"
            )
        
        return ToolResult(
            tool_name="image_gen_tool",
            success=True,
            artifact_type=ArtifactType.IMAGE,
            paths=image_paths,
            metadata={
                "prompt": prompt,
                "aspect_ratio": aspect_ratio,
                "num_images": len(image_paths),
                "used_reference": reference_images is not None
            },
            cost_estimate=cap.cost_per_call * len(image_paths)
        )
    
    except Exception as e:
        return ToolResult(
            tool_name="image_gen_tool",
            success=False,
            error=str(e),
            error_code="exception"
        )


def video_from_image_tool(prompt: str,
                          start_image: str,
                          duration: float = 5.0,
                          mode: str = "standard") -> ToolResult:
    """
    Generate video from image using Kling.
    
    Args:
        prompt: Video generation prompt (motion description)
        start_image: Path to starting image
        duration: Video duration (max 5s)
        mode: Generation mode ("standard" or "pro")
    
    Returns:
        ToolResult with video path
    """
    try:
        # Get capability info
        cap = CAPABILITY_REGISTRY.get_capability(ModelName.KLING)
        
        # Validate duration
        can_handle, issues = cap.can_handle(duration=duration)
        
        if not can_handle:
            return ToolResult(
                tool_name="video_from_image_tool",
                success=False,
                error=f"Invalid duration: {issues}",
                error_code="invalid_duration"
            )
        
        # Validate start image exists
        if not os.path.exists(start_image):
            return ToolResult(
                tool_name="video_from_image_tool",
                success=False,
                error=f"Start image not found: {start_image}",
                error_code="file_not_found"
            )
        
        # Call existing Kling wrapper
        video_path = rep.kling_text2video(
            prompt=prompt,
            start_image=start_image,
            duration=int(duration),
            mode=mode
        )
        
        if not video_path:
            return ToolResult(
                tool_name="video_from_image_tool",
                success=False,
                error="Video generation failed (no path returned)",
                error_code="video_gen_failed"
            )
        
        return ToolResult(
            tool_name="video_from_image_tool",
            success=True,
            artifact_type=ArtifactType.VIDEO,
            paths=[video_path],
            duration=duration,
            metadata={
                "prompt": prompt,
                "start_image": start_image,
                "mode": mode,
                "requested_duration": duration
            },
            cost_estimate=cap.cost_per_call
        )
    
    except Exception as e:
        return ToolResult(
            tool_name="video_from_image_tool",
            success=False,
            error=str(e),
            error_code="exception"
        )


def lip_sync_tool(video_path: str, audio_path: str) -> ToolResult:
    """
    Apply lip-sync to video using Sync SDK.
    
    Args:
        video_path: Path to video with face
        audio_path: Path to speech audio
    
    Returns:
        ToolResult with lip-synced video path
    """
    try:
        # Get capability info
        cap = CAPABILITY_REGISTRY.get_capability(ModelName.SYNC)
        
        # Validate inputs exist
        if not os.path.exists(video_path):
            return ToolResult(
                tool_name="lip_sync_tool",
                success=False,
                error=f"Video not found: {video_path}",
                error_code="file_not_found"
            )
        
        if not os.path.exists(audio_path):
            return ToolResult(
                tool_name="lip_sync_tool",
                success=False,
                error=f"Audio not found: {audio_path}",
                error_code="file_not_found"
            )
        
        # Import Sync SDK
        from sync import Sync
        import time
        import requests
        import tempfile
        
        sync = Sync()
        
        # Open files
        video_file = open(video_path, 'rb')
        audio_file = open(audio_path, 'rb')
        
        try:
            # Create lip-sync generation
            generation = sync.generations.create_with_files(
                model="lipsync-2",
                video=video_file,
                audio=audio_file,
            )
            
            # Poll for completion
            job_id = generation.id
            max_wait = 300  # 5 minutes
            start_time = time.time()
            
            while generation.status not in ['COMPLETED', 'FAILED', 'REJECTED']:
                if time.time() - start_time > max_wait:
                    return ToolResult(
                        tool_name="lip_sync_tool",
                        success=False,
                        error=f"Lip-sync timeout after {max_wait}s",
                        error_code="timeout"
                    )
                
                time.sleep(10)
                generation = sync.generations.get(job_id)
            
            if generation.status == 'COMPLETED':
                output_url = generation.output_url
                if not output_url:
                    return ToolResult(
                        tool_name="lip_sync_tool",
                        success=False,
                        error="No output URL from Sync",
                        error_code="no_output"
                    )
                
                # Download result
                resp = requests.get(output_url)
                if resp.status_code != 200:
                    return ToolResult(
                        tool_name="lip_sync_tool",
                        success=False,
                        error=f"Failed to download result: {resp.status_code}",
                        error_code="download_failed"
                    )
                
                # Save to temp file
                tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
                tmp.write(resp.content)
                tmp.close()
                
                return ToolResult(
                    tool_name="lip_sync_tool",
                    success=True,
                    artifact_type=ArtifactType.VIDEO,
                    paths=[tmp.name],
                    metadata={
                        "video_input": video_path,
                        "audio_input": audio_path,
                        "job_id": job_id
                    },
                    cost_estimate=cap.cost_per_call
                )
            else:
                return ToolResult(
                    tool_name="lip_sync_tool",
                    success=False,
                    error=f"Sync failed: {generation.status}",
                    error_code=generation.status.lower(),
                    metadata={"error_details": getattr(generation, 'error', None)}
                )
        
        finally:
            video_file.close()
            audio_file.close()
    
    except Exception as e:
        return ToolResult(
            tool_name="lip_sync_tool",
            success=False,
            error=str(e),
            error_code="exception"
        )


# Register all tools
TOOL_REGISTRY.register("tts_tool", tts_tool)
TOOL_REGISTRY.register("image_gen_tool", image_gen_tool)
TOOL_REGISTRY.register("video_from_image_tool", video_from_image_tool)
TOOL_REGISTRY.register("lip_sync_tool", lip_sync_tool)
