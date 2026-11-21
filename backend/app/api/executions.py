from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.db.session import SessionLocal, get_db
from app.models.execution import Execution, ExecutionStatus
from app.models.agent import Agent
from app.models.event import Event
from app.schemas.execution import ExecutionCreate, ExecutionOut
from app.schemas.event import EventOut
from app.services.agent_runner import run_agent
import asyncio, json

router = APIRouter()

@router.post("", response_model=ExecutionOut)
def create_execution(exec_in: ExecutionCreate, db: Session = Depends(get_db)):
    agent = db.query(Agent).filter(Agent.id == exec_in.agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    ex = Execution(agent_id=exec_in.agent_id, input_text=exec_in.input_text, status=ExecutionStatus.PENDING)
    db.add(ex)
    db.commit()
    db.refresh(ex)
    asyncio.create_task(run_agent(ex.id, agent, exec_in.input_text or ""))
    return ex

@router.get("", response_model=list[ExecutionOut])
def list_executions(db: Session = Depends(get_db)):
    return db.query(Execution).all()

@router.get("/{exec_id}", response_model=ExecutionOut)
def get_execution(exec_id: int, db: Session = Depends(get_db)):
    ex = db.query(Execution).filter(Execution.id == exec_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Execution not found")
    return ex

@router.get("/{exec_id}/events")
def stream_events(exec_id: int, db: Session = Depends(get_db)):
    ex = db.query(Execution).filter(Execution.id == exec_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Execution not found")

    async def event_stream():
        last_id = 0
        while True:
            events = db.query(Event).filter(Event.execution_id == exec_id, Event.id > last_id).all()
            for ev in events:
                last_id = ev.id
                payload = {"id": ev.id, "type": ev.type, "content": ev.content}
                yield f"data: {json.dumps(payload)}\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(event_stream(), media_type="text/event-stream")
