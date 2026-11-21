"""
Interactive Conversational Chat Router — enables multi-turn follow-up conversations
with any AI Agent, preserving conversation state and short-term memory across turns.
"""
from __future__ import annotations

import json
import logging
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


class ChatMessageRequest(BaseModel):
    agent_id: uuid.UUID = Field(..., description="ID of the agent to talk with")
    message: str = Field(..., min_length=1, max_length=16384, description="User's message or follow-up prompt")
    session_id: Optional[str] = Field(None, description="Chat session ID to continue a follow-up conversation")


class ChatMessageResponse(BaseModel):
    session_id: str
    agent_id: uuid.UUID
    agent_name: str
    reply: str
    steps_count: int
    history: List[Dict[str, Any]]
    execution_id: str
    created_at: str


class ChatSessionSummary(BaseModel):
    session_id: str
    agent_id: uuid.UUID
    agent_name: str
    message_count: int
    last_message: str
    updated_at: str


@router.post("/message", response_model=ChatMessageResponse, status_code=status.HTTP_200_OK)
async def send_chat_message(
    payload: ChatMessageRequest,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    """
    Send an interactive message to an agent and receive a conversational response.
    Maintains full session history in Redis so users can follow up naturally.
    """
    # 1. Verify agent exists
    agent_res = await db.execute(select(Agent).where(Agent.id == payload.agent_id))
    agent = agent_res.scalar_one_or_none()
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent '{payload.agent_id}' not found.",
        )

    # 2. Setup or load session
    session_id = payload.session_id or f"sess_{uuid.uuid4().hex[:12]}"
    session_key = f"chat:session:{current_user.id}:{session_id}"
    sessions_index_key = f"chat:user_sessions:{current_user.id}"

    raw_history = await redis.get(session_key)
    history: List[Dict[str, Any]] = json.loads(raw_history) if raw_history else []

    # 3. Add user message to history
    now_iso = datetime.now(timezone.utc).isoformat()
    user_msg_entry = {
        "role": "user",
        "content": payload.message,
        "timestamp": now_iso,
    }
    history.append(user_msg_entry)

    # 4. Create execution record for traceability
    exec_rec = await execution_service.create_execution(
        db=db,
        redis=redis,
        user_id=current_user.id,
        agent_id=agent.id,
        task=payload.message,
        context={"session_id": session_id, "chat_mode": True},
    )

    # 5. Format prior turns as ReAct conversation context
    # Build conversation messages for ReAct engine
    prior_turns: List[Dict[str, str]] = []
    for h in history[:-1]:  # all turns before current user message
        role = "user" if h["role"] == "user" else "assistant"
        prior_turns.append({"role": role, "content": h["content"]})

    resume_checkpoint = None
    if prior_turns:
        # Pass conversation history directly to engine
        from app.execution.engine import _build_system_prompt
        from app.tools.registry import ToolRegistry
        registry = ToolRegistry()
        tools_list = registry.get_tools_for_agent(getattr(agent, "tools", []) or [])
        tools_meta = [{"name": t.name, "description": t.description} for t in tools_list]
        instructions_text = (
            getattr(agent, "system_instructions", None)
            or getattr(agent, "instructions", None)
            or "You are a helpful AI assistant."
        )
        sys_prompt = _build_system_prompt(agent.name, instructions_text, tools_meta)

        engine_messages = [{"role": "system", "content": sys_prompt}]
        for t in prior_turns:
            engine_messages.append({"role": t["role"], "content": t["content"]})
        engine_messages.append({"role": "user", "content": f"Task: {payload.message}"})
        resume_checkpoint = {"messages": engine_messages, "step_number": 0}

    # 6. Execute Agent Engine
    sse_pub = SSEPublisher(redis=redis, execution_id=str(exec_rec.id))
    engine = AgentExecutionEngine()

    try:
        reply_text = await engine.execute(
            execution_id=str(exec_rec.id),
            agent=agent,
            task=payload.message,
            db=db,
            redis=redis,
            sse_publisher=sse_pub,
            resume_checkpoint=resume_checkpoint,
        )
    except Exception as exc:
        logger.exception("Chat execution failed: %s", exc)
        reply_text = f"An error occurred while processing your message: {exc}"

    # 7. Add assistant reply to history
    assistant_msg_entry = {
        "role": "assistant",
        "content": reply_text,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "execution_id": str(exec_rec.id),
    }
    history.append(assistant_msg_entry)

    # 8. Persist session history with 7-day TTL
    await redis.set(session_key, json.dumps(history), ex=60 * 60 * 24 * 7)

    # Update session index metadata
    session_meta = {
        "session_id": session_id,
        "agent_id": str(agent.id),
        "agent_name": agent.name,
        "message_count": len(history),
        "last_message": payload.message[:100],
        "updated_at": now_iso,
    }
    await redis.hset(sessions_index_key, session_id, json.dumps(session_meta))

    # Fetch steps count from DB
    from app.execution.models import ExecutionStep
    steps_res = await db.execute(select(ExecutionStep).where(ExecutionStep.execution_id == exec_rec.id))
    steps_count = len(steps_res.scalars().all())

    return ChatMessageResponse(
        session_id=session_id,
        agent_id=agent.id,
        agent_name=agent.name,
        reply=reply_text,
        steps_count=steps_count,
        history=history,
        execution_id=str(exec_rec.id),
        created_at=now_iso,
    )


@router.get("/sessions", response_model=List[ChatSessionSummary])
async def list_chat_sessions(
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    """List all active chat sessions for the current user."""
    sessions_index_key = f"chat:user_sessions:{current_user.id}"
    raw_sessions = await redis.hgetall(sessions_index_key)
    results: List[ChatSessionSummary] = []

    for _, raw_val in raw_sessions.items():
        try:
            val_str = raw_val.decode() if isinstance(raw_val, bytes) else raw_val
            data = json.loads(val_str)
            results.append(ChatSessionSummary(
                session_id=data["session_id"],
                agent_id=uuid.UUID(data["agent_id"]),
                agent_name=data["agent_name"],
                message_count=data.get("message_count", 0),
                last_message=data.get("last_message", ""),
                updated_at=data.get("updated_at", ""),
            ))
        except Exception:
            continue

    # Sort newest first
    results.sort(key=lambda s: s.updated_at, reverse=True)
    return results


@router.get("/sessions/{session_id}")
async def get_chat_session(
    session_id: str,
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    """Get the full message thread for a chat session."""
    session_key = f"chat:session:{current_user.id}:{session_id}"
    raw_history = await redis.get(session_key)
    if not raw_history:
        return {"session_id": session_id, "messages": []}
    history = json.loads(raw_history)
    return {"session_id": session_id, "messages": history}


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chat_session(
    session_id: str,
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    """Delete a chat session history."""
    session_key = f"chat:session:{current_user.id}:{session_id}"
    sessions_index_key = f"chat:user_sessions:{current_user.id}"
    await redis.delete(session_key)
    await redis.hdel(sessions_index_key, session_id)
    return None
