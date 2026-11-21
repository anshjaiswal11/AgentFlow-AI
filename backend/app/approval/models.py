"""
SQLAlchemy async models for the Human Approval System.
"""
import uuid
from datetime import datetime, timedelta
from enum import Enum as PyEnum

from sqlalchemy import (
    Column, String, Text, Integer, DateTime, ForeignKey, Enum
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from app.database import Base


class ApprovalStatus(str, PyEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
    )
    execution_id = Column(
        UUID(as_uuid=True),
        ForeignKey("executions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    step_number = Column(Integer, nullable=False)
    action_type = Column(String(128), nullable=False)
    action_description = Column(Text, nullable=False)
    proposed_input = Column(JSONB, nullable=False, default=dict)
    proposed_output_preview = Column(Text, nullable=True)

    status = Column(
        Enum(ApprovalStatus, name="approval_status_enum"),
        nullable=False,
        default=ApprovalStatus.PENDING,
        index=True,
    )
    user_comment = Column(Text, nullable=True)

    requested_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    responded_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.utcnow() + timedelta(minutes=30),
    )

    # Relationships
    execution = relationship("Execution", back_populates="approval_requests", lazy="selectin")
    user = relationship("User", lazy="selectin")

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<ApprovalRequest id={self.id} status={self.status} "
            f"action_type={self.action_type}>"
        )

    @property
    def is_expired(self) -> bool:
        return datetime.utcnow() > self.expires_at and self.status == ApprovalStatus.PENDING
