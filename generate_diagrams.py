"""Auto-generate Mermaid (.mmd) and optional PNG diagrams from compiled LangGraph workflows."""

from pathlib import Path

from src.workflows import (
    build_hybrid_workflow,
    build_parallel_workflow,
    build_sequential_workflow,
    build_single_workflow,
)

DIAGRAMS_DIR = Path(__file__).resolve().parent / "docs" / "diagrams"


def export_langgraph_diagrams(save_png: bool = False) -> None:
    DIAGRAMS_DIR.mkdir(parents=True, exist_ok=True)

    builders = {
        "single_workflow": build_single_workflow,
        "sequential_workflow": build_sequential_workflow,
        "parallel_workflow": build_parallel_workflow,
        "hybrid_workflow": build_hybrid_workflow,
    }

    for name, builder in builders.items():
        app = builder()
        graph = app.get_graph()

        # 1. Export Mermaid (.mmd) directly from the compiled LangGraph
        mermaid_code = graph.draw_mermaid()
        mmd_path = DIAGRAMS_DIR / f"{name}.mmd"
        mmd_path.write_text(mermaid_code, encoding="utf-8")
        print(f"Saved: {mmd_path}")

        # 2. Optional: Export PNG via Mermaid.ink API (requires internet)
        if save_png:
            try:
                png_bytes = graph.draw_mermaid_png()
                png_path = DIAGRAMS_DIR / f"{name}.png"
                png_path.write_bytes(png_bytes)
                print(f"Saved: {png_path}")
            except Exception as exc:
                print(f"Skipped PNG for {name}: {exc}")


if __name__ == "__main__":
    # Set save_png=True if you also want .png images generated automatically
    export_langgraph_diagrams(save_png=True)