"""
Async service layer for the AI Agent Builder module.
"""
from __future__ import annotations

import math
import uuid
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.models import Agent
from app.agents.schemas import (
    AgentCreate,
    AgentResponse,
    AgentListResponse,
    AgentStats,
    AgentTemplate,
    AgentUpdate,
)

# ---------------------------------------------------------------------------
# Predefined templates
# ---------------------------------------------------------------------------

_TEMPLATES: List[AgentTemplate] = [
    AgentTemplate(
        id="research",
        name="Research Agent",
        description=(
            "Searches the web for information and summarises findings "
            "with cited sources."
        ),
        system_instructions=(
            "You are a thorough research assistant. When asked a question, "
            "search the web for up-to-date information, synthesise the results, "
            "and always cite your sources with URLs."
        ),
        llm_model="llama-3.1-8b-instant",
        temperature=0.3,
        max_tokens=4096,
        max_steps=15,
        memory_enabled=True,
        tools=["web_search", "file_reader"],
    ),
    AgentTemplate(
        id="coding",
        name="Coding Agent",
        description=(
            "Helps with programming tasks: writes, reviews, and debugs code."
        ),
        system_instructions=(
            "You are an expert software engineer. Help the user write clean, "
            "efficient, and well-documented code. Use the calculator tool for "
            "any numerical reasoning and file_reader to inspect provided files."
        ),
        llm_model="llama-3.1-70b-versatile",
        temperature=0.2,
        max_tokens=8192,
        max_steps=20,
        memory_enabled=True,
        tools=["calculator", "file_reader"],
    ),
    AgentTemplate(
        id="data_analyst",
        name="Data Analyst Agent",
        description=(
            "Analyses CSV data and produces statistical summaries and insights."
        ),
        system_instructions=(
            "You are a data analyst. Use the csv_analyzer tool to load and "
            "inspect datasets, and the calculator for derived metrics. "
            "Always explain your findings clearly with numbers."
        ),
        llm_model="mixtral-8x7b-32768",
        temperature=0.1,
        max_tokens=4096,
        max_steps=20,
        memory_enabled=False,
        tools=["csv_analyzer", "calculator"],
    ),
    AgentTemplate(
        id="customer_support",
        name="Customer Support Agent",
        description=(
            "Answers customer queries using the knowledge base and CRM data."
        ),
        system_instructions=(
            "You are a friendly and professional customer support representative. "
            "Use the file_reader tool to access product documentation and "
            "db_query to look up customer records. Always be polite and helpful."
        ),
        llm_model="llama-3.1-8b-instant",
        temperature=0.5,
        max_tokens=2048,
        max_steps=10,
        memory_enabled=True,
        tools=["file_reader", "db_query"],
    ),
    AgentTemplate(
        id="coordinator",
        name="Multi-Agent Coordinator",
        description=(
            "Orchestrates multiple specialized agents (Research, Coding, Analyst) "
            "to solve complex end-to-end multi-disciplinary projects."
        ),
        system_instructions=(
            "You are a master AI project coordinator. Break complex tasks down into "
            "sub-tasks and use the delegate_agent tool to assign research to the Research Agent, "
            "software development to the Coding Agent, or metrics to the Data Analyst. "
            "Synthesize all agent outputs into a unified, high-quality final result."
        ),
        llm_model="auto",
        temperature=0.2,
        max_tokens=8192,
        max_steps=25,
        memory_enabled=True,
        tools=["delegate_agent", "web_search", "calculator"],
    ),
]


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------


async def _get_agent_or_404(
    db: AsyncSession,
    agent_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Agent:
    """
    Retrieve an active agent that belongs to *user_id*.
    Raises 404 when not found, 403 when the agent belongs to another user.
    """
    result = await db.execute(
        select(Agent).where(Agent.id == agent_id)
    )
    agent: Optional[Agent] = result.scalar_one_or_none()

    if agent is None or not agent.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent {agent_id} not found.",
        )

    if agent.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this agent.",
        )

    return agent


def _to_response(agent: Agent, execution_count: int = 0) -> AgentResponse:
    return AgentResponse(
        id=agent.id,
        user_id=agent.user_id,
        name=agent.name,
        description=agent.description,
        system_instructions=agent.system_instructions,
        llm_model=agent.llm_model,
        temperature=agent.temperature,
        max_tokens=agent.max_tokens,
        max_steps=agent.max_steps,
        memory_enabled=agent.memory_enabled,
        tools=agent.tools or [],
        is_active=agent.is_active,
        created_at=agent.created_at,
        updated_at=agent.updated_at,
        execution_count=execution_count,
    )


# ---------------------------------------------------------------------------
# Public service functions
# ---------------------------------------------------------------------------


async def create_agent(
    db: AsyncSession,
    user_id: uuid.UUID,
    agent_create: AgentCreate,
) -> AgentResponse:
    """Create and persist a new agent owned by *user_id*."""
    agent = Agent(
        user_id=user_id,
        name=agent_create.name,
        description=agent_create.description,
        system_instructions=agent_create.system_instructions,
        llm_model=agent_create.llm_model,
        temperature=agent_create.temperature,
        max_tokens=agent_create.max_tokens,
        max_steps=agent_create.max_steps,
        memory_enabled=agent_create.memory_enabled,
        tools=agent_create.tools,
        is_active=True,
    )
    db.add(agent)
    await db.commit()
    await db.refresh(agent)
    return _to_response(agent)


async def get_agent(
    db: AsyncSession,
    agent_id: uuid.UUID,
    user_id: uuid.UUID,
) -> AgentResponse:
    """Return a single agent, verifying ownership."""
    agent = await _get_agent_or_404(db, agent_id, user_id)

    # Count executions (gracefully skip if Execution table is not yet migrated)
    execution_count = await _count_executions(db, agent_id)

    return _to_response(agent, execution_count)


async def list_agents(
    db: AsyncSession,
    user_id: uuid.UUID,
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
) -> AgentListResponse:
    """
    Return a paginated, optionally-filtered list of agents for *user_id*.

    *search* performs a case-insensitive LIKE match against agent name and
    description.
    """
    page = max(1, page)
    page_size = min(max(1, page_size), 100)
    offset = (page - 1) * page_size

    base_query = (
        select(Agent)
        .where(Agent.user_id == user_id, Agent.is_active.is_(True))
    )

    if search:
        pattern = f"%{search}%"
        base_query = base_query.where(
            Agent.name.ilike(pattern) | Agent.description.ilike(pattern)
        )

    # Total count
    count_result = await db.execute(
        select(func.count()).select_from(base_query.subquery())
    )
    total: int = count_result.scalar_one()

    # Paginated rows
    rows_result = await db.execute(
        base_query.order_by(Agent.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    agents: List[Agent] = list(rows_result.scalars().all())

    # Bulk-fetch execution counts for each agent
    exec_counts = await _bulk_execution_counts(db, [a.id for a in agents])

    return AgentListResponse(
        agents=[_to_response(a, exec_counts.get(a.id, 0)) for a in agents],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 1,
    )


async def update_agent(
    db: AsyncSession,
    agent_id: uuid.UUID,
    user_id: uuid.UUID,
    agent_update: AgentUpdate,
) -> AgentResponse:
    """Apply a partial update to an agent, verifying ownership."""
    agent = await _get_agent_or_404(db, agent_id, user_id)

    update_data = agent_update.model_dump(exclude_unset=True, exclude_none=False)

    for field, value in update_data.items():
        if value is not None or field in update_data:
            setattr(agent, field, value)

    await db.commit()
    await db.refresh(agent)

    execution_count = await _count_executions(db, agent_id)
    return _to_response(agent, execution_count)


async def delete_agent(
    db: AsyncSession,
    agent_id: uuid.UUID,
    user_id: uuid.UUID,
) -> None:
    """Soft-delete an agent (set is_active=False), verifying ownership."""
    agent = await _get_agent_or_404(db, agent_id, user_id)
    agent.is_active = False
    await db.commit()


def get_agent_templates() -> List[AgentTemplate]:
    """Return the list of predefined agent templates."""
    return _TEMPLATES


async def clone_agent(
    db: AsyncSession,
    agent_id: uuid.UUID,
    user_id: uuid.UUID,
) -> AgentResponse:
    """
    Clone an existing agent.

    The clone is owned by *user_id* (which may differ from the original owner
    only if the original owner explicitly shares the agent — not implemented
    here; for now, the caller must own the source agent).
    """
    source = await _get_agent_or_404(db, agent_id, user_id)

    clone = Agent(
        user_id=user_id,
        name=f"{source.name} (copy)",
        description=source.description,
        system_instructions=source.system_instructions,
        llm_model=source.llm_model,
        temperature=source.temperature,
        max_tokens=source.max_tokens,
        max_steps=source.max_steps,
        memory_enabled=source.memory_enabled,
        tools=list(source.tools or []),
        is_active=True,
    )
    db.add(clone)
    await db.commit()
    await db.refresh(clone)
    return _to_response(clone)


async def get_agent_stats(
    db: AsyncSession,
    agent_id: uuid.UUID,
    user_id: uuid.UUID,
) -> AgentStats:
    """Return execution statistics for an agent, verifying ownership."""
    # Ownership check
    await _get_agent_or_404(db, agent_id, user_id)

    # Lazily import Execution model to avoid circular imports at module load.
    try:
        from app.execution.models import Execution  # noqa: PLC0415

        total_result = await db.execute(
            select(func.count()).where(Execution.agent_id == agent_id)
        )
        total: int = total_result.scalar_one()

        success_result = await db.execute(
            select(func.count()).where(
                Execution.agent_id == agent_id,
                Execution.status == "completed",
            )
        )
        successful: int = success_result.scalar_one()

        failed_result = await db.execute(
            select(func.count()).where(
                Execution.agent_id == agent_id,
                Execution.status == "failed",
            )
        )
        failed: int = failed_result.scalar_one()

        pending_result = await db.execute(
            select(func.count()).where(
                Execution.agent_id == agent_id,
                Execution.status.in_(["pending", "running"]),
            )
        )
        pending: int = pending_result.scalar_one()

        # Average steps used
        avg_steps_result = await db.execute(
            select(func.avg(Execution.steps_used)).where(
                Execution.agent_id == agent_id
            )
        )
        avg_steps: float | None = avg_steps_result.scalar_one_or_none()

        # Last execution timestamp
        last_exec_result = await db.execute(
            select(func.max(Execution.created_at)).where(
                Execution.agent_id == agent_id
            )
        )
        last_executed_at = last_exec_result.scalar_one_or_none()

    except Exception:  # noqa: BLE001 — Execution table may not exist yet
        total = successful = failed = pending = 0
        avg_steps = None
        last_executed_at = None

    success_rate = (successful / total) if total > 0 else 0.0

    return AgentStats(
        agent_id=agent_id,
        total_executions=total,
        successful_executions=successful,
        failed_executions=failed,
        pending_executions=pending,
        success_rate=round(success_rate, 4),
        avg_steps_used=round(avg_steps, 2) if avg_steps is not None else None,
        last_executed_at=last_executed_at,
    )


# ---------------------------------------------------------------------------
# Private helpers for execution counts
# ---------------------------------------------------------------------------


async def _count_executions(db: AsyncSession, agent_id: uuid.UUID) -> int:
    try:
        from app.execution.models import Execution  # noqa: PLC0415

        result = await db.execute(
            select(func.count()).where(Execution.agent_id == agent_id)
        )
        return result.scalar_one()
    except Exception:  # noqa: BLE001
        return 0


async def _bulk_execution_counts(
    db: AsyncSession,
    agent_ids: List[uuid.UUID],
) -> dict[uuid.UUID, int]:
    if not agent_ids:
        return {}
    try:
        from app.execution.models import Execution  # noqa: PLC0415

        result = await db.execute(
            select(Execution.agent_id, func.count(Execution.id).label("cnt"))
            .where(Execution.agent_id.in_(agent_ids))
            .group_by(Execution.agent_id)
        )
        return {row.agent_id: row.cnt for row in result}
    except Exception:  # noqa: BLE001
        return {}
