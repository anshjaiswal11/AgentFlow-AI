"""
Base classes for all AgentFlow tools.
Every concrete tool must subclass BaseTool and implement execute().
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Type

from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Result model
# ---------------------------------------------------------------------------

class ToolResult(BaseModel):
    """Uniform return type for every tool execution."""

    success: bool
    output: Any
    error: Optional[str] = None
    metadata: Dict[str, Any] = {}

    class Config:
        arbitrary_types_allowed = True


# ---------------------------------------------------------------------------
# Abstract base
# ---------------------------------------------------------------------------

class BaseTool(ABC):
    """
    Abstract base class every AgentFlow tool must inherit from.

    Class-level attributes to set on each concrete subclass
    --------------------------------------------------------
    name              : str   – unique machine-readable identifier (snake_case)
    description       : str   – human/LLM-readable description of what the tool does
    input_schema      : Type[BaseModel] – Pydantic model that describes & validates input
    requires_approval : bool  – if True the execution engine must wait for human sign-off
    """

    # Subclasses override these
    name: str = ""
    description: str = ""
    input_schema: Type[BaseModel] = BaseModel
    requires_approval: bool = False

    # Optional: list of user_ids that may use this tool (empty = all users)
    _allowed_users: List[str] = []

    # ------------------------------------------------------------------
    # Abstract interface
    # ------------------------------------------------------------------

    @abstractmethod
    async def execute(self, input_data: Dict[str, Any], user_id: str) -> ToolResult:
        """
        Execute the tool with the supplied input and return a ToolResult.

        Parameters
        ----------
        input_data : dict   – raw input (will be validated by validate_input before this is called)
        user_id    : str    – identifier of the user/agent calling the tool

        Returns
        -------
        ToolResult – always return a ToolResult; never raise unhandled exceptions.
        """

    # ------------------------------------------------------------------
    # Provided helpers
    # ------------------------------------------------------------------

    def get_description_for_llm(self) -> str:
        """
        Return a formatted description suitable for injection into an LLM prompt.

        Example output::

            Tool: calculator
            Description: Safely evaluates mathematical expressions.
            Input Schema:
              expression (string, required): The math expression to evaluate.
        """
        try:
            schema = self.input_schema.model_json_schema()
        except Exception:
            schema = {}

        props = schema.get("properties", {})
        required_fields = set(schema.get("required", []))

        lines = [
            f"Tool: {self.name}",
            f"Description: {self.description}",
            "Input Schema:",
        ]

        if props:
            for field_name, field_info in props.items():
                field_type = field_info.get("type", "any")
                field_desc = field_info.get("description", "")
                req_marker = "required" if field_name in required_fields else "optional"
                line = f"  {field_name} ({field_type}, {req_marker})"
                if field_desc:
                    line += f": {field_desc}"
                lines.append(line)
        else:
            lines.append("  (no input fields)")

        if self.requires_approval:
            lines.append("NOTE: This tool requires human approval before execution.")

        return "\n".join(lines)

    def validate_input(self, input_data: Dict[str, Any]) -> BaseModel:
        """
        Validate *input_data* against *self.input_schema*.

        Returns
        -------
        Validated Pydantic model instance.

        Raises
        ------
        ValueError  – with a descriptive message on validation failure.
        """
        try:
            return self.input_schema(**input_data)
        except ValidationError as exc:
            # Flatten errors into a readable string
            errors = "; ".join(
                f"{'.'.join(str(loc) for loc in e['loc'])}: {e['msg']}"
                for e in exc.errors()
            )
            raise ValueError(f"Input validation failed for tool '{self.name}': {errors}") from exc

    def check_permissions(self, user_id: str) -> bool:
        """
        Return True if *user_id* is allowed to run this tool.

        Default implementation: allow everyone unless _allowed_users is set.
        Override in subclass for fine-grained access control.
        """
        if not self._allowed_users:
            return True
        return user_id in self._allowed_users

    # ------------------------------------------------------------------
    # Repr / identity helpers
    # ------------------------------------------------------------------

    def __repr__(self) -> str:
        return f"<Tool name={self.name!r} requires_approval={self.requires_approval}>"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, BaseTool):
            return NotImplemented
        return self.name == other.name

    def __hash__(self) -> int:
        return hash(self.name)
