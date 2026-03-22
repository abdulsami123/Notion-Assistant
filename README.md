# 📓 Notion Assistant

A full-stack AI-powered revision assistant that syncs with your Notion workspace, stores notes as semantic embeddings, and lets you query and review your knowledge through a conversational interface.

---

## Overview

Notion Assistant ingests content from your Notion pages, chunks and embeds it using transformer models, and stores vectors in PostgreSQL via `pgvector`. A FastAPI backend exposes endpoints for note retrieval and AI-driven revision sessions, while a TypeScript/React frontend provides the conversational UI. An `Automation` layer handles scheduled syncing and background jobs.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend API | FastAPI, Python 3.11+, Uvicorn |
| Database | PostgreSQL + pgvector |
| ORM | SQLAlchemy (async) |
| Embeddings | `sentence-transformers` via HuggingFace Transformers |
| LLM Integration | OpenAI SDK |
| Frontend | React, TypeScript, CSS |
| Dependency Management | `uv` |
| Automation | Python scripts (scheduled sync jobs) |

---

## Project Structure

```
Notion-Assistant/
├── main.py              # FastAPI app entrypoint
├── pyproject.toml       # Python dependencies (managed with uv)
├── server/
│   ├── core/
│   │   ├── database.py  # Async SQLAlchemy engine & session
│   │   └── logging.py   # Structured logging setup
│   └── routes/
│       ├── notes.py     # Notes ingestion & retrieval endpoints
│       └── revision.py  # AI revision/quiz session endpoints
├── client/              # React + TypeScript frontend
├── Automation/          # Notion sync scripts & scheduled jobs
└── logs/                # Application log output
```

---

## Features

- **Notion Sync** — Pulls pages from your Notion workspace and parses them into chunks
- **Semantic Search** — Embeds chunks with `all-mpnet-base-v2` (768-dim) and stores them in pgvector for similarity search
- **AI Revision Sessions** — Query your notes conversationally; the LLM synthesizes answers grounded in your own content
- **Async API** — Fully async FastAPI backend with SQLAlchemy async sessions
- **React Frontend** — Clean TypeScript UI for browsing notes and running revision sessions
- **Structured Logging** — Rotating log files under `logs/` with configurable log levels

---

## Getting Started

### Prerequisites

- Python 3.11+
- PostgreSQL with the `pgvector` extension enabled
- Node.js 18+ (for the frontend)
- [`uv`](https://github.com/astral-sh/uv) for Python dependency management

### 1. Clone the repo

```bash
git clone https://github.com/abdulsami123/Notion-Assistant.git
cd Notion-Assistant
```

### 2. Set up environment variables

Create a `.env` file in the project root:

```env
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/notion_assistant
NOTION_API_KEY=your_notion_integration_token
OPENAI_API_KEY=your_openai_api_key
```

### 3. Install Python dependencies

```bash
uv sync
```

### 4. Enable pgvector in PostgreSQL

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

### 5. Start the backend

```bash
python main.py
```

The API will start at `http://localhost:8000`. Database tables are created automatically on startup.

### 6. Start the frontend

```bash
cd client
npm install
npm run dev
```

The frontend will be available at `http://localhost:5173`.

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health check |
| `GET` | `/api/notes` | Retrieve paginated notes |
| `POST` | `/api/notes` | Ingest / upsert a note |
| `POST` | `/api/revision` | Start an AI revision session |

Full interactive docs available at `http://localhost:8000/docs` (Swagger UI).

---

## Notion Sync

Scripts in the `Automation/` directory handle periodic syncing from Notion. Configure your target page IDs and run sync jobs manually or via a scheduler (e.g., cron):

```bash
python Automation/sync.py
```

---

## License

MIT
