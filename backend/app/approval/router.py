"""
FastAPI router for the Human Approval System.
"""
from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sse_starlette.sse import EventSourceResponse
from sqlalchemy.ext.asyncio import AsyncSession
from redis.asyncio import Redis

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.database import get_db
from app.redis_client import get_redis
from app.approval.schemas import (
    ApprovalResponse,
    ApprovalActionRequest,
    ApprovalListResponse,
)
from app.approval import service as approval_service

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/", response_model=ApprovalListResponse)
async def list_pending_approvals(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve all pending approvals requiring human review for the current user."""
    items = await approval_service.get_pending_approvals(db, current_user.id)
    return ApprovalListResponse(
        items=[ApprovalResponse.model_validate(item) for item in items],
        total=len(items),
    )


@router.get("/{approval_id}", response_model=ApprovalResponse)
async def get_approval_details(
    approval_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get full details of a specific approval request."""
    try:
        req = await approval_service.get_approval(db, current_user.id, approval_id)
        return ApprovalResponse.model_validate(req)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.post("/{approval_id}/respond", response_model=ApprovalResponse)
async def respond_to_approval(
    approval_id: uuid.UUID,
    payload: ApprovalActionRequest,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    """
    Approve or reject a sensitive tool action.
    Resumes or cancels the paused AI execution accordingly.
    """
    try:
        req = await approval_service.respond_to_approval(
            db=db,
            redis=redis,
            user_id=current_user.id,
            approval_id=approval_id,
            decision=payload.decision,
            comment=payload.comment,
        )
        return ApprovalResponse.model_validate(req)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/stream/notifications")
async def stream_approval_notifications(
    request: Request,
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    """
    SSE stream providing real-time notification alerts whenever an agent pauses
    and requires human approval for a sensitive tool call.
    """
    channel_name = f"approvals:{current_user.id}"

    async def event_generator():
        pubsub = redis.pubsub()
        await pubsub.subscribe(channel_name)
        try:
            yield {
                "event": "connected",
                "data": json.dumps({"user_id": str(current_user.id), "status": "listening_for_approvals"}),
            }
            while True:
                if await request.is_disconnected():
                    break
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if message and message.get("type") == "message":
                    raw = message.get("data")
                    yield {"event": "approval_required", "data": str(raw)}
                await asyncio.sleep(0.1)
        finally:
            await pubsub.unsubscribe(channel_name)
            await pubsub.close()

    return EventSourceResponse(event_generator())
