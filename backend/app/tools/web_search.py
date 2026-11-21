"""
Web search tool — uses DuckDuckGo (duckduckgo-search package) with Redis
caching to avoid duplicate API calls.
"""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

from app.tools.base import BaseTool, ToolResult

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Input schema
# ---------------------------------------------------------------------------

class WebSearchInput(BaseModel):
    query: str = Field(
        ...,
        description="The search query string.",
        min_length=1,
        max_length=500,
    )
    max_results: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Maximum number of results to return (1–10, default 5).",
    )

    @field_validator("query")
    @classmethod
    def strip_query(cls, v: str) -> str:
        return v.strip()


# ---------------------------------------------------------------------------
# Result shape
# ---------------------------------------------------------------------------

class SearchResult(BaseModel):
    title: str
    url: str
    snippet: str


# ---------------------------------------------------------------------------
# Tool class
# ---------------------------------------------------------------------------

CACHE_TTL_SECONDS = 300  # 5 minutes


class WebSearchTool(BaseTool):
    name = "web_search"
    description = (
        "Search the web using DuckDuckGo and return a list of relevant results "
        "(title, URL, snippet). Results are cached for 5 minutes to reduce "
        "redundant requests."
    )
    input_schema = WebSearchInput
    requires_approval = False

    # ------------------------------------------------------------------
    # Cache helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _cache_key(query: str, max_results: int) -> str:
        raw = f"web_search:{query.lower()}:{max_results}"
        return "tool:" + hashlib.sha256(raw.encode()).hexdigest()

    async def _get_cached(self, key: str) -> Optional[List[Dict[str, str]]]:
        try:
            from app.redis_client import get_redis  # deferred to avoid startup issues
            redis = await get_redis()
            data = await redis.get(key)
            if data:
                return json.loads(data)
        except Exception as exc:
            logger.warning("Redis get failed for web_search cache: %s", exc)
        return None

    async def _set_cached(self, key: str, results: List[Dict[str, str]]) -> None:
        try:
            from app.redis_client import get_redis
            redis = await get_redis()
            await redis.set(key, json.dumps(results), ex=CACHE_TTL_SECONDS)
        except Exception as exc:
            logger.warning("Redis set failed for web_search cache: %s", exc)

    # ------------------------------------------------------------------
    # Core search
    # ------------------------------------------------------------------

    async def _do_search(self, query: str, max_results: int) -> List[Dict[str, str]]:
        """Run the actual DuckDuckGo search (blocking call in thread pool)."""
        import asyncio
        from duckduckgo_search import DDGS

        def _sync_search() -> List[Dict[str, str]]:
            results: List[Dict[str, str]] = []
            with DDGS() as ddgs:
                for item in ddgs.text(query, max_results=max_results):
                    results.append(
                        {
                            "title": item.get("title", ""),
                            "url": item.get("href", item.get("url", "")),
                            "snippet": item.get("body", item.get("snippet", "")),
                        }
                    )
            return results

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _sync_search)

    # ------------------------------------------------------------------
    # execute
    # ------------------------------------------------------------------

    async def execute(self, input_data: Dict[str, Any], user_id: str) -> ToolResult:
        try:
            validated = self.validate_input(input_data)
        except ValueError as exc:
            return ToolResult(success=False, output=None, error=str(exc))

        query = validated.query
        max_results = validated.max_results
        cache_key = self._cache_key(query, max_results)

        # Try cache first
        cached = await self._get_cached(cache_key)
        from_cache = cached is not None
        raw_results = cached if from_cache else None

        if raw_results is None:
            try:
                raw_results = await self._do_search(query, max_results)
                await self._set_cached(cache_key, raw_results)
            except Exception as exc:
                logger.exception("DuckDuckGo search failed for query %r", query)
                error_msg = str(exc)
                # Provide user-friendly messages for common errors
                if "ratelimit" in error_msg.lower() or "429" in error_msg:
                    error_msg = (
                        "DuckDuckGo rate limit reached. Please wait a moment "
                        "and try again."
                    )
                elif "network" in error_msg.lower() or "connect" in error_msg.lower():
                    error_msg = "Network error while searching. Check connectivity."
                return ToolResult(success=False, output=None, error=error_msg)

        # Validate / structure results
        results: List[SearchResult] = []
        for item in raw_results:
            try:
                results.append(SearchResult(**item))
            except Exception:
                pass  # skip malformed items

        # Format as readable text for LLM
        formatted = self._format_for_llm(query, results)

        return ToolResult(
            success=True,
            output=formatted,
            metadata={
                "query": query,
                "result_count": len(results),
                "from_cache": from_cache,
                "results": [r.model_dump() for r in results],
            },
        )

    # ------------------------------------------------------------------
    # Formatting
    # ------------------------------------------------------------------

    @staticmethod
    def _format_for_llm(query: str, results: List[SearchResult]) -> str:
        if not results:
            return f"No results found for query: {query!r}"

        lines = [f"Search results for: {query!r}", ""]
        for i, result in enumerate(results, 1):
            lines.append(f"{i}. **{result.title}**")
            lines.append(f"   URL: {result.url}")
            if result.snippet:
                lines.append(f"   {result.snippet}")
            lines.append("")

        return "\n".join(lines).rstrip()
