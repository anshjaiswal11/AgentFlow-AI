"""
FastAPI router for Analytics and Agent Evaluation.
"""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.database import get_db
from app.analytics import service as analytics_service
from app.analytics.evaluation_dataset import DEFAULT_EVAL_CASES

router = APIRouter()


class RunEvaluationRequest(BaseModel):
    agent_id: uuid.UUID
    test_case_ids: Optional[List[str]] = None


@router.get("/overview")
async def get_overview_analytics(
    days: int = Query(30, ge=1, le=365, description="Lookback window in days"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve workspace-wide analytics (total executions, success rate, cost, tool usage)."""
    return await analytics_service.get_user_analytics(db, current_user.id, days=days)


@router.get("/agents/{agent_id}")
async def get_agent_metrics(
    agent_id: uuid.UUID,
    days: int = Query(30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve performance analytics for a specific agent."""
    return await analytics_service.get_agent_analytics(db, current_user.id, agent_id, days=days)


@router.get("/tools")
async def get_tool_metrics(
    days: int = Query(30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve tool invocation frequencies across all executions."""
    analytics = await analytics_service.get_user_analytics(db, current_user.id, days=days)
    return {"tools_usage": analytics.get("tool_usage_frequency", {})}


@router.get("/evaluation/dataset")
async def get_evaluation_dataset(
    current_user: User = Depends(get_current_user),
):
    """List available benchmark evaluation test cases."""
    return {"test_cases": DEFAULT_EVAL_CASES, "total": len(DEFAULT_EVAL_CASES)}


@router.post("/evaluation/run")
async def run_evaluation(
    payload: RunEvaluationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Run evaluation benchmark tests on an agent to measure tool selection and answer accuracy."""
    try:
        return await analytics_service.run_evaluation(
            db, current_user.id, payload.agent_id, payload.test_case_ids
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
