# Kiến trúc Hệ thống — Knowledge Hub

Tài liệu mô tả kiến trúc tổng thể, phân tầng kỹ thuật, hạ tầng tìm kiếm, bảo mật, đồng bộ realtime (SSE) và mô hình triển khai Docker cho **Knowledge Hub**.

---

## 1. Tổng quan Hệ thống

**Knowledge Hub** là phần mềm quản lý tài liệu, xây dựng kho tri thức và trực quan hóa liên kết ý tưởng theo từng **Project**, hỗ trợ cộng tác đa người dùng và kết nối trực tiếp AI Agent qua giao thức **MCP (Model Context Protocol)**.

### Công nghệ lõi
| Thành phần | Công nghệ | Vai trò |
|---|---|---|
| Frontend | **Next.js (App Router, TypeScript)**, Tailwind CSS, React Flow, Force Graph, Markdown Editor/Preview | Giao diện Monochrome High-Contrast (Light/Dark) + bảng màu accent bên trong, song ngữ `EN/VI`, đồng bộ SSE |
| Backend API | **FastAPI (Python 3.12+)**, Async SQLAlchemy 2.0, `asyncpg`, Alembic, Pydantic v2 | REST API phân tầng (`router` / `service` / `repository` / `schema`), SSE Event Bus, Async Crawler |
| MCP Server | **FastMCP / Official Python MCP SDK** (Streamable HTTP `/mcp`) | Cung cấp MCP Tools có xác thực Bearer Token cho AI Agent đọc/tìm kiếm/tạo/cập nhật tri thức |
| Database | **PostgreSQL 16 (`pgvector/pgvector:pg16`)** | Lưu trữ quan hệ, Full-Text Search (`tsvector` + `unaccent` + `pg_trgm`) và tùy chọn semantic search (`pgvector`) |
| File Storage | **Docker Volume** sau lớp `StorageService` | Lưu file upload (`PDF`, `DOCX`, `MD`, `TXT`, ảnh) và ảnh nhúng trong bài viết/sticky note |
| Deployment | **Docker & Docker Compose** | Triển khai đơn giản 1 lệnh (`postgres`, `backend`, `frontend`) |

---

## 2. Sơ đồ Kiến trúc Tổng thể

```mermaid
flowchart TB
    subgraph Clients["Tầng Client"]
        Browser["Web Browser\n(Next.js UI — Light/Dark, EN/VI)"]
        AIAgent["AI Agent Client\n(Claude / Cursor / Antigravity / Custom)"]
    end

    subgraph Frontend["Frontend Service (Next.js — Port 3000)"]
        AppRouter["App Router Pages\n(Home, Auth, Settings, Project Workspace)"]
        UIModules["UI Modules\n(Overview, Storage, Articles, Visual Board, Cmd+K)"]
        ClientState["State / Hooks / SSE Client / i18n"]
        APIClient["Typed API Service Layer"]
        AppRouter --> UIModules --> ClientState --> APIClient
    end

    subgraph Backend["Backend Service (FastAPI — Port 8000)"]
        subgraph Entry["Entrypoints"]
            REST["REST Routers (/api/v1/*)"]
            SSE["SSE Stream (/api/v1/projects/{id}/events)"]
            MCP["MCP Streamable HTTP (/mcp)"]
        end
        subgraph Services["Service Layer (Business Logic)"]
            AuthSvc["Auth, OAuth & Token Service"]
            ProjectSvc["Project, Member & Folder Service"]
            StorageSvc["Storage Source, Upload & Crawler Service"]
            ArticleSvc["Article, WikiLink/Footnote Parser, Graph & Revision Service"]
            BoardSvc["Visual Board & Auto/Manual Edge Service"]
            SearchSvc["Hybrid Search Service (FTS + Optional pgvector)"]
            EventBus["In-Memory / PG LISTEN-NOTIFY SSE Event Bus"]
        end
        subgraph Repos["Repository Layer"]
            SQLRepos["Async SQLAlchemy Repositories"]
            FileStore["StorageService Abstraction (Local Volume / S3-ready)"]
        end

        REST --> Services
        MCP --> Services
        SSE --> EventBus
        Services --> SQLRepos
        Services --> FileStore
        Services --> EventBus
    end

    subgraph Data["Data & External Layer"]
        PG[("PostgreSQL 16\n(Relational + FTS/pg_trgm + pgvector)")]
        Volume[("Docker Volume\n/data/uploads")]
        ExtWeb["External Web Pages\n(httpx + trafilatura)"]
        ExtFallback["Optional JS Crawl Fallback\n(Jina / Firecrawl / Playwright via .env)"]
        ExtEmbed["Optional Embedding API\n(OpenAI / Gemini / Ollama via .env)"]
    end

    Browser --> AppRouter
    APIClient -->|"HTTP JSON"| REST
    ClientState -->|"EventSource (SSE)"| SSE
    AIAgent -->|"MCP Streamable HTTP\nAuthorization: Bearer kh_..."| MCP

    SQLRepos --> PG
    FileStore --> Volume
    StorageSvc -->|"Async + SSRF Guard"| ExtWeb
    StorageSvc -.->|"Optional Fallback"| ExtFallback
    SearchSvc -.->|"Optional Vectorize"| ExtEmbed
```

---

## 3. Cấu trúc Thư mục Dự án

```text
knowledge_hub/
├── AGENTS.md
├── .env.example                 # Template biến môi trường (không chứa giá trị thật)
├── docker-compose.yml           # Orchestrate postgres, backend, frontend
├── design/                      # Bộ mockup UI trên Brilliant Design
├── docs/                        # Bộ tài liệu đặc tả & sơ đồ hệ thống
│   ├── architecture.md
│   ├── database-erd.md
│   ├── flows.md
│   ├── api-spec.md
│   ├── mcp-spec.md
│   └── ui-ux-spec.md
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/versions/        # Database migrations
│   ├── app/
│   │   ├── main.py              # FastAPI app, lifespan, mount /api/v1 & /mcp
│   │   ├── core/                # config (.env), security, database, logging, exceptions
│   │   ├── models/              # SQLAlchemy ORM models
│   │   ├── schemas/             # Pydantic request/response models
│   │   ├── repositories/        # Tầng truy vấn dữ liệu (tránh N+1)
│   │   ├── services/            # Business logic, crawler, markdown parser, graph, SSE
│   │   ├── routers/             # HTTP & SSE endpoints (/api/v1/*)
│   │   └── mcp/                 # FastMCP server, Bearer auth middleware, 4 nhóm tools
│   └── tests/                   # Pytest unit & integration tests
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── src/
    │   ├── app/                 # Next.js App Router pages & layouts
    │   ├── components/          # UI primitives & feature components (layout, storage, articles, board)
    │   ├── hooks/               # Custom hooks (useAuth, useSSE, useProjectTabs, useKeyboardShortcuts)
    │   ├── services/            # API client modules theo domain
    │   ├── stores/              # Client UI state (open tabs, theme, locale, panels)
    │   ├── i18n/                # Từ điển song ngữ EN / VI
    │   └── types/               # TypeScript interfaces đồng bộ API contract
```

---

## 4. Kiến trúc Phân tầng & Nguyên tắc Kỹ thuật

### 4.1. Backend (FastAPI)
- **Phân tách 4 tầng rõ ràng:**
  - `router`: validate request/auth/permission, ủy quyền sang `service`, trả schema chuẩn.
  - `service`: xử lý toàn bộ nghiệp vụ, transaction boundary, kiểm tra quyền truy cập xuyên Project, phát sự kiện SSE và ghi `activity_logs`.
  - `repository`: truy vấn bất đồng bộ qua `AsyncSession` (`selectinload`/`joinedload` để tránh N+1 query).
  - `schema`: Pydantic v2 strict validation, tách biệt rõ `Create`, `Update`, `Response`.
- **Không chặn Event Loop:**
  - Mọi truy vấn DB (`asyncpg`), HTTP crawl (`httpx.AsyncClient`), và SSE stream đều chạy async.
  - Các tác vụ CPU-bound/sync (trích xuất text `PDF`/`DOCX`, `trafilatura.extract`, tạo thumbnail, hashing Argon2) được đẩy sang `asyncio.to_thread(...)`.
- **Xử lý lỗi chuẩn hóa:**
  - Mọi lỗi trả về định dạng JSON đồng nhất:
    ```json
    {
      "error": {
        "code": "RESOURCE_NOT_FOUND",
        "message": "Article not found or access denied.",
        "details": {}
      }
    }
    ```
  - Tuyệt đối không lộ stack trace ra client; mọi exception ngoài dự kiến được log đầy đủ kèm `request_id` ở phía server.

### 4.2. Frontend (Next.js)
- **Tách biệt UI / State / API:** Không nhồi logic `fetch` hoặc biến đổi dữ liệu phức tạp trong page component.
- **Realtime Sync (`SSE`):** Hook `useProjectSSE(projectId)` lắng nghe luồng sự kiện từ backend (kèm auto-reconnect exponential backoff), cập nhật cache/state cục bộ cho Storage, Articles, Graph, Board và hiển thị trạng thái `SSE Synced` / `Reconnecting` trên Top Bar.
- **Hiệu năng & Animation:**
  - Tôn trọng `prefers-reduced-motion`.
  - Virtualize hoặc paginate danh sách lớn; debounce auto-save Markdown Editor (`800ms`) và debounce parse preview/graph hợp lý để giữ 60fps.

---

## 5. Hạ tầng Tìm kiếm & Đồng bộ Dữ liệu

### 5.1. Tìm kiếm Kết hợp (Hybrid Search)
1. **Chế độ mặc định (Zero-external-dependency):**
   - Dùng PostgreSQL `tsvector` kết hợp `unaccent` (hỗ trợ tìm tiếng Việt có dấu và không dấu) + `pg_trgm` (trigram similarity cho autocomplete `[[` và `Cmd+K`).
   - Áp dụng trên `storage_sources` (`title`, `summary`, `content_markdown`, `url`, `author`) và `articles` (`title`, `summary`, `content_markdown`).
2. **Chế độ Semantic Search mở rộng (Optional `pgvector`):**
   - Bật khi `EMBEDDING_ENABLED=true` và có cấu hình `EMBEDDING_PROVIDER` (`openai` | `gemini` | `openai_compatible`) + `EMBEDDING_API_KEY` + `EMBEDDING_MODEL` trong `.env`.
   - Khi source crawl xong hoặc bài viết được lưu, background task tạo vector embedding lưu vào cột `embedding` (`vector(1536)` có HNSW index).
   - Truy vấn `search` kết hợp điểm xếp hạng FTS + Cosine Similarity (Reciprocal Rank Fusion — RRF). Nếu embedding chưa bật, hệ thống dùng thuần FTS + `pg_trgm` hoàn toàn mượt mà.

### 5.2. SSE Event Bus
- Sử dụng pub/sub theo `project_id` (kết hợp PostgreSQL `LISTEN/NOTIFY` để vẫn hoạt động chính xác ngay cả khi chạy nhiều uvicorn worker).
- Các sự kiện chuẩn: `source.created`, `source.updated`, `source.deleted`, `source.crawl_status`, `article.created`, `article.updated`, `article.deleted`, `folder.changed`, `board.changed`, `project.updated`, `activity.created`.

---

## 6. Thiết kế Bảo mật

1. **Authentication & Authorization:**
   - Mật khẩu băm bằng **Argon2id** (`passlib`/`argon2-cffi`).
   - JWT Access Token (ngắn hạn, ví dụ `30m`) + Refresh Token (lưu hash trong DB, hỗ trợ rotation & revoke).
   - Google OAuth 2.0 Authorization Code flow (chỉ kích hoạt khi có `GOOGLE_CLIENT_ID` và `GOOGLE_CLIENT_SECRET` trong `.env`).
   - Kiểm tra quyền Project (`owner`, `editor`, `viewer`, `agent`) ở tầng `service` cho mọi endpoint REST và mọi tool MCP.
   - **Cross-Project Reference Isolation:** Khi giải mã `[[article:id|...]]` hoặc `[[source:id|...]]` thuộc Project khác, backend kiểm tra membership của người gọi trên `target_project_id`. Nếu không còn quyền, chỉ trả về trạng thái `status: "restricted"` và không trả bất kỳ nội dung/tiêu đề mới nào từ đích.
2. **MCP Bearer Token Security:**
   - Token sinh ngẫu nhiên 32+ bytes với tiền tố `kh_live_...`, chỉ hiển thị nguyên bản **1 lần duy nhất** lúc tạo.
   - Database chỉ lưu `token_prefix` (để hiển thị nhận diện) và `SHA-256(token)`.
   - Mọi request `/mcp` phải vượt qua lớp xác thực token: kiểm tra tồn tại, chưa `revoked_at`, chưa quá `expires_at`, khớp scope (`mcp:read`/`mcp:write`) và nằm trong `project_scope`.
3. **SSRF Protection & Giới hạn Tài nguyên cho URL Crawler:**
   - Crawl là **tùy chọn (optional)** khi thêm URL (`enable_crawl = false` chỉ lưu đường link & metadata, không gọi mạng).
   - Khi bật crawl, chỉ chấp nhận scheme `http://` và `https://` cho cả URL gốc lẫn mọi đường link/file con phát hiện được.
   - Resolve DNS trước khi kết nối và từ chối mọi IP thuộc dải loopback (`127.0.0.0/8`, `::1`), private (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `fc00::/7`), link-local/cloud metadata (`169.254.0.0/16`, `fe80::/10`), multicast/reserved (trừ khi cấu hình rõ `CRAWLER_ALLOW_PRIVATE_NETWORKS=true` trong môi trường dev/internal).
   - Mọi giới hạn trần crawl (`CRAWLER_TIMEOUT_SECONDS`, `CRAWLER_MAX_REDIRECTS`, `CRAWLER_MAX_BYTES`, `CRAWLER_MAX_DEPTH`, `CRAWLER_MAX_PAGES`, `CRAWLER_MAX_FILES_PER_SOURCE`, `CRAWLER_MAX_FILE_BYTES`, `CRAWLER_ALLOWED_ASSET_EXTENSIONS`) đều cấu hình qua `.env` — tuyệt đối không hardcode.
4. **Upload Security:**
   - Kiểm tra cả phần mở rộng và MIME type/magic bytes; giới hạn `MAX_UPLOAD_SIZE_MB`.
   - Lưu file bằng UUID key ngẫu nhiên (không dùng trực tiếp tên file user nhập làm đường dẫn hệ thống để tránh path traversal).
   - Phục vụ file kèm `X-Content-Type-Options: nosniff` và `Content-Disposition` an toàn (chặn inline SVG/HTML thực thi script).

---

## 7. Cấu hình Biến Môi trường (`.env.example`) & Docker Topology

### Docker Compose Services
- **`postgres`**: `pgvector/pgvector:pg16`, mount volume `postgres_data`, ánh xạ cổng qua `POSTGRES_PORT`, healthcheck `pg_isready`.
- **`backend`**: Build từ `backend/Dockerfile`, chạy Alembic migration khi khởi động, mount volume `uploads_data:${STORAGE_LOCAL_ROOT}`, mở cổng theo `BACKEND_HOST` / `BACKEND_PORT` (REST + SSE + `/mcp`).
- **`frontend`**: Build từ `frontend/Dockerfile` (standalone Next.js), nhận build args `NEXT_PUBLIC_*` và chạy trên `FRONTEND_HOST` / `FRONTEND_PORT` từ `.env`.

### Nhóm biến môi trường chính (quản lý bắt buộc trong `.env`, mẫu không chứa secret trong `.env.example`, fail-fast nếu thiếu)
| Nhóm | Biến môi trường |
|---|---|
| Server & Logging | `BACKEND_HOST`, `BACKEND_PORT`, `FRONTEND_HOST`, `FRONTEND_PORT`, `LOG_LEVEL` |
| Database | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_PORT`, `DATABASE_URL`, `DB_ECHO`, `DB_POOL_SIZE`, `DB_MAX_OVERFLOW` |
| Auth & JWT | `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`, `JWT_REFRESH_TOKEN_EXPIRE_DAYS`, `CORS_ORIGINS`, `OAUTH_HTTP_TIMEOUT_SECONDS` |
| Google OAuth (Optional) | `GOOGLE_OAUTH_ENABLED`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `GOOGLE_OAUTH_AUTH_URL`, `GOOGLE_OAUTH_TOKEN_URL`, `GOOGLE_OAUTH_USERINFO_URL` |
| Storage | `STORAGE_BACKEND` (`local`), `STORAGE_LOCAL_ROOT`, `MAX_UPLOAD_SIZE_MB`, `ALLOWED_UPLOAD_EXTENSIONS`, `ALLOWED_MEDIA_EXTENSIONS` |
| Crawler | `CRAWLER_TIMEOUT_SECONDS`, `CRAWLER_MAX_BYTES`, `CRAWLER_MAX_REDIRECTS`, `CRAWLER_MAX_DEPTH`, `CRAWLER_MAX_PAGES`, `CRAWLER_MAX_FILES_PER_SOURCE`, `CRAWLER_MAX_FILE_BYTES`, `CRAWLER_ALLOWED_ASSET_EXTENSIONS`, `CRAWLER_USER_AGENT`, `CRAWLER_ALLOW_PRIVATE_NETWORKS`, `CRAWLER_FALLBACK_PROVIDER` (`none` \| `jina` \| `firecrawl`), `CRAWLER_FALLBACK_API_KEY`, `CRAWLER_FALLBACK_BASE_URL` |
| Semantic Search (Optional) | `EMBEDDING_ENABLED`, `EMBEDDING_PROVIDER`, `EMBEDDING_API_KEY`, `EMBEDDING_BASE_URL`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS` |
| MCP, SSE & App URLs | `MCP_SERVER_NAME`, `MCP_DEFAULT_TOKEN_EXPIRE_DAYS`, `MCP_PUBLIC_URL`, `SSE_HEARTBEAT_SECONDS`, `SSE_QUEUE_MAXSIZE`, `PUBLIC_APP_URL` |
| Frontend Public (`Next.js`) | `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_MCP_PUBLIC_URL`, `NEXT_PUBLIC_SSE_RECONNECT_BASE_MS`, `NEXT_PUBLIC_SSE_RECONNECT_MAX_MS` |
