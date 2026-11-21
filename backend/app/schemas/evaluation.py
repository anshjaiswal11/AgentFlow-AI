from pydantic import BaseModel
from typing import Optional
class EvaluationRun(BaseModel):
    agent_id: Optional[int] = None
    name: str = "default"
class EvaluationOut(BaseModel):
    id: int
    name: str
    score: Optional[float]
    details: Optional[str]
    created_at: str
    class Config:
        from_attributes = True
