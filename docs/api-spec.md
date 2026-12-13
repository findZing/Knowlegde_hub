# Đặc tả REST API & SSE Contract — Knowledge Hub

Base URL: `/api/v1`  
Định dạng: `application/json` (trừ upload file dùng `multipart/form-data` và SSE dùng `text/event-stream`).  
Xác thực: `Authorization: Bearer <jwt_access_token>` (trừ các endpoint Auth public và Healthcheck).

---

## 1. Quy ước Chung

### 1.1. Quyền hạn Project (RBAC Matrix)
| Nhóm thao tác | `owner` | `editor` | `viewer` | `agent` (MCP) |
|---|:---:|:---:|:---:|:---:|
| Đọc Project, Overview, Storage, Articles, Graph, Boards | ✅ | ✅ | ✅ | ✅ (`mcp:read`) |
| Tạo/sửa/xóa Folders, Sources, Articles, Boards, Tags | ✅ | ✅ | ❌ | ✅ (`mcp:write`) |
| Quản lý thành viên / Chia sẻ Project / Xóa Project | ✅ | ❌ | ❌ | ❌ |

### 1.2. Cấu trúc Phản hồi & Lỗi Chuẩn
- **Danh sách phân trang:**
  ```json
  {
    "items": [],
    "total": 42,
    "limit": 20,
    "offset": 0
  }
  ```
- **Lỗi chuẩn (không lộ stack trace):**
  ```json
  {
    "error": {
      "code": "FORBIDDEN",
      "message": "You do not have write permission on this project.",
      "details": {}
    }
  }
  ```
- **Mã lỗi phổ biến:** `VALIDATION_ERROR` (422), `UNAUTHORIZED` (401), `FORBIDDEN` (403), `NOT_FOUND` (404), `CONFLICT` (409), `SSRF_BLOCKED` (400), `FILE_TOO_LARGE` (413), `UNSUPPORTED_MEDIA_TYPE` (415), `RATE_LIMITED` (429), `INTERNAL_ERROR` (500).

---

## 2. System, Auth, User, AI Agent Bots & MCP Tokens

| Method | Endpoint | Mô tả |
|---|---|---|
| `GET` | `/health` | Kiểm tra trạng thái API, PostgreSQL, MCP server, feature flags (`features`) và giới hạn công khai từ `.env` (`limits`: upload, crawler, MCP token expiry) |
| `POST` | `/auth/register` | Đăng ký tài khoản Email/Username/Password |
| `POST` | `/auth/login` | Đăng nhập Email hoặc Username + Password -> trả `access_token`, `refresh_token`, `user` |
| `POST` | `/auth/refresh` | Đổi `refresh_token` lấy cặp token mới (rotation) |
| `POST` | `/auth/logout` | Thu hồi `refresh_token` hiện tại |
| `GET` | `/auth/google/start` | Chuyển hướng sang Google OAuth (nếu `GOOGLE_OAUTH_ENABLED=true`) |
| `GET` | `/auth/google/callback` | Nhận callback Google OAuth và tạo phiên đăng nhập |
| `GET` | `/users/me` | Lấy thông tin người dùng hiện tại (`locale`, `theme`, profile) |
| `PATCH` | `/users/me` | Cập nhật `display_name`, `avatar_url`, `locale`, `theme`, đổi mật khẩu |
| `GET` | `/agent-bots` | Danh sách AI Agent Bots do người dùng sở hữu |
| `POST` | `/agent-bots` | Tạo AI Agent Bot (`handle`, `display_name`, `description`, `color`) |
| `PATCH` | `/agent-bots/{bot_id}` | Cập nhật thông tin/trạng thái Bot |
| `DELETE` | `/agent-bots/{bot_id}` | Xóa AI Agent Bot |
| `GET` | `/mcp-tokens` | Liệt kê MCP Bearer Tokens (chỉ trả `token_prefix`, không trả raw token) |
| `POST` | `/mcp-tokens` | Sinh MCP Bearer Token mới (`name`, `acting_bot_id` \| `acting_self`, `scopes`, `project_scope_mode`, `project_ids`, `expires_in_days`) -> trả `raw_token` duy nhất 1 lần |
| `DELETE` | `/mcp-tokens/{token_id}` | Thu hồi (`revoke`) MCP Bearer Token |

---

## 3. Projects, Members, Overview, Search & Tags

| Method | Endpoint | Mô tả |
|---|---|---|
| `GET` | `/projects` | Danh sách Project người dùng có quyền truy cập; lọc `filter=all\|owned\|shared\|starred\|archived`, `q`, `sort=last_opened\|updated\|name` |
| `POST` | `/projects` | Tạo Project mới (tự động tạo 4 cột Kanban mặc định cho Storage: `Inbox`, `Reading`, `Processed`, `Archived`) |
| `GET` | `/projects/{project_id}` | Chi tiết Project + vai trò của người dùng hiện tại + cập nhật `last_opened_at` |
| `PATCH` | `/projects/{project_id}` | Cập nhật tên, mô tả, màu, icon, trạng thái lưu trữ (`is_archived`) hoặc `is_starred` (cá nhân) |
| `DELETE` | `/projects/{project_id}` | Xóa Project (`owner` only) |
| `GET` | `/projects/{project_id}/overview` | Dữ liệu **Tab Tổng quan**: thống kê (`sources_count`, `articles_count`, `boards_count`, `links_count`), thành viên & bots, `pinned_items`, `recent_items`, `recent_activities`, `mini_graph` |
| `GET` | `/projects/{project_id}/members` | Danh sách thành viên người dùng & AI Agent Bots trong Project |
| `POST` | `/projects/{project_id}/members` | Thêm thành viên (theo `username_or_email` + `role=editor\|viewer`) hoặc gắn AI Agent Bot (`bot_id`, `role=agent`) |
| `PATCH` | `/projects/{project_id}/members/{member_id}` | Đổi vai trò thành viên |
| `DELETE` | `/projects/{project_id}/members/{member_id}` | Gỡ thành viên hoặc AI Agent Bot khỏi Project |
| `GET` | `/projects/{project_id}/tags` | Liệt kê tags màu của Project |
| `POST` | `/projects/{project_id}/tags` | Tạo tag (`name`, `color`) |
| `PATCH` | `/projects/{project_id}/tags/{tag_id}` | Đổi tên/màu tag |
| `DELETE` | `/projects/{project_id}/tags/{tag_id}` | Xóa tag |
| `GET` | `/search` | Tìm kiếm toàn cục (`Cmd+K` & `[[` autocomplete): `q`, `scope=current_project\|my_projects\|shared\|all`, `project_id`, `types=project,source,article,board`, `mode=hybrid\|fts\|semantic`, `limit` |
| `GET` | `/projects/{project_id}/events` | **SSE Stream** realtime theo Project |

---

## 4. Nested Folders (Dùng chung cho 3 phân hệ)

| Method | Endpoint | Mô tả |
|---|---|---|
| `GET` | `/projects/{project_id}/folders` | Lấy cây thư mục theo `module=storage\|articles\|boards` (kèm số lượng mục trong từng thư mục) |
| `POST` | `/projects/{project_id}/folders` | Tạo thư mục mới (`module`, `parent_id`, `name`, `color`, `icon`) |
| `PATCH` | `/projects/{project_id}/folders/{folder_id}` | Đổi tên, đổi màu/icon, kéo thả đổi `parent_id` hoặc `sort_order` (chống cycle) |
| `DELETE` | `/projects/{project_id}/folders/{folder_id}` | Xóa thư mục với `mode=move_to_parent\|cascade_items` |

---

## 5. Hệ thống Lưu trữ (`Storage / Sources`)

| Method | Endpoint | Mô tả |
|---|---|---|
| `GET` | `/projects/{project_id}/storage/columns` | Lấy danh sách cột Kanban của Project |
| `POST` | `/projects/{project_id}/storage/columns` | Tạo cột Kanban mới (`name`, `color`, `sort_order`) |
| `PATCH` | `/projects/{project_id}/storage/columns/{column_id}` | Đổi tên, màu, thứ tự cột Kanban |
| `DELETE` | `/projects/{project_id}/storage/columns/{column_id}` | Xóa cột Kanban (chuyển các nguồn về `fallback_column_id`) |
| `GET` | `/projects/{project_id}/storage/sources` | Danh sách nguồn hỗ trợ `folder_id` (`all`\|`unfiled`\|UUID), `column_id`, `source_type=url\|file\|snippet`, `tag_ids`, `crawl_status`, `q`, `sort=uploaded_at\|source_published_at\|title`, `order=asc\|desc`, `limit`, `offset` |
| `POST` | `/projects/{project_id}/storage/sources` | Tạo nguồn `url` hoặc `snippet`. Với `url`, hỗ trợ toggle `enable_crawl: bool` (`false` = chỉ lưu đường link & metadata, `crawl_status='none'`; `true` = kích hoạt crawl theo `crawl_config`: `level=page_only\|page_with_assets\|subpages`, `save_files`, `save_links`, `max_depth`, `max_pages`, `same_domain_only`, `use_fallback`) |
| `POST` | `/projects/{project_id}/storage/sources/upload` | Upload file (`multipart/form-data`: `file`, `title?`, `folder_id?`, `kanban_column_id?`, `source_published_at?`, `color?`, `tag_ids?`) -> lưu volume + trích xuất text |
| `GET` | `/projects/{project_id}/storage/sources/{source_id}` | Chi tiết nguồn (bao gồm `content_markdown`, `crawl_enabled`, `crawl_config`, 2 mốc thời gian, danh sách `crawled_files`, `extracted_links`, `child_sources` và `cited_by_articles`) |
| `PATCH` | `/projects/{project_id}/storage/sources/{source_id}` | Sửa tiêu đề, nội dung, `source_published_at`, chuyển thư mục, kéo thả đổi cột Kanban & `sort_order`, màu, tags, `is_pinned` |
| `DELETE` | `/projects/{project_id}/storage/sources/{source_id}` | Xóa nguồn kèm toàn bộ file upload, file crawl (`storage_source_files`), links và trang con liên quan |
| `POST` | `/projects/{project_id}/storage/sources/{source_id}/crawl` | Kích hoạt crawl (cho nguồn link-only chưa crawl) hoặc Re-crawl với `crawl_config` mới (`level`, `save_files`, `save_links`, `max_depth`, `max_pages`, `same_domain_only`, `use_fallback`) |
| `GET` | `/projects/{project_id}/storage/sources/{source_id}/files/{file_id}/download` | Tải an toàn 1 file/tài liệu đã được lưu từ kết quả crawl của nguồn URL (`X-Content-Type-Options: nosniff`) |
| `POST` | `/projects/{project_id}/storage/sources/{source_id}/links/{link_id}/promote` | Chuyển 1 đường link trích xuất trong kết quả crawl thành một nguồn `storage_sources` độc lập (tùy chọn bật crawl ngay) |
| `GET` | `/projects/{project_id}/storage/sources/{source_id}/download` | Tải file gốc an toàn đối với nguồn `source_type='file'` (`X-Content-Type-Options: nosniff`) |
| `POST` | `/projects/{project_id}/storage/sources/{source_id}/citation` | Sinh đoạn trích + cú pháp footnote chuẩn Markdown (`excerpt?`, `next_footnote_index?`) phục vụ nút "Copy / Insert Citation" |

---

## 6. Hệ thống Bài viết (`Articles`, Graph, Revisions & Media)

| Method | Endpoint | Mô tả |
|---|---|---|
| `GET` | `/projects/{project_id}/articles` | Danh sách bài viết lọc theo `folder_id`, `tag_ids`, `q`, `pinned_only`, `sort=updated_at\|created_at\|title` |
| `POST` | `/projects/{project_id}/articles` | Tạo bài viết mới (`title`, `folder_id`, `content_markdown`, `color`, `icon`, `tag_ids`) -> tự động parse links/footnotes, tạo revision v1, trả kèm `resolved_links` |
| `GET` | `/projects/{project_id}/articles/{article_id}` | Lấy chi tiết bài viết + `resolved_links` (`valid`\|`broken`\|`restricted`) + `backlinks` + `footnotes` |
| `PATCH` | `/projects/{project_id}/articles/{article_id}` | Cập nhật bài viết (auto-save / manual save) -> tự động rebuild `article_links`, cập nhật `search_vector`, lưu revision khi `create_revision=true` hoặc đổi đáng kể, đẩy SSE |
| `DELETE` | `/projects/{project_id}/articles/{article_id}` | Xóa bài viết |
| `GET` | `/projects/{project_id}/articles/{article_id}/graph` | Lấy **Local Graph** quanh bài viết (`depth=1..3`, `include_sources=true\|false`, `include_cross_project=true\|false`) -> trả `{ nodes, edges }` |
| `GET` | `/projects/{project_id}/graph` | Lấy **Global Project Graph** toàn Project (`include_sources=true\|false`, `include_cross_project=true\|false`, `folder_id?`, `tag_ids?`) |
| `GET` | `/projects/{project_id}/articles/{article_id}/revisions` | Danh sách lịch sử phiên bản (kèm tác giả User/AI Agent, thời gian, tóm tắt thay đổi) |
| `GET` | `/projects/{project_id}/articles/{article_id}/revisions/{version}` | Xem nội dung chi tiết & diff của một phiên bản |
| `POST` | `/projects/{project_id}/articles/{article_id}/revisions/{version}/restore` | Khôi phục bài viết về phiên bản cũ (tạo một revision mới ghi nhận thao tác restore) |
| `POST` | `/projects/{project_id}/media` | Upload/paste ảnh cho Editor hoặc Sticky Note (`multipart/form-data`) -> trả `{ id, url, file_name, width, height }` |
| `GET` | `/media/{asset_id}` | Truy xuất ảnh (kiểm tra quyền đọc Project chứa `media_asset`) |

---

## 7. Hệ thống Board Trực quan (`Visual Knowledge Boards`)

| Method | Endpoint | Mô tả |
|---|---|---|
| `GET` | `/projects/{project_id}/boards` | Danh sách các Board theo `folder_id`, `q` |
| `POST` | `/projects/{project_id}/boards` | Tạo Board mới (`name`, `folder_id`, `description`, `color`) |
| `GET` | `/projects/{project_id}/boards/{board_id}` | Lấy toàn bộ state của Board: metadata, `viewport_json`, `nodes` (kèm trạng thái bài viết/nguồn `valid`\|`broken`\|`restricted`), `auto_edges` (đã gộp override), `manual_edges` |
| `PATCH` | `/projects/{project_id}/boards/{board_id}` | Cập nhật tên, mô tả, thư mục, màu, `viewport_json`, `is_pinned` |
| `DELETE` | `/projects/{project_id}/boards/{board_id}` | Xóa Board (không xóa bài viết/nguồn gốc) |
| `POST` | `/projects/{project_id}/boards/{board_id}/nodes` | Thêm 1 hoặc nhiều node lên Board (`node_type`: `article`\|`source`\|`sticky_note`\|`group`, `article_id?`, `source_id?`, tọa độ, màu) -> trả node mới + danh sách `auto_edges` mới phát sinh |
| `PATCH` | `/projects/{project_id}/boards/{board_id}/nodes/batch` | Cập nhật hàng loạt tọa độ/kích thước/màu/`parent_group_id` sau khi kéo thả hoặc chạy Auto-layout |
| `DELETE` | `/projects/{project_id}/boards/{board_id}/nodes/{node_id}` | Gỡ node khỏi Board (không xóa bài viết/nguồn gốc) |
| `POST` | `/projects/{project_id}/boards/{board_id}/edges` | Tạo `Manual-Edge` (`source_node_id`, `target_node_id`, `label`, `note_markdown`, `color`, `line_style`, `arrow_type`) |
| `PATCH` | `/projects/{project_id}/boards/{board_id}/edges/{edge_id}` | Sửa nhãn, `note_markdown`, màu, kiểu nét, mũi tên (dùng cho cả `manual` và tạo/sửa `auto_override` kèm `is_hidden`) |
| `DELETE` | `/projects/{project_id}/boards/{board_id}/edges/{edge_id}` | Xóa `Manual-Edge` hoặc reset `auto_override` về mặc định |

---

## 8. Đặc tả Sự kiện SSE (`GET /api/v1/projects/{project_id}/events`)

```text
event: article.updated
id: 0194f8d2-a1b2-7c3d-9e4f-1234567890ab
data: {"project_id":"...","entity_type":"article","entity_id":"...","actor":{"type":"agent","name":"Research Agent"},"version":4,"timestamp":"2026-12-13T09:10:00Z"}
```

- **Heartbeat:** Server gửi comment `: keep-alive\n\n` mỗi `25s` để giữ kết nối qua proxy/Docker.
- **Các loại sự kiện:** `connected`, `project.updated`, `folder.changed`, `source.created`, `source.updated`, `source.deleted`, `source.crawl_status`, `article.created`, `article.updated`, `article.deleted`, `board.changed`, `activity.created`.
