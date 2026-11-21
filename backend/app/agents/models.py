"""
SQLAlchemy async models for the AI Agent Builder module.
"""
import uuid
from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Agent(Base):
    """Represents a user-defined AI agent configuration."""

    __tablename__ = "agents"

    # Primary key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
    )

    # Ownership
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Identity
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    system_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # LLM configuration
    llm_model: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="llama-3.1-8b-instant",
    )
    temperature: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.7
    )
    max_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=2048)
    max_steps: Mapped[int] = mapped_column(Integer, nullable=False, default=10)

    # Features
    memory_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Tools — stored as a JSON array of tool name strings
    tools: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True, default=list)

    # Soft-delete flag
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship(  # noqa: F821
        "User",
        back_populates="agents",
        lazy="select",
    )
    executions: Mapped[List["Execution"]] = relationship(  # noqa: F821
        "Execution",
        back_populates="agent",
        cascade="all, delete-orphan",
        lazy="select",
    )
    documents: Mapped[List["Document"]] = relationship(  # noqa: F821
        "Document",
        back_populates="agent",
        cascade="all, delete-orphan",
        lazy="select",
    )
    memories: Mapped[List["LongTermMemory"]] = relationship(  # noqa: F821
        "LongTermMemory",
        back_populates="agent",
        cascade="all, delete-orphan",
        lazy="select",
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Agent id={self.id} name={self.name!r} user_id={self.user_id}>"
