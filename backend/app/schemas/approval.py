from pydantic import BaseModel
from typing import Optional
from datetime import datetime
class ApprovalBase(BaseModel):
    execution_id: int
    action: str
class ApprovalCreate(ApprovalBase):
    pass
class ApprovalOut(ApprovalBase):
    id: int
    status: str
    created_at: datetime
    decided_at: Optional[datetime] = None
    class Config:
        from_attributes = True
class ApprovalDecision(BaseModel):
    status: str
