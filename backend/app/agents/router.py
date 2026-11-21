"""
FastAPI router for the AI Agent Builder module.

Prefix  : /agents
Tags    : ["Agents"]
Auth    : Bearer JWT (get_current_active_user dependency on every endpoint)
"""
from __future__ import annotations

import uuid
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents import service
from app.agents.schemas import (
    AgentCreate,
    AgentListResponse,
    AgentResponse,
    AgentStats,
    AgentTemplate,
    AgentUpdate,
)
from app.auth.dependencies import get_current_active_user
from app.auth.models import User
from app.database import get_db

router = APIRouter(tags=["Agents"])

# ---------------------------------------------------------------------------
# Type aliases for DI
# ---------------------------------------------------------------------------

DBDep = Annotated[AsyncSession, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_active_user)]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/",
    response_model=AgentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new agent",
)
async def create_agent(
    agent_create: AgentCreate,
    db: DBDep,
    current_user: CurrentUser,
) -> AgentResponse:
    """
    Create a new AI agent owned by the authenticated user.

    - **name**: required, up to 100 characters.
    - **tools**: must be from the allowed list (`calculator`, `web_search`,
      `file_reader`, `csv_analyzer`, `db_query`).
    - **temperature**: float between 0.0 and 2.0.
    - **max_tokens**: integer between 1 and 8192.
    - **max_steps**: integer between 1 and 50.
    """
    return await service.create_agent(db, current_user.id, agent_create)


@router.get(
    "/",
    response_model=AgentListResponse,
    status_code=status.HTTP_200_OK,
    summary="List agents",
)
async def list_agents(
    db: DBDep,
    current_user: CurrentUser,
    page: Annotated[int, Query(ge=1, description="Page number (1-indexed).")] = 1,
    page_size: Annotated[
        int, Query(ge=1, le=100, description="Results per page.")
    ] = 20,
    search: Annotated[
        Optional[str],
        Query(description="Case-insensitive search on name / description."),
    ] = None,
) -> AgentListResponse:
    """Return a paginated list of the caller's agents, optionally filtered by *search*."""
    return await service.list_agents(
        db,
        user_id=current_user.id,
        page=page,
        page_size=page_size,
        search=search,
    )


@router.get(
    "/templates",
    response_model=List[AgentTemplate],
    status_code=status.HTTP_200_OK,
    summary="Get predefined agent templates",
)
async def get_templates(
    current_user: CurrentUser,  # auth required so bots cannot enumerate templates
) -> List[AgentTemplate]:
    """
    Return the list of built-in agent templates.

    Templates provide a quick starting point; use the **create agent** endpoint
    with the template's fields to instantiate one.
    """
    return service.get_agent_templates()


@router.get(
    "/{agent_id}",
    response_model=AgentResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a single agent",
)
async def get_agent(
    agent_id: uuid.UUID,
    db: DBDep,
    current_user: CurrentUser,
) -> AgentResponse:
    """Return full details for one agent.  Raises **404** if not found and **403** if not owned by the caller."""
    return await service.get_agent(db, agent_id, current_user.id)


@router.put(
    "/{agent_id}",
    response_model=AgentResponse,
    status_code=status.HTTP_200_OK,
    summary="Update an agent",
)
async def update_agent(
    agent_id: uuid.UUID,
    agent_update: AgentUpdate,
    db: DBDep,
    current_user: CurrentUser,
) -> AgentResponse:
    """
    Partially update an agent.

    Only the fields present in the request body are changed; omitted fields
    keep their current values.
    """
    return await service.update_agent(db, agent_id, current_user.id, agent_update)


@router.delete(
    "/{agent_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete (soft-delete) an agent",
)
async def delete_agent(
    agent_id: uuid.UUID,
    db: DBDep,
    current_user: CurrentUser,
):
    """
    Soft-delete an agent by setting `is_active = False`.

    The agent and its execution history are retained in the database but
    will no longer appear in list results or be executable.
    """
    await service.delete_agent(db, agent_id, current_user.id)
    return {"message": "Agent deleted successfully."}


@router.post(
    "/{agent_id}/clone",
    response_model=AgentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Clone an agent",
)
async def clone_agent(
    agent_id: uuid.UUID,
    db: DBDep,
    current_user: CurrentUser,
) -> AgentResponse:
    """
    Create a copy of an existing agent.

    The clone is owned by the authenticated user and gets the name
    `"<original name> (copy)"`.  All settings and tools are duplicated;
    execution history is **not** copied.
    """
    return await service.clone_agent(db, agent_id, current_user.id)


@router.get(
    "/{agent_id}/stats",
    response_model=AgentStats,
    status_code=status.HTTP_200_OK,
    summary="Get agent execution statistics",
)
async def get_agent_stats(
    agent_id: uuid.UUID,
    db: DBDep,
    current_user: CurrentUser,
) -> AgentStats:
    """
    Return aggregate execution statistics for an agent:

    - Total, successful, failed and pending execution counts.
    - Success rate (0.0 – 1.0).
    - Average steps used per execution.
    - Timestamp of the most recent execution.
    """
    return await service.get_agent_stats(db, agent_id, current_user.id)
