"""Aggregation helpers for latency, token usage, tool calls, and cost."""

from typing import Any, Dict, List


def summarize_metrics(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute averages across a list of benchmark run records for one workflow."""
    if not records:
        return {
            "runs": 0,
            "avg_latency_ms": 0.0,
            "avg_total_tokens": 0.0,
            "avg_tool_calls": 0.0,
            "total_cost_usd": 0.0,
            "avg_score": 0.0,
        }

    n = len(records)
    return {
        "runs": n,
        "avg_latency_ms": round(sum(r["latency_ms"] for r in records) / n, 2),
        "avg_total_tokens": round(sum(r["total_tokens"] for r in records) / n, 1),
        "avg_tool_calls": round(sum(r["tool_calls_count"] for r in records) / n, 2),
        "total_cost_usd": round(sum(r["estimated_cost_usd"] for r in records), 6),
        "avg_score": round(sum(r["score"] for r in records) / n, 2),
    }