"""
Delegate Agent Tool — enables an agent to connect with and delegate subtasks
to other AI agents in the user's workspace.
"""
from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field

from app.tools.base import BaseTool, ToolResult
from app.database import AsyncSessionLocal
from app.agents.models import Agent
from sqlalchemy import select

logger = logging.getLogger(__name__)


class DelegateAgentInput(BaseModel):
    agent_name: str = Field(
        ...,
        description="Name or ID of the target agent to call (e.g. 'Coding Agent', 'Research Agent', 'Data Analyst Agent').",
        min_length=1,
    )
    subtask: str = Field(
        ...,
        description="The detailed task or prompt instruction to delegate to the target agent.",
        min_length=1,
    )


class DelegateAgentTool(BaseTool):
    name = "delegate_agent"
    description = (
        "Delegates a subtask to another specialized AI agent in your workspace "
        "(e.g., Coding Agent, Research Agent, Data Analyst Agent) and receives its response. "
        "Allows multiple agents to collaborate on complex multi-step workflows."
    )
    input_schema = DelegateAgentInput
    requires_approval = False

    async def execute(self, input_data: Dict[str, Any], user_id: str) -> ToolResult:
        try:
            validated = self.validate_input(input_data)
        except ValueError as exc:
            return ToolResult(success=False, output=None, error=str(exc))

        target_name = validated.agent_name.strip()
        subtask = validated.subtask.strip()

        # Look up target agent in user's workspace
        async with AsyncSessionLocal() as session:
            # Try UUID match first if valid UUID
            target_agent = None
            try:
                agent_uuid = uuid.UUID(target_name)
                res = await session.execute(
                    select(Agent).where(Agent.id == agent_uuid)
                )
                target_agent = res.scalar_one_or_none()
            except ValueError:
                pass

            if not target_agent:
                # Search by name (case-insensitive substring)
                res = await session.execute(
                    select(Agent).where(
                        Agent.name.ilike(f"%{target_name}%")
                    )
                )
                agents = res.scalars().all()
                if agents:
                    target_agent = agents[0]

            if not target_agent:
                # Fallback: get all agents to give helpful error
                all_res = await session.execute(select(Agent.name))
                all_names = [a[0] for a in all_res.all()]
                return ToolResult(
                    success=False,
                    output=None,
                    error=(
                        f"Agent '{target_name}' not found. "
                        f"Available workspace agents: {', '.join(all_names) if all_names else 'None'}"
                    ),
                )

            logger.info("Delegating task to Agent '%s' (%s): %s", target_agent.name, target_agent.id, subtask[:80])

            # Execute the target agent
            from app.execution.engine import AgentExecutionEngine, SSEPublisher
            from app.redis_client import get_redis_client
            from app.execution import service as execution_service

            redis = await get_redis_client()
            exec_rec = await execution_service.create_execution(
                db=session,
                redis=redis,
                user_id=target_agent.user_id,
                agent_id=target_agent.id,
                task=f"[Subtask from parent agent]: {subtask}",
                context={"delegated": True, "caller_user_id": str(user_id)},
            )

            sse_pub = SSEPublisher(redis=redis, execution_id=str(exec_rec.id))
            engine = AgentExecutionEngine()
            
            try:
                sub_result = await engine.execute(
                    execution_id=str(exec_rec.id),
                    agent=target_agent,
                    task=subtask,
                    db=session,
                    redis=redis,
                    sse_publisher=sse_pub,
                )
                output_str = f"Agent [{target_agent.name}] completed the task:\n\n{sub_result}"
                return ToolResult(
                    success=True,
                    output=output_str,
                    metadata={
                        "target_agent_id": str(target_agent.id),
                        "target_agent_name": target_agent.name,
                        "execution_id": str(exec_rec.id),
                    },
                )
            except Exception as exc:
                logger.exception("Delegated execution failed: %s", exc)
                return ToolResult(
                    success=False,
                    output=None,
                    error=f"Error executing agent '{target_agent.name}': {str(exc)}",
                )
