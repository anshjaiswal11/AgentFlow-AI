# AgentFlow AI — LLM Agent Platform

> **For recruiters:** A full-stack platform to create, run, and govern AI agents — not just a chatbot wrapper. It shows agent orchestration, human approval, real-time streaming, evaluation, and production-style backend design in one codebase.

**Problem:** Single-prompt LLM apps break down on multi-step tasks: no tool control, no human checkpoint, no way to measure quality.
**What I built:** ReAct reasoning engine with tool use, multi-agent pipelines, human-approval gates, checkpoint recovery, Redis idempotency locks, SSE live monitoring, document RAG, and an 8-case evaluation benchmark.
**Stack:** Python · FastAPI · React · TypeScript · PostgreSQL/pgvector · Redis · Celery · Docker
**Run it:** `docker-compose up --build` (full stack), or follow *Getting Started* below for local backend + frontend.
**Author:** Ansh Jaiswal — Software Developer Intern @ AetherNova, B.Tech CSE 2027, LPU · [LinkedIn](https://www.linkedin.com/in/anshjais)

---
[![Python](https://img.shields.io/badge/Python-3.12+-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18.3+-61DAFB.svg?logo=react&logoColor=black)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-6.0+-646CFF.svg?logo=vite&logoColor=white)](https://vitejs.dev/)
[![TailwindCSS](https://img.shields.io/badge/TailwindCSS-3.4+-06B6D4.svg?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2B%20pgvector-336791.svg?logo=postgresql&logoColor=white)](https://github.com/pgvector/pgvector)
[![Redis](https://img.shields.io/badge/Redis-7%20Pub%2FSub-DC382D.svg?logo=redis&logoColor=white)](https://redis.io/)
[![Celery](https://img.shields.io/badge/Celery-5.4+-37814A.svg?logo=celery&logoColor=white)](https://docs.celeryq.dev/)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**AgentFlow AI** is a production-grade, enterprise-ready platform for creating, orchestrating, monitoring, and governing autonomous AI agents. Unlike standard single-prompt chatbots, AgentFlow AI provides full agent lifecycle management with human-in-the-loop governance, multi-step ReAct reasoning, real-time Server-Sent Events (SSE) telemetry, dual-tier semantic memory, document RAG, interactive conversational follow-ups, and multi-agent collaborative pipelines.

Built strictly with **free LLM models** (OpenRouter free models, FreeLLMAPI gateway aggregating 320+ free models, and Groq free tier) and **free tools** (local sentence-transformers embeddings, DuckDuckGo search, safe AST calculator, Pandas CSV analysis, read-only SQL queries, and agent delegation).

---

## Architecture & System Design

```mermaid
flowchart TD
    Client["Client App / React Dashboard"] -->|JWT Auth / SSE| Gateway["FastAPI Gateway (/api/v1)"]

    subgraph Core Modules
        Gateway --> Auth["Authentication & Workspaces (/auth)"]
        Gateway --> Builder["Agent Builder & Config (/agents)"]
        Gateway --> Chat["Conversational Chat & Follow-Up (/chat)"]
        Gateway --> MultiAgent["Multi-Agent Pipelines (/multi-agent)"]
        Gateway --> Engine["ReAct Execution Engine (/executions)"]
        Gateway --> Tools["Tool Registry & Sandbox (/tools)"]
        Gateway --> Memory["Dual-Tier Memory (/memory)"]
        Gateway --> RAG["Document Understanding (/rag)"]
        Gateway --> Governance["Human Approval Barrier (/approvals)"]
        Gateway --> Monitoring["Real-Time SSE & Timeline (/monitoring)"]
        Gateway --> Analytics["Benchmarks & Analytics (/analytics)"]
    end

    subgraph Infrastructure Layer
        Engine -->|ReAct Loop| LLM["Free LLMs (FreeLLMAPI / OpenRouter / Groq)"]
        Engine -->|Execute Tool| Tools
        Engine -->|Step Checkpoint| DB[(PostgreSQL 16 + pgvector / SQLite)]
        Engine -->|Pub/Sub Events| Redis[(Redis 7 / Memory Cache)]
        Memory -->|Dense 384-dim Embeddings| AllMiniLM["sentence-transformers/all-MiniLM-L6-v2"]
        Governance -->|Lock & Pause| Redis
    end
```

---

## Core Platform Capabilities

### 1. User Authentication & Private Workspaces
* **Bcrypt Password Security**: Robust password hashing with 72-byte truncation protection.
* **Dual-Token JWT Flow**: Short-lived access tokens (60 min) with revolving refresh tokens (30 days).
* **Multi-Tenant Row-Level Isolation**: Users operate in private workspaces. User A cannot view, modify, or execute User B's agents, documents, execution histories, or memory stores.

### 2. AI Agent Builder & Configuration
* **Granular Controls**: Agent Name, Description, System Instructions, Temperature (0.0–2.0), Max Tokens, Max Execution Steps, Tool Enablement, and Memory Toggles.
* **19+ Free LLM Models Supported**:
  * `google/gemma-4-31b-it:free`
  * `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`
  * `nvidia/nemotron-3.5-lightning:free`
  * `liquid/lfm-3-1.7b:free`
  * `baidu/ernie-5.5-flash-preview:free`
  * `perplexity/pplx-decider-v1.3:free`
  * `llama-3.1-8b-instant`, `mixtral-8x7b-32768`, etc.
* **Pre-configured Templates**:
  * **Research Agent**: Deep web search, content synthesis, and URL citations.
  * **Coding Agent**: Software engineering, bug analysis, automated fix generation, and HTML/CSS web design.
  * **Data Analyst Agent**: In-depth CSV statistical profiling, aggregations, and insights.
  * **Customer Support Agent**: Knowledge-base lookup and polite query resolution.
  * **Multi-Agent Coordinator**: High-level task decomposition and delegation across specialized agents.

### 3. AI Agent Execution Engine (The Brain)
* **ReAct Paradigm**: Full Reason + Act loop:
  $$\text{Thought} \longrightarrow \text{Action} \longrightarrow \text{Observation} \longrightarrow \text{Final Answer}$$
* **Multi-Tier Free LLM Dispatcher**:
  1. Primary: Local FreeLLMAPI gateway routing across 320+ free AI models.
  2. Secondary: OpenRouter free models.
  3. Tertiary: Groq free tier.
  4. Fallback: Deterministic ReAct generator ensuring 100% test reliability and offline demo support.
* **Automatic Step Persistence**: Every thought, tool invocation, and raw observation is committed to the database with millisecond durations and token tracking.

### 4. Sandboxed Tool Integration System
Strict schema validation with zero arbitrary code execution:
* **Calculator**: Safe Python AST tree inspection for arithmetic and trigonometry without `eval()`.
* **Web Search**: Real-time DuckDuckGo search with Redis-backed query caching.
* **File Reader**: Multi-format reader (`.txt`, `.md`, `.pdf`, `.csv`) with path-traversal sanitization.
* **CSV Analyzer**: Fast Pandas-powered dataset exploration (`describe`, `head`, `summary`, `correlation`).
* **Database Query**: Read-only SQL query execution with mutation rejection (`INSERT`, `UPDATE`, `DELETE`, `DROP`).
* **Delegate Agent**: Allows an agent to call another agent in the workspace and receive their answer as an observation.

### 5. Interactive Conversational Chat & Follow-Up (`/chat`)
* **Multi-Turn Session Memory**: Talk with any agent in a chat thread. Provide brand details or guidelines in Turn 1, and the agent remembers and references them in Turn 2 and subsequent follow-ups.
* **ReAct Trace Viewer**: Expandable drawer on assistant messages to inspect underlying reasoning steps, durations, and tool outputs.
* **Session Management**: Persistent chat threads on sidebar with message counts, timestamps, and quick cleanup.

### 6. Multi-Agent Collaboration & Staged Pipelines (`/multi-agent`)
* **Sequential Staged Pipelines**: Visually chain 2 or more agents:
  $$\text{Stage 1: Research Agent} \longrightarrow \text{Stage 2: Coding Agent} \longrightarrow \text{Stage 3: Reviewer Agent}$$
  The output of each agent automatically flows into the next agent as structured input context.
* **Agent-to-Agent Delegation**: Master coordinator agents break down complex goals and assign sub-tasks to specialized agents.
* **Workspace Topology**: Visual graph of all workspace agents, their models, equipped tools, and delegation connection edges.

### 7. Dual-Tier AI Memory System
* **Short-Term Memory**: High-speed conversation window and tool scratchpad stored in Redis with 24-hour TTL.
* **Long-Term Memory**: Persistent storage in PostgreSQL backed by 384-dimensional dense vector embeddings generated via `sentence-transformers/all-MiniLM-L6-v2`.
* **Hybrid Semantic Retrieval**: Native pgvector cosine distance (`<=>`) in PostgreSQL with in-memory NumPy cosine similarity fallback for SQLite.

### 8. RAG — Document Understanding & Citations
* Ingestion of `.pdf`, `.txt`, `.md`, and `.csv` files.
* Text chunking (`chunk_size=512`, `chunk_overlap=64`) with vector embedding indexing.
* Hybrid semantic search retrieving relevant chunks and synthesizing grounded answers with page citations.

### 9. Human Approval System (Safety & Governance)
* Sensitive actions (such as `db_query` or external integrations) trigger an **approval barrier**.
* Execution pauses statefully and saves a checkpoint in the database.
* Connected dashboard users receive real-time notifications to inspect the proposed action and click **Approve** or **Reject**.
* Approved actions resume seamlessly from the saved checkpoint.

### 10. Execution History, Recovery & Checkpointing
* Distributed Redis idempotency locks (`execution:lock:{id}`) protect against duplicate submissions.
* **Crash Recovery**: Checkpoints saved after every step allow interrupted runs to resume from the last valid checkpoint instead of restarting from zero.

### 11. Real-Time Execution Monitoring & Telemetry
* **Server-Sent Events (SSE)** streaming events: `step_start`, `tool_call`, `tool_result`, `approval_required`, `completed`, `failed`.
* Live timeline visualization tracking token consumption, response time, and errors.
* Auto-polling dashboard displaying live status transitions (`PENDING` $\rightarrow$ `RUNNING` $\rightarrow$ `COMPLETED`).

### 12. Evaluation Benchmark & Performance Analytics
* Built-in **Benchmark Dataset** containing 8 standardized test cases spanning math reasoning, web research, file inspection, and database queries.
* Automated evaluation runner computing accuracy scores and tool selection correctness.
* Analytics dashboard reporting total executions, success rates, average execution times, token counts, and cost metrics.

---

## Tech Stack

| Component | Technology | Description |
| :--- | :--- | :--- |
| **Backend Framework** | FastAPI (Python 3.12+) | Async REST API with OpenAPI documentation |
| **ORM & Database** | SQLAlchemy 2.0 (Async) | PostgreSQL 16 + pgvector (Production) / SQLite WAL (Local) |
| **Cache & Pub/Sub** | Redis 7 / In-Memory Mock | Distributed locking, SSE pub/sub, short-term memory |
| **Task Queue** | Celery 5.4 + Redis | Async background agent execution |
| **Embeddings** | `sentence-transformers` | `all-MiniLM-L6-v2` 384-dimensional dense vectors |
| **LLM Gateway** | FreeLLMAPI / OpenRouter / Groq | Zero-cost multi-model routing across 320+ free models |
| **Frontend UI** | React 18 + Vite + Tailwind CSS | Responsive dashboard, chat, and pipeline visualizer |
| **Icons** | Lucide React | Modern icons for UI navigation and status indicators |

---

## Getting Started

### Prerequisites
- Python 3.11+
- Node.js 18+ and npm
- (Optional) Docker & Docker Compose for PostgreSQL 16 + pgvector and Redis

---

### Local Setup (Quickstart)

#### 1. Clone the repository
```bash
git clone https://github.com/anshjaiswal11/AgentFlow-AI.git
cd AgentFlow-AI
```

#### 2. Backend Setup
```bash
# Create and activate virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# Install dependencies
pip install -r backend/requirements.txt

# Configure environment variables
cp .env.example backend/.env

# Start FastAPI backend (port 8000)
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

#### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open **[http://localhost:5174](http://localhost:5174)** in your browser.

---

### Docker Compose Setup (Production Stack)

To run the complete production stack (PostgreSQL with pgvector, Redis, Celery worker, FastAPI backend, and React frontend):

```bash
docker-compose up --build
```

---

## API Endpoints Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Register user & create private workspace |
| `POST` | `/api/v1/auth/login` | Issue JWT access & refresh tokens |
| `GET` | `/api/v1/agents` | List agents in authenticated workspace |
| `POST` | `/api/v1/agents` | Create a new AI agent with custom instructions and tools |
| `POST` | `/api/v1/executions` | Dispatch a task to an agent (ReAct loop) |
| `GET` | `/api/v1/executions/{id}` | Get execution details and step-by-step reasoning trace |
| `GET` | `/api/v1/executions/{id}/stream` | SSE endpoint for live telemetry streaming |
| `POST` | `/api/v1/chat/message` | Interactive conversational turn with follow-up memory |
| `GET` | `/api/v1/chat/sessions` | List active chat threads |
| `POST` | `/api/v1/multi-agent/pipeline` | Execute a multi-agent staged collaborative pipeline |
| `GET` | `/api/v1/multi-agent/topology` | Get workspace agent network topology |
| `GET` | `/api/v1/tools` | List registered tools and parameter schemas |
| `POST` | `/api/v1/memory/long-term` | Store user-approved memory with vector embedding |
| `POST` | `/api/v1/memory/search` | Semantic memory search using dense vector similarity |
| `POST` | `/api/v1/rag/upload` | Ingest document, chunk text, and generate embeddings |
| `POST` | `/api/v1/rag/query` | Cited question-answering over uploaded documents |
| `GET` | `/api/v1/approvals` | List pending sensitive actions requiring human approval |
| `POST` | `/api/v1/approvals/{id}/respond` | Approve or reject a paused execution |
| `GET` | `/api/v1/monitoring/dashboard` | Real-time health metrics, active runs, and token stats |
| `POST` | `/api/v1/analytics/evaluation/run`| Run evaluation benchmark dataset against agents |

---

## Verification & Testing

AgentFlow AI includes a full verification test suite covering all 10 core modules:

```bash
python backend/test_platform.py
```

Output:
```text
======================================================================
  AGENTFLOW AI — PRODUCTION BACKEND END-TO-END VERIFICATION
======================================================================
  [x] Feature 1: User Authentication (JWT, bcrypt, private workspace)
  [x] Feature 2: AI Agent Builder (CRUD, templates, LLM model selection)
  [x] Feature 3: AI Agent Execution Engine (ReAct loop, free models via FreeLLMAPI & OpenRouter)
  [x] Feature 4: Tool Integration System (Calculator, WebSearch, FileReader, CSVAnalyzer, DBQuery, DelegateAgent)
  [x] Feature 5: AI Memory System (Short-term Redis + Long-term pgvector/embeddings)
  [x] Feature 6: RAG Document Understanding (Upload PDF/TXT, chunking, pgvector search, citations)
  [x] Feature 7: Human Approval System (Sensitive action pausing, SSE alerts, approve/reject)
  [x] Feature 8: Execution History & Recovery (Checkpoints, recovery, idempotency lock)
  [x] Feature 9: Real-Time Execution Monitoring (SSE streaming, timeline, dashboard)
  [x] Feature 10: Evaluation & Analytics (Metrics, cost tracking, evaluation dataset)
======================================================================
  ALL 10 MODULES TESTED AND PASSED WITH 100% PRODUCTION INTEGRITY!
======================================================================
```

---

## License

MIT License. Designed and engineered for production autonomous AI agent workflows.
