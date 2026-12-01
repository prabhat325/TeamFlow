"""Unit tests for all 4 simulated read-only tool modules."""

from src.tools import (
    check_eligibility_rules,
    check_inventory_availability,
    get_delivery_proof,
    get_order_details,
    get_payment_record,
    get_return_policy,
    get_shipment_status,
)


def test_get_order_details_found_and_missing():
    ok = get_order_details("ORD-1001")
    assert ok["found"] is True
    assert ok["total_amount"] == 149.99
    assert ok["items"][0]["sku"] == "SKU-HEADPHONES-01"

    missing = get_order_details("ORD-9999")
    assert missing["found"] is False
    assert "not found" in missing["error"].lower()


def test_get_payment_record():
    paid = get_payment_record("ORD-1001")
    assert paid["found"] is True
    assert paid["status"] == "captured"
    assert paid["chargeback_open"] is False

    disputed = get_payment_record("ORD-1003")
    assert disputed["found"] is True
    assert disputed["chargeback_open"] is True


def test_shipping_and_delivery_proof():
    shp = get_shipment_status("ORD-1001")
    assert shp["found"] is True
    assert shp["shipment_id"] == "SHP-7001"
    assert shp["status"] == "delivered"

    proof = get_delivery_proof("SHP-7001")
    assert proof["found"] is True
    assert proof["damage_noted"] is True

    missing_proof = get_delivery_proof("SHP-7003")
    assert missing_proof["found"] is False


def test_inventory_availability():
    in_stock = check_inventory_availability("SKU-HEADPHONES-01")
    assert in_stock["found"] is True
    assert in_stock["in_stock"] is True
    assert in_stock["available_quantity"] == 24

    out_of_stock = check_inventory_availability("SKU-MONITOR-27")
    assert out_of_stock["found"] is True
    assert out_of_stock["in_stock"] is False


def test_return_policy_and_eligibility():
    policy = get_return_policy("electronics")
    assert policy["found"] is True
    assert policy["return_window_days"] == 15

    # Case 1: Damaged within window + in stock -> eligible for refund & replacement, 0% fee
    elig1 = check_eligibility_rules("ORD-1001", "damaged", reference_date="2026-11-30")
    assert elig1["eligible_for_refund"] is True
    assert elig1["eligible_for_replacement"] is True
    assert elig1["restocking_fee_percent"] == 0.0

    # Case 2: Return window expired (delivered Oct 5, checked Nov 30 -> 56 days > 30)
    elig2 = check_eligibility_rules("ORD-1002", "changed_mind", reference_date="2026-11-30")
    assert elig2["eligible_for_refund"] is False
    assert any("expired" in c.lower() for c in elig2["blocking_conditions"])

    # Case 3: Open chargeback + out of stock -> blocked
    elig3 = check_eligibility_rules("ORD-1003", "delayed", reference_date="2026-11-30")
    assert elig3["eligible_for_refund"] is False
    assert elig3["eligible_for_replacement"] is False
    assert any("chargeback" in c.lower() for c in elig3["blocking_conditions"])