"""
Advanced Video Composition Tools - UGC PiP, B-roll overlay, video compositing.

These tools enable complex multi-layer video composition:
- UGC-style Picture-in-Picture (avatar + product)
- B-roll overlay (insert user-provided footage)
- Multi-track video composition
"""

import os
import sys
import tempfile
import subprocess
from typing import List, Optional, Tuple
from pathlib import Path

# Add parent directories to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from agent.models import ToolResult, ArtifactType
from agent.tools.registry import TOOL_REGISTRY
from agent.capabilities import CAPABILITY_REGISTRY, ModelName


def ugc_pip_tool(
    base_video_path: str,
    pip_video_path: str,
    pip_position: str = "bottom-right",
    pip_size: str = "auto",
    base_aspect_ratio: str = "16:9"
) -> ToolResult:
    """
    Create UGC-style Picture-in-Picture composition.
    
    Overlays a smaller video (usually avatar/person speaking) on top of
    a base video (usually product showcase). Handles aspect ratio properly
    to prevent stretching.
    
    Args:
        base_video_path: Path to background/base video
        pip_video_path: Path to PiP overlay video (avatar/person)
        pip_position: "top-left", "top-right", "bottom-left", "bottom-right"
        pip_size: "auto" (adapts to base aspect ratio), "small", "medium", "large"
        base_aspect_ratio: Base video aspect ratio ("16:9", "9:16", "1:1")
    
    Returns:
        ToolResult with composited video path
    """
    try:
        # Validate inputs
        if not os.path.exists(base_video_path):
            return ToolResult(
                tool_name="ugc_pip_tool",
                success=False,
                error=f"Base video not found: {base_video_path}",
                error_code="file_not_found"
            )
        
        if not os.path.exists(pip_video_path):
            return ToolResult(
                tool_name="ugc_pip_tool",
                success=False,
                error=f"PiP video not found: {pip_video_path}",
                error_code="file_not_found"
            )
        
        # Calculate PiP dimensions based on base aspect ratio
        if pip_size == "auto":
            if base_aspect_ratio == "9:16":
                # Vertical base: smaller PiP
                pip_width = 180
                pip_height = 320
                padding = 15
            elif base_aspect_ratio == "1:1":
                # Square base: medium PiP
                pip_width = 220
                pip_height = 390
                padding = 18
            else:  # 16:9 horizontal
                # Horizontal base: larger PiP
                pip_width = 280
                pip_height = 498
                padding = 20
        elif pip_size == "small":
            pip_width = 160
            pip_height = 284
            padding = 12
        elif pip_size == "medium":
            pip_width = 220
            pip_height = 390
            padding = 18
        else:  # large
            pip_width = 300
            pip_height = 533
            padding = 25
        
        # Calculate position
        position_map = {
            "top-left": f"{padding}:{padding}",
            "top-right": f"W-w-{padding}:{padding}",
            "bottom-left": f"{padding}:H-h-{padding}",
            "bottom-right": f"W-w-{padding}:H-h-{padding}"
        }
        overlay_position = position_map.get(pip_position, position_map["bottom-right"])
        
        # Create output path
        output_path = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name
        output_path_forward = output_path.replace('\\', '/')
        
        # FFmpeg command for PiP composition
        # Scale PiP to target size while maintaining aspect ratio, then overlay
        cmd = [
            'ffmpeg', '-y',
            '-i', base_video_path,
            '-i', pip_video_path,
            '-filter_complex',
            f'[1:v]scale={pip_width}:{pip_height}:force_original_aspect_ratio=decrease,'
            f'pad={pip_width}:{pip_height}:(ow-iw)/2:(oh-ih)/2[pip];'
            f'[0:v][pip]overlay={overlay_position}[outv]',
            '-map', '[outv]',
            '-map', '1:a',  # Use audio from PiP (avatar speaking)
            '-c:v', 'libx264',
            '-c:a', 'aac',
            '-shortest',  # Match shortest duration
            output_path_forward
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            return ToolResult(
                tool_name="ugc_pip_tool",
                success=True,
                artifact_type=ArtifactType.VIDEO,
                paths=[output_path],
                metadata={
                    "base_video": base_video_path,
                    "pip_video": pip_video_path,
                    "pip_position": pip_position,
                    "pip_size": f"{pip_width}x{pip_height}",
                    "base_aspect_ratio": base_aspect_ratio
                }
            )
        else:
            return ToolResult(
                tool_name="ugc_pip_tool",
                success=False,
                error=f"FFmpeg error: {result.stderr}",
                error_code="ffmpeg_failed"
            )
    
    except Exception as e:
        return ToolResult(
            tool_name="ugc_pip_tool",
            success=False,
            error=str(e),
            error_code="exception"
        )


def broll_overlay_tool(
    main_video_path: str,
    broll_asset_path: str,
    overlay_start: float = 0.0,
    overlay_duration: Optional[float] = None,
    overlay_position: str = "fullscreen",
    transition_type: str = "cut"
) -> ToolResult:
    """
    Overlay B-roll footage on main video.
    
    Inserts user-provided B-roll content (video or image) over the main video
    at specified time with optional transitions.
    
    Args:
        main_video_path: Path to main/base video
        broll_asset_path: Path to B-roll video or image
        overlay_start: When to start B-roll overlay (seconds)
        overlay_duration: How long B-roll lasts (None = auto-detect from asset)
        overlay_position: "fullscreen", "pip" (small overlay), "split" (side-by-side)
        transition_type: "cut" (instant), "fade", "dissolve"
    
    Returns:
        ToolResult with composited video path
    """
    try:
        # Validate inputs
        if not os.path.exists(main_video_path):
            return ToolResult(
                tool_name="broll_overlay_tool",
                success=False,
                error=f"Main video not found: {main_video_path}",
                error_code="file_not_found"
            )
        
        if not os.path.exists(broll_asset_path):
            return ToolResult(
                tool_name="broll_overlay_tool",
                success=False,
                error=f"B-roll asset not found: {broll_asset_path}",
                error_code="file_not_found"
            )
        
        # Determine if B-roll is image or video
        is_image = broll_asset_path.lower().endswith(('.jpg', '.jpeg', '.png', '.webp'))
        
        output_path = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name
        output_path_forward = output_path.replace('\\', '/')
        
        # Build FFmpeg filter based on position and transition
        if overlay_position == "fullscreen":
            if transition_type == "fade":
                # Fade transition for fullscreen B-roll
                if is_image:
                    filter_complex = (
                        f'[1:v]loop=loop=-1:size=1:start=0,scale=iw:ih,setpts=PTS-STARTPTS,'
                        f'fade=in:st=0:d=0.5,fade=out:st={overlay_duration-0.5 if overlay_duration else 4.5}:d=0.5[broll];'
                        f'[0:v][broll]overlay=enable=\'between(t,{overlay_start},{overlay_start + (overlay_duration or 5.0)})\':shortest=1[outv]'
                    )
                else:
                    filter_complex = (
                        f'[1:v]fade=in:st=0:d=0.5,fade=out:st={overlay_duration-0.5 if overlay_duration else 4.5}:d=0.5[broll];'
                        f'[0:v][broll]overlay=enable=\'between(t,{overlay_start},{overlay_start + (overlay_duration or 5.0)})\':shortest=1[outv]'
                    )
            else:  # cut
                if is_image:
                    filter_complex = (
                        f'[1:v]loop=loop=-1:size=1:start=0,scale=iw:ih,setpts=PTS-STARTPTS[broll];'
                        f'[0:v][broll]overlay=enable=\'between(t,{overlay_start},{overlay_start + (overlay_duration or 5.0)})\':shortest=1[outv]'
                    )
                else:
                    filter_complex = (
                        f'[0:v][1:v]overlay=enable=\'between(t,{overlay_start},{overlay_start + (overlay_duration or 5.0)})\':shortest=1[outv]'
                    )
        
        elif overlay_position == "pip":
            # Small PiP overlay (20% of frame, bottom-right)
            filter_complex = (
                f'[1:v]scale=iw*0.2:ih*0.2[broll];'
                f'[0:v][broll]overlay=W-w-20:H-h-20:enable=\'between(t,{overlay_start},{overlay_start + (overlay_duration or 5.0)})\':shortest=1[outv]'
            )
        
        else:  # split (side-by-side for comparison)
            filter_complex = (
                f'[0:v]scale=iw/2:ih[left];[1:v]scale=iw/2:ih[right];'
                f'[left][right]hstack[outv]'
            )
        
        # Build command
        if is_image:
            cmd = [
                'ffmpeg', '-y',
                '-i', main_video_path,
                '-loop', '1', '-i', broll_asset_path,
                '-filter_complex', filter_complex,
                '-map', '[outv]',
                '-map', '0:a',  # Use audio from main video
                '-c:v', 'libx264',
                '-c:a', 'copy',
                '-shortest',
                output_path_forward
            ]
        else:
            cmd = [
                'ffmpeg', '-y',
                '-i', main_video_path,
                '-i', broll_asset_path,
                '-filter_complex', filter_complex,
                '-map', '[outv]',
                '-map', '0:a',
                '-c:v', 'libx264',
                '-c:a', 'copy',
                '-shortest',
                output_path_forward
            ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            return ToolResult(
                tool_name="broll_overlay_tool",
                success=True,
                artifact_type=ArtifactType.VIDEO,
                paths=[output_path],
                metadata={
                    "main_video": main_video_path,
                    "broll_asset": broll_asset_path,
                    "overlay_start": overlay_start,
                    "overlay_duration": overlay_duration,
                    "overlay_position": overlay_position,
                    "transition_type": transition_type,
                    "is_image": is_image
                }
            )
        else:
            return ToolResult(
                tool_name="broll_overlay_tool",
                success=False,
                error=f"FFmpeg error: {result.stderr}",
                error_code="ffmpeg_failed"
            )
    
    except Exception as e:
        return ToolResult(
            tool_name="broll_overlay_tool",
            success=False,
            error=str(e),
            error_code="exception"
        )


# Register tools
TOOL_REGISTRY.register("ugc_pip_tool", ugc_pip_tool)
TOOL_REGISTRY.register("broll_overlay_tool", broll_overlay_tool)
