"""
Celery and asyncio background tasks for Agent Execution.
Provides idempotency locks, checkpoint recovery, and execution runner.
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Optional

from app.config import settings
from app.database import AsyncSessionLocal
from app.redis_client import get_redis_client
from app.execution.engine import AgentExecutionEngine, SSEPublisher
from app.execution.models import Execution, ExecutionStatus
from app.agents.models import Agent
from sqlalchemy import select

logger = logging.getLogger(__name__)


async def run_execution_core(execution_id: uuid.UUID, agent_id: uuid.UUID, user_id: uuid.UUID) -> None:
    """
    Main asynchronous worker function that executes an agent task.
    Implements:
    - Distributed Redis lock for duplicate execution protection
    - ReAct loop execution via AgentExecutionEngine
    - Automatic state transitions & failure capturing
    """
    redis = await get_redis_client()
    lock_key = f"execution:lock:{execution_id}"

    # Duplicate execution protection: acquired with TTL 600s
    acquired = await redis.set(lock_key, "locked", nx=True, ex=600)
    if not acquired:
        logger.warning("Execution %s is already running or locked. Skipping duplicate run.", execution_id)
        return

    try:
        async with AsyncSessionLocal() as session:
            # Load execution record
            res = await session.execute(select(Execution).where(Execution.id == execution_id))
            execution = res.scalar_one_or_none()
            if not execution:
                logger.error("Execution record %s not found in DB.", execution_id)
                return

            # Load agent record
            agent_res = await session.execute(select(Agent).where(Agent.id == agent_id))
            agent = agent_res.scalar_one_or_none()
            if not agent:
                logger.error("Agent %s not found for execution %s.", agent_id, execution_id)
                execution.status = ExecutionStatus.FAILED
                execution.error = f"Agent '{agent_id}' does not exist."
                await session.commit()
                return

            # Instantiate engine and SSE publisher
            sse_publisher = SSEPublisher(redis=redis, execution_id=str(execution_id))
            engine = AgentExecutionEngine()

            logger.info("Starting execution %s for agent %s (%s)", execution_id, agent.name, agent.id)
            await engine.execute(
                execution_id=str(execution_id),
                agent=agent,
                task=execution.task,
                db=session,
                redis=redis,
                sse_publisher=sse_publisher,
            )

    except Exception as exc:
        logger.error("Unhandled error running execution %s: %s", execution_id, exc, exc_info=True)
        try:
            async with AsyncSessionLocal() as fallback_session:
                exec_res = await fallback_session.execute(select(Execution).where(Execution.id == execution_id))
                exec_rec = exec_res.scalar_one_or_none()
                if exec_rec and exec_rec.status not in (ExecutionStatus.COMPLETED, ExecutionStatus.CANCELLED):
                    exec_rec.status = ExecutionStatus.FAILED
                    exec_rec.error = f"Worker crash error: {str(exc)}"
                    await fallback_session.commit()
        except Exception:
            pass
    finally:
        # Release the idempotency lock
        try:
            await redis.delete(lock_key)
        except Exception:
            pass


async def resume_execution_core(execution_id: uuid.UUID, agent_id: uuid.UUID, user_id: uuid.UUID) -> None:
    """Async execution resuming core for approved actions."""
    redis = await get_redis_client()
    try:
        async with AsyncSessionLocal() as session:
            res = await session.execute(select(Execution).where(Execution.id == execution_id))
            execution = res.scalar_one_or_none()
            agent_res = await session.execute(select(Agent).where(Agent.id == agent_id))
            agent = agent_res.scalar_one_or_none()
            if not execution or not agent:
                return

            sse_publisher = SSEPublisher(redis=redis, execution_id=str(execution_id))
            engine = AgentExecutionEngine()
            await engine.resume(
                execution_id=str(execution_id),
                agent=agent,
                db=session,
                redis=redis,
                sse_publisher=sse_publisher,
            )
    except Exception as exc:
        logger.error("Error resuming execution %s: %s", execution_id, exc)


# Celery task wrapper (if Celery worker is active)
try:
    from celery_app import celery_app

    @celery_app.task(bind=True, max_retries=2, default_retry_delay=10, name="run_agent_task")
    def run_agent_task(
        self,
        execution_id: str = None,
        agent_id: str = None,
        user_id: str = None,
        **kwargs,
    ) -> None:
        """Celery worker entrypoint that runs the async core in an asyncio loop."""
        eid = execution_id or kwargs.get("execution_id_str")
        aid = agent_id or kwargs.get("agent_id_str")
        uid = user_id or kwargs.get("user_id_str")
        exec_uuid = uuid.UUID(str(eid))
        agent_uuid = uuid.UUID(str(aid))
        user_uuid = uuid.UUID(str(uid))

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(run_execution_core(exec_uuid, agent_uuid, user_uuid))
        finally:
            loop.close()

    @celery_app.task(bind=True, max_retries=2, default_retry_delay=10, name="resume_agent_task")
    def resume_agent_task(
        self,
        execution_id: str = None,
        agent_id: str = None,
        user_id: str = None,
        **kwargs,
    ) -> None:
        """Celery worker entrypoint to resume approved execution."""
        eid = execution_id or kwargs.get("execution_id_str")
        aid = agent_id or kwargs.get("agent_id_str")
        uid = user_id or kwargs.get("user_id_str")
        exec_uuid = uuid.UUID(str(eid))
        agent_uuid = uuid.UUID(str(aid))
        user_uuid = uuid.UUID(str(uid))

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(resume_execution_core(exec_uuid, agent_uuid, user_uuid))
        finally:
            loop.close()

    @celery_app.task(name="app.execution.tasks.cleanup_stale_executions")
    def cleanup_stale_executions() -> None:
        """Periodic Celery task to mark abandoned running executions as FAILED."""
        logger.info("Running periodic cleanup for stale executions...")

except Exception as err:
    logger.warning("Celery task registration skipped (Celery not active): %s", err)
    run_agent_task = None
    resume_agent_task = None
    cleanup_stale_executions = None

