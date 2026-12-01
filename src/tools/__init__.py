"""Simulated read-only tools for TeamFlow agents."""

from src.tools.order_tools import get_order_details, get_payment_record
from src.tools.shipping_tools import get_shipment_status, get_delivery_proof
from src.tools.inventory_tools import check_inventory_availability
from src.tools.policy_tools import get_return_policy, check_eligibility_rules

ALL_TOOLS = [
    get_order_details,
    get_payment_record,
    get_shipment_status,
    get_delivery_proof,
    check_inventory_availability,
    get_return_policy,
    check_eligibility_rules,
]

ORDER_ANALYST_TOOLS = [get_order_details, get_payment_record]
SHIPPING_ANALYST_TOOLS = [get_shipment_status, get_delivery_proof]
POLICY_CHECKER_TOOLS = [
    get_return_policy,
    check_eligibility_rules,
    check_inventory_availability,
]

__all__ = [
    "get_order_details",
    "get_payment_record",
    "get_shipment_status",
    "get_delivery_proof",
    "check_inventory_availability",
    "get_return_policy",
    "check_eligibility_rules",
    "ALL_TOOLS",
    "ORDER_ANALYST_TOOLS",
    "SHIPPING_ANALYST_TOOLS",
    "POLICY_CHECKER_TOOLS",
]