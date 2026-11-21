"""
Pydantic v2 schemas for the AI Agent Builder module.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VALID_TOOLS: List[str] = [
    "calculator",
    "web_search",
    "file_reader",
    "csv_analyzer",
    "db_query",
    "delegate_agent",
]

VALID_LLM_MODELS: List[str] = [
    # Groq free tier
    "llama-3.1-8b-instant",
    "llama-3.1-70b-versatile",
    "llama-3.2-3b-preview",
    "mixtral-8x7b-32768",
    "gemma2-9b-it",
    "gemma-7b-it",
    # OpenRouter free models
    "google/gemma-4-31b-it:free",
    "google/gemma-4-26b-a4b-it:free",
    "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "nvidia/nemotron-3-embed-1b:free",
    "fish-audio/s2.1-pro-free:free",
    "nvidia/nemotron-3.5-lightning:free",
    "respan/span-01-lite:free",
    "nvidia/nemotron-3.5-super-vl:free",
    "nvidia/nemotron-3.5-embed-8b:free",
    "recursive/flint-v1.0:free",
    "heygen/heygen-voice-1-turbo:free",
    "particle-ai/particle-1:free",
    "liquid/lfm-3-1.7b:free",
    "baidu/ernie-5.5-flash-preview:free",
    "perplexity/pplx-decider-v1.3:free",
    "perplexity/pplx-decider-flash-v1.3:free",
    "inclusionai/ling-3.2-flash:free",
    "recraft/recraft-v4.1-flash-v2:free",
]

# ---------------------------------------------------------------------------
# Base schema
# ---------------------------------------------------------------------------


class AgentBase(BaseModel):
    """Fields shared by create / update schemas."""

    model_config = ConfigDict(from_attributes=True)

    name: Optional[str] = Field(None, max_length=100, examples=["My Research Agent"])
    description: Optional[str] = Field(None, examples=["Searches the web and summarises findings."])
    system_instructions: Optional[str] = Field(
        None,
        examples=["You are a helpful research assistant. Always cite sources."],
    )
    llm_model: Optional[str] = Field(
        None,
        examples=["llama-3.1-8b-instant"],
    )
    temperature: Optional[float] = Field(None, ge=0.0, le=2.0, examples=[0.7])
    max_tokens: Optional[int] = Field(None, ge=1, le=8192, examples=[2048])
    max_steps: Optional[int] = Field(None, ge=1, le=50, examples=[10])
    memory_enabled: Optional[bool] = Field(None, examples=[True])
    tools: Optional[List[str]] = Field(None, examples=[["web_search", "file_reader"]])

    @model_validator(mode="before")
    @classmethod
    def normalize_aliases(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "model" in data and "llm_model" not in data:
                data["llm_model"] = data.pop("model")
            if "system_prompt" in data and "system_instructions" not in data:
                data["system_instructions"] = data.pop("system_prompt")
        return data

    # ------------------------------------------------------------------
    # Validators
    # ------------------------------------------------------------------

    @field_validator("tools")
    @classmethod
    def validate_tools(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return v
        invalid = set(v) - set(VALID_TOOLS)
        if invalid:
            raise ValueError(
                f"Invalid tool(s): {sorted(invalid)}. "
                f"Allowed tools are: {VALID_TOOLS}"
            )
        # Deduplicate while preserving order
        seen: set[str] = set()
        deduped: List[str] = []
        for tool in v:
            if tool not in seen:
                seen.add(tool)
                deduped.append(tool)
        return deduped

    @field_validator("llm_model")
    @classmethod
    def validate_llm_model(cls, v: Optional[str]) -> Optional[str]:
        if not v or not str(v).strip():
            return "llama-3.1-8b-instant"
        return str(v).strip()


# ---------------------------------------------------------------------------
# Create schema
# ---------------------------------------------------------------------------


class AgentCreate(AgentBase):
    """Schema for creating a new agent. All key fields are required."""

    name: str = Field(..., min_length=1, max_length=100, examples=["My Research Agent"])
    llm_model: str = Field(
        default="llama-3.1-8b-instant",
        examples=["llama-3.1-8b-instant"],
    )
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=2048, ge=1, le=8192)
    max_steps: int = Field(default=10, ge=1, le=50)
    memory_enabled: bool = Field(default=True)
    tools: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Update schema
# ---------------------------------------------------------------------------


class AgentUpdate(AgentBase):
    """Schema for partially updating an agent. Every field is optional."""

    # All fields inherited from AgentBase are already Optional.
    pass


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------


class AgentResponse(BaseModel):
    """Full agent details returned from the API."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    description: Optional[str]
    system_instructions: Optional[str]
    llm_model: str
    temperature: float
    max_tokens: int
    max_steps: int
    memory_enabled: bool
    tools: List[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    # Computed field — populated by the service layer
    execution_count: int = Field(default=0)


class AgentListResponse(BaseModel):
    """Paginated list of agents."""

    model_config = ConfigDict(from_attributes=True)

    agents: List[AgentResponse]
    items: Optional[List[AgentResponse]] = None
    total: int
    page: int
    page_size: int
    total_pages: int

    @model_validator(mode="after")
    def sync_items(self) -> "AgentListResponse":
        if self.items is None:
            self.items = self.agents
        elif not self.agents:
            self.agents = self.items
        return self


# ---------------------------------------------------------------------------
# Template schema
# ---------------------------------------------------------------------------


class AgentTemplate(BaseModel):
    """Predefined agent template for quick-start."""

    model_config = ConfigDict(from_attributes=True)

    id: str = Field(..., examples=["research"])
    name: str = Field(..., examples=["Research Agent"])
    description: str = Field(..., examples=["Searches the web and summarises findings."])
    system_instructions: str
    llm_model: str = Field(default="llama-3.1-8b-instant")
    temperature: float = Field(default=0.7)
    max_tokens: int = Field(default=2048)
    max_steps: int = Field(default=10)
    memory_enabled: bool = Field(default=True)
    tools: List[str]


# ---------------------------------------------------------------------------
# Stats schema
# ---------------------------------------------------------------------------


class AgentStats(BaseModel):
    """Execution statistics for a single agent."""

    model_config = ConfigDict(from_attributes=True)

    agent_id: uuid.UUID
    total_executions: int
    successful_executions: int
    failed_executions: int
    pending_executions: int
    success_rate: float  # 0.0 – 1.0
    avg_steps_used: Optional[float]
    last_executed_at: Optional[datetime]
