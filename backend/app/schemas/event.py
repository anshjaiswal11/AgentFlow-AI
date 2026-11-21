from pydantic import BaseModel
from typing import Optional
from datetime import datetime
class EventBase(BaseModel):
    execution_id: int
    type: str
    content: str
class EventOut(EventBase):
    id: int
    created_at: datetime
    class Config:
        from_attributes = True
