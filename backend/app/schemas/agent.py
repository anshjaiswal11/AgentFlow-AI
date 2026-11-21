from pydantic import BaseModel
from typing import Optional
from datetime import datetime
class AgentBase(BaseModel):
    name: str
    description: Optional[str] = None
    system_prompt: Optional[str] = None
    model: Optional[str] = "openrouter/auto"
    temperature: Optional[float] = 0.7
    is_active: Optional[bool] = True
class AgentCreate(AgentBase):
    pass
class AgentUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    system_prompt: Optional[str] = None
    model: Optional[str] = None
    temperature: Optional[float] = None
    is_active: Optional[bool] = None
class AgentOut(AgentBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    class Config:
        from_attributes = True
