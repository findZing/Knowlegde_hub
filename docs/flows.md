# Sơ đồ Luồng Nghiệp vụ & Vòng đời Dữ liệu — Knowledge Hub

Tài liệu mô tả chi tiết các luồng xử lý chính, vòng đời dữ liệu và tương tác giữa Frontend, Backend, PostgreSQL, Crawler, SSE và AI Agent (MCP).

---

## 1. Luồng Xác thực, Chia sẻ Project & Quản lý MCP Token

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant UI as Next.js Frontend
    participant API as FastAPI Auth/Settings
    participant DB as PostgreSQL

    alt Đăng nhập Email/Password
        User->>UI: Nhập email/username + password
        UI->>API: POST /api/v1/auth/login
        API->>DB: Verify user & Argon2id hash
        API->>DB: Lưu SHA-256(refresh_token)
        API-->>UI: access_token (JWT) + refresh_token
    else Đăng nhập Google OAuth
        User->>UI: Bấm "Continue with Google"
        UI->>API: GET /api/v1/auth/google/start
        API-->>UI: Redirect Google OAuth Consent
        User->>API: Callback ?code=...
        API->>DB: Upsert user theo google_sub/email
        API-->>UI: Redirect về App kèm session token
    end

    Note over User,DB: Tạo AI Agent Bot & MCP Bearer Token
    User->>UI: Settings -> AI Agent Bots -> Tạo bot (@research_bot)
    UI->>API: POST /api/v1/agent-bots
    API->>DB: Insert agent_bots
    User->>UI: Project -> Members -> Gắn @research_bot (role=agent)
    UI->>API: POST /api/v1/projects/{id}/members
    User->>UI: Settings -> MCP Access Tokens -> Generate Token
    UI->>API: POST /api/v1/mcp-tokens (acting_bot_id, scopes, project_scope)
    API->>DB: Lưu token_prefix + SHA-256(raw_token)
    API-->>UI: Trả raw_token (kh_live_...) DUY NHẤT 1 LẦN
```

---

## 2. Vòng đời Dữ liệu Hệ thống Lưu trữ & Luồng Crawl Data

### 2.1. Vòng đời Trạng thái Crawl (`crawl_status`)

```mermaid
stateDiagram-v2
    [*] --> none : File upload / Snippet / Web URL (enable_crawl=false · chỉ lưu link)
    [*] --> pending : Thêm Web URL có bật Crawl (enable_crawl=true + crawl_config)
    none --> pending : Người dùng hoặc AI Agent bật Crawl sau từ Detail Drawer
    pending --> crawling : Background task bắt đầu theo crawl_config
    crawling --> ready : Trích xuất sạch + lưu files/links/subpages theo mức độ đã chọn
    crawling --> failed : Lỗi mạng / SSRF bị chặn / Timeout / Empty body
    failed --> pending : Bấm Re-crawl (hoặc đổi cấu hình mức crawl / bật fallback)
    ready --> pending : Bấm Re-crawl với cấu hình crawl mới
```

### 2.2. Luồng Thêm Web URL (Optional Crawl + Cấu hình Mức độ & Lưu Tài nguyên)

```mermaid
sequenceDiagram
    actor Actor as User / AI Agent
    participant API as FastAPI Storage Router
    participant Svc as StorageService
    participant DB as PostgreSQL
    participant Crawler as Async Crawler Worker
    participant Vol as Docker Volume
    participant SSE as SSE Event Bus

    Actor->>API: POST /projects/{id}/sources (type=url, url, enable_crawl, crawl_config?)
    API->>Svc: Validate URL scheme, quyền & clamp crawl_config theo giới hạn .env
    alt enable_crawl = false (Chỉ lưu đường link)
        Svc->>DB: Insert storage_sources (crawl_enabled=false, crawl_status=none, uploaded_at=now())
        Svc->>SSE: Publish source.created
        Svc-->>Actor: 201 Created (Link-only source)
    else enable_crawl = true (Bật Crawl theo mức độ đã chọn)
        Svc->>DB: Insert storage_sources (crawl_enabled=true, crawl_config, crawl_status=pending)
        Svc->>SSE: Publish source.created
        Svc-->>Actor: 201 Created (crawl_status=pending)

        Svc->>Crawler: Schedule async crawl job(source_id, crawl_config)
        Crawler->>DB: Update crawl_status = crawling
        Crawler->>SSE: Publish source.crawl_status(crawling)
        Crawler->>Crawler: SSRF Guard (DNS resolve -> chặn loopback/private/metadata IP)
        alt IP bị chặn hoặc URL không hợp lệ
            Crawler->>DB: Update crawl_status=failed, crawl_error="Blocked by SSRF policy"
            Crawler->>SSE: Publish source.crawl_status(failed)
        else Hợp lệ
            Crawler->>Crawler: httpx GET + trafilatura extract (title, author, source_published_at, markdown)
            opt Fallback bật & trang JS-rendered rỗng
                Crawler->>Crawler: Gọi fallback crawler cấu hình trong .env
            end
            opt level in [page_with_assets, subpages] & save_links = true
                Crawler->>DB: Lưu danh sách link trích xuất vào storage_source_links (internal/external/asset)
            end
            opt level in [page_with_assets, subpages] & save_files = true
                Crawler->>Vol: Tải ảnh/PDF/DOCX/file hợp lệ (qua SSRF guard & max bytes .env) vào Volume
                Crawler->>DB: Lưu metadata + extracted_text vào storage_source_files gắn theo source_id
            end
            opt level = subpages (max_depth & max_pages trong giới hạn .env)
                Crawler->>Crawler: Crawl BFS các trang con (same_domain_only mặc định)
                Crawler->>DB: Lưu trang con vào storage_sources (parent_source_id=source_id) & liên kết child_source_id
            end
            Crawler->>DB: Update content_markdown, crawl_status=ready, crawled_at, search_vector (+ embedding nếu bật)
            Crawler->>SSE: Publish source.crawl_status(ready, files_count, links_count, subpages_count)
        end
    end
```

### 2.3. Luồng Upload File (`PDF`, `DOCX`, `MD`, `TXT`, `Image`)
1. Kiểm tra extension, MIME type/magic bytes và `MAX_UPLOAD_SIZE_MB` (từ `.env`).
2. Lưu binary file vào Docker Volume với key UUID qua `StorageService.save_bytes(...)`.
3. Chạy `asyncio.to_thread` trích xuất text (`pypdf`, `python-docx`, UTF-8 reader) + metadata thời gian tài liệu (`source_published_at` nếu có) -> lưu `content_markdown` & cập nhật `search_vector` (và `embedding` nếu bật).
4. Lưu `uploaded_at = now()`, đặt vào cột Kanban mặc định (`Inbox`) hoặc cột được chọn, và phát sự kiện SSE `source.created`.

---

## 3. Luồng Bài viết: Editor, Preview, Footnote & Đồ thị Liên kết

### 3.1. Luồng Copy Trích dẫn kèm Footnote từ Hệ thống Lưu trữ

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant Picker as Storage Tab / Quick Source Picker
    participant Editor as Markdown Editor
    participant Preview as Live Preview
    participant API as FastAPI ArticleService
    participant DB as PostgreSQL

    User->>Picker: Chọn nguồn (hoặc bôi đen đoạn trích) -> "Copy / Insert Citation"
    Picker-->>Editor: Sinh blockquote + tham chiếu [^fn-N] tại con trỏ
    Picker-->>Editor: Tự nối định nghĩa ở cuối bài:\n[^fn-N]: [[source:<uuid>|Tiêu đề]] — Nguồn: YYYY-MM-DD | Upload: YYYY-MM-DD
    Editor->>Preview: Debounce render real-time (Markdown + Footnotes clickable)
    Editor->>API: PATCH /projects/{id}/articles/{article_id} (auto-save 800ms / Ctrl+S)
    API->>API: Parse toàn bộ [[article:uuid|...]], [[source:uuid|...]] và footnote [^...]
    API->>DB: Transaction: update articles + rebuild article_links + update search_vector
    API->>DB: Insert article_revisions (khi có mốc save/version mới)
    API-->>Editor: Trả resolved_links (valid/broken/restricted) + local_graph
    API->>Preview: SSE article.updated (đồng bộ Graph & Backlinks ở mọi tab đang mở)
```

### 3.2. Luồng Phân giải Cross-Project Reference (`valid` / `broken` / `restricted`)

```mermaid
flowchart TD
    Start["Parse [[type:uuid|label]] trong Article"] --> QueryTarget{"Truy vấn target theo uuid\n(articles hoặc storage_sources)"}
    QueryTarget -->|"Không tồn tại\n(đã bị xóa)"| Broken["Trạng thái: BROKEN\nHiển thị badge đỏ + label cũ\nKhông click mở được"]
    QueryTarget -->|"Tồn tại"| SameProject{"target.project_id ==\nviewer accessible projects?"}
    SameProject -->|"Có quyền đọc\n(cùng project / project của mình / shared)"| Valid["Trạng thái: VALID\nHiển thị tiêu đề mới nhất + màu + hover preview\nClick điều hướng & hiện trên Graph"]
    SameProject -->|"Không có quyền\n(bị thu hồi share hoặc project riêng người khác)"| Restricted["Trạng thái: RESTRICTED\nHiển thị badge khóa 'Restricted reference'\nKHÔNG trả nội dung hay tiêu đề hiện tại từ đích"]
```

---

## 4. Luồng Board Trực quan: Auto-Edge, Manual-Edge & Edge Note

```mermaid
flowchart TB
    AddNode["Người dùng / AI Agent chọn thêm\nArticle Node hoặc Storage Source Node lên Board"] --> PersistNode["Lưu board_nodes (pos_x, pos_y, color)"]
    PersistNode --> ComputeAuto["BoardService truy vấn article_links\ngiữa mọi cặp Node đang có mặt trên Board"]
    ComputeAuto --> MergeOverrides["Gộp với bảng board_edges (edge_kind = auto_override):\n- Nếu is_hidden = true -> ẩn cạnh trên Board này\n- Nếu có label/note/color -> đè hiển thị lên Auto-Edge"]
    MergeOverrides --> MergeManual["Gộp với bảng board_edges (edge_kind = manual):\n- Cạnh do người dùng tự kéo nối\n- Lưu riêng theo từng Board (không sửa Markdown bài gốc)"]
    MergeManual --> RenderCanvas["Frontend React Flow render Canvas:\n- Auto-Edge: nét liền + badge Auto\n- Manual-Edge: nét đứt/tùy chỉnh + nhãn ngắn\n- Click cạnh mở Side Panel chỉnh sửa Edge Note (Markdown)"]
```

### Nguyên tắc Xóa trên Board
- **Xóa Node khỏi Board:** Xóa bản ghi trong `board_nodes` (và các `board_edges` gắn vào node đó) — **KHÔNG xóa** bài viết gốc trong `articles` hay nguồn gốc trong `storage_sources`.
- **Xóa Bài viết/Nguồn gốc:** `board_nodes.article_id` / `source_id` chuyển thành `NULL` (`ON DELETE SET NULL`), giữ `raw_ref_id` để Canvas hiển thị trạng thái `Deleted source/article` cho người dùng chủ động dọn khỏi Board.

---

## 5. Luồng AI Agent Tương tác qua MCP (`/mcp`)

```mermaid
sequenceDiagram
    actor Agent as AI Agent (MCP Client)
    participant MCP as FastAPI /mcp (Streamable HTTP)
    participant Auth as MCP Token Auth Guard
    participant Svc as Domain Service (Storage / Article / Board)
    participant DB as PostgreSQL
    participant SSE as SSE Event Bus
    participant UI as Next.js Browser Client

    Agent->>MCP: tools/call (Authorization: Bearer kh_live_...)
    MCP->>Auth: Validate SHA-256(token), expiry, revoked_at
    Auth->>Auth: Check scope (mcp:read / mcp:write) & project_scope
    alt Không hợp lệ hoặc thiếu quyền
        Auth-->>Agent: MCP Error (UNAUTHORIZED / FORBIDDEN)
    else Hợp lệ
        MCP->>Svc: Gọi service tương ứng kèm ActorContext(type=agent, bot_id/user_id)
        Svc->>DB: Thực thi nghiệp vụ (VD: create_article + validate [[links]] + sync article_links)
        opt Thao tác ghi bài viết
            Svc->>DB: Tự động lưu article_revisions (actor_type=agent)
        end
        Svc->>DB: Ghi activity_logs (actor_type=agent, action, entity)
        Svc->>SSE: Publish sự kiện realtime theo project_id
        SSE-->>UI: EventSource push (cập nhật UI tức thì + badge AI Agent)
        Svc-->>MCP: Kết quả JSON chuẩn
        MCP-->>Agent: Trả tool result có cấu trúc
    end
```

---

## 6. Vòng đời Quản lý Thư mục (Nested Folders)

- Áp dụng đồng nhất cho cả 3 phân hệ (`module = 'storage' | 'articles' | 'boards'`).
- **Tạo / Sửa / Kéo thả di chuyển:** Backend kiểm tra chống tạo vòng lặp (`new_parent_id` không được là chính folder đó hoặc con cháu của nó) và cùng `project_id` + `module`.
- **Xóa thư mục:** API hỗ trợ tham số `mode`:
  - `move_to_parent` *(mặc định an toàn)*: Di chuyển toàn bộ thư mục con và mục (source/article/board) lên thư mục cha (hoặc gốc nếu không có cha) trước khi xóa thư mục.
  - `cascade_items` *(chỉ khi user xác nhận rõ)*: Xóa thư mục và đệ quy thư mục con; các mục bên trong chuyển về gốc hoặc xóa theo lựa chọn rõ ràng trên modal xác nhận.
