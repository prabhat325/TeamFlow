"""Pydantic contracts for all simulated read-only tool outputs."""

from typing import Any, List, Optional
from pydantic import BaseModel, Field


class OrderItem(BaseModel):
    sku: str
    name: str
    category: str
    quantity: int = Field(ge=1)
    unit_price: float = Field(ge=0.0)


class OrderDetails(BaseModel):
    found: bool
    order_id: str
    customer_id: Optional[str] = None
    customer_tier: Optional[str] = None
    order_date: Optional[str] = None
    status: Optional[str] = None
    total_amount: Optional[float] = None
    currency: str = "USD"
    items: List[OrderItem] = Field(default_factory=list)
    error: Optional[str] = None


class PaymentRecord(BaseModel):
    found: bool
    order_id: str
    payment_id: Optional[str] = None
    method: Optional[str] = None
    status: Optional[str] = None  # captured | pending | refunded | disputed | failed
    amount: Optional[float] = None
    refunded_amount: float = 0.0
    chargeback_open: bool = False
    error: Optional[str] = None


class ShipmentStatus(BaseModel):
    found: bool
    order_id: str
    shipment_id: Optional[str] = None
    carrier: Optional[str] = None
    tracking_number: Optional[str] = None
    status: Optional[str] = None  # label_created | in_transit | delayed | delivered | lost
    shipped_date: Optional[str] = None
    estimated_delivery: Optional[str] = None
    delivered_date: Optional[str] = None
    last_location: Optional[str] = None
    delay_reason: Optional[str] = None
    error: Optional[str] = None


class DeliveryProof(BaseModel):
    found: bool
    shipment_id: str
    signed_by: Optional[str] = None
    photo_verified: Optional[bool] = None
    delivery_location: Optional[str] = None
    timestamp: Optional[str] = None
    damage_noted: bool = False
    notes: Optional[str] = None
    error: Optional[str] = None


class InventoryStatus(BaseModel):
    found: bool
    sku: str
    in_stock: bool = False
    available_quantity: int = 0
    warehouse: Optional[str] = None
    restock_date: Optional[str] = None
    error: Optional[str] = None


class ReturnPolicy(BaseModel):
    found: bool
    category: str
    return_window_days: Optional[int] = None
    restocking_fee_percent: float = 0.0
    final_sale: bool = False
    requires_unopened: bool = False
    damaged_item_override: bool = True
    notes: Optional[str] = None
    error: Optional[str] = None


class EligibilityResult(BaseModel):
    order_id: str
    reason: str
    eligible_for_refund: bool
    eligible_for_replacement: bool
    restocking_fee_percent: float = 0.0
    applied_rules: List[str] = Field(default_factory=list)
    blocking_conditions: List[str] = Field(default_factory=list)


class ToolCallRecord(BaseModel):
    """Auditable record of a single simulated tool invocation."""

    tool_name: str
    agent_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    output: dict[str, Any] = Field(default_factory=dict)
    success: bool = True
    error: Optional[str] = None