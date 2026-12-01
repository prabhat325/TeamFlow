"""Workflow 2: Sequential Multi-Agent Chain."""

import time
from langgraph.graph import END, START, StateGraph

from src.agents import (
    order_analyst_node,
    policy_checker_node,
    resolution_reviewer_node,
    shipping_analyst_node,
)
from src.schemas import OrderExceptionState, Resolution, create_initial_state


def build_sequential_workflow():
    graph = StateGraph(OrderExceptionState)
    graph.add_node("order_analyst", order_analyst_node)
    graph.add_node("shipping_analyst", shipping_analyst_node)
    graph.add_node("policy_checker", policy_checker_node)
    graph.add_node("resolution_reviewer", resolution_reviewer_node)

    graph.add_edge(START, "order_analyst")
    graph.add_edge("order_analyst", "shipping_analyst")
    graph.add_edge("shipping_analyst", "policy_checker")
    graph.add_edge("policy_checker", "resolution_reviewer")
    graph.add_edge("resolution_reviewer", END)
    return graph.compile()


def run_sequential_workflow(
    order_id: str,
    case_description: str,
    claim_reason: str = "general_exception",
) -> Resolution:
    app = build_sequential_workflow()
    initial_state = create_initial_state(
        order_id=order_id,
        case_description=case_description,
        claim_reason=claim_reason,
        workflow_type="sequential",
    )

    start = time.perf_counter()
    final_state = app.invoke(initial_state)
    wall_ms = round((time.perf_counter() - start) * 1000, 2)

    resolution = Resolution(**final_state["final_resolution"])
    if resolution.metrics:
        resolution.metrics.latency_ms = wall_ms
    return resolution