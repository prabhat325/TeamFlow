"""Single-Agent baseline: one LLM with access to all 7 read-only tools."""

from typing import Any, Dict

from src.agents.llm_utils import run_tool_agent
from src.agents.prompts import SINGLE_AGENT_PROMPT
from src.schemas.resolution import Resolution, WorkflowMetrics
from src.schemas.state import OrderExceptionState
from src.tools import ALL_TOOLS


def single_agent_node(state: OrderExceptionState) -> Dict[str, Any]:
    """Execute the full exception investigation in a single agent context."""
    order_id = state["order_id"]
    case_description = state["case_description"]
    claim_reason = state.get("claim_reason", "general_exception")

    user_prompt = (
        f"Order ID: {order_id}\n"
        f"Claim Reason: {claim_reason}\n"
        f"Customer Case Description: {case_description}\n\n"
        "Investigate this case using your tools and produce the final Resolution."
    )

    resolution, tool_records, stats = run_tool_agent(
        agent_name="single_agent",
        system_prompt=SINGLE_AGENT_PROMPT,
        user_prompt=user_prompt,
        tools=ALL_TOOLS,
        output_schema=Resolution,
        max_steps=8,
    )

    resolution.order_id = order_id
    resolution.workflow_type = "single"
    resolution.supporting_tool_outputs = tool_records
    resolution.metrics = WorkflowMetrics(
        workflow_type="single",
        latency_ms=stats["latency_ms"],
        input_tokens=stats["input_tokens"],
        output_tokens=stats["output_tokens"],
        total_tokens=stats["total_tokens"],
        tool_calls_count=stats["tool_calls_count"],
        estimated_cost_usd=stats["estimated_cost_usd"],
    )

    return {
        "tool_outputs": [r.model_dump() for r in tool_records],
        "unresolved_conditions": resolution.unresolved_conditions,
        "execution_trace": [stats],
        "final_resolution": resolution.model_dump(),
    }