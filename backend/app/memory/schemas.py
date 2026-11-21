"""
Pydantic v2 schemas for the AI Memory System.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.memory.models import MemoryType


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class MemoryCreate(BaseModel):
    key: str = Field(
        ...,
        min_length=1,
        max_length=512,
        description="Semantic key / label for this memory.",
    )
    content: str = Field(..., min_length=1, description="Memory content.")
    memory_type: MemoryType = Field(
        default=MemoryType.FACT,
        description="Categorisation of the memory.",
    )
    importance: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Importance weight between 0 (low) and 1 (high).",
    )
    agent_id: Optional[uuid.UUID] = Field(
        default=None,
        description="Scope this memory to a specific agent. Omit for user-global memories.",
    )
    expires_at: Optional[datetime] = Field(
        default=None,
        description="Optional expiry timestamp (UTC). None means never expire.",
    )

    model_config = {"from_attributes": True}


class MemoryUpdate(BaseModel):
    content: Optional[str] = Field(default=None, min_length=1)
    memory_type: Optional[MemoryType] = None
    importance: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    expires_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class MemoryResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    agent_id: Optional[uuid.UUID] = None
    key: str
    content: str
    memory_type: MemoryType
    importance: float
    access_count: int
    last_accessed_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Search schemas
# ---------------------------------------------------------------------------

class MemorySearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Natural-language search query.")
    limit: int = Field(default=10, ge=1, le=100)
    threshold: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Minimum cosine similarity score (0–1).",
    )
    agent_id: Optional[uuid.UUID] = Field(
        default=None,
        description="Filter results to a specific agent. Omit for user-global search.",
    )

    model_config = {"from_attributes": True}


class MemorySearchResult(BaseModel):
    memory: MemoryResponse
    similarity: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Cosine similarity score between query and memory embeddings.",
    )

    model_config = {"from_attributes": True}


class MemoryListResponse(BaseModel):
    items: list[MemoryResponse]
    total: int
    page: int
    page_size: int

    model_config = {"from_attributes": True}
