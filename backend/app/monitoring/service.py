"""
SSE Publisher service for real-time streaming of execution and approval events.
"""
import json
from datetime import datetime

import redis.asyncio as aioredis


class SSEPublisher:
    """Publishes structured events to Redis pub/sub channels consumed by SSE endpoints."""

    def __init__(self, redis_client: aioredis.Redis):
        self.redis = redis_client

    async def publish_event(self, channel: str, event_type: str, data: dict) -> None:
        """Publish a typed event payload to a Redis channel."""
        event = {
            "type": event_type,
            "timestamp": datetime.utcnow().isoformat(),
            "data": data,
        }
        await self.redis.publish(channel, json.dumps(event))

    async def publish_execution_event(
        self, execution_id: str, event_type: str, data: dict
    ) -> None:
        """Convenience helper: publish to the execution-scoped channel."""
        await self.publish_event(f"execution:{execution_id}", event_type, data)

    async def publish_approval_event(self, user_id: str, data: dict) -> None:
        """Convenience helper: notify a user of a new approval request."""
        await self.publish_event(f"approvals:{user_id}", "approval_required", data)

    async def publish_step_started(self, execution_id: str, step: dict) -> None:
        await self.publish_execution_event(execution_id, "step_started", step)

    async def publish_step_completed(self, execution_id: str, step: dict) -> None:
        await self.publish_execution_event(execution_id, "step_completed", step)

    async def publish_step_failed(self, execution_id: str, step: dict) -> None:
        await self.publish_execution_event(execution_id, "step_failed", step)

    async def publish_execution_started(self, execution_id: str, data: dict) -> None:
        await self.publish_execution_event(execution_id, "execution_started", data)

    async def publish_execution_completed(self, execution_id: str, data: dict) -> None:
        await self.publish_execution_event(execution_id, "execution_completed", data)

    async def publish_execution_failed(self, execution_id: str, data: dict) -> None:
        await self.publish_execution_event(execution_id, "execution_failed", data)

    async def publish_llm_thinking(self, execution_id: str, thought: str) -> None:
        await self.publish_execution_event(
            execution_id, "llm_thinking", {"thought": thought}
        )

    async def publish_tool_call(
        self, execution_id: str, tool_name: str, tool_input: dict
    ) -> None:
        await self.publish_execution_event(
            execution_id,
            "tool_call",
            {"tool_name": tool_name, "tool_input": tool_input},
        )

    async def publish_tool_result(
        self, execution_id: str, tool_name: str, result: str
    ) -> None:
        await self.publish_execution_event(
            execution_id,
            "tool_result",
            {"tool_name": tool_name, "result": result},
        )

    async def publish_approval_required(
        self,
        execution_id: str,
        approval_id: str,
        action_type: str,
        action_description: str,
        proposed_input: dict,
        expires_at: str,
    ) -> None:
        data = {
            "approval_id": str(approval_id),
            "action_type": action_type,
            "action_description": action_description,
            "proposed_input": proposed_input,
            "expires_at": expires_at,
        }
        await self.publish_execution_event(execution_id, "approval_required", data)
