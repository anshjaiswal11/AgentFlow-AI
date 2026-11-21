"""
SQLAlchemy async models for the RAG (Document Understanding) pipeline.
Stores uploaded documents and their vector-embedded chunks.
"""

import enum
import uuid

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
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import relationship

from app.database import Base


class FileType(str, enum.Enum):
    PDF = "PDF"
    TXT = "TXT"
    MD = "MD"
    CSV = "CSV"


class DocumentStatus(str, enum.Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    READY = "READY"
    FAILED = "FAILED"


class Document(Base):
    __tablename__ = "documents"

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
        ForeignKey("agents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    # Sanitised filename stored on disk
    filename = Column(String(512), nullable=False)
    # The original user-supplied filename
    original_filename = Column(String(512), nullable=False)
    file_type = Column(
        Enum(FileType, name="filetype"),
        nullable=False,
    )
    # Size in bytes
    file_size = Column(Integer, nullable=False)
    # Relative path inside the uploads directory
    file_path = Column(String(1024), nullable=False)
    status = Column(
        Enum(DocumentStatus, name="documentstatus"),
        nullable=False,
        default=DocumentStatus.PENDING,
        index=True,
    )
    # Populated once processing completes
    chunk_count = Column(Integer, nullable=False, default=0)
    # Non-null only when status == FAILED
    error = Column(Text, nullable=True)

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
    user = relationship("User", back_populates="documents")
    agent = relationship("Agent", back_populates="documents")
    chunks = relationship(
        "DocumentChunk",
        back_populates="document",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_doc_user_status", "user_id", "status"),
    )

    def __repr__(self) -> str:
        return (
            f"<Document id={self.id} filename={self.filename!r} "
            f"status={self.status} chunks={self.chunk_count}>"
        )


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
    )
    document_id = Column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Sequential position inside the parent document (0-based)
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    # 384-dimensional embedding from all-MiniLM-L6-v2
    embedding = Column(Vector(384), nullable=True)
    # Approximate token count (characters / 4)
    token_count = Column(Integer, nullable=False, default=0)
    # For PDF documents; None for plain-text formats
    page_number = Column(Integer, nullable=True)
    # {start_char, end_char, section} stored in 'metadata' DB column
    chunk_metadata = Column("metadata", JSON, nullable=False, default=dict)

    # Relationships
    document = relationship("Document", back_populates="chunks")
    user = relationship("User")

    __table_args__ = (
        Index("ix_chunk_doc_index", "document_id", "chunk_index"),
        Index("ix_chunk_user", "user_id"),
    )

    def __repr__(self) -> str:
        return (
            f"<DocumentChunk id={self.id} doc={self.document_id} "
            f"idx={self.chunk_index} tokens={self.token_count}>"
        )
