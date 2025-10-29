"""
Inspection tools - Quality checking and validation of generated artifacts.
"""

import os
import sys
from typing import List, Optional
from pathlib import Path

# Add parent directories to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from agent.models import ToolResult, ArtifactType, QualityCheck
from agent.quality_gates import QUALITY_INSPECTOR
from agent.tools.registry import TOOL_REGISTRY


def inspect_artifact_tool(artifact_path: str,
                          artifact_type: str,  # "image", "video", "audio"
                          checks: Optional[List[str]] = None,
                          **params) -> ToolResult:
    """
    Run quality checks on a generated artifact.
    
    Args:
        artifact_path: Path to artifact to inspect
        artifact_type: Type of artifact ("image", "video", "audio")
        checks: Optional list of specific checks to run
        **params: Parameters for individual checks (min_duration, max_duration, etc.)
    
    Returns:
        ToolResult with quality check results
    """
    try:
        if not os.path.exists(artifact_path):
            return ToolResult(
                tool_name="inspect_artifact_tool",
                success=False,
                error=f"Artifact not found: {artifact_path}",
                error_code="file_not_found"
            )
        
        # Map string type to enum
        artifact_type_map = {
            "image": ArtifactType.IMAGE,
            "video": ArtifactType.VIDEO,
            "audio": ArtifactType.AUDIO
        }
        
        artifact_enum = artifact_type_map.get(artifact_type.lower())
        if not artifact_enum:
            return ToolResult(
                tool_name="inspect_artifact_tool",
                success=False,
                error=f"Invalid artifact type: {artifact_type}",
                error_code="invalid_type"
            )
        
        # Run quality checks
        quality_checks = QUALITY_INSPECTOR.inspect(
            artifact_path=artifact_path,
            artifact_type=artifact_enum,
            checks=checks,
            **params
        )
        
        # Determine overall success
        all_passed = QUALITY_INSPECTOR.all_passed(quality_checks)
        issues = QUALITY_INSPECTOR.get_issues(quality_checks)
        
        # Collect metadata
        metadata = {
            "num_checks": len(quality_checks),
            "num_passed": sum(1 for c in quality_checks if c.passed),
            "num_failed": sum(1 for c in quality_checks if not c.passed),
            "checks": [c.to_dict() for c in quality_checks]
        }
        
        return ToolResult(
            tool_name="inspect_artifact_tool",
            success=all_passed,
            artifact_type=artifact_enum,
            paths=[artifact_path],
            metadata=metadata,
            error="; ".join(issues) if issues else None,
            error_code="quality_check_failed" if not all_passed else None
        )
    
    except Exception as e:
        return ToolResult(
            tool_name="inspect_artifact_tool",
            success=False,
            error=str(e),
            error_code="exception"
        )


# Register tool
TOOL_REGISTRY.register("inspect_artifact_tool", inspect_artifact_tool)
