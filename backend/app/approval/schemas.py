"""
Pydantic v2 schemas for the Human Approval System.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

from app.approval.models import ApprovalStatus


class ApprovalDecision(str, Enum):
    APPROVE = "approve"
    REJECT = "reject"


class ApprovalActionRequest(BaseModel):
    decision: ApprovalDecision = Field(..., description="'approve' to allow tool execution, 'reject' to deny.")
    comment: Optional[str] = Field(None, max_length=1000, description="Optional explanation or reason.")


class ApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    execution_id: uuid.UUID
    user_id: uuid.UUID
    step_number: int
    action_type: str
    action_description: str
    proposed_input: Dict[str, Any]
    proposed_output_preview: Optional[str] = None
    status: ApprovalStatus
    user_comment: Optional[str] = None
    requested_at: datetime
    responded_at: Optional[datetime] = None
    expires_at: datetime


class ApprovalListResponse(BaseModel):
    items: List[ApprovalResponse]
    total: int
