"""Workflow 3: Parallel Multi-Agent Fan-Out with Deterministic Merge."""

import time
from typing import Any, Dict, List
from langgraph.graph import END, START, StateGraph

from src.agents import (
    order_analyst_node,
    policy_checker_node,
    shipping_analyst_node,
)
from src.agents.llm_utils import estimate_cost_usd
from src.schemas import (
    OrderExceptionState,
    Resolution,
    ResolutionAction,
    ToolCallRecord,
    WorkflowMetrics,
    create_initial_state,
)


def merge_parallel_node(state: OrderExceptionState) -> Dict[str, Any]:
    """Deterministically combine parallel specialist findings without an extra LLM call."""
    order_id = state["order_id"]
    order_info = state.get("order_analysis") or {}
    shipping_info = state.get("shipping_analysis") or {}
    policy_info = state.get("policy_analysis") or {}
    unresolved = list(dict.fromkeys(state.get("unresolved_conditions", [])))

    # Determine action from deterministic signals in tool outputs / unresolved flags
    raw_tools = state.get("tool_outputs", [])
    unresolved_text = " ".join(unresolved).lower()
    policy_facts = policy_info.get("key_facts", {})
    eligible_refund = policy_facts.get("eligible_for_refund")
    eligible_replacement = policy_facts.get("eligible_for_replacement")

    # Fallback to raw tool outputs if LLM did not populate key_facts explicitly
    chargeback_from_tools = False
    for record in raw_tools:
        if not isinstance(record, dict):
            continue
        out = record.get("output") or {}
        tname = record.get("tool_name")
        if tname == "get_payment_record" and out.get("chargeback_open"):
            chargeback_from_tools = True
        if tname == "check_eligibility_rules":
            if eligible_refund is None:
                eligible_refund = out.get("eligible_for_refund")
            if eligible_replacement is None:
                eligible_replacement = out.get("eligible_for_replacement")
            for blocker in out.get("blocking_conditions") or []:
                if blocker not in unresolved:
                    unresolved.append(blocker)
                    unresolved_text = " ".join(unresolved).lower()

    if chargeback_from_tools or "chargeback" in unresolved_text or "dispute" in unresolved_text:
        action = ResolutionAction.ESCALATE_TO_HUMAN
    elif eligible_replacement is True:
        action = ResolutionAction.APPROVE_REPLACEMENT
    elif eligible_refund is True:
        action = ResolutionAction.APPROVE_FULL_REFUND
    elif eligible_refund is False:
        action = ResolutionAction.DENY_REQUEST
    elif unresolved:
        action = ResolutionAction.ESCALATE_TO_HUMAN
    else:
        action = ResolutionAction.REQUEST_MORE_INFO

    summary = (
        f"Parallel merge for {order_id}: "
        f"{order_info.get('summary', 'No order summary')} | "
        f"{shipping_info.get('summary', 'No shipping summary')} | "
        f"{policy_info.get('summary', 'No policy summary')}"
    )

    traces: List[Dict[str, Any]] = state.get("execution_trace", [])
    total_in = sum(t.get("input_tokens", 0) for t in traces)
    total_out = sum(t.get("output_tokens", 0) for t in traces)
    total_tools = sum(t.get("tool_calls_count", 0) for t in traces)

    resolution = Resolution(
        order_id=order_id,
        workflow_type="parallel",
        recommended_action=action,
        confidence=0.75 if not unresolved else 0.65,
        summary=summary,
        rationale="Synthesized deterministically from concurrent specialist outputs.",
        supporting_tool_outputs=[
            ToolCallRecord(**r) if isinstance(r, dict) else r for r in raw_tools
        ],
        unresolved_conditions=unresolved,
        customer_response_draft=(
            f"Thank you for contacting support regarding order {order_id}. "
            f"Our team has reviewed your case and the recommended next step is: "
            f"{action.value.replace('_', ' ')}."
        ),
        metrics=WorkflowMetrics(
            workflow_type="parallel",
            latency_ms=0.0,
            input_tokens=total_in,
            output_tokens=total_out,
            total_tokens=total_in + total_out,
            tool_calls_count=total_tools,
            estimated_cost_usd=estimate_cost_usd(total_in, total_out),
        ),
    )
    return {"final_resolution": resolution.model_dump()}


def build_parallel_workflow():
    graph = StateGraph(OrderExceptionState)
    graph.add_node("order_analyst", order_analyst_node)
    graph.add_node("shipping_analyst", shipping_analyst_node)
    graph.add_node("policy_checker", policy_checker_node)
    graph.add_node("merge_parallel", merge_parallel_node)

    # Fan-out concurrently from START
    graph.add_edge(START, "order_analyst")
    graph.add_edge(START, "shipping_analyst")
    graph.add_edge(START, "policy_checker")

    # Converge into deterministic merge
    graph.add_edge(["order_analyst", "shipping_analyst", "policy_checker"], "merge_parallel")
    graph.add_edge("merge_parallel", END)
    return graph.compile()


def run_parallel_workflow(
    order_id: str,
    case_description: str,
    claim_reason: str = "general_exception",
) -> Resolution:
    app = build_parallel_workflow()
    initial_state = create_initial_state(
        order_id=order_id,
        case_description=case_description,
        claim_reason=claim_reason,
        workflow_type="parallel",
    )

    start = time.perf_counter()
    final_state = app.invoke(initial_state)
    wall_ms = round((time.perf_counter() - start) * 1000, 2)

    resolution = Resolution(**final_state["final_resolution"])
    if resolution.metrics:
        resolution.metrics.latency_ms = wall_ms
    return resolution