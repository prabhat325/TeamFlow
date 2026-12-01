"""Verify that the Hybrid workflow sync barrier waits for all 3 parallel branches."""

from src.schemas import AgentFinding, Resolution, ResolutionAction, create_initial_state
from src.workflows.hybrid_workflow import build_hybrid_workflow


def test_hybrid_sync_barrier_waits_for_all_specialists(monkeypatch):
    execution_order = []

    def _mock_agent(agent_name, system_prompt, user_prompt, tools, output_schema, max_steps=6):
        execution_order.append(agent_name)
        stats = {
            "agent_name": agent_name,
            "latency_ms": 5.0,
            "input_tokens": 50,
            "output_tokens": 25,
            "total_tokens": 75,
            "tool_calls_count": 1 if tools else 0,
            "estimated_cost_usd": 0.00002,
        }
        if output_schema is Resolution:
            return (
                Resolution(
                    order_id="ORD-1003",
                    workflow_type="hybrid",
                    recommended_action=ResolutionAction.ESCALATE_TO_HUMAN,
                    confidence=0.95,
                    summary="Escalate due to open chargeback.",
                    rationale="Open chargeback detected on payment record.",
                    unresolved_conditions=["Open payment chargeback."],
                ),
                [],
                stats,
            )
        return (
            AgentFinding(
                agent_name=agent_name,
                order_id="ORD-1003",
                summary=f"{agent_name} completed.",
                key_facts={},
                unresolved_conditions=(
                    ["Open payment chargeback."] if agent_name == "order_analyst" else []
                ),
            ),
            [],
            stats,
        )

    monkeypatch.setattr("src.agents.order_analyst.run_tool_agent", _mock_agent)
    monkeypatch.setattr("src.agents.shipping_analyst.run_tool_agent", _mock_agent)
    monkeypatch.setattr("src.agents.policy_checker.run_tool_agent", _mock_agent)
    monkeypatch.setattr("src.agents.resolution_reviewer.run_tool_agent", _mock_agent)

    app = build_hybrid_workflow()
    state = create_initial_state("ORD-1003", "Order delayed and disputed.", "delayed", "hybrid")
    final_state = app.invoke(state)

    # All 3 specialists must run before resolution_reviewer
    assert execution_order[-1] == "resolution_reviewer"
    assert set(execution_order[:3]) == {"order_analyst", "shipping_analyst", "policy_checker"}

    # Barrier trace must confirm all branches completed
    barrier_traces = [
        t for t in final_state["execution_trace"] if t.get("agent_name") == "sync_barrier"
    ]
    assert len(barrier_traces) == 1
    assert barrier_traces[0]["all_branches_complete"] is True