"""Offline unit tests for all 4 workflows using mocked LLM agent outputs."""

import pytest

from src.schemas import (
    AgentFinding,
    Resolution,
    ResolutionAction,
    ToolCallRecord,
)
import src.workflows as wf_pkg


def _fake_run_tool_agent(agent_name, system_prompt, user_prompt, tools, output_schema, max_steps=6):
    stats = {
        "agent_name": agent_name,
        "latency_ms": 12.5,
        "input_tokens": 100,
        "output_tokens": 50,
        "total_tokens": 150,
        "tool_calls_count": 1 if tools else 0,
        "estimated_cost_usd": 0.000045,
    }
    record = ToolCallRecord(
        tool_name=tools[0].__name__ if tools else "none",
        agent_name=agent_name,
        arguments={"order_id": "ORD-1001"},
        output={"found": True},
    )

    if output_schema is Resolution:
        res = Resolution(
            order_id="ORD-1001",
            workflow_type="hybrid",
            recommended_action=ResolutionAction.APPROVE_REPLACEMENT,
            confidence=0.91,
            summary=f"{agent_name} recommends replacement.",
            rationale="Damaged box confirmed and replacement SKU in stock.",
            unresolved_conditions=[],
            customer_response_draft="We have approved a free replacement for ORD-1001.",
        )
        return res, ([record] if tools else []), stats

    finding = AgentFinding(
        agent_name=agent_name,
        order_id="ORD-1001",
        summary=f"{agent_name} verified ORD-1001.",
        key_facts={"eligible_for_refund": True, "eligible_for_replacement": True},
        unresolved_conditions=[],
    )
    return finding, [record], stats


@pytest.mark.parametrize("mode", ["single", "sequential", "parallel", "hybrid"])
def test_all_four_workflows_return_valid_resolution(monkeypatch, mode):
    monkeypatch.setattr("src.agents.single_agent.run_tool_agent", _fake_run_tool_agent)
    monkeypatch.setattr("src.agents.order_analyst.run_tool_agent", _fake_run_tool_agent)
    monkeypatch.setattr("src.agents.shipping_analyst.run_tool_agent", _fake_run_tool_agent)
    monkeypatch.setattr("src.agents.policy_checker.run_tool_agent", _fake_run_tool_agent)
    monkeypatch.setattr("src.agents.resolution_reviewer.run_tool_agent", _fake_run_tool_agent)

    result = wf_pkg.run_workflow(
        order_id="ORD-1001",
        case_description="Headphones arrived damaged.",
        claim_reason="damaged",
        workflow_type=mode,
    )

    assert isinstance(result, Resolution)
    assert result.order_id == "ORD-1001"
    assert result.workflow_type == mode
    assert result.recommended_action == ResolutionAction.APPROVE_REPLACEMENT
    assert result.metrics is not None
    assert result.metrics.total_tokens > 0
    assert result.metrics.latency_ms >= 0.0


def test_invalid_workflow_type_raises():
    with pytest.raises(ValueError):
        wf_pkg.run_workflow("ORD-1001", "Test", workflow_type="unknown_mode")