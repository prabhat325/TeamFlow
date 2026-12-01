"""Workflow 4 (Advanced): Hybrid Fan-Out + Synchronization Barrier + LLM Reviewer."""

import time
from typing import Any, Dict, List
from langgraph.graph import END, START, StateGraph

from src.agents import (
    order_analyst_node,
    policy_checker_node,
    resolution_reviewer_node,
    shipping_analyst_node,
)
from src.schemas import OrderExceptionState, Resolution, create_initial_state


def sync_barrier_node(state: OrderExceptionState) -> Dict[str, Any]:
    """
    Synchronization barrier: verifies all three parallel branches completed
    before handing off to the Resolution Reviewer.
    """
    missing: List[str] = []
    if not state.get("order_analysis"):
        missing.append("Missing order_analyst output at synchronization barrier.")
    if not state.get("shipping_analysis"):
        missing.append("Missing shipping_analyst output at synchronization barrier.")
    if not state.get("policy_analysis"):
        missing.append("Missing policy_checker output at synchronization barrier.")

    barrier_event = {
        "agent_name": "sync_barrier",
        "latency_ms": 0.0,
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
        "tool_calls_count": 0,
        "estimated_cost_usd": 0.0,
        "all_branches_complete": len(missing) == 0,
    }
    return {
        "unresolved_conditions": missing,
        "execution_trace": [barrier_event],
    }


def build_hybrid_workflow():
    graph = StateGraph(OrderExceptionState)
    graph.add_node("order_analyst", order_analyst_node)
    graph.add_node("shipping_analyst", shipping_analyst_node)
    graph.add_node("policy_checker", policy_checker_node)
    graph.add_node("sync_barrier", sync_barrier_node)
    graph.add_node("resolution_reviewer", resolution_reviewer_node)

    # Phase 1: Parallel fan-out of independent specialists
    graph.add_edge(START, "order_analyst")
    graph.add_edge(START, "shipping_analyst")
    graph.add_edge(START, "policy_checker")

    # Phase 2: Explicit synchronization barrier waits for all 3 branches
    graph.add_edge(
        ["order_analyst", "shipping_analyst", "policy_checker"],
        "sync_barrier",
    )

    # Phase 3: Dependent final synthesis
    graph.add_edge("sync_barrier", "resolution_reviewer")
    graph.add_edge("resolution_reviewer", END)
    return graph.compile()


def run_hybrid_workflow(
    order_id: str,
    case_description: str,
    claim_reason: str = "general_exception",
) -> Resolution:
    app = build_hybrid_workflow()
    initial_state = create_initial_state(
        order_id=order_id,
        case_description=case_description,
        claim_reason=claim_reason,
        workflow_type="hybrid",
    )

    start = time.perf_counter()
    final_state = app.invoke(initial_state)
    wall_ms = round((time.perf_counter() - start) * 1000, 2)

    resolution = Resolution(**final_state["final_resolution"])
    if resolution.metrics:
        resolution.metrics.latency_ms = wall_ms
    return resolution