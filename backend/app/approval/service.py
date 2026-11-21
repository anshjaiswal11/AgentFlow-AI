"""
Business logic and persistence service for Human Approval System.
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from redis.asyncio import Redis
from sqlalchemy import select, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.approval.models import ApprovalRequest, ApprovalStatus
from app.approval.schemas import ApprovalDecision

logger = logging.getLogger(__name__)


async def create_approval_request(
    db: AsyncSession,
    redis: Redis,
    execution_id: uuid.UUID,
    user_id: uuid.UUID,
    step_number: int,
    action_type: str,
    action_description: str,
    proposed_input: Dict[str, Any],
    proposed_output_preview: Optional[str] = None,
) -> ApprovalRequest:
    """Create a new human approval request and notify real-time channels."""
    req = ApprovalRequest(
        execution_id=execution_id,
        user_id=user_id,
        step_number=step_number,
        action_type=action_type,
        action_description=action_description,
        proposed_input=proposed_input,
        proposed_output_preview=proposed_output_preview,
        status=ApprovalStatus.PENDING,
    )
    db.add(req)
    await db.commit()
    await db.refresh(req)

    # Publish notification to Redis for user SSE stream
    payload = {
        "approval_id": str(req.id),
        "execution_id": str(execution_id),
        "action_type": action_type,
        "action_description": action_description,
        "proposed_input": proposed_input,
        "requested_at": req.requested_at.isoformat() if req.requested_at else None,
    }
    try:
        await redis.publish(f"approvals:{user_id}", json.dumps({"event": "approval_required", "data": payload}))
        await redis.publish(f"execution:{execution_id}", json.dumps({"event": "approval_required", "data": payload}))
    except Exception as exc:
        logger.warning("Failed to publish approval event: %s", exc)

    return req


async def get_pending_approvals(db: AsyncSession, user_id: uuid.UUID) -> List[ApprovalRequest]:
    """Return all pending approval requests for the given user."""
    result = await db.execute(
        select(ApprovalRequest)
        .where(and_(ApprovalRequest.user_id == user_id, ApprovalRequest.status == ApprovalStatus.PENDING))
        .order_by(desc(ApprovalRequest.requested_at))
    )
    return list(result.scalars().all())


async def get_approval(db: AsyncSession, user_id: uuid.UUID, approval_id: uuid.UUID) -> ApprovalRequest:
    """Fetch a single approval request with ownership validation."""
    result = await db.execute(
        select(ApprovalRequest).where(
            and_(ApprovalRequest.id == approval_id, ApprovalRequest.user_id == user_id)
        )
    )
    req = result.scalar_one_or_none()
    if not req:
        raise ValueError(f"Approval request '{approval_id}' not found or access denied.")
    return req


async def respond_to_approval(
    db: AsyncSession,
    redis: Redis,
    user_id: uuid.UUID,
    approval_id: uuid.UUID,
    decision: ApprovalDecision,
    comment: Optional[str] = None,
) -> ApprovalRequest:
    """
    Approve or reject a pending request.
    Notifies the execution engine via Redis pubsub channel 'approval_response:{approval_id}'.
    """
    req = await get_approval(db, user_id, approval_id)

    if req.status != ApprovalStatus.PENDING:
        raise ValueError(f"Approval request '{approval_id}' is already {req.status.value}.")

    req.status = ApprovalStatus.APPROVED if decision == ApprovalDecision.APPROVE else ApprovalStatus.REJECTED
    req.user_comment = comment
    req.responded_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(req)

    # Publish response on Redis channel so listening worker can unblock immediately
    event_data = {
        "approval_id": str(approval_id),
        "execution_id": str(req.execution_id),
        "decision": decision.value,
        "comment": comment,
        "responded_at": req.responded_at.isoformat(),
    }
    try:
        await redis.publish(f"approval_response:{approval_id}", json.dumps(event_data))
        await redis.publish(f"execution:{req.execution_id}", json.dumps({"event": "approval_responded", "data": event_data}))
    except Exception as exc:
        logger.warning("Failed to publish approval response to Redis: %s", exc)

    return req
