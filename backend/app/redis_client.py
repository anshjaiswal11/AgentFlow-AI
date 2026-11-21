"""
Async Redis client with automatic in-memory fallback for local development.
Provides connection pooling, caching, pub/sub, and helper functions.
"""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

import redis.asyncio as aioredis
from redis.asyncio import Redis

from app.config import settings

logger = logging.getLogger(__name__)

_redis_client: Optional[Any] = None


class InMemoryPubSub:
    """In-memory pub/sub implementation matching aioredis PubSub interface."""

    def __init__(self, in_memory_client: "InMemoryRedisClient") -> None:
        self.client = in_memory_client
        self.channels: Set[str] = set()
        self.queue: asyncio.Queue = asyncio.Queue()

    async def subscribe(self, *channels: str) -> None:
        for ch in channels:
            self.channels.add(ch)
            if ch not in self.client.subscribers:
                self.client.subscribers[ch] = set()
            self.client.subscribers[ch].add(self)

    async def unsubscribe(self, *channels: str) -> None:
        for ch in channels:
            self.channels.discard(ch)
            if ch in self.client.subscribers:
                self.client.subscribers[ch].discard(self)

    async def get_message(self, ignore_subscribe_messages: bool = True, timeout: float = 1.0) -> Optional[Dict[str, Any]]:
        try:
            return await asyncio.wait_for(self.queue.get(), timeout=timeout)
        except asyncio.TimeoutError:
            return None

    async def close(self) -> None:
        for ch in list(self.channels):
            if ch in self.client.subscribers:
                self.client.subscribers[ch].discard(self)
        self.channels.clear()


class InMemoryRedisClient:
    """Mock in-memory Redis client for local development when Redis server is offline."""

    def __init__(self) -> None:
        self.store: Dict[str, Any] = {}
        self.expires: Dict[str, float] = {}
        self.subscribers: Dict[str, Set[InMemoryPubSub]] = {}
        logger.info("Initialized InMemoryRedisClient fallback.")

    def _is_expired(self, key: str) -> bool:
        if key in self.expires:
            if asyncio.get_event_loop().time() > self.expires[key]:
                self.store.pop(key, None)
                self.expires.pop(key, None)
                return True
        return False

    async def ping(self) -> bool:
        return True

    async def get(self, key: str) -> Optional[str]:
        if self._is_expired(key):
            return None
        val = self.store.get(key)
        return str(val) if val is not None else None

    async def set(self, key: str, value: Any, ex: Optional[int] = None, nx: bool = False) -> bool:
        if nx and key in self.store and not self._is_expired(key):
            return False
        self.store[key] = value
        if ex:
            self.expires[key] = asyncio.get_event_loop().time() + ex
        else:
            self.expires.pop(key, None)
        return True

    async def setex(self, key: str, ttl: int, value: Any) -> bool:
        return await self.set(key, value, ex=ttl)

    async def delete(self, *keys: str) -> int:
        count = 0
        for k in keys:
            if k in self.store:
                del self.store[k]
                self.expires.pop(k, None)
                count += 1
        return count

    async def exists(self, key: str) -> int:
        return 0 if self._is_expired(key) or key not in self.store else 1

    async def hset(self, name: str, key: str, value: Any) -> int:
        if self._is_expired(name) or name not in self.store or not isinstance(self.store[name], dict):
            self.store[name] = {}
        self.store[name][key] = str(value)
        return 1

    async def hget(self, name: str, key: str) -> Optional[str]:
        if self._is_expired(name) or name not in self.store or not isinstance(self.store[name], dict):
            return None
        return self.store[name].get(key)

    async def hgetall(self, name: str) -> Dict[str, str]:
        if self._is_expired(name) or name not in self.store or not isinstance(self.store[name], dict):
            return {}
        return dict(self.store[name])

    async def hdel(self, name: str, *keys: str) -> int:
        if self._is_expired(name) or name not in self.store or not isinstance(self.store[name], dict):
            return 0
        count = 0
        for k in keys:
            if k in self.store[name]:
                del self.store[name][k]
                count += 1
        return count

    async def lpush(self, key: str, *values: Any) -> int:
        if self._is_expired(key) or key not in self.store:
            self.store[key] = []
        if not isinstance(self.store[key], list):
            self.store[key] = []
        for v in values:
            self.store[key].insert(0, str(v))
        return len(self.store[key])

    async def lrange(self, key: str, start: int = 0, end: int = -1) -> List[Any]:
        if self._is_expired(key) or key not in self.store:
            return []
        lst = self.store.get(key, [])
        if end == -1:
            return lst[start:]
        return lst[start : end + 1]

    async def publish(self, channel: str, message: Any) -> int:
        subs = self.subscribers.get(channel, set())
        for sub in list(subs):
            await sub.queue.put({"type": "message", "channel": channel, "data": str(message)})
        return len(subs)

    def pubsub(self) -> InMemoryPubSub:
        return InMemoryPubSub(self)

    async def aclose(self) -> None:
        self.store.clear()
        self.subscribers.clear()


async def get_redis_client() -> Any:
    """Return shared Redis connection pool, or fallback to in-memory store if Redis is unavailable."""
    global _redis_client
    if _redis_client is None:
        try:
            client = aioredis.from_url(
                settings.REDIS_URL,
                encoding="utf-8",
                decode_responses=True,
                max_connections=20,
            )
            # Test connectivity
            await asyncio.wait_for(client.ping(), timeout=1.5)
            _redis_client = client
            logger.info("Connected to live Redis server at %s", settings.REDIS_URL)
        except Exception as exc:
            logger.warning("Could not connect to Redis at %s (%s). Using InMemoryRedisClient.", settings.REDIS_URL, exc)
            _redis_client = InMemoryRedisClient()

    return _redis_client


async def get_redis() -> Any:
    """FastAPI dependency — returns the active Redis client."""
    return await get_redis_client()


async def close_redis() -> None:
    """Close the Redis client pool on application shutdown."""
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None


async def redis_set(key: str, value: Any, ttl: Optional[int] = None) -> None:
    client = await get_redis_client()
    serialized = json.dumps(value) if not isinstance(value, str) else value
    if ttl:
        await client.setex(key, ttl, serialized)
    else:
        await client.set(key, serialized)


async def redis_get(key: str) -> Optional[Any]:
    client = await get_redis_client()
    raw = await client.get(key)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return raw


async def redis_delete(key: str) -> int:
    client = await get_redis_client()
    return await client.delete(key)


async def redis_exists(key: str) -> bool:
    client = await get_redis_client()
    return bool(await client.exists(key))
