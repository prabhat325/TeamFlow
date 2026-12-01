"""Specialist Agent 1: Order & Payment Analyst."""

from typing import Any, Dict

from src.agents.llm_utils import run_tool_agent
from src.agents.prompts import ORDER_ANALYST_PROMPT
from src.schemas.state import AgentFinding, OrderExceptionState
from src.tools import ORDER_ANALYST_TOOLS


def order_analyst_node(state: OrderExceptionState) -> Dict[str, Any]:
    """Verify order metadata, line items, payment status, and chargebacks."""
    order_id = state["order_id"]
    case_description = state["case_description"]

    user_prompt = (
        f"Order ID: {order_id}\n"
        f"Case Description: {case_description}\n\n"
        "Retrieve order details and payment records, then return your structured AgentFinding."
    )

    finding, tool_records, stats = run_tool_agent(
        agent_name="order_analyst",
        system_prompt=ORDER_ANALYST_PROMPT,
        user_prompt=user_prompt,
        tools=ORDER_ANALYST_TOOLS,
        output_schema=AgentFinding,
        max_steps=4,
    )

    finding.agent_name = "order_analyst"
    finding.order_id = order_id

    return {
        "order_analysis": finding.model_dump(),
        "tool_outputs": [r.model_dump() for r in tool_records],
        "unresolved_conditions": finding.unresolved_conditions,
        "execution_trace": [stats],
    }