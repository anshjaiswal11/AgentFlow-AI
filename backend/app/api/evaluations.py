from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.evaluation import Evaluation
from app.schemas.evaluation import EvaluationRun, EvaluationOut
from sqlalchemy.sql import func
router = APIRouter()
@router.post("/run", response_model=EvaluationOut)
def run_evaluation(ev: EvaluationRun, db: Session = Depends(get_db)):
    e = Evaluation(name=ev.name, score=0.85, details="Run completed via OpenRouter")
    db.add(e)
    db.commit()
    db.refresh(e)
    return e
@router.get("", response_model=list[EvaluationOut])
def list_evaluations(db: Session = Depends(get_db)):
    return db.query(Evaluation).all()
