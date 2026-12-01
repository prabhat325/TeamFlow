"""Final recommendation schema shared across Single-Agent and Multi-Agent workflows."""

from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field

from src.schemas.tool_outputs import ToolCallRecord


class ResolutionAction(str, Enum):
    APPROVE_FULL_REFUND = "approve_full_refund"
    APPROVE_PARTIAL_REFUND = "approve_partial_refund"
    APPROVE_REPLACEMENT = "approve_replacement"
    DENY_REQUEST = "deny_request"
    ESCALATE_TO_HUMAN = "escalate_to_human"
    REQUEST_MORE_INFO = "request_more_info"


class WorkflowMetrics(BaseModel):
    workflow_type: str  # single | sequential | parallel | hybrid
    latency_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    tool_calls_count: int = 0
    estimated_cost_usd: float = 0.0


class Resolution(BaseModel):
    """Unified final output contract for all workflows and API responses."""

    order_id: str
    workflow_type: str
    recommended_action: ResolutionAction
    confidence: float = Field(ge=0.0, le=1.0, default=0.8)
    summary: str
    rationale: str
    supporting_tool_outputs: List[ToolCallRecord] = Field(default_factory=list)
    unresolved_conditions: List[str] = Field(default_factory=list)
    customer_response_draft: Optional[str] = None
    metrics: Optional[WorkflowMetrics] = None