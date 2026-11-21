"""
Database Query Tool — executes authorized, read-only SQL queries.
Requires human approval before execution. Strictly forbids mutation operations.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, Optional, List

from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text

from app.database import AsyncSessionLocal
from app.tools.base import BaseTool, ToolResult

logger = logging.getLogger(__name__)

# Dangerous keywords that are strictly prohibited in queries
MUTATION_KEYWORDS = (
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "CREATE",
    "TRUNCATE",
    "REPLACE",
    "GRANT",
    "REVOKE",
    "EXEC",
    "EXECUTE",
    "MERGE",
    "UPSERT",
    "CALL",
    "COPY",
)

MAX_ROWS = 100


class DBQueryInput(BaseModel):
    query: str = Field(
        ...,
        description="The read-only SQL query to execute (must start with SELECT or WITH).",
        min_length=6,
    )
    max_rows: int = Field(
        default=50,
        ge=1,
        le=MAX_ROWS,
        description=f"Maximum number of rows to return (up to {MAX_ROWS}).",
    )

    @field_validator("query")
    @classmethod
    def validate_read_only(cls, query_str: str) -> str:
        clean = query_str.strip()
        # Remove SQL comments
        uncommented = re.sub(r"--.*?$|/\*.*?\*/", "", clean, flags=re.MULTILINE).strip()

        # Check for multiple SQL statements (semicolon separator)
        statements = [s.strip() for s in uncommented.split(";") if s.strip()]
        if len(statements) > 1:
            raise ValueError("Only a single SQL statement is allowed.")

        if not statements:
            raise ValueError("Empty SQL query.")

        stmt = statements[0]
        first_word = stmt.split()[0].upper()

        if first_word not in ("SELECT", "WITH", "EXPLAIN"):
            raise ValueError(
                f"Only read-only queries (SELECT, WITH, EXPLAIN) are permitted. Found: {first_word}"
            )

        # Inspect token words for any forbidden mutation keywords
        words = set(re.findall(r"\b[A-Z]+\b", stmt.upper()))
        forbidden_found = words.intersection(MUTATION_KEYWORDS)
        if forbidden_found:
            raise ValueError(
                f"Disallowed mutation operations detected in query: {', '.join(forbidden_found)}"
            )

        return clean


class DBQueryTool(BaseTool):
    name = "db_query"
    description = (
        "Execute a safe, read-only SQL query (SELECT) against the database. "
        "Sensitive action: Requires human approval before execution. "
        "Strictly prevents any data modification (INSERT/UPDATE/DELETE/DROP etc.)."
    )
    input_schema = DBQueryInput
    requires_approval = True  # Triggers human approval flow!

    async def execute(self, input_data: Dict[str, Any], user_id: str) -> ToolResult:
        validated = self.validate_input(input_data)
        query_text = validated.query.rstrip(";")

        # Automatically wrap or limit query if not already limited
        if "LIMIT" not in query_text.upper():
            wrapped_query = f"{query_text} LIMIT {validated.max_rows}"
        else:
            wrapped_query = query_text

        try:
            async with AsyncSessionLocal() as session:
                result = await session.execute(text(wrapped_query))
                
                # Fetch column names
                columns: List[str] = list(result.keys()) if result.returns_rows else []
                
                if not result.returns_rows:
                    return ToolResult(
                        success=True,
                        output={"columns": [], "rows": [], "row_count": 0, "message": "Query executed successfully with no rows returned."},
                        metadata={"query": wrapped_query},
                    )

                rows = result.fetchmany(validated.max_rows)
                formatted_rows = [
                    {col: (str(val) if val is not None else None) for col, val in zip(columns, row)}
                    for row in rows
                ]

                return ToolResult(
                    success=True,
                    output={
                        "columns": columns,
                        "rows": formatted_rows,
                        "row_count": len(formatted_rows),
                    },
                    metadata={"query": wrapped_query, "row_count": len(formatted_rows)},
                )

        except Exception as exc:
            logger.error("DB query execution error for user %s: %s", user_id, exc, exc_info=True)
            return ToolResult(
                success=False,
                output=None,
                error=f"Database query error: {str(exc)}",
            )
