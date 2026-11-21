from pydantic import BaseModel
from typing import Optional
from datetime import datetime
class ExecutionBase(BaseModel):
    agent_id: int
    input_text: Optional[str] = None
class ExecutionCreate(ExecutionBase):
    pass
class ExecutionOut(ExecutionBase):
    id: int
    status: str
    output_text: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    class Config:
        from_attributes = True
