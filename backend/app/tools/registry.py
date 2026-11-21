"""
Tool Registry — singleton that holds every registered BaseTool.

Auto-registers all built-in tools on first import.
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional

from app.tools.base import BaseTool

logger = logging.getLogger(__name__)


class ToolRegistry:
    """
    Singleton registry for all AgentFlow tools.

    Usage
    -----
    registry = ToolRegistry.get_instance()
    registry.register(CalculatorTool())
    tool = registry.get_tool("calculator")
    """

    _instance: Optional["ToolRegistry"] = None
    _tools: Dict[str, BaseTool] = {}

    # ------------------------------------------------------------------
    # Singleton
    # ------------------------------------------------------------------

    def __new__(cls) -> "ToolRegistry":
        if cls._instance is None:
            inst = super().__new__(cls)
            inst._tools = {}
            cls._instance = inst
        return cls._instance

    @classmethod
    def get_instance(cls) -> "ToolRegistry":
        """Return (or create) the singleton ToolRegistry."""
        return cls()

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------

    def register(self, tool: BaseTool) -> None:
        """
        Register *tool* under its ``name`` attribute.

        Raises
        ------
        ValueError – if the tool's name is empty or already registered.
        """
        if not tool.name:
            raise ValueError(f"Tool {tool!r} has no name set.")
        if tool.name in self._tools:
            logger.warning("Tool %r is already registered; overwriting.", tool.name)
        self._tools[tool.name] = tool
        logger.debug("Registered tool %r.", tool.name)

    def unregister(self, name: str) -> None:
        """Remove a tool by name (useful in tests)."""
        self._tools.pop(name, None)

    # ------------------------------------------------------------------
    # Retrieval
    # ------------------------------------------------------------------

    def get_tool(self, name: str) -> Optional[BaseTool]:
        """Return the tool registered under *name*, or None."""
        return self._tools.get(name)

    def has_tool(self, name: str) -> bool:
        """Check whether a tool with *name* is registered."""
        return name in self._tools

    async def execute_tool(self, name: str, input_data: Any, db: Any = None, user_id: str = "system") -> Any:
        """Execute a registered tool by name with input parameters."""
        import json
        tool = self.get_tool(name)
        if not tool:
            raise ValueError(f"Tool '{name}' is not registered.")

        if isinstance(input_data, str):
            try:
                input_data = json.loads(input_data)
            except Exception:
                pass
        if not isinstance(input_data, dict):
            input_data = {"expression": str(input_data), "query": str(input_data)}

        # Call execute() which all BaseTool subclasses implement
        if hasattr(tool, "execute"):
            res = await tool.execute(input_data=input_data, user_id=user_id)
            if hasattr(res, "output"):
                if not getattr(res, "success", True):
                    return f"Tool error: {getattr(res, 'error', 'Unknown error')}"
                out = res.output
                if isinstance(out, (dict, list)):
                    return json.dumps(out)
                return str(out)
            return str(res)
        elif hasattr(tool, "run"):
            if name == "db_query" and db is not None:
                return await tool.run(db=db, **input_data)
            return await tool.run(**input_data)
        else:
            raise AttributeError(f"Tool '{name}' has neither 'execute' nor 'run' method.")

    def get_tools_for_agent(self, tool_names: List[str]) -> List[BaseTool]:
        """
        Return the subset of registered tools whose names appear in *tool_names*.

        Unknown names are silently skipped (with a warning).
        """
        result: List[BaseTool] = []
        for name in tool_names:
            tool = self._tools.get(name)
            if tool is None:
                logger.warning("Tool %r requested but not registered.", name)
            else:
                result.append(tool)
        return result

    def get_all_tools(self) -> Dict[str, BaseTool]:
        """Return a shallow copy of the full tool map."""
        return dict(self._tools)

    # ------------------------------------------------------------------
    # LLM-prompt helpers
    # ------------------------------------------------------------------

    def get_tools_description(self, tool_names: List[str]) -> str:
        """
        Format descriptions of the requested tools for injection into an LLM prompt.

        Returns a multi-line string with one block per tool, separated by blank lines.
        """
        tools = self.get_tools_for_agent(tool_names)
        if not tools:
            return "No tools available."
        return "\n\n".join(tool.get_description_for_llm() for tool in tools)

    def get_all_tools_description(self) -> str:
        """Return descriptions for every registered tool."""
        return self.get_tools_description(list(self._tools.keys()))

    # ------------------------------------------------------------------
    # Dunder helpers
    # ------------------------------------------------------------------

    def __len__(self) -> int:
        return len(self._tools)

    def __contains__(self, name: str) -> bool:
        return name in self._tools

    def __repr__(self) -> str:
        names = list(self._tools.keys())
        return f"<ToolRegistry tools={names}>"


# ---------------------------------------------------------------------------
# Auto-register built-in tools
# ---------------------------------------------------------------------------

def _auto_register() -> None:
    """Import every built-in tool and register it with the singleton registry."""
    # Local imports to avoid circular dependencies at module load time
    from app.tools.calculator import CalculatorTool
    from app.tools.web_search import WebSearchTool
    from app.tools.file_reader import FileReaderTool
    from app.tools.csv_analyzer import CSVAnalyzerTool
    from app.tools.db_query import DBQueryTool
    from app.tools.delegate_agent import DelegateAgentTool

    registry = ToolRegistry.get_instance()
    builtin_tools: List[BaseTool] = [
        CalculatorTool(),
        WebSearchTool(),
        FileReaderTool(),
        CSVAnalyzerTool(),
        DBQueryTool(),
        DelegateAgentTool(),
    ]
    for tool in builtin_tools:
        try:
            registry.register(tool)
        except Exception as exc:  # pragma: no cover
            logger.error("Failed to register built-in tool %r: %s", tool.name, exc)


# Run once when this module is imported
_auto_register()

# ---------------------------------------------------------------------------
# FastAPI Router for Tools
# ---------------------------------------------------------------------------
from fastapi import APIRouter, HTTPException, Depends
from app.auth.dependencies import get_current_user

router = APIRouter()

@router.get("", summary="List available tools")
@router.get("/", include_in_schema=False)
async def list_tools(current_user: Any = Depends(get_current_user)):
    """Return all registered tools and their metadata/schemas."""
    registry = ToolRegistry.get_instance()
    all_tools = registry.get_all_tools()
    results = []
    for name, tool in all_tools.items():
        results.append({
            "name": tool.name,
            "description": tool.description,
            "requires_approval": tool.requires_approval,
            "input_schema": tool.input_schema.model_json_schema() if tool.input_schema else {},
        })
    return {"tools": results, "total": len(results)}

@router.get("/{tool_name}", summary="Get tool details")
async def get_tool_details(tool_name: str, current_user: Any = Depends(get_current_user)):
    """Return schema and details for a specific tool."""
    tool = ToolRegistry.get_instance().get_tool(tool_name)
    if not tool:
        raise HTTPException(status_code=404, detail=f"Tool '{tool_name}' not found.")
    return {
        "name": tool.name,
        "description": tool.description,
        "requires_approval": tool.requires_approval,
        "input_schema": tool.input_schema.model_json_schema() if tool.input_schema else {},
    }

