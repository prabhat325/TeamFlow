"""HTTP routes for listing workflows, running 1 agent mode, and comparing all 4 modes."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.api.services.agent_service import (
    get_available_workflows,
    run_all_agent_modes,
    run_single_agent_mode,
)

router = APIRouter(tags=["workflows"])


class RunRequest(BaseModel):
    order_id: str
    case_description: str
    claim_reason: str = "general_exception"
    workflow_type: str = "hybrid"


class CompareRequest(BaseModel):
    order_id: str
    case_description: str
    claim_reason: str = "general_exception"


@router.get("/workflows")
def list_workflows():
    return {"workflows": get_available_workflows()}


@router.post("/run")
def run_agent(body: RunRequest):
    try:
        return run_single_agent_mode(
            order_id=body.order_id,
            case_description=body.case_description,
            claim_reason=body.claim_reason,
            workflow_type=body.workflow_type,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Agent execution failed: {exc}")


@router.post("/compare")
def compare_agents(body: CompareRequest):
    try:
        results = run_all_agent_modes(
            order_id=body.order_id,
            case_description=body.case_description,
            claim_reason=body.claim_reason,
        )
        return {"order_id": body.order_id, "results": results}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Comparison execution failed: {exc}")