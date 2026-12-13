# Đặc tả Hệ thống MCP & AI Agent Tools — Knowledge Hub

**Endpoint:** `POST / GET / DELETE /mcp` (Streamable HTTP, mount trực tiếp vào FastAPI qua FastMCP / official Python MCP SDK).  
**Xác thực:** Header `Authorization: Bearer kh_live_<token>`.

---

## 1. Cơ chế Xác thực, Phân quyền & Dấu vết Tác giả

1. **Xác thực Token:**
   - Backend băm `SHA-256(token)` và đối chiếu `mcp_tokens`.
   - Từ chối ngay (`401` / `UNAUTHORIZED`) nếu token không tồn tại, đã `revoked_at` hoặc quá `expires_at`.
2. **Phân quyền Scope:**
   - Nhóm tool đọc yêu cầu scope `mcp:read`.
   - Nhóm tool ghi yêu cầu scope `mcp:write` **và** danh tính thực thi (`acting_user` hoặc `acting_bot`) phải có quyền ghi (`owner`/`editor`/`agent`) trên Project mục tiêu nằm trong `project_scope`.
3. **An toàn ghi dữ liệu & Tự động đồng bộ:**
   - Mọi thao tác ghi từ MCP tự động:
     - Gắn `actor_type = 'agent'` (nếu dùng token của AI Agent Bot) hoặc `'user'` (nếu dùng Personal Access Token).
     - Ghi nhận `activity_logs`.
     - Lưu snapshot vào `article_revisions` đối với thao tác tạo/sửa bài viết.
     - Phát sự kiện SSE lên toàn bộ trình duyệt đang mở Project đó.

### Cấu hình kết nối mẫu cho AI Agent Client
```json
{
  "mcpServers": {
    "knowledge-hub": {
      "url": "http://localhost:8000/mcp",
      "headers": {
        "Authorization": "Bearer kh_live_..."
      }
    }
  }
}
```

---

## 2. Danh mục 4 Nhóm MCP Tools

Mọi tool đều trả về JSON nhất quán (`{ "ok": true, "data": ... }` hoặc lỗi có cấu trúc `code`, `message`, `hint`) để AI Agent xử lý tin cậy.

### Nhóm 1: Discovery, Search & Pull Context (`mcp:read`)

| Tool Name | Mục đích | Input chính | Output chính |
|---|---|---|---|
| `list_projects` | Liệt kê các Project mà token có quyền truy cập | `include_archived?: bool` | Danh sách `projects` (`id`, `name`, `description`, `role`, `counts`) |
| `get_project_structure` | Pull cây thư mục (`storage`, `articles`, `boards`), cột Kanban và danh sách Tags của 1 Project | `project_id: uuid` | `{ folders_by_module, kanban_columns, tags }` |
| `search_knowledge` | Tìm kiếm toàn văn (FTS + `pg_trgm`) và ngữ nghĩa (`pgvector` nếu bật) trên Sources & Articles | `query: str`, `project_id?: uuid`, `scope?: "project"\|"accessible"`, `types?: ["source","article"]`, `mode?: "hybrid"\|"fts"\|"semantic"`, `limit?: int` | Danh sách kết quả xếp hạng kèm snippet highlight, `project_id`, `source_published_at`/`updated_at` |
| `get_source` | Đọc đầy đủ nội dung, metadata, file crawl về, link trích xuất và trang con của 1 Nguồn lưu trữ | `project_id: uuid`, `source_id: uuid`, `include_content?: bool`, `include_crawl_artifacts?: bool` | Metadata, 2 mốc thời gian, `crawl_enabled`, `crawl_config`, `crawl_status`, `content_markdown`, `crawled_files`, `extracted_links`, `child_sources`, `cited_by_articles` |
| `get_article` | Đọc toàn bộ bài viết kèm resolved links, footnotes và backlinks | `project_id: uuid`, `article_id: uuid`, `include_linked_summaries?: bool` | `article` (`title`, `content_markdown`, `version`), `resolved_links`, `footnotes`, `backlinks` |
| `get_knowledge_graph` | Pull đồ thị liên kết kiểu Obsidian (Local quanh 1 bài hoặc Global toàn Project) để Agent hiểu ngữ cảnh liên kết | `project_id: uuid`, `article_id?: uuid`, `depth?: 1..3`, `include_sources?: bool`, `include_cross_project?: bool` | `{ nodes: [...], edges: [...] }` |
| `get_board` | Pull toàn bộ cấu trúc 1 Visual Board (nodes, auto_edges, manual_edges + edge notes) | `project_id: uuid`, `board_id: uuid` | `{ board, nodes, auto_edges, manual_edges }` |

---

### Nhóm 2: Storage & Crawl (`mcp:write`)

| Tool Name | Mục đích | Input chính | Output chính |
|---|---|---|---|
| `create_folder` | Tạo thư mục mới trong phân hệ `storage`, `articles`, hoặc `boards` | `project_id: uuid`, `module: "storage"\|"articles"\|"boards"`, `name: str`, `parent_id?: uuid`, `color?: str` | Bản ghi `folder` vừa tạo |
| `add_storage_source` | Thêm nguồn Web URL (có tùy chọn bật/tắt crawl + cấu hình mức độ crawl) hoặc đoạn trích thủ công vào Hệ thống Lưu trữ | `project_id: uuid`, `source_type: "url"\|"snippet"`, `title?: str`, `url?: str`, `content_markdown?: str`, `source_published_at?: iso8601`, `folder_id?: uuid`, `kanban_column_id?: uuid`, `tag_names?: list[str]`, `color?: str`, `enable_crawl?: bool` (mặc định `false` -> chỉ lưu link), `crawl_config?: { level: "page_only"\|"page_with_assets"\|"subpages", save_files?: bool, save_links?: bool, max_depth?: 1..3, max_pages?: int, same_domain_only?: bool, use_fallback?: bool }`, `wait_for_crawl?: bool` | Bản ghi `source` (nếu `enable_crawl=false` trả ngay nguồn link-only; nếu bật crawl và `wait_for_crawl=true` trả kèm nội dung, `crawled_files`, `extracted_links`, `child_sources`) |
| `trigger_source_crawl` | Kích hoạt crawl (cho nguồn link-only) hoặc re-crawl URL source với mức độ cấu hình cụ thể | `project_id: uuid`, `source_id: uuid`, `crawl_config?: { level, save_files, save_links, max_depth, max_pages, same_domain_only, use_fallback }`, `wait_for_crawl?: bool` | Trạng thái `crawl_status`, `content_markdown`, `crawled_files`, `extracted_links`, `child_sources`, `crawl_error` |
| `update_storage_source` | Cập nhật phân loại thư mục, trạng thái cột Kanban, tags, tóm tắt, màu sắc hoặc `source_published_at` | `project_id: uuid`, `source_id: uuid`, `title?`, `summary?`, `folder_id?`, `kanban_column_id?`, `tag_names?`, `color?`, `source_published_at?` | Bản ghi `source` sau cập nhật |

---

### Nhóm 3: Knowledge Authoring (`mcp:write`)

| Tool Name | Mục đích | Input chính | Output chính |
|---|---|---|---|
| `create_article` | Tạo bài viết Markdown mới, tự động validate liên kết `[[article:id\|Title]]` / `[[source:id\|Title]]` và footnote `[^1]`, tự đồng bộ Graph & Backlinks | `project_id: uuid`, `title: str`, `content_markdown: str`, `folder_id?: uuid`, `summary?: str`, `color?: str`, `tag_names?: list[str]`, `cite_source_ids?: list[uuid]` | Bản ghi `article`, `version: 1`, `resolved_links`, `warnings` (nếu có target ID không tồn tại hoặc không có quyền) |
| `update_article` | Cập nhật bài viết hiện có (hỗ trợ ghi đè toàn bộ hoặc nối thêm section), tự lưu `article_revisions` kèm `change_summary` | `project_id: uuid`, `article_id: uuid`, `title?`, `content_markdown?`, `append_markdown?`, `folder_id?`, `color?`, `tag_names?`, `change_summary: str`, `expected_version?: int` | Bản ghi `article` (`version` mới), `resolved_links`, `revision_id` |
| `append_source_citation` | Tự động tạo trích dẫn + footnote chuẩn Markdown cho 1 nguồn trong Storage và chèn vào bài viết một cách khoa học | `project_id: uuid`, `article_id: uuid`, `source_id: uuid`, `excerpt: str`, `section_heading?: str`, `change_summary?: str` | `footnote_key` đã tạo, `article` sau cập nhật, `revision_id` |

> [!NOTE]
> Tham số `expected_version` trên `update_article` hỗ trợ **Optimistic Concurrency Control**, ngăn AI Agent vô tình ghi đè nội dung người dùng vừa sửa song song trên trình duyệt.

---

### Nhóm 4: Visual Board Curation (`mcp:write`)

| Tool Name | Mục đích | Input chính | Output chính |
|---|---|---|---|
| `create_board` | Tạo một Visual Board mới trong thư mục chỉ định | `project_id: uuid`, `name: str`, `folder_id?: uuid`, `description?: str`, `color?: str` | Bản ghi `board` vừa tạo |
| `add_board_nodes` | Thêm hàng loạt `Article Node`, `Storage Source Node`, `Sticky Note` hoặc `Group Frame` lên Board (tự động tính `auto_edges` phát sinh) | `project_id: uuid`, `board_id: uuid`, `nodes: list[{ node_type, article_id?, source_id?, title?, content_markdown?, color?, pos_x?, pos_y?, width?, height?, parent_group_id? }]`, `auto_layout?: bool` | Danh sách `nodes` đã thêm + `auto_edges` hiện có |
| `upsert_board_edge` | Tạo `Manual-Edge` kèm nhãn & ghi chú Markdown giữa 2 node trên Board, hoặc thêm ghi chú/màu lên một `Auto-Edge` | `project_id: uuid`, `board_id: uuid`, `source_node_id: uuid`, `target_node_id: uuid`, `edge_kind: "manual"\|"auto_override"`, `label?: str`, `note_markdown?: str`, `color?: str`, `line_style?: "solid"\|"dashed"\|"dotted"`, `arrow_type?: "end"\|"both"\|"none"`, `is_hidden?: bool` | Bản ghi `board_edge` sau cập nhật |
| `remove_board_node` | Gỡ 1 node khỏi Board (không xóa bài viết hay nguồn lưu trữ gốc) | `project_id: uuid`, `board_id: uuid`, `node_id: uuid` | `{ removed_node_id }` |

---

## 3. MCP Resources (Chỉ đọc, tùy chọn cho AI Client hỗ trợ Resources)

- `kh://projects` — Danh sách Project có quyền truy cập.
- `kh://projects/{project_id}/overview` — Tóm tắt Project & cấu trúc thư mục.
- `kh://projects/{project_id}/articles/{article_id}` — Nội dung Markdown bài viết kèm danh sách Footnotes & Backlinks.
- `kh://projects/{project_id}/sources/{source_id}` — Nội dung Markdown đã crawl/trích xuất của Nguồn lưu trữ kèm metadata thời gian.
