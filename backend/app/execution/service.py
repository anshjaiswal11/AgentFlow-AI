"""
Service layer for the Execution module.

Handles business logic for creating, querying, cancelling, resuming,
and retrying agent executions. The actual ReAct loop is dispatched to
Celery via ``run_agent_task``.
"""

from __future__ import annotations

import logging
import math
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from redis.asyncio import Redis
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.execution.models import Execution, ExecutionStatus, ExecutionStep

logger = logging.getLogger(__name__)

# Redis key templates
_CANCEL_KEY = "execution:cancel:{execution_id}"
_RESUME_KEY = "execution:resume:{execution_id}"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _load_agent(db: AsyncSession, agent_id: uuid.UUID, user_id: uuid.UUID) -> Any:
    """Load agent and validate ownership.  Raises ValueError on failure."""
    # Import here to avoid circular dependencies
    from app.agents.models import Agent  # noqa: PLC0415

    result = await db.execute(
        select(Agent).where(and_(Agent.id == agent_id, Agent.user_id == user_id))
    )
    agent = result.scalar_one_or_none()
    if agent is None:
        raise ValueError(
            f"Agent {agent_id} not found or does not belong to user {user_id}."
        )
    return agent


async def _load_execution_owned(
    db: AsyncSession, execution_id: uuid.UUID, user_id: uuid.UUID
) -> Execution:
    """Load execution with ownership check.  Raises ValueError on failure."""
    result = await db.execute(
        select(Execution)
        .options(selectinload(Execution.steps))
        .where(and_(Execution.id == execution_id, Execution.user_id == user_id))
    )
    execution = result.scalar_one_or_none()
    if execution is None:
        raise ValueError(
            f"Execution {execution_id} not found or does not belong to user {user_id}."
        )
    return execution


# ---------------------------------------------------------------------------
# Public service functions
# ---------------------------------------------------------------------------


async def create_execution(
    db: AsyncSession,
    redis: Redis,
    user_id: uuid.UUID,
    agent_id: uuid.UUID,
    task: str,
    context: Optional[Dict[str, Any]] = None,
) -> Execution:
    """
    Validate agent ownership, create an Execution record in PENDING state,
    then enqueue the Celery task that will run the ReAct loop.

    Returns the newly created Execution ORM object.
    """
    # Validate agent ownership
    agent = await _load_agent(db, agent_id, user_id)

    # Create execution record
    execution = Execution(
        agent_id=agent_id,
        user_id=user_id,
        task=task,
        context=context,
        status=ExecutionStatus.PENDING,
    )
    db.add(execution)
    await db.commit()
    await db.refresh(execution)

    execution_id = str(execution.id)
    logger.info("Created execution %s for agent %s user %s", execution_id, agent_id, user_id)

    from app.config import settings
    # Dispatch Celery task if in production and broker available
    if settings.APP_ENV == "production":
        try:
            from app.execution.tasks import run_agent_task  # noqa: PLC0415
            if run_agent_task is not None:
                run_agent_task.apply_async(
                    args=[execution_id, str(agent_id), str(user_id)],
                    retry=False,
                )
                logger.info("Enqueued run_agent_task for execution %s", execution_id)
        except Exception as exc:
            logger.info("Celery broker unavailable (%s); execution handled by background runner.", exc)

    return execution


async def get_execution(
    db: AsyncSession,
    user_id: uuid.UUID,
    execution_id: uuid.UUID,
) -> Execution:
    """Return a single execution (with steps) owned by user_id."""
    return await _load_execution_owned(db, execution_id, user_id)


async def list_executions(
    db: AsyncSession,
    user_id: uuid.UUID,
    agent_id: Optional[uuid.UUID] = None,
    page: int = 1,
    page_size: int = 20,
    status_filter: Optional[ExecutionStatus] = None,
) -> Dict[str, Any]:
    """
    Return a paginated list of executions owned by user_id.

    Returns a dict compatible with ``ExecutionListResponse``.
    """
    page = max(1, page)
    page_size = max(1, min(100, page_size))

    conditions = [Execution.user_id == user_id]
    if agent_id is not None:
        conditions.append(Execution.agent_id == agent_id)
    if status_filter is not None:
        conditions.append(Execution.status == status_filter)

    # Count total
    count_result = await db.execute(
        select(func.count()).select_from(Execution).where(and_(*conditions))
    )
    total: int = count_result.scalar_one()

    # Fetch page
    offset = (page - 1) * page_size
    rows_result = await db.execute(
        select(Execution)
        .where(and_(*conditions))
        .order_by(Execution.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    items = list(rows_result.scalars().all())

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": math.ceil(total / page_size) if total else 0,
    }


async def cancel_execution(
    db: AsyncSession,
    redis: Redis,
    user_id: uuid.UUID,
    execution_id: uuid.UUID,
) -> Execution:
    """
    Set a cancellation flag in Redis so the running Celery task will stop
    at its next check, then mark the execution as CANCELLED.
    """
    execution = await _load_execution_owned(db, execution_id, user_id)

    if execution.status not in (ExecutionStatus.PENDING, ExecutionStatus.RUNNING):
        raise ValueError(
            f"Execution {execution_id} cannot be cancelled in state '{execution.status}'."
        )

    cancel_key = _CANCEL_KEY.format(execution_id=str(execution_id))
    await redis.set(cancel_key, "1", ex=3600)  # expire after 1 h just in case

    execution.status = ExecutionStatus.CANCELLED
    execution.completed_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(execution)

    logger.info("Cancelled execution %s", execution_id)
    return execution


async def resume_execution(
    db: AsyncSession,
    redis: Redis,
    user_id: uuid.UUID,
    execution_id: uuid.UUID,
) -> Execution:
    """
    Resume a WAITING_APPROVAL execution after the human has approved the
    pending tool call.  Re-enqueues a Celery task that calls engine.resume().
    """
    execution = await _load_execution_owned(db, execution_id, user_id)

    if execution.status != ExecutionStatus.WAITING_APPROVAL:
        raise ValueError(
            f"Execution {execution_id} is not in WAITING_APPROVAL state "
            f"(current: {execution.status})."
        )

    execution.status = ExecutionStatus.RUNNING
    await db.commit()

    if settings.APP_ENV == "production":
        try:
            from app.execution.tasks import resume_agent_task  # noqa: PLC0415
            if resume_agent_task is not None:
                resume_agent_task.apply_async(
                    args=[str(execution_id), str(execution.agent_id), str(user_id)],
                    retry=False,
                )
                logger.info("Enqueued resume_agent_task for execution %s", execution_id)
        except Exception as exc:
            logger.info("Celery broker unavailable (%s); resuming in background task.", exc)
    else:
        import asyncio
        from app.execution.tasks import resume_execution_core
        asyncio.create_task(resume_execution_core(execution_id, execution.agent_id, user_id))

    await db.refresh(execution)
    return execution


async def retry_execution(
    db: AsyncSession,
    redis: Redis,
    user_id: uuid.UUID,
    execution_id: uuid.UUID,
) -> Execution:
    """
    Retry a FAILED or CANCELLED execution by creating a fresh Execution
    record with the same agent and task, then enqueuing a new Celery task.

    Returns the **new** Execution.
    """
    original = await _load_execution_owned(db, execution_id, user_id)

    if original.status not in (ExecutionStatus.FAILED, ExecutionStatus.CANCELLED):
        raise ValueError(
            f"Only FAILED or CANCELLED executions can be retried "
            f"(current: {original.status})."
        )

    return await create_execution(
        db=db,
        redis=redis,
        user_id=user_id,
        agent_id=original.agent_id,
        task=original.task,
        context=original.context,
    )


async def get_execution_steps(
    db: AsyncSession,
    user_id: uuid.UUID,
    execution_id: uuid.UUID,
) -> List[ExecutionStep]:
    """Return all steps for an execution, asserting user ownership."""
    execution = await _load_execution_owned(db, execution_id, user_id)
    return execution.steps
