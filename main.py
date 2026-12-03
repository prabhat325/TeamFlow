"""CLI entrypoint to run single workflows or compare all 4 modes and save traces to SQLite."""

import argparse

from src.db import get_db
from src.workflows import WORKFLOW_RUNNERS, run_workflow


def save_trace(resolution_dict: dict) -> str:
    return get_db().save_trace(resolution_dict)


def main() -> None:
    parser = argparse.ArgumentParser(description="TeamFlow Order Exception CLI")
    parser.add_argument("--order-id", required=True, help="Order ID (e.g., ORD-1001)")
    parser.add_argument("--description", required=True, help="Customer case description")
    parser.add_argument("--reason", default="general_exception", help="Claim reason")
    parser.add_argument(
        "--mode",
        default="hybrid",
        choices=["single", "sequential", "parallel", "hybrid", "all"],
        help="Workflow mode to run (use 'all' to compare all 4)",
    )
    args = parser.parse_args()

    modes = list(WORKFLOW_RUNNERS.keys()) if args.mode == "all" else [args.mode]
    for mode in modes:
        print(f"\n--- Running [{mode.upper()}] for {args.order_id} ---")
        res = run_workflow(
            order_id=args.order_id,
            case_description=args.description,
            claim_reason=args.reason,
            workflow_type=mode,
        )
        data = res.model_dump(mode="json")
        trace_id = save_trace(data)
        m = data.get("metrics") or {}
        print(f"Action   : {data['recommended_action']} (confidence: {data['confidence']})")
        print(
            f"Latency  : {m.get('latency_ms', 0)} ms | "
            f"Tokens: {m.get('total_tokens', 0)} | "
            f"Cost: ${m.get('estimated_cost_usd', 0)}"
        )
        print(f"Summary  : {data['summary']}")
        print(f"Trace DB : {get_db().db_path} ({trace_id})")


if __name__ == "__main__":
    main()