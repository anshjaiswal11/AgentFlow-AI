"""
Pydantic v2 schemas for the RAG (Document Understanding) pipeline.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.rag.models import DocumentStatus, FileType


# ---------------------------------------------------------------------------
# Document schemas
# ---------------------------------------------------------------------------

class DocumentResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    agent_id: Optional[uuid.UUID] = None
    filename: str
    original_filename: str
    file_type: FileType
    file_size: int
    file_path: str
    status: DocumentStatus
    chunk_count: int
    error: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    total: int
    page: int
    page_size: int

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Chunk schemas
# ---------------------------------------------------------------------------

class ChunkResponse(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    chunk_index: int
    content: str
    token_count: int
    page_number: Optional[int] = None
    metadata: dict

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# RAG query schemas
# ---------------------------------------------------------------------------

class RAGQueryRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Natural-language question.")
    document_ids: Optional[list[uuid.UUID]] = Field(
        default=None,
        description="Restrict search to these document IDs. Omit to search all user documents.",
    )
    limit: int = Field(default=5, ge=1, le=20, description="Maximum chunks to retrieve.")
    threshold: float = Field(
        default=0.4,
        ge=0.0,
        le=1.0,
        description="Minimum cosine similarity score for a chunk to be included.",
    )

    model_config = {"from_attributes": True}


class RAGSource(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_name: str
    chunk_index: int
    content: str
    page_number: Optional[int] = None
    similarity: float

    model_config = {"from_attributes": True}


class RAGQueryResponse(BaseModel):
    answer: str
    sources: list[RAGSource]
    tokens_used: int

    model_config = {"from_attributes": True}
