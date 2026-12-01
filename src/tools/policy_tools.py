"""Simulated read-only tools for return policy and eligibility evaluation."""

from datetime import date
from typing import Any, Dict, List

from src.schemas.tool_outputs import EligibilityResult, ReturnPolicy
from src.tools.mock_store import mock_store


def get_return_policy(category: str) -> Dict[str, Any]:
    """Fetch return policy rules for a product category."""
    normalized = category.strip().lower()
    record = mock_store.get_record("return_policies", normalized)
    if not record:
        return ReturnPolicy(
            found=False,
            category=normalized,
            error=f"Return policy for category '{category}' not found.",
        ).model_dump()

    return ReturnPolicy(found=True, **record).model_dump()


def check_eligibility_rules(
    order_id: str,
    reason: str,
    reference_date: str = "2026-11-30",
) -> Dict[str, Any]:
    """Evaluate return/refund/replacement eligibility using order, payment, shipment, and policy data."""
    normalized_reason = reason.strip().lower()
    applied_rules: List[str] = []
    blocking_conditions: List[str] = []

    order = mock_store.get_record("orders", order_id.strip())
    if not order:
        return EligibilityResult(
            order_id=order_id,
            reason=normalized_reason,
            eligible_for_refund=False,
            eligible_for_replacement=False,
            blocking_conditions=[f"Order '{order_id}' not found."],
        ).model_dump()

    payment = mock_store.get_record("payments", order_id.strip())
    shipment = mock_store.get_record("shipments", order_id.strip())

    # Rule 1: Open chargeback blocks automated refund/replacement
    if payment and payment.get("chargeback_open"):
        blocking_conditions.append(
            "Open payment chargeback/dispute requires manual human escalation."
        )

    # Rule 2: Check primary item category policy & inventory
    items = order.get("items", [])
    if not items:
        blocking_conditions.append("Order contains no line items.")
        return EligibilityResult(
            order_id=order_id,
            reason=normalized_reason,
            eligible_for_refund=False,
            eligible_for_replacement=False,
            blocking_conditions=blocking_conditions,
        ).model_dump()

    primary_item = items[0]
    category = primary_item["category"].lower()
    sku = primary_item["sku"]
    policy = mock_store.get_record("return_policies", category)
    inventory = mock_store.get_record("inventory", sku)

    if not policy:
        blocking_conditions.append(f"No return policy found for category '{category}'.")
        return EligibilityResult(
            order_id=order_id,
            reason=normalized_reason,
            eligible_for_refund=False,
            eligible_for_replacement=False,
            blocking_conditions=blocking_conditions,
        ).model_dump()

    restocking_fee = float(policy.get("restocking_fee_percent", 0.0))
    is_damaged = normalized_reason in {"damaged", "defective", "damaged_in_transit"}

    # Rule 3: Final sale check
    if policy.get("final_sale") and not (is_damaged and policy.get("damaged_item_override")):
        blocking_conditions.append(f"Category '{category}' is final sale.")

    # Rule 4: Return window check (measured from delivered_date or order_date)
    anchor_date_str = (
        shipment.get("delivered_date")
        if shipment and shipment.get("delivered_date")
        else order.get("order_date")
    )
    if anchor_date_str:
        days_elapsed = (
            date.fromisoformat(reference_date) - date.fromisoformat(anchor_date_str)
        ).days
        window_days = int(policy.get("return_window_days", 0))
        if days_elapsed > window_days:
            blocking_conditions.append(
                f"Return window expired ({days_elapsed} days elapsed vs {window_days}-day limit)."
            )
        else:
            applied_rules.append(
                f"Within {window_days}-day return window ({days_elapsed} days elapsed)."
            )

    # Rule 5: Damaged item restocking fee waiver
    if is_damaged and policy.get("damaged_item_override"):
        restocking_fee = 0.0
        applied_rules.append("Damaged-item override applied: restocking fee waived.")

    # Rule 6: Replacement depends on stock availability
    in_stock = bool(
        inventory
        and inventory.get("in_stock")
        and inventory.get("available_quantity", 0) > 0
    )
    if in_stock:
        applied_rules.append(f"Replacement SKU '{sku}' is in stock.")
    else:
        applied_rules.append(f"Replacement SKU '{sku}' is currently out of stock.")

    eligible_for_refund = len(blocking_conditions) == 0
    eligible_for_replacement = eligible_for_refund and in_stock

    return EligibilityResult(
        order_id=order_id,
        reason=normalized_reason,
        eligible_for_refund=eligible_for_refund,
        eligible_for_replacement=eligible_for_replacement,
        restocking_fee_percent=restocking_fee,
        applied_rules=applied_rules,
        blocking_conditions=blocking_conditions,
    ).model_dump()