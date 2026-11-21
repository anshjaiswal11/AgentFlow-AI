from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.execution import Execution
from app.models.agent import Agent
from app.models.evaluation import Evaluation
from sqlalchemy import func
router = APIRouter()
@router.get("")
def get_usage(db: Session = Depends(get_db)):
    total_agents = db.query(func.count(Agent.id)).scalar()
    total_executions = db.query(func.count(Execution.id)).scalar()
    total_evals = db.query(func.count(Evaluation.id)).scalar()
    return {
        "total_agents": total_agents,
        "total_executions": total_executions,
        "total_evaluations": total_evals,
    }
