import os

from agent.ugc.multi_hook import HookType, MultiHookGenerator
from agent.ugc.product_anchor import ProductAnchorCompositor


def test_multi_hook_planner():
    generator = MultiHookGenerator()
    hooks = generator.plan_hooks("Smart Watch", "Track your heart rate", "Fitness lovers")
    assert len(hooks) == 3
    assert any(h.hook_type == HookType.PAIN_POINT for h in hooks)
    assert any(h.hook_type == HookType.CURIOSITY for h in hooks)
    assert any(h.hook_type == HookType.SOCIAL_PROOF for h in hooks)


def test_product_anchor_composite(tmp_path):
    compositor = ProductAnchorCompositor()
    res = compositor.create_anchor_image(
        product_image=None,
        character_image=None,
        prompt="person holding smart watch",
        aspect_ratio="9:16",
        output_dir=str(tmp_path),
    )
    assert res is not None
    assert os.path.exists(res)
