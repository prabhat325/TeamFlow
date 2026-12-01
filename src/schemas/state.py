"""Shared LangGraph state and structured hand-off format."""

import operator
from typing import Annotated, Any, Dict, List, Optional, TypedDict
from pydantic import BaseModel, Field


class AgentFinding(BaseModel):
    """Structured hand-off payload produced by each specialist agent."""

    agent_name: str
    order_id: str
    summary: str
    key_facts: Dict[str, Any] = Field(default_factory=dict)
    unresolved_conditions: List[str] = Field(default_factory=list)
    completed: bool = True


class OrderExceptionState(TypedDict, total=False):
    # Immutable case identifiers (preserved across every hand-off)
    order_id: str
    case_description: str
    claim_reason: str
    workflow_type: str

    # Structured specialist outputs (each key owned by one specialist role)
    order_analysis: Optional[Dict[str, Any]]
    shipping_analysis: Optional[Dict[str, Any]]
    policy_analysis: Optional[Dict[str, Any]]

    # Append-only shared logs (safe for concurrent parallel/hybrid branches)
    tool_outputs: Annotated[List[Dict[str, Any]], operator.add]
    unresolved_conditions: Annotated[List[str], operator.add]
    execution_trace: Annotated[List[Dict[str, Any]], operator.add]

    # Final synthesized resolution
    final_resolution: Optional[Dict[str, Any]]


def create_initial_state(
    order_id: str,
    case_description: str,
    claim_reason: str = "general_exception",
    workflow_type: str = "hybrid",
) -> OrderExceptionState:
    """Initialize a clean shared state with preserved order identifiers."""
    return {
        "order_id": order_id,
        "case_description": case_description,
        "claim_reason": claim_reason,
        "workflow_type": workflow_type,
        "order_analysis": None,
        "shipping_analysis": None,
        "policy_analysis": None,
        "tool_outputs": [],
        "unresolved_conditions": [],
        "execution_trace": [],
        "final_resolution": None,
    }