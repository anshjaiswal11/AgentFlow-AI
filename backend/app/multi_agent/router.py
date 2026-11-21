"""
Multi-Agent Orchestration Router — connect and orchestrate multiple AI agents
working together via pipelines, delegations, and swarms.
"""
from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from redis.asyncio import Redis

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.database import get_db
from app.redis_client import get_redis
from app.agents.models import Agent
from app.execution.engine import AgentExecutionEngine, SSEPublisher
from app.execution import service as execution_service

logger = logging.getLogger(__name__)

router = APIRouter()


class MultiAgentPipelineRequest(BaseModel):
    pipeline_name: Optional[str] = Field("Multi-Agent Collaborative Workflow", description="Name of the multi-agent pipeline")
    agent_ids: List[uuid.UUID] = Field(..., min_length=2, max_length=10, description="Ordered list of agent IDs to chain")
    initial_prompt: str = Field(..., min_length=1, description="Initial project task for the first agent")


class PipelineStageResult(BaseModel):
    stage_number: int
    agent_id: uuid.UUID
    agent_name: str
    agent_role: str
    stage_input: str
    stage_output: str
    duration_ms: int
    execution_id: str


class MultiAgentPipelineResponse(BaseModel):
    pipeline_id: str
    pipeline_name: str
    total_stages: int
    total_duration_ms: int
    stages: List[PipelineStageResult]
    final_output: str
    completed_at: str


class MultiAgentCollaborateRequest(BaseModel):
    coordinator_agent_id: uuid.UUID = Field(..., description="Lead coordinator agent ID")
    sub_agent_ids: List[uuid.UUID] = Field(default_factory=list, description="Optional team members to make available")
    task: str = Field(..., min_length=1, description="Complex task requiring multi-agent collaboration")


class AgentTopologyNode(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    model: str
    tools: List[str]
    capabilities: List[str]


class AgentTopologyEdge(BaseModel):
    source: uuid.UUID
    target: uuid.UUID
    relationship: str


class WorkspaceTopologyResponse(BaseModel):
    agents: List[AgentTopologyNode]
    connections: List[AgentTopologyEdge]
    total_agents: int


@router.post("/pipeline", response_model=MultiAgentPipelineResponse)
async def run_multi_agent_pipeline(
    payload: MultiAgentPipelineRequest,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    """
    Connect multiple agents into a staged pipeline.
    Output of Agent N is seamlessly passed as the refined input context to Agent N+1.
    Example: Research Agent -> Coding Agent -> Reviewer Agent.
    """
    pipeline_id = f"pipe_{uuid.uuid4().hex[:10]}"
    stages: List[PipelineStageResult] = []
    current_input = payload.initial_prompt
    start_total = time.monotonic()

    # Load all agents
    agents_map: Dict[uuid.UUID, Agent] = {}
    for aid in payload.agent_ids:
        res = await db.execute(select(Agent).where(Agent.id == aid))
        agent_obj = res.scalar_one_or_none()
        if not agent_obj:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Agent with ID '{aid}' not found in workspace.",
            )
        agents_map[aid] = agent_obj

    # Execute chain
    for idx, aid in enumerate(payload.agent_ids, 1):
        agent = agents_map[aid]
        stage_start = time.monotonic()

        # Format prompt with context from previous stage
        if idx == 1:
            stage_prompt = current_input
        else:
            prev_agent = agents_map[payload.agent_ids[idx - 2]]
            stage_prompt = (
                f"You are stage {idx} in a multi-agent team. "
                f"Previous output from [{prev_agent.name}]:\n\n{current_input}\n\n"
                f"Your task: Build upon, implement, or refine this output based on your role."
            )

        exec_rec = await execution_service.create_execution(
            db=db,
            redis=redis,
            user_id=current_user.id,
            agent_id=agent.id,
            task=stage_prompt,
            context={"pipeline_id": pipeline_id, "stage": idx},
        )

        sse_pub = SSEPublisher(redis=redis, execution_id=str(exec_rec.id))
        engine = AgentExecutionEngine()

        try:
            stage_output = await engine.execute(
                execution_id=str(exec_rec.id),
                agent=agent,
                task=stage_prompt,
                db=db,
                redis=redis,
                sse_publisher=sse_pub,
            )
        except Exception as exc:
            logger.exception("Pipeline stage %d failed: %s", idx, exc)
            stage_output = f"Stage execution failed: {exc}"

        duration_ms = int((time.monotonic() - stage_start) * 1000)

        stages.append(PipelineStageResult(
            stage_number=idx,
            agent_id=agent.id,
            agent_name=agent.name,
            agent_role=getattr(agent, "description", "") or "Specialist Agent",
            stage_input=stage_prompt[:300] + ("..." if len(stage_prompt) > 300 else ""),
            stage_output=stage_output,
            duration_ms=duration_ms,
            execution_id=str(exec_rec.id),
        ))

        # Forward output to next agent
        current_input = stage_output

    total_duration_ms = int((time.monotonic() - start_total) * 1000)

    return MultiAgentPipelineResponse(
        pipeline_id=pipeline_id,
        pipeline_name=payload.pipeline_name or "Multi-Agent Pipeline",
        total_stages=len(stages),
        total_duration_ms=total_duration_ms,
        stages=stages,
        final_output=current_input,
        completed_at=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/topology", response_model=WorkspaceTopologyResponse)
async def get_workspace_topology(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Get the topology of agents in the workspace, their tool relationships,
    and delegation edges.
    """
    res = await db.execute(select(Agent).where(Agent.user_id == current_user.id))
    agents = res.scalars().all()

    nodes: List[AgentTopologyNode] = []
    edges: List[AgentTopologyEdge] = []

    for a in agents:
        tools = getattr(a, "tools", []) or []
        caps = []
        if "web_search" in tools: caps.append("Internet Research")
        if "calculator" in tools: caps.append("Math & Computation")
        if "file_reader" in tools: caps.append("Document Analysis")
        if "csv_analyzer" in tools: caps.append("Data Analytics")
        if "db_query" in tools: caps.append("Database Querying")
        if "delegate_agent" in tools: caps.append("Multi-Agent Delegation")

        nodes.append(AgentTopologyNode(
            id=a.id,
            name=a.name,
            description=a.description or "",
            model=getattr(a, "llm_model", "auto") or "auto",
            tools=tools,
            capabilities=caps,
        ))

        # If agent has delegate_agent, it connects to all other agents in workspace
        if "delegate_agent" in tools:
            for target in agents:
                if target.id != a.id:
                    edges.append(AgentTopologyEdge(
                        source=a.id,
                        target=target.id,
                        relationship="delegates_to",
                    ))

    return WorkspaceTopologyResponse(
        agents=nodes,
        connections=edges,
        total_agents=len(nodes),
    )
