"""Service layer that bridges FastAPI routes with LangGraph workflows."""

from typing import Any, Dict, List
from src.workflows import WORKFLOW_RUNNERS, run_workflow

WORKFLOW_METADATA = [
    {"id": "single", "label": "Single-Agent Baseline", "description": "1 agent with all 7 tools"},
    {"id": "sequential", "label": "Sequential Multi-Agent", "description": "Step-by-step specialist pipeline"},
    {"id": "parallel", "label": "Parallel Multi-Agent", "description": "Concurrent specialists + deterministic merge"},
    {"id": "hybrid", "label": "Hybrid Multi-Agent", "description": "Concurrent specialists + sync barrier + LLM reviewer"},
]


def get_available_workflows() -> List[Dict[str, str]]:
    return WORKFLOW_METADATA


def run_single_agent_mode(
    order_id: str,
    case_description: str,
    claim_reason: str = "general_exception",
    workflow_type: str = "hybrid",
) -> Dict[str, Any]:
    if workflow_type not in WORKFLOW_RUNNERS:
        raise ValueError(
            f"Invalid workflow_type '{workflow_type}'. Must be one of {list(WORKFLOW_RUNNERS.keys())}."
        )

    resolution = run_workflow(
        order_id=order_id,
        case_description=case_description,
        claim_reason=claim_reason,
        workflow_type=workflow_type,
    )
    return resolution.model_dump()


def run_all_agent_modes(
    order_id: str,
    case_description: str,
    claim_reason: str = "general_exception",
) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for mode in WORKFLOW_RUNNERS.keys():
        resolution = run_workflow(
            order_id=order_id,
            case_description=case_description,
            claim_reason=claim_reason,
            workflow_type=mode,
        )
        results.append(resolution.model_dump())
    return results