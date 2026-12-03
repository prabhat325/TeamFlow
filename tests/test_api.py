"""Integration tests for FastAPI routes, frontend serving, and agent service."""

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
import src.api.services.agent_service as agent_svc
from src.db import TeamFlowDB, set_db
from src.schemas import Resolution, ResolutionAction, ToolCallRecord, WorkflowMetrics


client = TestClient(app)


@pytest.fixture(autouse=True)
def _isolated_sqlite_db(tmp_path):
    set_db(TeamFlowDB(db_path=tmp_path / "test_api.db"))
    yield
    set_db(None)


def test_health_and_workflows():
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "sqlite"
    assert "gemini_configured" in body
    assert "model" in body

    wf_resp = client.get("/workflows")
    assert wf_resp.status_code == 200
    ids = [w["id"] for w in wf_resp.json()["workflows"]]
    assert ids == ["single", "sequential", "parallel", "hybrid"]


def test_frontend_pages_served():
    for path in [
        "/",
        "/landing.html",
        "/userdashboard.html",
        "/ticketandagentrunner.html",
        "/comparisonmetrics.html",
        "/app.js",
    ]:
        res = client.get(path)
        assert res.status_code == 200, f"Failed serving {path}"


def test_cases_list_and_create():
    res = client.get("/cases")
    assert res.status_code == 200
    cases = res.json()["cases"]
    assert len(cases) >= 5
    assert cases[0]["order_id"] == "ORD-1001"

    create_res = client.post(
        "/cases",
        json={
            "case_id": "CASE-TEST-99",
            "order_id": "ORD-1001",
            "claim_reason": "damaged",
            "case_description": "API test case creation.",
        },
    )
    assert create_res.status_code == 201
    assert create_res.json()["case"]["case_id"] == "CASE-TEST-99"

    dup_res = client.post(
        "/cases",
        json={
            "case_id": "CASE-TEST-99",
            "order_id": "ORD-1001",
            "claim_reason": "damaged",
            "case_description": "Duplicate.",
        },
    )
    assert dup_res.status_code == 400


@pytest.mark.parametrize(
    "order_id,reason,desc,expected",
    [
        ("ORD-1001", "damaged", "Headphones arrived crushed.", "approve_replacement"),
        ("ORD-1002", "changed_mind", "Returning jacket after window.", "deny_request"),
        ("ORD-1003", "delayed", "Disputed payment and delayed monitor.", "escalate_to_human"),
        ("ORD-1004", "missing_delivery", "Left without signature, request replacement.", "approve_replacement"),
        ("ORD-1005", "damaged", "Keyboard damaged, refund if out of stock.", "approve_full_refund"),
    ],
)
def test_run_simulated_mode_all_cases(order_id, reason, desc, expected):
    res = client.post(
        "/run",
        json={
            "order_id": order_id,
            "case_description": desc,
            "claim_reason": reason,
            "workflow_type": "hybrid",
            "simulate": True,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["order_id"] == order_id
    assert data["recommended_action"] == expected
    assert len(data["supporting_tool_outputs"]) >= 4
    assert data["simulated"] is True


def test_run_real_workflow_path_with_mock(monkeypatch):
    def _fake_run_workflow(order_id, case_description, claim_reason="general_exception", workflow_type="hybrid"):
        return Resolution(
            order_id=order_id,
            workflow_type=workflow_type,
            recommended_action=ResolutionAction.APPROVE_REPLACEMENT,
            confidence=0.95,
            summary="Approved via mocked LLM workflow.",
            rationale="Verified all tools.",
            supporting_tool_outputs=[
                ToolCallRecord(
                    tool_name="get_order_details",
                    agent_name="order_analyst",
                    arguments={"order_id": order_id},
                    output={"found": True},
                )
            ],
            unresolved_conditions=[],
            metrics=WorkflowMetrics(
                workflow_type=workflow_type,
                latency_ms=321.0,
                input_tokens=500,
                output_tokens=150,
                total_tokens=650,
                tool_calls_count=1,
                estimated_cost_usd=0.000165,
            ),
        )

    monkeypatch.setattr(agent_svc, "run_workflow", _fake_run_workflow)
    res = client.post(
        "/run",
        json={
            "order_id": "ORD-1001",
            "case_description": "Headphones damaged.",
            "claim_reason": "damaged",
            "workflow_type": "hybrid",
            "simulate": False,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["recommended_action"] == "approve_replacement"
    assert data["simulated"] is False

    traces_res = client.get("/traces")
    assert traces_res.status_code == 200
    traces = traces_res.json()["traces"]
    assert len(traces) == 1
    assert traces[0]["recommended_action"] == "approve_replacement"
    assert traces[0]["customer_response_draft"] == ""


def test_run_invalid_workflow_returns_400():
    res = client.post(
        "/run",
        json={
            "order_id": "ORD-1001",
            "case_description": "Test",
            "workflow_type": "invalid_mode",
            "simulate": True,
        },
    )
    assert res.status_code == 400


def test_compare_and_benchmark_endpoints(monkeypatch, tmp_path):
    monkeypatch.setattr(agent_svc, "BENCHMARK_RESULTS_PATH", tmp_path / "missing_benchmark.json")

    res = client.post(
        "/compare",
        json={
            "order_id": "ORD-1001",
            "case_description": "Box arrived crushed, requesting replacement.",
            "claim_reason": "damaged",
            "simulate": True,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["order_id"] == "ORD-1001"
    assert [r["workflow_type"] for r in body["results"]] == [
        "single",
        "sequential",
        "parallel",
        "hybrid",
    ]
    assert body["scores"]["hybrid"]["score"] == 100

    bench_res = client.get("/benchmark")
    assert bench_res.status_code == 200
    bench = bench_res.json()
    assert bench["has_benchmark"] is True
    assert bench["summary"]["hybrid"]["runs"] == 1


def test_run_and_compare_reject_blank_inputs():
    run_res = client.post(
        "/run",
        json={
            "order_id": "   ",
            "case_description": "Headphones damaged.",
            "workflow_type": "hybrid",
            "simulate": True,
        },
    )
    assert run_res.status_code == 400

    cmp_res = client.post(
        "/compare",
        json={
            "order_id": "ORD-1001",
            "case_description": "   ",
            "simulate": True,
        },
    )
    assert cmp_res.status_code == 400


def test_compare_custom_case_without_expected_action_uses_confidence_score(monkeypatch, tmp_path):
    monkeypatch.setattr(agent_svc, "BENCHMARK_RESULTS_PATH", tmp_path / "missing_benchmark.json")
    create_res = client.post(
        "/cases",
        json={
            "case_id": "CASE-CUSTOM-NO-EXP",
            "order_id": "ORD-9999",
            "claim_reason": "damaged",
            "case_description": "Custom order check without ground truth.",
        },
    )
    assert create_res.status_code == 201

    cmp_res = client.post(
        "/compare",
        json={
            "order_id": "ORD-9999",
            "case_description": "Custom order check without ground truth.",
            "claim_reason": "damaged",
            "simulate": True,
        },
    )
    assert cmp_res.status_code == 200
    scores = cmp_res.json()["scores"]
    assert scores["hybrid"]["action_match"] is None
    assert scores["hybrid"]["score"] == 94


def test_cors_allows_dev_origins_with_credentials_and_blocks_unknown():
    for origin in ("http://localhost:5500", "http://localhost:4173", "http://127.0.0.1:5173"):
        res = client.get("/health", headers={"Origin": origin})
        assert res.status_code == 200
        assert res.headers.get("access-control-allow-origin") == origin
        assert res.headers.get("access-control-allow-credentials") == "true"

    bad = client.get("/health", headers={"Origin": "https://evil.example"})
    assert bad.status_code == 200
    assert "access-control-allow-origin" not in bad.headers
