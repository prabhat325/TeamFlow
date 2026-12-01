"""Simulated read-only tools for shipment tracking and delivery proof."""

from typing import Any, Dict

from src.schemas.tool_outputs import DeliveryProof, ShipmentStatus
from src.tools.mock_store import mock_store


def get_shipment_status(order_id: str) -> Dict[str, Any]:
    """Fetch carrier tracking status, dates, and delay info for an order."""
    record = mock_store.get_record("shipments", order_id.strip())
    if not record:
        return ShipmentStatus(
            found=False,
            order_id=order_id,
            error=f"Shipment for order '{order_id}' not found.",
        ).model_dump()

    return ShipmentStatus(found=True, **record).model_dump()


def get_delivery_proof(shipment_id: str) -> Dict[str, Any]:
    """Fetch proof-of-delivery details including signature, photo check, and damage notes."""
    record = mock_store.get_record("delivery_proofs", shipment_id.strip())
    if not record:
        return DeliveryProof(
            found=False,
            shipment_id=shipment_id,
            error=f"Delivery proof for shipment '{shipment_id}' not found.",
        ).model_dump()

    return DeliveryProof(found=True, **record).model_dump()