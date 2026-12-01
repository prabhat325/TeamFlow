"""Specialist Agent 3: Return Policy, Eligibility & Inventory Checker."""

from typing import Any, Dict

from src.agents.llm_utils import run_tool_agent
from src.agents.prompts import POLICY_CHECKER_PROMPT
from src.schemas.state import AgentFinding, OrderExceptionState
from src.tools import POLICY_CHECKER_TOOLS


def policy_checker_node(state: OrderExceptionState) -> Dict[str, Any]:
    """Evaluate eligibility rules, category return policy, and replacement stock."""
    order_id = state["order_id"]
    case_description = state["case_description"]
    claim_reason = state.get("claim_reason", "general_exception")
    order_context = state.get("order_analysis")

    user_prompt = (
        f"Order ID: {order_id}\n"
        f"Claim Reason: {claim_reason}\n"
        f"Case Description: {case_description}\n"
        f"Known Order Analysis (may be None in parallel mode): {order_context}\n\n"
        "Call check_eligibility_rules(order_id, reason), and also check return policy "
        "and replacement inventory if category/SKU are known. Return your AgentFinding."
    )

    finding, tool_records, stats = run_tool_agent(
        agent_name="policy_checker",
        system_prompt=POLICY_CHECKER_PROMPT,
        user_prompt=user_prompt,
        tools=POLICY_CHECKER_TOOLS,
        output_schema=AgentFinding,
        max_steps=5,
    )

    finding.agent_name = "policy_checker"
    finding.order_id = order_id

    return {
        "policy_analysis": finding.model_dump(),
        "tool_outputs": [r.model_dump() for r in tool_records],
        "unresolved_conditions": finding.unresolved_conditions,
        "execution_trace": [stats],
    }