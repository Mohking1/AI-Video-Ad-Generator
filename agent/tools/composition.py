"""
Composition tools - Video assembly, audio overlay, concatenation.

These wrap ffmpeg/MoviePy for deterministic video editing.
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

# Add parent directories to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from agent.models import ArtifactType, ToolResult
from agent.tools.registry import TOOL_REGISTRY


def concat_videos_tool(video_paths: list[str], method: str = "compose", output_path: str | None = None) -> ToolResult:
    """
    Concatenate multiple videos into one.

    Args:
        video_paths: List of video file paths to concatenate
        method: "compose" (handles different sizes) or "concatenate" (must be same size)
        output_path: Optional output path (temp file if not provided)

    Returns:
        ToolResult with concatenated video path
    """
    try:
        # Validate inputs
        for path in video_paths:
            if not os.path.exists(path):
                return ToolResult(
                    tool_name="concat_videos_tool",
                    success=False,
                    error=f"Video not found: {path}",
                    error_code="file_not_found",
                )

        if len(video_paths) < 2:
            return ToolResult(
                tool_name="concat_videos_tool",
                success=False,
                error="Need at least 2 videos to concatenate",
                error_code="insufficient_inputs",
            )

        # Use MoviePy for concatenation
        from moviepy import VideoFileClip, concatenate_videoclips

        clips = []
        for path in video_paths:
            clip = VideoFileClip(path)
            clips.append(clip)

        # Concatenate
        final = concatenate_videoclips(clips, method=method)

        # Save
        if not output_path:
            output_path = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name

        final.write_videofile(output_path, codec="libx264", audio_codec="aac", logger=None, fps=24)

        duration = final.duration

        # Cleanup
        for clip in clips:
            clip.close()
        final.close()

        return ToolResult(
            tool_name="concat_videos_tool",
            success=True,
            artifact_type=ArtifactType.VIDEO,
            paths=[output_path],
            duration=duration,
            metadata={"num_inputs": len(video_paths), "method": method},
        )

    except Exception as e:
        return ToolResult(tool_name="concat_videos_tool", success=False, error=str(e), error_code="exception")


def overlay_audio_tool(
    video_path: str, audio_path: str, output_path: str | None = None, replace: bool = True
) -> ToolResult:
    """
    Overlay or replace audio track on video.

    Args:
        video_path: Path to video file
        audio_path: Path to audio file
        output_path: Optional output path
        replace: If True, replace audio; if False, mix with existing

    Returns:
        ToolResult with output video path
    """
    try:
        # Validate inputs
        if not os.path.exists(video_path):
            return ToolResult(
                tool_name="overlay_audio_tool",
                success=False,
                error=f"Video not found: {video_path}",
                error_code="file_not_found",
            )

        if not os.path.exists(audio_path):
            return ToolResult(
                tool_name="overlay_audio_tool",
                success=False,
                error=f"Audio not found: {audio_path}",
                error_code="file_not_found",
            )

        if not output_path:
            output_path = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name

        # Use ffmpeg to combine
        # Convert paths to forward slashes for cross-platform compatibility
        video_forward = video_path.replace("\\", "/")
        audio_forward = audio_path.replace("\\", "/")
        output_forward = output_path.replace("\\", "/")

        if replace:
            # Replace audio track
            cmd = [
                "ffmpeg",
                "-y",
                "-i",
                video_forward,
                "-i",
                audio_forward,
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-map",
                "0:v:0",  # Video from first input
                "-map",
                "1:a:0",  # Audio from second input
                "-shortest",  # Match shorter duration
                output_forward,
            ]
        else:
            # Mix audio tracks
            cmd = [
                "ffmpeg",
                "-y",
                "-i",
                video_forward,
                "-i",
                audio_forward,
                "-filter_complex",
                "[0:a][1:a]amix=inputs=2[a]",
                "-map",
                "0:v",
                "-map",
                "[a]",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-shortest",
                output_forward,
            ]

        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            return ToolResult(
                tool_name="overlay_audio_tool",
                success=False,
                error=f"ffmpeg error: {result.stderr}",
                error_code="ffmpeg_error",
            )

        # Get duration
        from moviepy import VideoFileClip

        video = VideoFileClip(output_path)
        duration = video.duration
        video.close()

        return ToolResult(
            tool_name="overlay_audio_tool",
            success=True,
            artifact_type=ArtifactType.VIDEO,
            paths=[output_path],
            duration=duration,
            metadata={"video_input": video_path, "audio_input": audio_path, "replace_audio": replace},
        )

    except Exception as e:
        return ToolResult(tool_name="overlay_audio_tool", success=False, error=str(e), error_code="exception")


def transcode_tool(
    input_path: str, output_path: str | None = None, preset: str = "1080p", fps: int = 24, bitrate: str = "2M"
) -> ToolResult:
    """
    Transcode video to standard format.

    Args:
        input_path: Path to input video
        output_path: Optional output path
        preset: Quality preset ("1080p", "720p", "480p")
        fps: Frame rate
        bitrate: Video bitrate

    Returns:
        ToolResult with transcoded video path
    """
    try:
        if not os.path.exists(input_path):
            return ToolResult(
                tool_name="transcode_tool",
                success=False,
                error=f"Input not found: {input_path}",
                error_code="file_not_found",
            )

        if not output_path:
            output_path = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name

        # Map presets to resolutions
        resolution_map = {"1080p": (1920, 1080), "720p": (1280, 720), "480p": (854, 480)}
        width, height = resolution_map.get(preset, (1920, 1080))

        # Transcode with ffmpeg
        input_forward = input_path.replace("\\", "/")
        output_forward = output_path.replace("\\", "/")

        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            input_forward,
            "-vf",
            f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-b:v",
            bitrate,
            "-r",
            str(fps),
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            output_forward,
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            return ToolResult(
                tool_name="transcode_tool",
                success=False,
                error=f"ffmpeg error: {result.stderr}",
                error_code="ffmpeg_error",
            )

        # Get duration
        from moviepy import VideoFileClip

        video = VideoFileClip(output_path)
        duration = video.duration
        size = video.size
        video.close()

        return ToolResult(
            tool_name="transcode_tool",
            success=True,
            artifact_type=ArtifactType.VIDEO,
            paths=[output_path],
            duration=duration,
            metadata={"preset": preset, "fps": fps, "bitrate": bitrate, "resolution": size},
        )

    except Exception as e:
        return ToolResult(tool_name="transcode_tool", success=False, error=str(e), error_code="exception")


def static_image_video_tool(
    image_path: str, audio_path: str, duration: float = 5.0, add_motion: bool = False, output_path: str | None = None
) -> ToolResult:
    """
    Create video from static image with audio (fallback for video generation failure).

    Args:
        image_path: Path to image
        audio_path: Path to audio
        duration: Video duration in seconds
        add_motion: If True, add Ken Burns effect (zoom/pan)
        output_path: Optional output path

    Returns:
        ToolResult with video path
    """
    try:
        from moviepy import AudioFileClip, ImageClip

        if not os.path.exists(image_path):
            return ToolResult(
                tool_name="static_image_video_tool",
                success=False,
                error=f"Image not found: {image_path}",
                error_code="file_not_found",
            )

        if not os.path.exists(audio_path):
            return ToolResult(
                tool_name="static_image_video_tool",
                success=False,
                error=f"Audio not found: {audio_path}",
                error_code="file_not_found",
            )

        if not output_path:
            output_path = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name

        # Load audio
        audio = AudioFileClip(audio_path)
        actual_duration = min(duration, audio.duration)

        # Create image clip
        image_clip = ImageClip(image_path, duration=actual_duration)

        # Add Ken Burns effect if requested
        if add_motion:
            # Slow zoom in effect
            def zoom_effect(t):
                zoom_factor = 1.0 + (0.1 * t / actual_duration)  # 10% zoom over duration
                return zoom_factor

            # Apply zoom
            image_clip = image_clip.resize(lambda t: zoom_effect(t))

        # Set audio
        image_clip = image_clip.set_audio(audio)

        # Write video
        image_clip.write_videofile(output_path, codec="libx264", audio_codec="aac", fps=24, logger=None)

        # Cleanup
        image_clip.close()
        audio.close()

        return ToolResult(
            tool_name="static_image_video_tool",
            success=True,
            artifact_type=ArtifactType.VIDEO,
            paths=[output_path],
            duration=actual_duration,
            metadata={"image_input": image_path, "audio_input": audio_path, "motion_effect": add_motion},
        )

    except Exception as e:
        return ToolResult(tool_name="static_image_video_tool", success=False, error=str(e), error_code="exception")

    except Exception as e:
        return ToolResult(tool_name="transcode_tool", success=False, error=str(e), error_code="exception")


# Register tools
TOOL_REGISTRY.register("concat_videos_tool", concat_videos_tool)
TOOL_REGISTRY.register("overlay_audio_tool", overlay_audio_tool)
TOOL_REGISTRY.register("transcode_tool", transcode_tool)
