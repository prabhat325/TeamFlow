"""Specialist Agent 2: Shipping & Delivery Proof Analyst."""

from typing import Any, Dict

from src.agents.llm_utils import run_tool_agent
from src.agents.prompts import SHIPPING_ANALYST_PROMPT
from src.schemas.state import AgentFinding, OrderExceptionState
from src.tools import SHIPPING_ANALYST_TOOLS


def shipping_analyst_node(state: OrderExceptionState) -> Dict[str, Any]:
    """Check shipment tracking first, then fetch delivery proof using shipment_id."""
    order_id = state["order_id"]
    case_description = state["case_description"]
    order_context = state.get("order_analysis")

    user_prompt = (
        f"Order ID: {order_id}\n"
        f"Case Description: {case_description}\n"
        f"Known Order Analysis (may be None in parallel mode): {order_context}\n\n"
        "Call get_shipment_status(order_id). If a shipment_id is returned, "
        "call get_delivery_proof(shipment_id). Return your structured AgentFinding."
    )

    finding, tool_records, stats = run_tool_agent(
        agent_name="shipping_analyst",
        system_prompt=SHIPPING_ANALYST_PROMPT,
        user_prompt=user_prompt,
        tools=SHIPPING_ANALYST_TOOLS,
        output_schema=AgentFinding,
        max_steps=4,
    )

    finding.agent_name = "shipping_analyst"
    finding.order_id = order_id

    return {
        "shipping_analysis": finding.model_dump(),
        "tool_outputs": [r.model_dump() for r in tool_records],
        "unresolved_conditions": finding.unresolved_conditions,
        "execution_trace": [stats],
    }