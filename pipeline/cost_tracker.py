"""
Cost tracker for non-agent workflow.

Tracks API usage and calculates costs based on real pricing.
"""

from dataclasses import dataclass, field
from typing import Dict, List
from datetime import datetime


@dataclass
class CostItem:
    """Single cost item."""
    service: str
    operation: str
    quantity: float
    unit_cost: float
    total_cost: float
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict = field(default_factory=dict)


class CostTracker:
    """Tracks costs for pipeline operations."""
    
    # Real API pricing (as of October 16, 2025)
    PRICING = {
        "kling": 0.05,  # $0.05 per second (Replicate)
        "seedream": 0.03,  # $0.03 per image (Replicate)
        "elevenlabs": 0.00022,  # $0.00022 per character (Creator plan)
        "sync_sdk": 0.05,  # $0.05 per second (lipsync-2 standard)
        "sync_sdk_pro": 0.08325,  # $0.08325 per second (lipsync-2-pro)
        "gemini_pro_input": 1.25 / 1_000_000,  # $1.25 per 1M tokens
        "gemini_pro_output": 10.00 / 1_000_000,  # $10.00 per 1M tokens
        "gemini_flash_input": 0.30 / 1_000_000,  # $0.30 per 1M tokens
        "gemini_flash_output": 2.50 / 1_000_000,  # $2.50 per 1M tokens
    }
    
    # Fixed costs
    SYNC_SDK_SUBSCRIPTION = 5.00  # $5/month
    ELEVENLABS_SUBSCRIPTION = 5.00  # $5/month (Creator plan)
    
    def __init__(self):
        self.items: List[CostItem] = []
        self.totals_by_service: Dict[str, float] = {}
    
    def add_kling_video(self, duration: float = 5.0, metadata: Dict = None):
        """Track Kling video generation cost."""
        cost = duration * self.PRICING["kling"]
        self._add_item("Kling AI", f"Video generation ({duration}s)", 
                      duration, self.PRICING["kling"], cost, metadata or {})
    
    def add_seedream_image(self, count: int = 1, metadata: Dict = None):
        """Track SeedDream image generation cost."""
        cost = count * self.PRICING["seedream"]
        self._add_item("SeedDream", f"Image generation ({count}x)", 
                      count, self.PRICING["seedream"], cost, metadata or {})
    
    def add_elevenlabs_tts(self, text_length: int = 0, metadata: Dict = None):
        """Track ElevenLabs TTS cost (character-based pricing)."""
        cost = text_length * self.PRICING["elevenlabs"]
        self._add_item("ElevenLabs", f"Text-to-Speech ({text_length} chars)", 
                      text_length, self.PRICING["elevenlabs"], cost, metadata or {})
    
    def add_sync_sdk(self, duration: float = 5.0, pro: bool = False, metadata: Dict = None):
        """Track Sync SDK lip-sync cost."""
        pricing_key = "sync_sdk_pro" if pro else "sync_sdk"
        model = "lipsync-2-pro" if pro else "lipsync-2"
        cost = duration * self.PRICING[pricing_key]
        self._add_item("Sync SDK", f"Lip-sync {model} ({duration}s)", 
                      duration, self.PRICING[pricing_key], cost, metadata or {})
    
    def add_gemini_tokens(self, model: str, input_tokens: int, output_tokens: int, metadata: Dict = None):
        """Track Gemini API token usage cost."""
        model_lower = model.lower()
        if "pro" in model_lower:
            input_cost = input_tokens * self.PRICING["gemini_pro_input"]
            output_cost = output_tokens * self.PRICING["gemini_pro_output"]
        else:  # flash
            input_cost = input_tokens * self.PRICING["gemini_flash_input"]
            output_cost = output_tokens * self.PRICING["gemini_flash_output"]
        
        total = input_cost + output_cost
        self._add_item(f"Gemini {model}", 
                      f"{input_tokens} input, {output_tokens} output tokens",
                      input_tokens + output_tokens, 
                      total / (input_tokens + output_tokens) if (input_tokens + output_tokens) > 0 else 0,
                      total, metadata or {})
    
    def _add_item(self, service: str, operation: str, quantity: float, 
                  unit_cost: float, total_cost: float, metadata: Dict):
        """Internal method to add cost item."""
        item = CostItem(
            service=service,
            operation=operation,
            quantity=quantity,
            unit_cost=unit_cost,
            total_cost=total_cost,
            metadata=metadata
        )
        self.items.append(item)
        
        # Update totals
        if service not in self.totals_by_service:
            self.totals_by_service[service] = 0.0
        self.totals_by_service[service] += total_cost
    
    def get_total(self) -> float:
        """Get total cost across all services."""
        return sum(item.total_cost for item in self.items)
    
    def get_breakdown(self) -> Dict[str, float]:
        """Get cost breakdown by service."""
        return self.totals_by_service.copy()
    
    def get_summary(self) -> str:
        """Get human-readable cost summary."""
        if not self.items:
            return "No costs tracked yet."
        
        lines = ["💰 Cost Breakdown:"]
        lines.append("-" * 50)
        
        for service, cost in sorted(self.totals_by_service.items(), key=lambda x: -x[1]):
            lines.append(f"  {service:20s} ${cost:.4f}")
        
        lines.append("-" * 50)
        lines.append(f"  {'Total':20s} ${self.get_total():.4f}")
        
        # Add subscription notes
        subscriptions = []
        if "Sync SDK" in self.totals_by_service:
            subscriptions.append(f"Sync SDK: ${self.SYNC_SDK_SUBSCRIPTION:.2f}/month")
        if "ElevenLabs" in self.totals_by_service:
            subscriptions.append(f"ElevenLabs Creator: ${self.ELEVENLABS_SUBSCRIPTION:.2f}/month")
        
        if subscriptions:
            lines.append("")
            lines.append("  Monthly subscriptions:")
            for sub in subscriptions:
                lines.append(f"    - {sub}")
        
        return "\n".join(lines)
    
    def get_detailed_report(self) -> str:
        """Get detailed cost report with all items."""
        if not self.items:
            return "No costs tracked yet."
        
        lines = ["💰 Detailed Cost Report:"]
        lines.append("=" * 70)
        
        for i, item in enumerate(self.items, 1):
            lines.append(f"{i}. {item.service} - {item.operation}")
            lines.append(f"   Quantity: {item.quantity:.2f}, Unit: ${item.unit_cost:.6f}, Total: ${item.total_cost:.4f}")
            if item.metadata:
                lines.append(f"   Metadata: {item.metadata}")
            lines.append("-" * 70)
        
        lines.append("")
        lines.append(self.get_summary())
        
        return "\n".join(lines)
    
    def reset(self):
        """Reset all tracked costs."""
        self.items.clear()
        self.totals_by_service.clear()


# Global tracker instance for app.py
_tracker = None

def get_tracker() -> CostTracker:
    """Get the global cost tracker instance."""
    global _tracker
    if _tracker is None:
        _tracker = CostTracker()
    return _tracker

def reset_tracker():
    """Reset the global cost tracker."""
    global _tracker
    _tracker = CostTracker()
