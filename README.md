# Knowledge Hub

Project-based knowledge management, optional multi-level web crawling, interconnected Markdown articles (Live Preview + Footnotes + Obsidian-style Knowledge Graph), Visual Knowledge Boards, and Streamable HTTP MCP (`/mcp`) for AI Agents.

## Stack
- **Frontend:** Next.js 15 (App Router, TypeScript), Tailwind CSS v4, `@xyflow/react`, `react-markdown` + `remark-gfm`, `lucide-react`
- **Backend:** FastAPI (Python 3.13), SQLAlchemy 2 Async, Alembic, PostgreSQL 16 + `pgvector` + `pg_trgm` + `unaccent`, `trafilatura` async web crawler, official Python `mcp` SDK (`Streamable HTTP /mcp`)
- **Deployment:** Docker & `docker-compose.yml`

## Quick Start (Docker Compose)
1. Copy `.env.example` to `.env` and fill in `POSTGRES_PASSWORD`, `DATABASE_URL`, and `JWT_SECRET_KEY`:
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL, Backend (auto-runs `alembic upgrade head`), and Frontend:
   ```bash
   docker compose up -d --build
   ```
3. Open:
   - Web App: `http://localhost:3000`
   - FastAPI Swagger Docs: `http://localhost:8000/docs`
   - MCP Streamable HTTP Endpoint: `http://localhost:8000/mcp`

## Local Development
### Backend
```bash
cd backend
uv sync --python 3.13
.venv/bin/uvicorn app.main:app --reload --port 8000
```
### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Documentation
- [Architecture](docs/architecture.md)
- [Database ERD](docs/database-erd.md)
- [Core Flows](docs/flows.md)
- [REST API & SSE Spec](docs/api-spec.md)
- [MCP Server Spec](docs/mcp-spec.md)
- [UI/UX Spec](docs/ui-ux-spec.md)
