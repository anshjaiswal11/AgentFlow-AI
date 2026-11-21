from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.approval import Approval, ApprovalStatus
from app.models.execution import Execution
from app.schemas.approval import ApprovalCreate, ApprovalOut, ApprovalDecision
from sqlalchemy.sql import func
router = APIRouter()
@router.post("", response_model=ApprovalOut)
def create_approval(ap: ApprovalCreate, db: Session = Depends(get_db)):
    a = Approval(execution_id=ap.execution_id, action=ap.action, status=ApprovalStatus.PENDING)
    db.add(a)
    db.commit()
    db.refresh(a)
    return a
@router.post("/{approval_id}/approve", response_model=ApprovalOut)
def approve(approval_id: int, db: Session = Depends(get_db)):
    a = db.query(Approval).filter(Approval.id == approval_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Approval not found")
    a.status = ApprovalStatus.APPROVED
    a.decided_at = func.now()
    db.commit()
    db.refresh(a)
    return a
@router.post("/{approval_id}/reject", response_model=ApprovalOut)
def reject(approval_id: int, db: Session = Depends(get_db)):
    a = db.query(Approval).filter(Approval.id == approval_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Approval not found")
    a.status = ApprovalStatus.REJECTED
    a.decided_at = func.now()
    db.commit()
    db.refresh(a)
    return a
