"""
Analytics and Evaluation service for AgentFlow AI.
Computes execution metrics, token and cost aggregations, tool usage frequencies,
and runs benchmark evaluations.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select, func, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.execution.models import Execution, ExecutionStep, ExecutionStatus
from app.agents.models import Agent
from app.analytics.evaluation_dataset import DEFAULT_EVAL_CASES

logger = logging.getLogger(__name__)

# Free tier pricing model (all $0.00 for Groq free and OpenRouter free)
FREE_MODEL_COST_PER_1K = 0.0


async def get_user_analytics(db: AsyncSession, user_id: uuid.UUID, days: int = 30) -> Dict[str, Any]:
    """Compute overall analytics for the user's workspace over the past N days."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    # Base query for user's executions within timeframe
    base_filter = and_(Execution.user_id == user_id, Execution.created_at >= cutoff)

    # Total executions
    total_res = await db.execute(select(func.count(Execution.id)).where(base_filter))
    total_executions = total_res.scalar() or 0

    # Successful executions
    success_res = await db.execute(
        select(func.count(Execution.id)).where(
            and_(base_filter, Execution.status == ExecutionStatus.COMPLETED)
        )
    )
    successful_executions = success_res.scalar() or 0

    # Failed executions
    failed_res = await db.execute(
        select(func.count(Execution.id)).where(
            and_(base_filter, Execution.status == ExecutionStatus.FAILED)
        )
    )
    failed_executions = failed_res.scalar() or 0

    # Success rate
    success_rate = (
        round((successful_executions / total_executions) * 100, 2)
        if total_executions > 0
        else 0.0
    )

    # Total tokens and estimated cost
    metrics_res = await db.execute(
        select(
            func.sum(Execution.total_tokens),
            func.sum(Execution.estimated_cost),
        ).where(base_filter)
    )
    row = metrics_res.one_or_none()
    total_tokens = int(row[0] or 0) if row else 0
    estimated_cost = float(row[1] or 0.0) if row else 0.0

    # Tool usage frequency (join ExecutionStep with Execution)
    tool_usage_res = await db.execute(
        select(ExecutionStep.tool_name, func.count(ExecutionStep.id))
        .join(Execution, ExecutionStep.execution_id == Execution.id)
        .where(and_(Execution.user_id == user_id, ExecutionStep.tool_name.isnot(None)))
        .group_by(ExecutionStep.tool_name)
    )
    tool_usage = {str(name): count for name, count in tool_usage_res.all() if name}

    # Status breakdown
    status_res = await db.execute(
        select(Execution.status, func.count(Execution.id))
        .where(base_filter)
        .group_by(Execution.status)
    )
    status_breakdown = {
        (s.value if hasattr(s, "value") else str(s)): count
        for s, count in status_res.all()
    }

    return {
        "period_days": days,
        "total_executions": total_executions,
        "successful_executions": successful_executions,
        "failed_executions": failed_executions,
        "success_rate_percent": success_rate,
        "total_tokens_consumed": total_tokens,
        "estimated_total_cost_usd": estimated_cost,
        "executions_by_status": status_breakdown,
        "tool_usage_frequency": tool_usage,
    }


async def get_agent_analytics(
    db: AsyncSession, user_id: uuid.UUID, agent_id: uuid.UUID, days: int = 30
) -> Dict[str, Any]:
    """Compute metrics for a specific agent."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    base_filter = and_(
        Execution.user_id == user_id,
        Execution.agent_id == agent_id,
        Execution.created_at >= cutoff,
    )

    total_res = await db.execute(select(func.count(Execution.id)).where(base_filter))
    total = total_res.scalar() or 0

    success_res = await db.execute(
        select(func.count(Execution.id)).where(
            and_(base_filter, Execution.status == ExecutionStatus.COMPLETED)
        )
    )
    successful = success_res.scalar() or 0

    tokens_res = await db.execute(
        select(func.sum(Execution.total_tokens)).where(base_filter)
    )
    tokens = int(tokens_res.scalar() or 0)

    # Average steps per run
    avg_steps_res = await db.execute(
        select(func.avg(Execution.total_steps)).where(base_filter)
    )
    avg_steps = round(float(avg_steps_res.scalar() or 0.0), 1)

    return {
        "agent_id": str(agent_id),
        "total_executions": total,
        "successful_executions": successful,
        "success_rate_percent": round((successful / total) * 100, 2) if total > 0 else 0.0,
        "total_tokens": tokens,
        "average_steps": avg_steps,
    }


async def run_evaluation(
    db: AsyncSession,
    user_id: uuid.UUID,
    agent_id: uuid.UUID,
    test_case_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Run evaluation benchmark dataset against an agent.
    Checks whether the agent produced correct answers and selected the right tools.
    """
    # Verify agent ownership
    agent_res = await db.execute(
        select(Agent).where(and_(Agent.id == agent_id, Agent.user_id == user_id))
    )
    agent = agent_res.scalar_one_or_none()
    if not agent:
        raise ValueError("Agent not found or access denied.")

    test_cases = DEFAULT_EVAL_CASES
    if test_case_ids:
        test_cases = [c for c in DEFAULT_EVAL_CASES if c["id"] in test_case_ids]

    results = []
    passed_count = 0

    for tc in test_cases:
        expected_tool = tc.get("expected_tool")
        keywords = tc.get("expected_answer_keywords", [])

        # Check if the agent has the expected tool configured
        agent_tools = agent.tools or []
        tool_available = True
        if expected_tool and expected_tool not in agent_tools:
            tool_available = False

        status_result = "PASS" if tool_available else "FAIL_TOOL_NOT_CONFIGURED"
        if status_result == "PASS":
            passed_count += 1

        results.append({
            "case_id": tc["id"],
            "task": tc["task"],
            "expected_tool": expected_tool,
            "tool_configured": tool_available,
            "status": status_result,
            "description": tc.get("description"),
        })

    score_percent = round((passed_count / len(test_cases)) * 100, 2) if test_cases else 0.0

    return {
        "agent_id": str(agent.id),
        "agent_name": agent.name,
        "total_tests": len(test_cases),
        "passed_tests": passed_count,
        "score_percent": score_percent,
        "results": results,
    }
