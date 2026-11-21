from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api import agents, executions, approvals, evaluations, usage
from app.core.config import settings
app = FastAPI(title="Agentic AI Platform", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(agents.router, prefix="/api/v1/agents", tags=["agents"])
app.include_router(executions.router, prefix="/api/v1/executions", tags=["executions"])
app.include_router(approvals.router, prefix="/api/v1/approvals", tags=["approvals"])
app.include_router(evaluations.router, prefix="/api/v1/evaluations", tags=["evaluations"])
app.include_router(usage.router, prefix="/api/v1/usage", tags=["usage"])
@app.get("/health")
def health():
    return {"status": "ok"}
