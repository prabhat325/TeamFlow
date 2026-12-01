"""Simulated read-only tools for order and payment lookups."""

from typing import Any, Dict

from src.schemas.tool_outputs import OrderDetails, PaymentRecord
from src.tools.mock_store import mock_store


def get_order_details(order_id: str) -> Dict[str, Any]:
    """Fetch read-only order metadata and line items for a given order_id."""
    record = mock_store.get_record("orders", order_id.strip())
    if not record:
        return OrderDetails(
            found=False,
            order_id=order_id,
            error=f"Order '{order_id}' not found.",
        ).model_dump()

    return OrderDetails(found=True, **record).model_dump()


def get_payment_record(order_id: str) -> Dict[str, Any]:
    """Fetch read-only payment status, refund history, and dispute flags for an order."""
    record = mock_store.get_record("payments", order_id.strip())
    if not record:
        return PaymentRecord(
            found=False,
            order_id=order_id,
            error=f"Payment record for order '{order_id}' not found.",
        ).model_dump()

    return PaymentRecord(found=True, **record).model_dump()