"""Unified workflow registry and dispatcher for FastAPI, CLI, and benchmarks."""

from typing import Callable, Dict

from src.schemas import Resolution
from src.workflows.single_workflow import build_single_workflow, run_single_workflow
from src.workflows.sequential_workflow import build_sequential_workflow, run_sequential_workflow
from src.workflows.parallel_workflow import build_parallel_workflow, run_parallel_workflow
from src.workflows.hybrid_workflow import build_hybrid_workflow, run_hybrid_workflow

WORKFLOW_RUNNERS: Dict[str, Callable[..., Resolution]] = {
    "single": run_single_workflow,
    "sequential": run_sequential_workflow,
    "parallel": run_parallel_workflow,
    "hybrid": run_hybrid_workflow,
}


def run_workflow(
    order_id: str,
    case_description: str,
    claim_reason: str = "general_exception",
    workflow_type: str = "hybrid",
) -> Resolution:
    """Run any supported workflow mode and return a unified Resolution."""
    key = workflow_type.strip().lower()
    runner = WORKFLOW_RUNNERS.get(key)
    if runner is None:
        raise ValueError(
            f"Unsupported workflow_type '{workflow_type}'. "
            f"Choose from: {list(WORKFLOW_RUNNERS.keys())}"
        )
    return runner(
        order_id=order_id,
        case_description=case_description,
        claim_reason=claim_reason,
    )


__all__ = [
    "build_single_workflow",
    "run_single_workflow",
    "build_sequential_workflow",
    "run_sequential_workflow",
    "build_parallel_workflow",
    "run_parallel_workflow",
    "build_hybrid_workflow",
    "run_hybrid_workflow",
    "WORKFLOW_RUNNERS",
    "run_workflow",
]