"""
Memory Service — business logic for the AI Memory System.

Short-term memory:  Redis (conversation history with 24-h TTL)
Long-term memory:   PostgreSQL + pgvector (semantic search)
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, List, Optional

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.memory.models import LongTermMemory, MemoryType
from app.memory.schemas import MemoryCreate, MemorySearchResult, MemoryUpdate

logger = logging.getLogger(__name__)

# Redis key helpers
_CONV_KEY = "conv:{execution_id}:messages"
_CONV_TTL = 60 * 60 * 24  # 24 hours


# ---------------------------------------------------------------------------
# Embedding Service
# ---------------------------------------------------------------------------

class EmbeddingService:
    """Lazy-loaded sentence-transformers wrapper with deterministic fallback.

    The model (~100 MB) is loaded once and reused across all requests.
    ``generate_embedding`` offloads the CPU-bound inference to a thread pool
    so it does not block the asyncio event loop.
    """

    _model = None
    _use_fallback = False

    @classmethod
    def get_model(cls):
        if cls._model is None and not cls._use_fallback:
            try:
                from sentence_transformers import SentenceTransformer
                logger.info("Loading SentenceTransformer model 'all-MiniLM-L6-v2' …")
                cls._model = SentenceTransformer("all-MiniLM-L6-v2")
                logger.info("Model loaded.")
            except Exception as exc:
                logger.warning("Could not load sentence-transformers (%s); using deterministic 384-dim fallback.", exc)
                cls._use_fallback = True
        return cls._model

    @classmethod
    def _fallback_embedding(cls, text: str) -> List[float]:
        """Deterministic 384-dimensional normalized vector from text hashing."""
        import hashlib, math
        vec = []
        for i in range(384):
            h = hashlib.sha256(f"{text}:{i}".encode("utf-8")).digest()
            val = (int.from_bytes(h[:4], "big") / (2**32 - 1)) * 2 - 1
            vec.append(val)
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    @classmethod
    async def generate_embedding(cls, text: str) -> List[float]:
        """Return a 384-dimensional embedding for *text*."""
        model = cls.get_model()
        if model is None:
            return cls._fallback_embedding(text)
        loop = asyncio.get_event_loop()
        embedding = await loop.run_in_executor(None, model.encode, text)
        return embedding.tolist()

    @classmethod
    async def generate_embeddings_batch(
        cls, texts: List[str], batch_size: int = 32
    ) -> List[List[float]]:
        """Generate embeddings for a list of texts in batches."""
        model = cls.get_model()
        if model is None:
            return [cls._fallback_embedding(t) for t in texts]
        loop = asyncio.get_event_loop()
        all_embeddings: List[List[float]] = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            embeddings = await loop.run_in_executor(None, model.encode, batch)
            all_embeddings.extend(e.tolist() for e in embeddings)

        return all_embeddings


# ---------------------------------------------------------------------------
# Short-term memory helpers (Redis)
# ---------------------------------------------------------------------------

def _conv_key(execution_id: str) -> str:
    return f"conv:{execution_id}:messages"


async def save_conversation(
    redis, execution_id: str, messages: List[dict]
) -> None:
    """Persist *messages* to Redis with a 24-hour TTL."""
    key = _conv_key(execution_id)
    await redis.set(key, json.dumps(messages), ex=_CONV_TTL)


async def get_conversation(redis, execution_id: str) -> List[dict]:
    """Retrieve conversation history from Redis.  Returns [] if not found."""
    key = _conv_key(execution_id)
    raw = await redis.get(key)
    if raw is None:
        return []
    return json.loads(raw)


async def append_message(
    redis, execution_id: str, message: dict
) -> List[dict]:
    """Append *message* to the conversation and reset the TTL."""
    messages = await get_conversation(redis, execution_id)
    messages.append(message)
    await save_conversation(redis, execution_id, messages)
    return messages


async def clear_conversation(redis, execution_id: str) -> None:
    """Delete the conversation history for *execution_id*."""
    key = _conv_key(execution_id)
    await redis.delete(key)


# ---------------------------------------------------------------------------
# Long-term memory helpers (PostgreSQL + pgvector)
# ---------------------------------------------------------------------------

async def create_memory(
    db: AsyncSession,
    user_id: uuid.UUID,
    memory_create: MemoryCreate,
) -> LongTermMemory:
    """Generate an embedding for *memory_create.content* and persist to DB."""
    embedding = await EmbeddingService.generate_embedding(memory_create.content)

    memory = LongTermMemory(
        user_id=user_id,
        agent_id=memory_create.agent_id,
        key=memory_create.key,
        content=memory_create.content,
        embedding=embedding,
        memory_type=memory_create.memory_type,
        importance=memory_create.importance,
        expires_at=memory_create.expires_at,
    )
    db.add(memory)
    await db.commit()
    await db.refresh(memory)
    return memory


async def get_memory(
    db: AsyncSession,
    user_id: uuid.UUID,
    memory_id: uuid.UUID,
) -> Optional[LongTermMemory]:
    """Fetch a single memory that belongs to *user_id*."""
    stmt = select(LongTermMemory).where(
        LongTermMemory.id == memory_id,
        LongTermMemory.user_id == user_id,
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def list_memories(
    db: AsyncSession,
    user_id: uuid.UUID,
    page: int = 1,
    page_size: int = 20,
    agent_id: Optional[uuid.UUID] = None,
) -> tuple[List[LongTermMemory], int]:
    """Return a paginated list of memories for *user_id*."""
    base_filter = [LongTermMemory.user_id == user_id]
    if agent_id is not None:
        base_filter.append(LongTermMemory.agent_id == agent_id)

    # Total count
    count_stmt = select(func.count()).select_from(LongTermMemory).where(*base_filter)
    total = (await db.execute(count_stmt)).scalar_one()

    # Page slice
    stmt = (
        select(LongTermMemory)
        .where(*base_filter)
        .order_by(LongTermMemory.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    result = await db.execute(stmt)
    return result.scalars().all(), total


async def search_memories(
    db: AsyncSession,
    user_id: uuid.UUID,
    query: str,
    limit: int = 10,
    threshold: float = 0.5,
    agent_id: Optional[uuid.UUID] = None,
) -> List[MemorySearchResult]:
    """Semantic search over long-term memories using pgvector cosine distance.

    Returns a list of ``MemorySearchResult`` ordered by descending similarity.
    """
    from app.memory.schemas import MemoryResponse

    query_embedding = await EmbeddingService.generate_embedding(query)
    # Represent the embedding as a Postgres literal for the raw SQL query
    embedding_literal = "[" + ",".join(str(v) for v in query_embedding) + "]"

    agent_filter = (
        "AND agent_id = :agent_id" if agent_id is not None else ""
    )

    sql = text(
        f"""
        SELECT *,
               1 - (embedding <=> CAST(:embedding AS vector)) AS similarity
        FROM   long_term_memories
        WHERE  user_id  = :user_id
               AND (expires_at IS NULL OR expires_at > NOW())
               {agent_filter}
        HAVING 1 - (embedding <=> CAST(:embedding AS vector)) > :threshold
        ORDER  BY similarity DESC
        LIMIT  :limit
        """
    )

    params: dict[str, Any] = {
        "user_id": str(user_id),
        "embedding": embedding_literal,
        "threshold": threshold,
        "limit": limit,
    }
    if agent_id is not None:
        params["agent_id"] = str(agent_id)

    try:
        rows = (await db.execute(sql, params)).mappings().all()
    except Exception as exc:
        logger.warning("Vector SQL query failed (%s); running in-memory cosine fallback.", exc)
        import numpy as np
        # Fetch candidate memories for this user
        candidate_stmt = select(LongTermMemory).where(
            LongTermMemory.user_id == user_id,
            (LongTermMemory.expires_at.is_(None) | (LongTermMemory.expires_at > datetime.now(timezone.utc)))
        )
        if agent_id is not None:
            candidate_stmt = candidate_stmt.where(LongTermMemory.agent_id == agent_id)
        candidates = (await db.execute(candidate_stmt)).scalars().all()

        scored = []
        q_vec = np.array(query_embedding, dtype=np.float32)
        q_norm = np.linalg.norm(q_vec) or 1.0

        for m in candidates:
            if m.embedding is not None:
                m_vec = np.array(m.embedding, dtype=np.float32)
                sim = float(np.dot(q_vec, m_vec) / (q_norm * (np.linalg.norm(m_vec) or 1.0)))
            else:
                sim = 0.5
            if sim >= threshold:
                scored.append((m, sim))

        scored.sort(key=lambda x: x[1], reverse=True)
        top = scored[:limit]
        return [
            MemorySearchResult(
                memory=MemoryResponse.model_validate(mem),
                similarity=round(score, 4),
            )
            for mem, score in top
        ]

    # Bulk-update access metadata
    ids = [row["id"] for row in rows]
    if ids:
        await db.execute(
            update(LongTermMemory)
            .where(LongTermMemory.id.in_(ids))
            .values(
                access_count=LongTermMemory.access_count + 1,
                last_accessed_at=datetime.now(timezone.utc),
            )
        )
        await db.commit()

    results: List[MemorySearchResult] = []
    for row in rows:
        mem_data = dict(row)
        similarity = float(mem_data.pop("similarity", 0.0))
        memory_obj = LongTermMemory(**{
            k: v for k, v in mem_data.items()
            if k in LongTermMemory.__table__.columns.keys()
        })
        results.append(
            MemorySearchResult(
                memory=MemoryResponse.model_validate(memory_obj),
                similarity=similarity,
            )
        )
    return results


async def update_memory(
    db: AsyncSession,
    user_id: uuid.UUID,
    memory_id: uuid.UUID,
    memory_update: MemoryUpdate,
) -> Optional[LongTermMemory]:
    """Update mutable fields; re-generate embedding when *content* changes."""
    memory = await get_memory(db, user_id, memory_id)
    if memory is None:
        return None

    update_data = memory_update.model_dump(exclude_unset=True)
    if "content" in update_data:
        update_data["embedding"] = await EmbeddingService.generate_embedding(
            update_data["content"]
        )

    for field, value in update_data.items():
        setattr(memory, field, value)

    await db.commit()
    await db.refresh(memory)
    return memory


async def delete_memory(
    db: AsyncSession,
    user_id: uuid.UUID,
    memory_id: uuid.UUID,
) -> bool:
    """Delete a memory.  Returns True if it existed, False otherwise."""
    memory = await get_memory(db, user_id, memory_id)
    if memory is None:
        return False
    await db.delete(memory)
    await db.commit()
    return True


async def delete_expired_memories(db: AsyncSession) -> int:
    """Hard-delete all memories whose TTL has elapsed.

    Intended to be called from a periodic Celery task / APScheduler job.
    Returns the number of rows deleted.
    """
    stmt = delete(LongTermMemory).where(
        LongTermMemory.expires_at.isnot(None),
        LongTermMemory.expires_at <= datetime.now(timezone.utc),
    )
    result = await db.execute(stmt)
    await db.commit()
    deleted = result.rowcount
    if deleted:
        logger.info("Cleaned up %d expired memory record(s).", deleted)
    return deleted


# ---------------------------------------------------------------------------
# Combined helper used by the execution engine
# ---------------------------------------------------------------------------

async def get_relevant_memories_for_task(
    db: AsyncSession,
    redis,
    user_id: uuid.UUID,
    agent_id: Optional[uuid.UUID],
    task: str,
) -> dict:
    """Return both short-term conversation history and semantically relevant
    long-term memories for a given *task* description.

    Returns::

        {
            "conversation_history": [...],   # from Redis
            "long_term_memories": [...],     # MemorySearchResult list
        }
    """
    # Short-term — use task as the execution ID key when no explicit ID given
    conversation = await get_conversation(redis, str(user_id))

    # Long-term — semantic search
    long_term = await search_memories(
        db=db,
        user_id=user_id,
        query=task,
        limit=10,
        threshold=0.4,
        agent_id=agent_id,
    )

    return {
        "conversation_history": conversation,
        "long_term_memories": long_term,
    }
