"""Workflow 1: Single-Agent Baseline."""

import time
from langgraph.graph import END, START, StateGraph

from src.agents import single_agent_node
from src.schemas import OrderExceptionState, Resolution, create_initial_state


def build_single_workflow():
    graph = StateGraph(OrderExceptionState)
    graph.add_node("single_agent", single_agent_node)
    graph.add_edge(START, "single_agent")
    graph.add_edge("single_agent", END)
    return graph.compile()


def run_single_workflow(
    order_id: str,
    case_description: str,
    claim_reason: str = "general_exception",
) -> Resolution:
    app = build_single_workflow()
    initial_state = create_initial_state(
        order_id=order_id,
        case_description=case_description,
        claim_reason=claim_reason,
        workflow_type="single",
    )

    start = time.perf_counter()
    final_state = app.invoke(initial_state)
    wall_ms = round((time.perf_counter() - start) * 1000, 2)

    resolution = Resolution(**final_state["final_resolution"])
    if resolution.metrics:
        resolution.metrics.latency_ms = wall_ms
    return resolution