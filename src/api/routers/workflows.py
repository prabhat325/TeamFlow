"""HTTP routes for workflows, cases, traces, benchmarks, single run, and 4-way comparison."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel

from src.api.services.agent_service import (
    create_case,
    get_available_workflows,
    get_benchmark_summary,
    list_cases,
    list_traces,
    run_all_agent_modes,
    run_single_agent_mode,
)

router = APIRouter(tags=["workflows"])


def require_authenticated_user(request: Request):
    user = request.session.get("user")
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in required to access this resource.",
        )
    return user


class RunRequest(BaseModel):
    order_id: str
    case_description: str
    claim_reason: str = "general_exception"
    workflow_type: str = "hybrid"
    simulate: bool = False


class CompareRequest(BaseModel):
    order_id: str
    case_description: str
    claim_reason: str = "general_exception"
    simulate: bool = False


class CreateCaseRequest(BaseModel):
    case_id: str
    order_id: str
    case_description: str
    claim_reason: str = "general_exception"
    expected_action: Optional[str] = None


@router.get("/workflows")
def list_workflows():
    return {"workflows": get_available_workflows()}


@router.get("/cases", dependencies=[Depends(require_authenticated_user)])
def get_cases():
    return {"cases": list_cases()}


@router.post("/cases", status_code=201, dependencies=[Depends(require_authenticated_user)])
def post_case(body: CreateCaseRequest):
    try:
        case = create_case(
            case_id=body.case_id,
            order_id=body.order_id,
            case_description=body.case_description,
            claim_reason=body.claim_reason,
            expected_action=body.expected_action,
        )
        return {"case": case}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/traces", dependencies=[Depends(require_authenticated_user)])
def get_traces(
    order_id: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=200),
):
    return {"traces": list_traces(order_id=order_id, limit=limit)}


@router.get("/benchmark", dependencies=[Depends(require_authenticated_user)])
def get_benchmark():
    return get_benchmark_summary()


@router.post("/run", dependencies=[Depends(require_authenticated_user)])
def run_agent(body: RunRequest):
    try:
        return run_single_agent_mode(
            order_id=body.order_id,
            case_description=body.case_description,
            claim_reason=body.claim_reason,
            workflow_type=body.workflow_type,
            simulate=body.simulate,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Agent execution failed: {exc}")


@router.post("/compare", dependencies=[Depends(require_authenticated_user)])
def compare_agents(body: CompareRequest):
    try:
        return run_all_agent_modes(
            order_id=body.order_id,
            case_description=body.case_description,
            claim_reason=body.claim_reason,
            simulate=body.simulate,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Comparison execution failed: {exc}")
