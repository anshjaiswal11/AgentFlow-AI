"""
SQLAlchemy async models for the AI Memory System.
Uses pgvector for semantic similarity search on long-term memories.
"""

import enum
import uuid
from datetime import datetime
from typing import Optional

try:
    from pgvector.sqlalchemy import Vector
except ImportError:
    from sqlalchemy.types import UserDefinedType
    class Vector(UserDefinedType):
        def __init__(self, dim=384):
            self.dim = dim
        def get_col_spec(self, **kw):
            return f"vector({self.dim})"

from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class MemoryType(str, enum.Enum):
    FACT = "FACT"
    PREFERENCE = "PREFERENCE"
    CONTEXT = "CONTEXT"
    SKILL = "SKILL"


class LongTermMemory(Base):
    __tablename__ = "long_term_memories"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
    )
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    agent_id = Column(
        UUID(as_uuid=True),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    # Semantic key for the memory — human-readable identifier
    key = Column(String(512), nullable=False, index=True)
    # The actual memory content
    content = Column(Text, nullable=False)
    # 384-dimensional embedding from all-MiniLM-L6-v2
    embedding = Column(Vector(384), nullable=True)
    memory_type = Column(
        Enum(MemoryType, name="memorytype"),
        nullable=False,
        default=MemoryType.FACT,
    )
    # Importance score between 0.0 (least) and 1.0 (most)
    importance = Column(Float, nullable=False, default=0.5)
    # How many times this memory has been retrieved
    access_count = Column(Integer, nullable=False, default=0)
    last_accessed_at = Column(DateTime(timezone=True), nullable=True)
    # Optional TTL — None means the memory never expires
    expires_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    # Relationships
    user = relationship("User", back_populates="memories")
    agent = relationship("Agent", back_populates="memories")

    # Constraints
    __table_args__ = (
        UniqueConstraint("user_id", "key", name="uq_user_memory_key"),
        # Index for fast user+agent scoped lookups
        Index("ix_ltm_user_agent", "user_id", "agent_id"),
    )

    def __repr__(self) -> str:
        return (
            f"<LongTermMemory id={self.id} user_id={self.user_id} "
            f"key={self.key!r} type={self.memory_type}>"
        )
