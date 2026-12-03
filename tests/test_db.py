"""Unit and persistence tests for the SQLite database layer and MockStore."""

import pytest

from src.db import TeamFlowDB, hash_password, verify_password
from src.tools.mock_store import MockStore


def test_sqlite_seeding_and_domain_records(tmp_path):
    db_file = tmp_path / "teamflow_test.db"
    db = TeamFlowDB(db_path=db_file)
    db.initialize()

    assert db_file.exists()

    order = db.get_record("orders", "ORD-1001")
    assert order is not None
    assert order["total_amount"] == 149.99
    assert len(order["items"]) == 1
    assert order["items"][0]["sku"] == "SKU-HEADPHONES-01"

    payment = db.get_record("payments", "ORD-1003")
    assert payment is not None
    assert payment["chargeback_open"] is True

    proof = db.get_record("delivery_proofs", "SHP-7001")
    assert proof is not None
    assert proof["photo_verified"] is True
    assert proof["damage_noted"] is True

    inv = db.get_record("inventory", "SKU-MONITOR-27")
    assert inv is not None
    assert inv["in_stock"] is False

    policy = db.get_record("return_policies", "electronics")
    assert policy is not None
    assert policy["damaged_item_override"] is True

    cases = db.list_cases()
    assert len(cases) == 5
    assert cases[0]["case_id"] == "CASE-01"


def test_sqlite_persistence_across_restarts(tmp_path):
    db_file = tmp_path / "persist.db"

    # First lifecycle: create user, custom case, trace, and benchmark
    db1 = TeamFlowDB(db_path=db_file)
    db1.create_user(
        email="ops@teamflow.dev",
        name="Ops User",
        password_hash=hash_password("secret-123"),
        provider="email",
    )
    db1.upsert_google_user(
        email="google.user@gmail.com",
        name="Google User",
        picture="https://example.com/pic.png",
    )
    db1.create_case(
        case_id="CASE-CUSTOM-1",
        order_id="ORD-1001",
        case_description="Custom SQLite case",
        claim_reason="damaged",
    )
    trace_id = db1.save_trace(
        {
            "order_id": "ORD-1001",
            "workflow_type": "hybrid",
            "recommended_action": "approve_replacement",
            "confidence": 0.94,
            "summary": "Approved replacement",
            "rationale": "Tool evidence verified.",
            "supporting_tool_outputs": [{"tool_name": "get_order_details", "output": {"found": True}}],
            "unresolved_conditions": [],
            "customer_response_draft": "Approved.",
            "metrics": {"latency_ms": 12.5, "total_tokens": 0},
            "simulated": True,
        }
    )
    assert trace_id.startswith("ORD-1001_hybrid_")
    db1.save_benchmark(
        summary={"hybrid": {"runs": 1, "avg_score": 100.0}},
        details={"hybrid": [{"order_id": "ORD-1001", "score": 100}]},
    )

    # Second lifecycle: brand-new TeamFlowDB instance pointing to same SQLite file
    db2 = TeamFlowDB(db_path=db_file)
    user = db2.get_user("ops@teamflow.dev")
    assert user is not None
    assert user["name"] == "Ops User"
    assert verify_password("secret-123", user["password_hash"])

    g_user = db2.get_user("google.user@gmail.com")
    assert g_user is not None
    assert g_user["provider"] == "google"
    assert g_user["picture"] == "https://example.com/pic.png"

    cases = db2.list_cases()
    custom_cases = [c for c in cases if c["case_id"] == "CASE-CUSTOM-1"]
    assert len(custom_cases) == 1
    assert custom_cases[0]["custom"] is True

    with pytest.raises(ValueError, match="already exists"):
        db2.create_case(
            case_id="CASE-CUSTOM-1",
            order_id="ORD-1001",
            case_description="Duplicate",
        )

    traces = db2.list_traces(order_id="ORD-1001")
    assert len(traces) == 1
    assert traces[0]["simulated"] is True
    assert traces[0]["metrics"]["latency_ms"] == 12.5

    bench = db2.get_latest_benchmark()
    assert bench is not None
    assert bench["summary"]["hybrid"]["runs"] == 1


def test_mock_store_with_sqlite_path_and_deep_copy(tmp_path):
    store = MockStore(db_path=tmp_path / "store.db")
    rec1 = store.get_record("orders", "ORD-1001")
    assert rec1 is not None
    rec1["items"].append({"sku": "MUTATED"})

    rec2 = store.get_record("orders", "ORD-1001")
    assert rec2 is not None
    assert len(rec2["items"]) == 1
