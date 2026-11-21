import asyncio
from app.db.session import SessionLocal
from app.models.execution import Execution, ExecutionStatus
from app.models.event import Event
from app.services.openrouter import chat_completion
async def run_agent(execution_id: int, agent, input_text: str):
    db = SessionLocal()
    try:
        exec_row = db.query(Execution).filter(Execution.id == execution_id).first()
        if not exec_row:
            return
        exec_row.status = ExecutionStatus.RUNNING
        db.commit()
        def add_event(etype, content):
            ev = Event(execution_id=execution_id, type=etype, content=content)
            db.add(ev)
            db.commit()
        add_event("log", f"Starting execution for agent: {agent.name}")
        messages = [
            {"role": "system", "content": agent.system_prompt or "You are a helpful assistant."},
            {"role": "user", "content": input_text},
        ]
        try:
            result = await chat_completion(messages, model=agent.model, temperature=agent.temperature or 0.7)
            content = result["choices"][0]["message"]["content"]
            add_event("result", content)
            exec_row.output_text = content
            exec_row.status = ExecutionStatus.COMPLETED
            add_event("log", "Execution completed successfully")
        except Exception as e:
            exec_row.status = ExecutionStatus.FAILED
            add_event("error", str(e))
        db.commit()
    finally:
        db.close()
