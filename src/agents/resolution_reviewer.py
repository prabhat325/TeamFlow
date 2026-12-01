"""Specialist Agent 4: Final Resolution Reviewer (No tools; synthesis only)."""

import json
from typing import Any, Dict, List

from src.agents.llm_utils import estimate_cost_usd, run_tool_agent
from src.agents.prompts import RESOLUTION_REVIEWER_PROMPT
from src.schemas.resolution import Resolution, WorkflowMetrics
from src.schemas.state import OrderExceptionState
from src.schemas.tool_outputs import ToolCallRecord


def resolution_reviewer_node(state: OrderExceptionState) -> Dict[str, Any]:
    """Synthesize all upstream specialist findings into the unified Resolution."""
    order_id = state["order_id"]
    workflow_type = state.get("workflow_type", "hybrid")

    evidence_bundle = {
        "order_id": order_id,
        "claim_reason": state.get("claim_reason", "general_exception"),
        "case_description": state["case_description"],
        "order_analysis": state.get("order_analysis"),
        "shipping_analysis": state.get("shipping_analysis"),
        "policy_analysis": state.get("policy_analysis"),
        "unresolved_conditions": state.get("unresolved_conditions", []),
    }

    user_prompt = (
        "Review the specialist findings below and produce the final Resolution:\n\n"
        f"{json.dumps(evidence_bundle, indent=2, default=str)}"
    )

    resolution, _, stats = run_tool_agent(
        agent_name="resolution_reviewer",
        system_prompt=RESOLUTION_REVIEWER_PROMPT,
        user_prompt=user_prompt,
        tools=[],
        output_schema=Resolution,
        max_steps=1,
    )

    # Aggregate metrics across all upstream agents + reviewer
    prior_traces: List[Dict[str, Any]] = state.get("execution_trace", [])
    all_traces = prior_traces + [stats]

    total_in = sum(t.get("input_tokens", 0) for t in all_traces)
    total_out = sum(t.get("output_tokens", 0) for t in all_traces)
    total_tools = sum(t.get("tool_calls_count", 0) for t in all_traces)
    total_latency = round(sum(t.get("latency_ms", 0.0) for t in all_traces), 2)

    raw_tool_outputs = state.get("tool_outputs", [])
    resolution.order_id = order_id
    resolution.workflow_type = workflow_type
    resolution.supporting_tool_outputs = [
        ToolCallRecord(**r) if isinstance(r, dict) else r for r in raw_tool_outputs
    ]
    resolution.metrics = WorkflowMetrics(
        workflow_type=workflow_type,
        latency_ms=total_latency,
        input_tokens=total_in,
        output_tokens=total_out,
        total_tokens=total_in + total_out,
        tool_calls_count=total_tools,
        estimated_cost_usd=estimate_cost_usd(total_in, total_out),
    )

    return {
        "execution_trace": [stats],
        "final_resolution": resolution.model_dump(),
    }