"""
Tools Registry - Central dispatch for all agent tools.

Each tool is a standardized wrapper that:
1. Accepts structured inputs
2. Calls external services or existing pipeline code
3. Returns ToolResult with success, paths, metadata, and cost
"""

from typing import Dict, Callable, Any, Optional
import os

from ..models import ToolResult, ArtifactType
from ..capabilities import CAPABILITY_REGISTRY, ModelName


class ToolRegistry:
    """Central registry for all tools the agent can use."""
    
    def __init__(self):
        self.tools: Dict[str, Callable] = {}
        self.capability_registry = CAPABILITY_REGISTRY
    
    def register(self, name: str, func: Callable):
        """Register a tool function."""
        self.tools[name] = func
        print(f"Registered tool: {name}")
    
    def call(self, tool_name: str, **kwargs) -> ToolResult:
        """
        Call a tool by name with parameters.
        
        Args:
            tool_name: Name of the tool
            **kwargs: Tool-specific parameters
        
        Returns:
            ToolResult with success, paths, metadata
        """
        if tool_name not in self.tools:
            return ToolResult(
                tool_name=tool_name,
                success=False,
                error=f"Tool '{tool_name}' not found in registry",
                error_code="tool_not_found"
            )
        
        try:
            # Get cost estimate before calling
            model = self._get_model_for_tool(tool_name)
            cost = self.capability_registry.estimate_cost(model) if model else 0.0
            
            # Call the tool
            result = self.tools[tool_name](**kwargs)
            
            # Add cost to result if not already set
            if result.cost_estimate == 0.0:
                result.cost_estimate = cost
            
            return result
        
        except Exception as e:
            return ToolResult(
                tool_name=tool_name,
                success=False,
                error=str(e),
                error_code="tool_execution_error"
            )
    
    def _get_model_for_tool(self, tool_name: str) -> Optional[ModelName]:
        """Map tool name to model for cost estimation."""
        mapping = {
            "tts_tool": ModelName.ELEVENLABS,
            "image_gen_tool": ModelName.SEEDREAM,
            "video_from_image_tool": ModelName.KLING,
            "lip_sync_tool": ModelName.SYNC,
            "plan_tool": ModelName.GEMINI_PRO,
            "adjust_text_tool": ModelName.GEMINI_FLASH
        }
        return mapping.get(tool_name)
    
    def list_tools(self) -> list[str]:
        """List all registered tools."""
        return list(self.tools.keys())
    
    def get_tool_info(self, tool_name: str) -> Optional[Dict[str, Any]]:
        """Get information about a tool."""
        if tool_name not in self.tools:
            return None
        
        model = self._get_model_for_tool(tool_name)
        capability = self.capability_registry.get_capability(model) if model else None
        
        return {
            "name": tool_name,
            "model": model.value if model else None,
            "cost_per_call": capability.cost_per_call if capability else 0.0,
            "avg_latency_sec": capability.avg_latency_sec if capability else 0.0
        }


# Global singleton
TOOL_REGISTRY = ToolRegistry()
