"""Simulated read-only tools for checking replacement inventory availability."""

from typing import Any, Dict

from src.schemas.tool_outputs import InventoryStatus
from src.tools.mock_store import mock_store


def check_inventory_availability(sku: str) -> Dict[str, Any]:
    """Check whether a product SKU is in stock for a replacement shipment."""
    record = mock_store.get_record("inventory", sku.strip())
    if not record:
        return InventoryStatus(
            found=False,
            sku=sku,
            error=f"Inventory record for SKU '{sku}' not found.",
        ).model_dump()

    return InventoryStatus(found=True, **record).model_dump()