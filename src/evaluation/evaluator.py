"""Scores a Resolution against ground-truth expectations (0-100 scale)."""

from typing import Any, Dict
from src.schemas import Resolution


def score_resolution(resolution: Resolution, test_case: Dict[str, Any]) -> Dict[str, Any]:
    """
    Evaluate a Resolution on 4 criteria (total 100 pts):
    - Action accuracy (50 pts)
    - Order ID preservation / hand-off integrity (15 pts)
    - Tool grounding (20 pts)
    - Unresolved condition handling (15 pts)
    """
    action_match = resolution.recommended_action.value == test_case["expected_action"]
    order_preserved = resolution.order_id == test_case["order_id"]
    has_tools = len(resolution.supporting_tool_outputs) > 0

    must_flag = bool(test_case.get("must_flag_unresolved", False))
    has_unresolved = len(resolution.unresolved_conditions) > 0
    unresolved_ok = has_unresolved if must_flag else True

    score = 0
    score += 50 if action_match else 0
    score += 15 if order_preserved else 0
    score += 20 if has_tools else 0
    score += 15 if unresolved_ok else 0

    return {
        "score": score,
        "action_match": action_match,
        "order_preserved": order_preserved,
        "has_tools": has_tools,
        "unresolved_ok": unresolved_ok,
    }