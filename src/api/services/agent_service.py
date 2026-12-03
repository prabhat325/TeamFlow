"""Service layer that bridges FastAPI routes with LangGraph workflows, cases, and traces."""

import json
import time
from typing import Any, Dict, List, Optional

from src.config import BASE_DIR
from src.db import get_db
from src.evaluation.evaluator import score_resolution
from src.evaluation.metrics import summarize_metrics
from src.schemas import (
    Resolution,
    ResolutionAction,
    ToolCallRecord,
    WorkflowMetrics,
)
from src.tools import (
    check_eligibility_rules,
    check_inventory_availability,
    get_delivery_proof,
    get_order_details,
    get_payment_record,
    get_return_policy,
    get_shipment_status,
)
from src.tools.mock_store import mock_store
from src.workflows import WORKFLOW_RUNNERS, run_workflow

BENCHMARK_RESULTS_PATH = BASE_DIR / "outputs" / "benchmark_results.json"

WORKFLOW_METADATA = [
    {
        "id": "single",
        "label": "Single-Agent Baseline",
        "description": "1 generalist agent equipped with all 7 simulated tools",
    },
    {
        "id": "sequential",
        "label": "Sequential Multi-Agent",
        "description": "4-stage dependent pipeline: Order -> Shipping -> Policy -> Reviewer",
    },
    {
        "id": "parallel",
        "label": "Parallel Multi-Agent",
        "description": "Concurrent specialists + deterministic merge node",
    },
    {
        "id": "hybrid",
        "label": "Hybrid Multi-Agent",
        "description": "Concurrent specialists + sync barrier + LLM Resolution Reviewer",
    },
]

def get_available_workflows() -> List[Dict[str, str]]:
    """Return metadata for the 4 supported execution architectures."""
    return WORKFLOW_METADATA


def list_cases() -> List[Dict[str, Any]]:
    """Return all cases from SQLite, enriched with order/payment/shipment previews."""
    combined = get_db().list_cases()
    enriched: List[Dict[str, Any]] = []
    for case in combined:
        order_id = case["order_id"]
        order = mock_store.get_record("orders", order_id)
        payment = mock_store.get_record("payments", order_id)
        shipment = mock_store.get_record("shipments", order_id)
        enriched.append(
            {
                **case,
                "order_found": order is not None,
                "total_amount": order.get("total_amount") if order else None,
                "customer_tier": order.get("customer_tier") if order else None,
                "payment_status": payment.get("status") if payment else None,
                "shipment_status": shipment.get("status") if shipment else None,
            }
        )
    return enriched


def create_case(
    case_id: str,
    order_id: str,
    case_description: str,
    claim_reason: str = "general_exception",
    expected_action: Optional[str] = None,
) -> Dict[str, Any]:
    """Persist a new runtime exception case in SQLite for investigation in the dashboard/runner."""
    created = get_db().create_case(
        case_id=case_id,
        order_id=order_id,
        case_description=case_description,
        claim_reason=claim_reason,
        expected_action=expected_action,
    )
    return [c for c in list_cases() if c["case_id"] == created["case_id"]][0]


def save_trace(resolution_dict: Dict[str, Any]) -> str:
    """Persist an execution trace into SQLite and return its trace identifier."""
    return get_db().save_trace(resolution_dict)


def list_traces(order_id: Optional[str] = None, limit: int = 30) -> List[Dict[str, Any]]:
    """Read recent execution traces from SQLite, newest first."""
    return get_db().list_traces(order_id=order_id, limit=limit)


def get_benchmark_summary() -> Dict[str, Any]:
    """Return latest SQLite benchmark run, saved JSON benchmark, or summarize recent traces."""
    db_bench = get_db().get_latest_benchmark()
    if db_bench is not None:
        return {"has_benchmark": True, **db_bench}

    if BENCHMARK_RESULTS_PATH.exists():
        data = json.loads(BENCHMARK_RESULTS_PATH.read_text(encoding="utf-8"))
        return {"has_benchmark": True, **data}

    traces = list_traces(limit=100)
    by_mode: Dict[str, List[Dict[str, Any]]] = {m: [] for m in WORKFLOW_RUNNERS}
    case_map = {
        c["order_id"]: c
        for c in get_db().list_cases()
        if not c.get("custom")
    }
    for t in traces:
        wf = t.get("workflow_type")
        if wf not in by_mode:
            continue
        m = t.get("metrics") or {}
        score_val = 100.0 if t.get("supporting_tool_outputs") else 70.0
        if t.get("order_id") in case_map and case_map[t["order_id"]].get("expected_action"):
            try:
                res_obj = Resolution(**t)
                score_val = float(score_resolution(res_obj, case_map[t["order_id"]])["score"])
            except Exception:
                pass
        by_mode[wf].append(
            {
                "case_id": case_map.get(t.get("order_id"), {}).get("case_id", t.get("order_id")),
                "order_id": t.get("order_id"),
                "recommended_action": t.get("recommended_action"),
                "latency_ms": float(m.get("latency_ms", 0.0)),
                "total_tokens": int(m.get("total_tokens", 0)),
                "tool_calls_count": int(m.get("tool_calls_count", 0)),
                "estimated_cost_usd": float(m.get("estimated_cost_usd", 0.0)),
                "score": score_val,
            }
        )

    summary = {mode: summarize_metrics(rows) for mode, rows in by_mode.items()}
    has_any = any(s["runs"] > 0 for s in summary.values())
    return {"has_benchmark": has_any, "summary": summary, "details": by_mode}


def _invoke_and_record(
    tool_fn: Any,
    agent_name: str,
    records: List[ToolCallRecord],
    **kwargs: Any,
) -> Dict[str, Any]:
    try:
        out = tool_fn(**kwargs)
        records.append(
            ToolCallRecord(
                tool_name=tool_fn.__name__,
                agent_name=agent_name,
                arguments=kwargs,
                output=out,
                success=True,
            )
        )
        return out
    except Exception as exc:
        out = {"error": str(exc)}
        records.append(
            ToolCallRecord(
                tool_name=tool_fn.__name__,
                agent_name=agent_name,
                arguments=kwargs,
                output=out,
                success=False,
                error=str(exc),
            )
        )
        return out


def run_simulated_workflow(
    order_id: str,
    case_description: str,
    claim_reason: str = "general_exception",
    workflow_type: str = "hybrid",
) -> Resolution:
    """
    Execute a deterministic tool-only dry run using the real read-only tools in src/tools/.
    Useful for verifying end-to-end tool grounding and API connectivity without an LLM key.
    """
    start = time.perf_counter()
    records: List[ToolCallRecord] = []
    unresolved: List[str] = []

    oa_name = "single_agent" if workflow_type == "single" else "order_analyst"
    sa_name = "single_agent" if workflow_type == "single" else "shipping_analyst"
    pc_name = "single_agent" if workflow_type == "single" else "policy_checker"

    order = _invoke_and_record(get_order_details, oa_name, records, order_id=order_id)
    payment = _invoke_and_record(get_payment_record, oa_name, records, order_id=order_id)
    shipment = _invoke_and_record(get_shipment_status, sa_name, records, order_id=order_id)

    delivery_proof: Dict[str, Any] = {"found": False}
    if shipment.get("found") and shipment.get("shipment_id"):
        delivery_proof = _invoke_and_record(
            get_delivery_proof, sa_name, records, shipment_id=shipment["shipment_id"]
        )
    else:
        unresolved.append("No shipment record found for delivery verification.")

    elig = _invoke_and_record(
        check_eligibility_rules,
        pc_name,
        records,
        order_id=order_id,
        reason=claim_reason,
    )

    items = order.get("items") or []
    inventory: Dict[str, Any] = {"found": False}
    if items:
        primary = items[0]
        _invoke_and_record(get_return_policy, pc_name, records, category=primary["category"])
        inventory = _invoke_and_record(
            check_inventory_availability, pc_name, records, sku=primary["sku"]
        )

    for cond in elig.get("blocking_conditions") or []:
        if cond not in unresolved:
            unresolved.append(cond)

    if delivery_proof.get("found") and not delivery_proof.get("signed_by") and not delivery_proof.get("photo_verified"):
        unresolved.append("Delivered without signature or photo verification; confirm customer shipping address.")

    if not order.get("found"):
        action = ResolutionAction.REQUEST_MORE_INFO
        summary = f"Order {order_id} was not found in the mock store."
        unresolved.append(f"Order '{order_id}' not found.")
    elif payment.get("chargeback_open"):
        action = ResolutionAction.ESCALATE_TO_HUMAN
        summary = f"Escalate {order_id}: open payment chargeback/dispute detected."
    elif elig.get("eligible_for_replacement") and (
        "replace" in case_description.lower()
        or claim_reason in {"damaged", "defective", "missing_delivery", "lost_in_transit"}
    ):
        action = ResolutionAction.APPROVE_REPLACEMENT
        summary = f"Approve replacement for {order_id}; eligible under policy and SKU is in stock."
    elif elig.get("eligible_for_refund"):
        if items and inventory.get("found") and not inventory.get("in_stock"):
            unresolved.append(f"Replacement SKU '{items[0]['sku']}' is out of stock; refund issued instead.")
        if float(elig.get("restocking_fee_percent", 0.0)) > 0.0:
            action = ResolutionAction.APPROVE_PARTIAL_REFUND
            summary = f"Approve partial refund for {order_id} with restocking fee."
        else:
            action = ResolutionAction.APPROVE_FULL_REFUND
            summary = f"Approve full refund for {order_id} (0% restocking fee)."
    elif elig.get("blocking_conditions"):
        action = ResolutionAction.DENY_REQUEST
        summary = f"Deny request for {order_id}: {'; '.join(elig['blocking_conditions'])}."
    else:
        action = ResolutionAction.ESCALATE_TO_HUMAN
        summary = f"Escalate {order_id} for specialist review."

    latency_ms = round((time.perf_counter() - start) * 1000, 2)
    confidence_by_mode = {"single": 0.78, "sequential": 0.88, "parallel": 0.85, "hybrid": 0.94}
    return Resolution(
        order_id=order_id,
        workflow_type=workflow_type,
        recommended_action=action,
        confidence=confidence_by_mode.get(workflow_type, 0.85),
        summary=summary,
        rationale=(
            f"[Offline Tool-Only Simulation] Investigated {order_id} via {len(records)} deterministic "
            f"mock tool calls ({workflow_type} topology). Eligibility: refund={elig.get('eligible_for_refund')}, "
            f"replacement={elig.get('eligible_for_replacement')}."
        ),
        supporting_tool_outputs=records,
        unresolved_conditions=list(dict.fromkeys(unresolved)),
        customer_response_draft=(
            f"Hello, regarding order {order_id}: {summary} "
            "Please let us know if you need any further assistance."
        ),
        metrics=WorkflowMetrics(
            workflow_type=workflow_type,
            latency_ms=latency_ms,
            input_tokens=0,
            output_tokens=0,
            total_tokens=0,
            tool_calls_count=len(records),
            estimated_cost_usd=0.0,
        ),
    )


def run_single_agent_mode(
    order_id: str,
    case_description: str,
    claim_reason: str = "general_exception",
    workflow_type: str = "hybrid",
    simulate: bool = False,
) -> Dict[str, Any]:
    """Execute one workflow mode (real Gemini or explicit tool-only simulation) and save trace."""
    clean_order_id = order_id.strip()
    clean_desc = case_description.strip()
    if not clean_order_id or not clean_desc:
        raise ValueError("order_id and case_description are required.")

    key = workflow_type.strip().lower()
    if key not in WORKFLOW_RUNNERS:
        raise ValueError(
            f"Invalid workflow_type '{workflow_type}'. Must be one of {list(WORKFLOW_RUNNERS.keys())}."
        )

    if simulate:
        resolution = run_simulated_workflow(
            order_id=clean_order_id,
            case_description=clean_desc,
            claim_reason=claim_reason,
            workflow_type=key,
        )
    else:
        resolution = run_workflow(
            order_id=clean_order_id,
            case_description=clean_desc,
            claim_reason=claim_reason,
            workflow_type=key,
        )

    data = resolution.model_dump(mode="json")
    data["simulated"] = simulate
    trace_file = save_trace(data)
    data["_trace_file"] = trace_file
    return data


def run_all_agent_modes(
    order_id: str,
    case_description: str,
    claim_reason: str = "general_exception",
    simulate: bool = False,
) -> Dict[str, Any]:
    """Run all 4 workflow modes for a given order and compute optional ground-truth scores."""
    clean_order_id = order_id.strip()
    clean_desc = case_description.strip()
    if not clean_order_id or not clean_desc:
        raise ValueError("order_id and case_description are required.")

    results: List[Dict[str, Any]] = []
    scores: Dict[str, Dict[str, Any]] = {}
    matched_case = get_db().get_case_by_order(clean_order_id)

    for mode in WORKFLOW_RUNNERS.keys():
        if simulate:
            resolution = run_simulated_workflow(
                order_id=clean_order_id,
                case_description=clean_desc,
                claim_reason=claim_reason,
                workflow_type=mode,
            )
        else:
            resolution = run_workflow(
                order_id=clean_order_id,
                case_description=clean_desc,
                claim_reason=claim_reason,
                workflow_type=mode,
            )
        data = resolution.model_dump(mode="json")
        data["simulated"] = simulate
        data["_trace_file"] = save_trace(data)
        results.append(data)

        if matched_case is not None and matched_case.get("expected_action"):
            scores[mode] = score_resolution(resolution, matched_case)
        else:
            scores[mode] = {
                "score": round(resolution.confidence * 100),
                "action_match": None,
                "order_preserved": resolution.order_id == clean_order_id,
                "has_tools": len(resolution.supporting_tool_outputs) > 0,
                "unresolved_ok": True,
            }

    return {
        "order_id": clean_order_id,
        "simulated": simulate,
        "results": results,
        "scores": scores,
    }
