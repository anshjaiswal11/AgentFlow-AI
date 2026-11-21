"""
FastAPI router for Real-Time Execution Monitoring & Observability.
"""
from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sse_starlette.sse import EventSourceResponse
from sqlalchemy import select, func, desc, and_
from sqlalchemy.ext.asyncio import AsyncSession
from redis.asyncio import Redis

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.database import get_db
from app.redis_client import get_redis
from app.execution.models import Execution, ExecutionStep, ExecutionStatus
from app.approval.models import ApprovalRequest, ApprovalStatus
from app.agents.models import Agent

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/dashboard")
async def get_monitoring_dashboard(
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    """
    Real-time monitoring telemetry for the user's workspace:
    - Active running executions
    - Pending human approval requests
    - System health (Database, Redis)
    - Recent errors and execution failures
    """
    # Active executions count
    active_res = await db.execute(
        select(func.count(Execution.id)).where(
            and_(Execution.user_id == current_user.id, Execution.status == ExecutionStatus.RUNNING)
        )
    )
    active_count = active_res.scalar() or 0

    # Pending approvals count
    pending_appr_res = await db.execute(
        select(func.count(ApprovalRequest.id)).where(
            and_(ApprovalRequest.user_id == current_user.id, ApprovalRequest.status == ApprovalStatus.PENDING)
        )
    )
    pending_approvals_count = pending_appr_res.scalar() or 0

    # Total agents created
    agents_count_res = await db.execute(
        select(func.count(Agent.id)).where(Agent.user_id == current_user.id)
    )
    agents_count = agents_count_res.scalar() or 0

    # Recent execution failures
    failed_res = await db.execute(
        select(Execution)
        .where(and_(Execution.user_id == current_user.id, Execution.status == ExecutionStatus.FAILED))
        .order_by(desc(Execution.created_at))
        .limit(5)
    )
    failed_executions = [
        {
            "id": str(e.id),
            "agent_id": str(e.agent_id),
            "task": e.task,
            "error": e.error,
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in failed_res.scalars().all()
    ]

    # Redis ping check
    redis_healthy = False
    try:
        await redis.ping()
        redis_healthy = True
    except Exception:
        pass

    return {
        "status": "online",
        "active_executions": active_count,
        "pending_approvals": pending_approvals_count,
        "total_agents": agents_count,
        "services": {
            "database": "connected",
            "redis": "connected" if redis_healthy else "disconnected",
        },
        "recent_errors": failed_executions,
    }


@router.get("/executions/{execution_id}/timeline")
async def get_execution_timeline(
    execution_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Fetch an ordered timeline of all steps taken during an agent's execution.
    Shows thoughts, tool calls, tool outputs, tokens, duration, and status.
    """
    exec_res = await db.execute(
        select(Execution).where(and_(Execution.id == execution_id, Execution.user_id == current_user.id))
    )
    execution = exec_res.scalar_one_or_none()
    if not execution:
        raise HTTPException(status_code=404, detail="Execution not found.")

    steps_res = await db.execute(
        select(ExecutionStep)
        .where(ExecutionStep.execution_id == execution_id)
        .order_by(ExecutionStep.step_number.asc())
    )
    steps = steps_res.scalars().all()

    timeline_items = []
    for s in steps:
        timeline_items.append({
            "step_id": str(s.id),
            "step_number": s.step_number,
            "step_type": s.step_type.value if hasattr(s.step_type, "value") else str(s.step_type),
            "status": s.status.value if hasattr(s.status, "value") else str(s.status),
            "content": s.content,
            "tool_name": s.tool_name,
            "tool_input": s.tool_input,
            "tool_output": s.tool_output,
            "tokens_used": s.tokens_used,
            "duration_ms": s.duration_ms,
            "error": s.error,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        })

    return {
        "execution_id": str(execution.id),
        "task": execution.task,
        "status": execution.status.value if hasattr(execution.status, "value") else str(execution.status),
        "total_steps": execution.total_steps,
        "total_tokens": execution.total_tokens,
        "estimated_cost": execution.estimated_cost,
        "started_at": execution.started_at.isoformat() if execution.started_at else None,
        "completed_at": execution.completed_at.isoformat() if execution.completed_at else None,
        "steps": timeline_items,
    }


@router.get("/executions/{execution_id}/stream")
async def stream_execution_monitoring(
    execution_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    """
    SSE stream dedicated to monitoring an active execution step-by-step.
    """
    exec_res = await db.execute(
        select(Execution).where(and_(Execution.id == execution_id, Execution.user_id == current_user.id))
    )
    if not exec_res.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Execution not found.")

    channel_name = f"execution:{execution_id}"

    async def event_generator():
        pubsub = redis.pubsub()
        await pubsub.subscribe(channel_name)
        try:
            yield {"event": "connected", "data": json.dumps({"monitoring": str(execution_id)})}
            while True:
                if await request.is_disconnected():
                    break
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if message and message.get("type") == "message":
                    yield {"event": "update", "data": str(message.get("data"))}
                await asyncio.sleep(0.1)
        finally:
            await pubsub.unsubscribe(channel_name)
            await pubsub.close()

    return EventSourceResponse(event_generator())
