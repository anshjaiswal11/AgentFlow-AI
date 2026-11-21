"""
Pydantic v2 schemas for the Execution module.
"""

from __future__ import annotations

import enum
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


# ---------------------------------------------------------------------------
# Enum mirrors (for schema-level validation / OpenAPI docs)
# ---------------------------------------------------------------------------


class ExecutionStatusEnum(str, enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    WAITING_APPROVAL = "WAITING_APPROVAL"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class StepTypeEnum(str, enum.Enum):
    LLM_CALL = "LLM_CALL"
    TOOL_CALL = "TOOL_CALL"
    TOOL_RESULT = "TOOL_RESULT"
    FINAL_ANSWER = "FINAL_ANSWER"
    APPROVAL_REQUESTED = "APPROVAL_REQUESTED"


class StepStatusEnum(str, enum.Enum):
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------


class ExecutionCreate(BaseModel):
    """Payload to create and start a new agent execution."""

    agent_id: UUID = Field(..., description="ID of the agent to run")
    task: str = Field(..., min_length=1, max_length=16_384, description="User's task")
    context: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional key-value context passed to the agent",
    )

    model_config = ConfigDict(str_strip_whitespace=True)

    @model_validator(mode="before")
    @classmethod
    def normalize_execution_input(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "input_text" in data and "task" not in data:
                data["task"] = data.pop("input_text")
            if "prompt" in data and "task" not in data:
                data["task"] = data.pop("prompt")
        return data


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------


class ExecutionStepResponse(BaseModel):
    """Public representation of a single execution step."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    execution_id: UUID
    step_number: int
    step_type: StepTypeEnum
    content: str
    tool_name: Optional[str] = None
    tool_input: Optional[Any] = None
    tool_output: Optional[str] = None
    tokens_used: int
    duration_ms: int
    status: StepStatusEnum
    error: Optional[str] = None
    created_at: datetime


class ExecutionResponse(BaseModel):
    """Full public representation of an execution (with steps)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    agent_id: UUID
    user_id: UUID
    task: str
    context: Optional[Dict[str, Any]] = None
    status: ExecutionStatusEnum
    result: Optional[str] = None
    error: Optional[str] = None
    total_steps: int
    total_tokens: int
    estimated_cost: float
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    steps: List[ExecutionStepResponse] = Field(default_factory=list)


class ExecutionSummary(BaseModel):
    """Lightweight representation used in list responses."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    agent_id: UUID
    user_id: UUID
    task: str
    status: ExecutionStatusEnum
    total_steps: int
    total_tokens: int
    estimated_cost: float
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime


class ExecutionListResponse(BaseModel):
    """Paginated list of executions."""

    items: List[ExecutionSummary]
    total: int
    page: int
    page_size: int
    pages: int


# ---------------------------------------------------------------------------
# Action schemas
# ---------------------------------------------------------------------------


class ExecutionCancelResponse(BaseModel):
    execution_id: UUID
    status: ExecutionStatusEnum
    message: str


class ExecutionRetryResponse(BaseModel):
    original_execution_id: UUID
    new_execution_id: UUID
    status: ExecutionStatusEnum
    message: str
