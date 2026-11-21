"""
SQLAlchemy async models for the Execution module.
Tracks agent execution lifecycle, steps, and checkpoint data.
"""

import uuid
import enum
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Column,
    String,
    Text,
    Integer,
    Float,
    DateTime,
    ForeignKey,
    Enum as SAEnum,
    JSON,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class ExecutionStatus(str, enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    WAITING_APPROVAL = "WAITING_APPROVAL"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class StepType(str, enum.Enum):
    LLM_CALL = "LLM_CALL"
    TOOL_CALL = "TOOL_CALL"
    TOOL_RESULT = "TOOL_RESULT"
    FINAL_ANSWER = "FINAL_ANSWER"
    APPROVAL_REQUESTED = "APPROVAL_REQUESTED"


class StepStatus(str, enum.Enum):
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class Execution(Base):
    """
    Represents a single agent execution run.
    Stores the full lifecycle of a user task being processed by an AI agent.
    """

    __tablename__ = "executions"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
    )
    agent_id = Column(
        UUID(as_uuid=True),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Task input
    task = Column(Text, nullable=False)
    context = Column(JSON, nullable=True)  # optional extra context from caller

    # Lifecycle
    status = Column(
        SAEnum(ExecutionStatus, name="execution_status_enum"),
        nullable=False,
        default=ExecutionStatus.PENDING,
        index=True,
    )

    # Outputs
    result = Column(Text, nullable=True)
    error = Column(Text, nullable=True)

    # Metrics
    total_steps = Column(Integer, nullable=False, default=0)
    total_tokens = Column(Integer, nullable=False, default=0)
    estimated_cost = Column(Float, nullable=False, default=0.0)

    # Timestamps
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # Checkpoint: stores full conversation history + step index for resume
    checkpoint_data = Column(JSON, nullable=True)

    # Relationships
    user = relationship("User", back_populates="executions", lazy="select")
    agent = relationship("Agent", back_populates="executions", lazy="select")
    approval_requests = relationship(
        "ApprovalRequest",
        back_populates="execution",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    steps = relationship(
        "ExecutionStep",
        back_populates="execution",
        cascade="all, delete-orphan",
        order_by="ExecutionStep.step_number",
        lazy="selectin",
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Execution id={self.id} status={self.status}>"


class ExecutionStep(Base):
    """
    One atomic step within an Execution (LLM call, tool call, approval, etc.).
    """

    __tablename__ = "execution_steps"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
    )
    execution_id = Column(
        UUID(as_uuid=True),
        ForeignKey("executions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    step_number = Column(Integer, nullable=False)
    step_type = Column(
        SAEnum(StepType, name="step_type_enum"),
        nullable=False,
    )

    # LLM response text or tool input description
    content = Column(Text, nullable=False, default="")

    # Tool fields
    tool_name = Column(String(128), nullable=True)
    tool_input = Column(JSON, nullable=True)
    tool_output = Column(Text, nullable=True)

    # Metrics
    tokens_used = Column(Integer, nullable=False, default=0)
    duration_ms = Column(Integer, nullable=False, default=0)

    # Step lifecycle
    status = Column(
        SAEnum(StepStatus, name="step_status_enum"),
        nullable=False,
        default=StepStatus.RUNNING,
    )
    error = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # Relationships
    execution = relationship("Execution", back_populates="steps")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<ExecutionStep exec={self.execution_id} step={self.step_number} type={self.step_type}>"
