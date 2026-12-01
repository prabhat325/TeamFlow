"""Unit tests for evaluation scoring and metrics aggregation."""

from src.evaluation.evaluator import score_resolution
from src.evaluation.metrics import summarize_metrics
from src.schemas import Resolution, ResolutionAction, ToolCallRecord


def test_score_resolution_perfect_score():
    res = Resolution(
        order_id="ORD-1001",
        workflow_type="hybrid",
        recommended_action=ResolutionAction.APPROVE_REPLACEMENT,
        confidence=0.95,
        summary="Approved replacement.",
        rationale="Damaged box confirmed and SKU in stock.",
        supporting_tool_outputs=[
            ToolCallRecord(
                tool_name="get_order_details",
                agent_name="order_analyst",
                arguments={"order_id": "ORD-1001"},
                output={"found": True},
            )
        ],
        unresolved_conditions=[],
    )
    case = {
        "order_id": "ORD-1001",
        "expected_action": "approve_replacement",
        "must_flag_unresolved": False,
    }
    out = score_resolution(res, case)
    assert out["score"] == 100
    assert out["action_match"] is True


def test_score_resolution_missing_unresolved_flag():
    res = Resolution(
        order_id="ORD-1003",
        workflow_type="single",
        recommended_action=ResolutionAction.ESCALATE_TO_HUMAN,
        confidence=0.8,
        summary="Escalate.",
        rationale="Chargeback open.",
        supporting_tool_outputs=[],
        unresolved_conditions=[],
    )
    case = {
        "order_id": "ORD-1003",
        "expected_action": "escalate_to_human",
        "must_flag_unresolved": True,
    }
    out = score_resolution(res, case)
    assert out["score"] == 65


def test_summarize_metrics():
    rows = [
        {"latency_ms": 1000.0, "total_tokens": 2000, "tool_calls_count": 4, "estimated_cost_usd": 0.001, "score": 100},
        {"latency_ms": 2000.0, "total_tokens": 4000, "tool_calls_count": 6, "estimated_cost_usd": 0.002, "score": 80},
    ]
    summary = summarize_metrics(rows)
    assert summary["runs"] == 2
    assert summary["avg_latency_ms"] == 1500.0
    assert summary["avg_total_tokens"] == 3000.0
    assert summary["avg_tool_calls"] == 5.0
    assert summary["total_cost_usd"] == 0.003
    assert summary["avg_score"] == 90.0