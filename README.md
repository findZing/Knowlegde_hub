# Knowledge Hub

Project-based knowledge management, optional multi-level web crawling, interconnected Markdown articles (Live Preview + Footnotes + Obsidian-style Knowledge Graph), Visual Knowledge Boards, and Streamable HTTP MCP (`/mcp`) for AI Agents.

## Stack
- **Frontend:** Next.js 15 (App Router, TypeScript), Tailwind CSS v4, `@xyflow/react`, `react-markdown` + `remark-gfm`, `lucide-react`
- **Backend:** FastAPI (Python 3.13), SQLAlchemy 2 Async, Alembic, PostgreSQL 16 + `pgvector` + `pg_trgm` + `unaccent`, `trafilatura` async web crawler, official Python `mcp` SDK (`Streamable HTTP /mcp`)
- **Deployment:** Docker & `docker-compose.yml`

## Quick Start (Docker Compose)
1. Copy `.env.example` to `.env` and fill in required values (`POSTGRES_PASSWORD`, `DATABASE_URL`, `JWT_SECRET_KEY`, ports `BACKEND_PORT` / `FRONTEND_PORT` / `POSTGRES_PORT`, and URLs):
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL, Backend (auto-runs `alembic upgrade head`), and Frontend:
   ```bash
   docker compose up -d --build
   ```
3. Open (using the ports configured in `.env`, e.g. `FRONTEND_PORT=3000`, `BACKEND_PORT=8000`):
   - Web App: `http://localhost:${FRONTEND_PORT}`
   - FastAPI Swagger Docs: `http://localhost:${BACKEND_PORT}/docs`
   - MCP Streamable HTTP Endpoint: `http://localhost:${BACKEND_PORT}/mcp`

## Local Development
Ensure `.env` exists at the repository root before starting either service (both backend and frontend fail fast if required variables are missing).

### Backend
```bash
cd backend
uv sync --python 3.13
set -a && source ../.env && set +a
.venv/bin/uvicorn app.main:app --reload --host "$BACKEND_HOST" --port "$BACKEND_PORT"
```
### Frontend
```bash
cd frontend
npm install
npm run dev
```
> `npm run dev` and `npm run start` automatically load `FRONTEND_HOST` and `FRONTEND_PORT` from the root `.env`.

## Documentation
- [Architecture](docs/architecture.md)
- [Database ERD](docs/database-erd.md)
- [Core Flows](docs/flows.md)
- [REST API & SSE Spec](docs/api-spec.md)
- [MCP Server Spec](docs/mcp-spec.md)
- [UI/UX Spec](docs/ui-ux-spec.md)
