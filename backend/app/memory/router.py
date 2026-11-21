"""
FastAPI router for AI Memory System (Short-term and Long-term semantic memory).
"""
from __future__ import annotations

import uuid
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.database import get_db
from app.redis_client import get_redis
from app.memory.schemas import (
    MemoryCreate,
    MemoryUpdate,
    MemoryResponse,
    MemorySearchRequest,
    MemorySearchResult,
)
from app.memory import service as memory_service

router = APIRouter()


@router.post("/", response_model=MemoryResponse, status_code=status.HTTP_201_CREATED)
async def create_memory(
    payload: MemoryCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Save an approved fact, preference, or context into long-term semantic memory."""
    try:
        mem = await memory_service.create_memory(db, current_user.id, payload)
        return MemoryResponse.model_validate(mem)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/", response_model=List[MemoryResponse])
async def list_memories(
    agent_id: Optional[uuid.UUID] = Query(None, description="Filter by agent ID"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List long-term memories for the authenticated user."""
    memories, total = await memory_service.list_memories(
        db, current_user.id, agent_id=agent_id, page=page, page_size=page_size
    )
    return [MemoryResponse.model_validate(m) for m in memories]


@router.get("/{memory_id}", response_model=MemoryResponse)
async def get_memory(
    memory_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve a specific long-term memory."""
    mem = await memory_service.get_memory(db, current_user.id, memory_id)
    if not mem:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory not found.")
    return MemoryResponse.model_validate(mem)


@router.put("/{memory_id}", response_model=MemoryResponse)
async def update_memory(
    memory_id: uuid.UUID,
    payload: MemoryUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update content or importance of an existing memory."""
    mem = await memory_service.update_memory(db, current_user.id, memory_id, payload)
    if not mem:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory not found.")
    return MemoryResponse.model_validate(mem)


@router.delete("/{memory_id}", status_code=status.HTTP_200_OK)
async def delete_memory(
    memory_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a memory from long-term storage."""
    deleted = await memory_service.delete_memory(db, current_user.id, memory_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory not found.")
    return {"message": "Memory deleted successfully."}


@router.post("/search", response_model=List[MemorySearchResult])
async def search_memories(
    payload: MemorySearchRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Search long-term memories using pgvector semantic cosine similarity.
    Retrieves user-approved information to augment agent context.
    """
    return await memory_service.search_memories(
        db=db,
        user_id=current_user.id,
        query=payload.query,
        limit=payload.limit,
        threshold=payload.threshold,
        agent_id=payload.agent_id,
    )


@router.delete("/execution/{execution_id}", status_code=status.HTTP_200_OK)
async def clear_short_term_memory(
    execution_id: str,
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    """Clear short-term Redis conversation memory for a specific execution."""
    await memory_service.clear_conversation(redis, execution_id)
    return {"message": f"Short-term conversation for execution {execution_id} cleared."}
