"""
Execution Router — manages agent execution endpoints and real-time SSE streaming.
"""
from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status, BackgroundTasks
from sse_starlette.sse import EventSourceResponse
from sqlalchemy.ext.asyncio import AsyncSession
from redis.asyncio import Redis

from app.config import settings
from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.database import get_db
from app.redis_client import get_redis
from app.execution.models import ExecutionStatus
from app.execution.schemas import (
    ExecutionCreate,
    ExecutionResponse,
    ExecutionListResponse,
)
from app.execution import service as execution_service
from app.execution.tasks import run_execution_core, run_agent_task

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/", response_model=ExecutionResponse, status_code=status.HTTP_201_CREATED)
async def create_execution(
    payload: ExecutionCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    """
    Start an AI agent execution for a given task.
    Dispatches to Celery or an async background task.
    """
    execution = await execution_service.create_execution(
        db=db,
        redis=redis,
        user_id=current_user.id,
        agent_id=payload.agent_id,
        task=payload.task,
        context=payload.context or {},
    )

    # Dispatch execution: Celery when in production, otherwise FastAPI background task
    dispatched_celery = False
    if settings.APP_ENV == "production" and run_agent_task is not None:
        try:
            run_agent_task.apply_async(
                args=[str(execution.id), str(payload.agent_id), str(current_user.id)],
                retry=False,
            )
            dispatched_celery = True
        except Exception as exc:
            logger.warning("Celery dispatch failed (%s), running in background task.", exc)

    if not dispatched_celery:
        asyncio.create_task(run_execution_core(execution.id, payload.agent_id, current_user.id))

    # Return initial execution state
    return await execution_service.get_execution(db, current_user.id, execution.id)


@router.get("/", response_model=ExecutionListResponse)
async def list_executions(
    agent_id: Optional[uuid.UUID] = Query(None, description="Filter by agent ID"),
    status: Optional[ExecutionStatus] = Query(None, description="Filter by execution status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List executions belonging to the authenticated user with optional filtering."""
    return await execution_service.list_executions(
        db=db,
        user_id=current_user.id,
        agent_id=agent_id,
        status_filter=status,
        page=page,
        page_size=page_size,
    )


@router.get("/{execution_id}", response_model=ExecutionResponse)
async def get_execution(
    execution_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get full details of an execution including all intermediate ReAct steps."""
    return await execution_service.get_execution(db, current_user.id, execution_id)


@router.delete("/{execution_id}", status_code=status.HTTP_200_OK)
async def cancel_execution(
    execution_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    """Cancel an in-progress execution."""
    return await execution_service.cancel_execution(db, redis, current_user.id, execution_id)


@router.post("/{execution_id}/retry", response_model=ExecutionResponse)
async def retry_execution(
    execution_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    """Retry a failed or cancelled execution."""
    execution = await execution_service.retry_execution(db, redis, current_user.id, execution_id)
    background_tasks.add_task(run_execution_core, execution.id, execution.agent_id, current_user.id)
    return execution


@router.post("/{execution_id}/resume", response_model=ExecutionResponse)
async def resume_execution(
    execution_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    """Resume an execution from its last saved checkpoint (e.g. after approval)."""
    execution = await execution_service.resume_execution(db, redis, current_user.id, execution_id)
    background_tasks.add_task(run_execution_core, execution.id, execution.agent_id, current_user.id)
    return execution


@router.get("/{execution_id}/stream")
async def stream_execution(
    execution_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    """
    Real-time Server-Sent Events (SSE) stream for an execution.
    Streams thought steps, tool calls, tool results, and final answers as they happen.
    """
    # Verify ownership
    await execution_service.get_execution(db, current_user.id, execution_id)

    channel_name = f"execution:{execution_id}"

    async def event_generator():
        pubsub = redis.pubsub()
        await pubsub.subscribe(channel_name)
        try:
            # Yield initial connected event
            yield {
                "event": "connected",
                "data": json.dumps({"execution_id": str(execution_id), "status": "streaming"}),
            }

            while True:
                if await request.is_disconnected():
                    logger.info("Client disconnected from SSE stream for %s", execution_id)
                    break

                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if message and message.get("type") == "message":
                    raw_data = message.get("data")
                    try:
                        parsed = json.loads(raw_data)
                        yield {
                            "event": parsed.get("event", "update"),
                            "data": json.dumps(parsed.get("data", {})),
                        }
                        # If execution finished, stop the stream
                        if parsed.get("event") in ("completed", "failed", "cancelled"):
                            break
                    except Exception:
                        yield {"event": "message", "data": str(raw_data)}

                await asyncio.sleep(0.1)

        finally:
            await pubsub.unsubscribe(channel_name)
            await pubsub.close()

    return EventSourceResponse(event_generator())
