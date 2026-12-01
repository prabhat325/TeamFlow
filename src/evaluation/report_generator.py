"""Generate docs/benchmark_report.md from outputs/benchmark_results.json."""

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
RESULTS_PATH = BASE_DIR / "outputs" / "benchmark_results.json"
REPORT_PATH = BASE_DIR / "docs" / "benchmark_report.md"


def generate_benchmark_report(
    results_path: Path = RESULTS_PATH,
    report_path: Path = REPORT_PATH,
) -> Path:
    if not results_path.exists():
        raise FileNotFoundError(
            f"{results_path} not found. Run `python -m src.evaluation.benchmark_runner` first."
        )

    data = json.loads(results_path.read_text(encoding="utf-8"))
    summary = data.get("summary", {})
    details = data.get("details", {})

    lines = [
        "# TeamFlow Benchmark Report",
        "",
        "## 1. Overall Workflow Comparison",
        "",
        "| Workflow | Runs | Avg Latency (ms) | Avg Tokens | Avg Tool Calls | Total Cost (USD) | Avg Score (/100) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    for mode, m in summary.items():
        lines.append(
            f"| **{mode}** | {m['runs']} | {m['avg_latency_ms']} | {m['avg_total_tokens']} "
            f"| {m['avg_tool_calls']} | ${m['total_cost_usd']:.6f} | {m['avg_score']} |"
        )

    lines.extend(["", "## 2. Per-Case Breakdown", ""])
    for mode, rows in details.items():
        lines.append(f"### {mode.upper()}")
        lines.append("")
        lines.append("| Case ID | Order ID | Expected | Predicted | Score | Latency (ms) | Tokens |")
        lines.append("| :--- | :--- | :--- | :--- | :---: | :---: | :---: |")
        for r in rows:
            lines.append(
                f"| {r['case_id']} | {r['order_id']} | `{r['expected_action']}` "
                f"| `{r['recommended_action']}` | {r['score']} | {r['latency_ms']} | {r['total_tokens']} |"
            )
        lines.append("")

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Generated benchmark report at {report_path}")
    return report_path


if __name__ == "__main__":
    generate_benchmark_report()