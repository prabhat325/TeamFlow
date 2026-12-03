"""Runs all cases across all 4 workflows and saves results to SQLite and JSON."""

import json
from pathlib import Path
from typing import Any, Dict, List

from src.db import get_db
from src.evaluation.evaluator import score_resolution
from src.evaluation.metrics import summarize_metrics
from src.workflows import WORKFLOW_RUNNERS, run_workflow

BASE_DIR = Path(__file__).resolve().parent.parent.parent
TEST_CASES_PATH = BASE_DIR / "data" / "test_cases.json"
OUTPUT_PATH = BASE_DIR / "outputs" / "benchmark_results.json"


def run_benchmark(
    test_cases_path: Path = TEST_CASES_PATH,
    output_path: Path = OUTPUT_PATH,
) -> Dict[str, Any]:
    db = get_db()
    cases: List[Dict[str, Any]] = (
        json.loads(test_cases_path.read_text(encoding="utf-8"))
        if test_cases_path != TEST_CASES_PATH
        else db.list_cases()
    )
    results_by_mode: Dict[str, List[Dict[str, Any]]] = {m: [] for m in WORKFLOW_RUNNERS}

    for case in cases:
        for mode in WORKFLOW_RUNNERS:
            print(f"Benchmarking {case['case_id']} ({case['order_id']}) -> {mode}...")
            res = run_workflow(
                order_id=case["order_id"],
                case_description=case["case_description"],
                claim_reason=case["claim_reason"],
                workflow_type=mode,
            )
            eval_out = score_resolution(res, case)
            m = res.metrics
            results_by_mode[mode].append(
                {
                    "case_id": case["case_id"],
                    "order_id": case["order_id"],
                    "expected_action": case["expected_action"],
                    "recommended_action": res.recommended_action.value,
                    "latency_ms": m.latency_ms if m else 0.0,
                    "total_tokens": m.total_tokens if m else 0,
                    "tool_calls_count": m.tool_calls_count if m else 0,
                    "estimated_cost_usd": m.estimated_cost_usd if m else 0.0,
                    **eval_out,
                }
            )

    summary = {mode: summarize_metrics(rows) for mode, rows in results_by_mode.items()}
    payload = {"summary": summary, "details": results_by_mode}

    run_id = db.save_benchmark(summary=summary, details=results_by_mode)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved benchmark run #{run_id} to SQLite ({db.db_path}) and {output_path}")
    return payload


if __name__ == "__main__":
    run_benchmark()