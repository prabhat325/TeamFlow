"""Unit tests for shared state, hand-off, and resolution schemas."""

import pytest
from pydantic import ValidationError

from src.schemas import (
    AgentFinding,
    Resolution,
    ResolutionAction,
    ToolCallRecord,
    WorkflowMetrics,
    create_initial_state,
)


def test_create_initial_state_preserves_order_id():
    state = create_initial_state(
        order_id="ORD-1001",
        case_description="Headphones box arrived crushed.",
        claim_reason="damaged",
        workflow_type="hybrid",
    )
    assert state["order_id"] == "ORD-1001"
    assert state["workflow_type"] == "hybrid"
    assert state["tool_outputs"] == []
    assert state["unresolved_conditions"] == []


def test_resolution_schema_valid():
    res = Resolution(
        order_id="ORD-1001",
        workflow_type="hybrid",
        recommended_action=ResolutionAction.APPROVE_REPLACEMENT,
        confidence=0.92,
        summary="Approve free replacement for damaged headphones.",
        rationale="Carrier photo confirms box damage and SKU is in stock.",
        supporting_tool_outputs=[
            ToolCallRecord(
                tool_name="get_delivery_proof",
                agent_name="shipping_analyst",
                arguments={"shipment_id": "SHP-7001"},
                output={"damage_noted": True},
            )
        ],
        unresolved_conditions=[],
        metrics=WorkflowMetrics(
            workflow_type="hybrid",
            latency_ms=1240.5,
            input_tokens=800,
            output_tokens=250,
            total_tokens=1050,
            tool_calls_count=5,
            estimated_cost_usd=0.00027,
        ),
    )
    assert res.order_id == "ORD-1001"
    assert res.recommended_action == ResolutionAction.APPROVE_REPLACEMENT


def test_resolution_rejects_invalid_confidence():
    with pytest.raises(ValidationError):
        Resolution(
            order_id="ORD-1001",
            workflow_type="single",
            recommended_action=ResolutionAction.DENY_REQUEST,
            confidence=1.5,
            summary="Invalid confidence test",
            rationale="Should fail validation",
        )


def test_agent_finding_handoff_model():
    finding = AgentFinding(
        agent_name="order_analyst",
        order_id="ORD-1003",
        summary="Open chargeback detected on payment PAY-9003.",
        key_facts={"chargeback_open": True, "amount": 299.0},
        unresolved_conditions=["Chargeback must be resolved before refund."],
    )
    assert finding.order_id == "ORD-1003"
    assert len(finding.unresolved_conditions) == 1