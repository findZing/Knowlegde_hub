# Thiết kế Cơ sở Dữ liệu & Sơ đồ ERD — Knowledge Hub

Tài liệu mô tả chi tiết mô hình dữ liệu quan hệ trên **PostgreSQL 16** (kèm extension `uuid-ossp`, `unaccent`, `pg_trgm`, và `vector` từ `pgvector`).

---

## 1. Sơ đồ ERD Tổng thể

```mermaid
erDiagram
    users ||--o{ refresh_tokens : has
    users ||--o{ agent_bots : owns
    users ||--o{ mcp_tokens : creates
    agent_bots ||--o{ mcp_tokens : acts_as
    mcp_tokens ||--o{ mcp_token_projects : scopes

    users ||--o{ projects : owns
    projects ||--o{ project_members : has
    users ||--o{ project_members : joins
    agent_bots ||--o{ project_members : attached_to
    projects ||--o{ mcp_token_projects : granted_to

    projects ||--o{ folders : organizes
    folders ||--o{ folders : contains
    projects ||--o{ tags : defines
    projects ||--o{ activity_logs : records
    projects ||--o{ media_assets : stores

    projects ||--o{ storage_kanban_columns : configures
    folders ||--o{ storage_sources : groups
    storage_kanban_columns ||--o{ storage_sources : tracks
    storage_sources ||--o{ storage_sources : crawls_subpages
    storage_sources ||--o{ storage_source_files : downloads_files
    storage_sources ||--o{ storage_source_links : extracts_links
    storage_sources ||--o{ storage_source_tags : tagged
    tags ||--o{ storage_source_tags : labels

    folders ||--o{ articles : groups
    articles ||--o{ article_tags : tagged
    tags ||--o{ article_tags : labels
    articles ||--o{ article_links : references
    articles ||--o{ article_revisions : snapshots
    storage_sources ||--o{ article_links : cited_by

    folders ||--o{ boards : groups
    boards ||--o{ board_nodes : places
    board_nodes ||--o{ board_nodes : groups_in_frame
    articles ||--o{ board_nodes : represented_as
    storage_sources ||--o{ board_nodes : represented_as
    boards ||--o{ board_edges : connects
    board_nodes ||--o{ board_edges : from_node
    board_nodes ||--o{ board_edges : to_node
```

---

## 2. Quy ước Thiết kế Bảng

- **Khóa chính:** Dùng `UUID` (`gen_random_uuid()`) trên toàn bộ thực thể để an toàn khi tham chiếu xuyên Project, hỗ trợ cú pháp `[[article:<uuid>|...]]` và `[[source:<uuid>|...]]` ổn định.
- **Thời gian:** Toàn bộ cột thời gian dùng `TIMESTAMPTZ` (UTC).
- **Attribution (Dấu vết tác giả):** Mọi thực thể có thể tạo/sửa bởi người dùng hoặc AI Agent đều lưu cặp cột `*_user_id` (FK `users.id`) và `*_bot_id` (FK `agent_bots.id`) để UI hiển thị chính xác huy hiệu `User` hay `AI Agent`.
- **Màu sắc:** Cột `color` lưu mã preset (ví dụ `neutral`, `blue`, `emerald`, `amber`, `rose`, `violet`, `cyan`, `orange`, `teal`, `indigo`, `pink`, `lime`, `slate`) hoặc mã hex tùy chỉnh `#RRGGBB` (validate bằng regex).

---

## 3. Chi tiết Các Nhóm Bảng

### 3.1. Identity, Auth & MCP Access

#### `users`
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | PK | Định danh người dùng |
| `email` | `VARCHAR(255)` | UNIQUE, NOT NULL | Email đăng nhập |
| `username` | `VARCHAR(64)` | UNIQUE, NOT NULL | Handle hiển thị (`@username`) |
| `display_name` | `VARCHAR(120)` | NOT NULL | Tên hiển thị |
| `avatar_url` | `TEXT` | NULL | Ảnh đại diện |
| `password_hash` | `TEXT` | NULL | Argon2id hash (`NULL` nếu chỉ đăng nhập Google OAuth) |
| `google_sub` | `VARCHAR(255)` | UNIQUE, NULL | Subject ID từ Google OAuth |
| `locale` | `VARCHAR(8)` | NOT NULL, DEFAULT `'vi'` | Ngôn ngữ UI (`'vi'` \| `'en'`) |
| `theme` | `VARCHAR(8)` | NOT NULL, DEFAULT `'light'` | Giao diện (`'light'` \| `'dark'`) |
| `is_active` | `BOOLEAN` | NOT NULL, DEFAULT `true` | Trạng thái tài khoản |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm tạo |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm cập nhật |

#### `refresh_tokens`
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | PK | Định danh session refresh |
| `user_id` | `UUID` | FK -> `users.id` ON DELETE CASCADE | Chủ sở hữu |
| `token_hash` | `CHAR(64)` | UNIQUE, NOT NULL | SHA-256 hash của refresh token |
| `expires_at` | `TIMESTAMPTZ` | NOT NULL | Hạn sử dụng |
| `revoked_at` | `TIMESTAMPTZ` | NULL | Thời điểm thu hồi |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm phát hành |

#### `agent_bots`
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | PK | Định danh AI Agent Bot |
| `owner_user_id` | `UUID` | FK -> `users.id` ON DELETE CASCADE | Người tạo/quản lý Bot |
| `handle` | `VARCHAR(64)` | UNIQUE, NOT NULL | Handle bot (VD: `research_bot`) |
| `display_name` | `VARCHAR(120)` | NOT NULL | Tên hiển thị (VD: `Research Agent`) |
| `description` | `TEXT` | NULL | Mô tả vai trò của bot |
| `color` | `VARCHAR(16)` | NOT NULL, DEFAULT `'neutral'` | Màu huy hiệu |
| `is_active` | `BOOLEAN` | NOT NULL, DEFAULT `true` | Bật/tắt hoạt động |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm tạo |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm cập nhật |

#### `mcp_tokens` & `mcp_token_projects`
- **`mcp_tokens`**: `id`, `created_by_user_id` (FK `users`), `acting_user_id` (FK `users` NULL), `acting_bot_id` (FK `agent_bots` NULL), `name` (`VARCHAR(120)`), `token_prefix` (`VARCHAR(20)`), `token_hash` (`CHAR(64)` UNIQUE), `scopes` (`JSONB`, chứa `["mcp:read"]` hoặc `["mcp:read","mcp:write"]`), `project_scope_mode` (`'all'` \| `'selected'`), `expires_at` (`TIMESTAMPTZ` NULL), `last_used_at` (`TIMESTAMPTZ` NULL), `revoked_at` (`TIMESTAMPTZ` NULL), `created_at`.
  - `CHECK`: đúng 1 trong 2 cột `acting_user_id` hoặc `acting_bot_id` phải `NOT NULL`.
- **`mcp_token_projects`**: PK composite `(mcp_token_id, project_id)` khi `project_scope_mode = 'selected'`.

---

### 3.2. Projects, Members, Folders, Tags & Activity

#### `projects`
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | PK | Định danh Project |
| `owner_id` | `UUID` | FK -> `users.id` | Chủ sở hữu gốc |
| `name` | `VARCHAR(160)` | NOT NULL | Tên Project |
| `slug` | `VARCHAR(180)` | NOT NULL | Slug thân thiện |
| `description` | `TEXT` | NULL | Mô tả Project |
| `color` | `VARCHAR(16)` | NOT NULL, DEFAULT `'neutral'` | Màu nhận diện |
| `icon` | `VARCHAR(48)` | NULL | Tên icon Phosphor |
| `is_archived` | `BOOLEAN` | NOT NULL, DEFAULT `false` | Đã lưu trữ hay chưa |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm tạo |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm cập nhật |

#### `project_members`
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | PK | Định danh thành viên |
| `project_id` | `UUID` | FK -> `projects.id` ON DELETE CASCADE | Project |
| `user_id` | `UUID` | FK -> `users.id` ON DELETE CASCADE, NULL | Thành viên người dùng |
| `bot_id` | `UUID` | FK -> `agent_bots.id` ON DELETE CASCADE, NULL | AI Agent Bot được gắn |
| `role` | `VARCHAR(16)` | NOT NULL | `'owner'` \| `'editor'` \| `'viewer'` \| `'agent'` |
| `is_starred` | `BOOLEAN` | NOT NULL, DEFAULT `false` | Ghim sao riêng theo từng user |
| `last_opened_at` | `TIMESTAMPTZ` | NULL | Thời điểm mở gần nhất |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm thêm vào Project |

- `CHECK`: `(user_id IS NOT NULL AND bot_id IS NULL AND role IN ('owner','editor','viewer')) OR (bot_id IS NOT NULL AND user_id IS NULL AND role = 'agent')`.
- `UNIQUE (project_id, user_id)` và `UNIQUE (project_id, bot_id)`.

#### `folders`
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | PK | Định danh thư mục |
| `project_id` | `UUID` | FK -> `projects.id` ON DELETE CASCADE | Project chứa thư mục |
| `module` | `VARCHAR(16)` | NOT NULL | `'storage'` \| `'articles'` \| `'boards'` |
| `parent_id` | `UUID` | FK -> `folders.id` ON DELETE CASCADE, NULL | Thư mục cha (`NULL` = gốc) |
| `name` | `VARCHAR(140)` | NOT NULL | Tên thư mục |
| `color` | `VARCHAR(16)` | NOT NULL, DEFAULT `'neutral'` | Màu thư mục |
| `icon` | `VARCHAR(48)` | NULL | Icon tùy chọn |
| `sort_order` | `INTEGER` | NOT NULL, DEFAULT `0` | Thứ tự sắp xếp |
| `created_by_user_id` | `UUID` | FK -> `users.id` NULL | Người tạo |
| `created_by_bot_id` | `UUID` | FK -> `agent_bots.id` NULL | Bot tạo |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm tạo |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm cập nhật |

- Ràng buộc nghiệp vụ ở `service`: `parent_id` phải thuộc cùng `project_id` và cùng `module`, không tạo vòng lặp (cycle).

#### `tags`, `media_assets` & `activity_logs`
- **`tags`**: `id`, `project_id` (FK `projects`), `name` (`VARCHAR(64)`), `color` (`VARCHAR(16)`), `created_at`. `UNIQUE (project_id, lower(name))`.
- **`media_assets`**: `id`, `project_id` (FK `projects`), `storage_key` (`VARCHAR(255)` UNIQUE), `file_name`, `mime_type`, `size_bytes`, `width` (NULL), `height` (NULL), `uploaded_by_user_id`, `uploaded_by_bot_id`, `created_at`.
- **`activity_logs`**: `id`, `project_id` (FK `projects`), `actor_type` (`'user'` \| `'agent'`), `actor_user_id` (NULL), `actor_bot_id` (NULL), `action` (`VARCHAR(64)`), `entity_type` (`VARCHAR(32)`), `entity_id` (`UUID`), `entity_title` (`VARCHAR(255)`), `metadata` (`JSONB`), `created_at`.

---

### 3.3. Hệ thống Lưu trữ (`Storage / Sources`)

#### `storage_kanban_columns`
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | PK | Định danh cột Kanban |
| `project_id` | `UUID` | FK -> `projects.id` ON DELETE CASCADE | Project |
| `name` | `VARCHAR(80)` | NOT NULL | Tên cột (VD: `Inbox`, `Reading`, `Processed`, `Archived`) |
| `slug` | `VARCHAR(80)` | NOT NULL | Mã cột ổn định trong Project |
| `color` | `VARCHAR(16)` | NOT NULL, DEFAULT `'neutral'` | Màu nhận diện cột |
| `sort_order` | `INTEGER` | NOT NULL, DEFAULT `0` | Thứ tự hiển thị |
| `is_default` | `BOOLEAN` | NOT NULL, DEFAULT `false` | Cột mặc định cho nguồn mới thêm |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm tạo |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm cập nhật |

#### `storage_sources`, `storage_source_files`, `storage_source_links` & `storage_source_tags`
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | PK | Định danh nguồn thông tin |
| `project_id` | `UUID` | FK -> `projects.id` ON DELETE CASCADE | Project |
| `folder_id` | `UUID` | FK -> `folders.id` ON DELETE SET NULL, NULL | Thư mục chứa |
| `kanban_column_id` | `UUID` | FK -> `storage_kanban_columns.id` ON DELETE SET NULL, NULL | Trạng thái Kanban |
| `parent_source_id` | `UUID` | FK -> `storage_sources.id` ON DELETE CASCADE, NULL | Nguồn URL cha (nếu đây là trang con sinh ra từ crawl sâu `subpages`) |
| `source_type` | `VARCHAR(16)` | NOT NULL | `'url'` \| `'file'` \| `'snippet'` |
| `title` | `VARCHAR(300)` | NOT NULL | Tiêu đề nguồn |
| `url` | `TEXT` | NULL | Đường link gốc (nếu `source_type='url'`) |
| `author` | `VARCHAR(200)` | NULL | Tác giả / tên miền nguồn |
| `summary` | `TEXT` | NULL | Tóm tắt ngắn |
| `content_markdown` | `TEXT` | NOT NULL, DEFAULT `''` | Nội dung sạch đã crawl/trích xuất/nhập (rỗng nếu chỉ lưu link) |
| `color` | `VARCHAR(16)` | NULL | Màu thẻ/nguồn tùy chọn |
| `favicon_url` | `TEXT` | NULL | Icon trang web |
| `cover_image_url` | `TEXT` | NULL | Ảnh cover/thumbnail |
| `source_published_at` | `TIMESTAMPTZ` | NULL | **Thời gian phát hành của nguồn thông tin** |
| `uploaded_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | **Thời gian upload / lưu vào hệ thống** |
| `crawl_enabled` | `BOOLEAN` | NOT NULL, DEFAULT `false` | Người dùng có bật crawl hay không (`false` = chỉ lưu đường link) |
| `crawl_config` | `JSONB` | NOT NULL, DEFAULT `'{}'` | Cài đặt mức độ crawl: `level` (`page_only` \| `page_with_assets` \| `subpages`), `save_files`, `save_links`, `max_depth`, `max_pages`, `same_domain_only`, `use_fallback` |
| `crawl_status` | `VARCHAR(16)` | NOT NULL, DEFAULT `'none'` | `'none'` \| `'pending'` \| `'crawling'` \| `'ready'` \| `'failed'` |
| `crawl_error` | `TEXT` | NULL | Thông báo lỗi crawl gần nhất (nếu thất bại) |
| `crawl_provider` | `VARCHAR(32)` | NULL | `'trafilatura'` \| `'jina'` \| `'firecrawl'` \| `'playwright'` |
| `crawled_at` | `TIMESTAMPTZ` | NULL | Thời điểm crawl thành công gần nhất |
| `file_storage_key` | `VARCHAR(255)` | NULL | Key lưu file trong `StorageService` (cho `source_type='file'`) |
| `file_name` | `VARCHAR(255)` | NULL | Tên file gốc |
| `file_mime_type` | `VARCHAR(120)` | NULL | MIME type |
| `file_size_bytes` | `BIGINT` | NULL | Dung lượng file |
| `is_pinned` | `BOOLEAN` | NOT NULL, DEFAULT `false` | Ghim lên đầu & Overview |
| `sort_order` | `INTEGER` | NOT NULL, DEFAULT `0` | Thứ tự trong cột Kanban |
| `search_vector` | `TSVECTOR` | NULL | Vector Full-Text Search (index GIN) |
| `embedding` | `VECTOR(1536)` | NULL | Vector semantic search (optional, HNSW) |
| `created_by_user_id` | `UUID` | FK -> `users.id` NULL | Người tạo |
| `created_by_bot_id` | `UUID` | FK -> `agent_bots.id` NULL | AI Agent tạo |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm tạo bản ghi |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm cập nhật |

- **`storage_source_files`** *(lưu các file, ảnh, PDF, DOCX... tải được khi crawl thành công theo nguồn URL gốc)*:
  | Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
  |---|---|---|---|
  | `id` | `UUID` | PK | Định danh file đính kèm từ crawl |
  | `source_id` | `UUID` | FK -> `storage_sources.id` ON DELETE CASCADE | Nguồn URL crawl gốc |
  | `original_url` | `TEXT` | NOT NULL | URL gốc của file trên trang web |
  | `file_storage_key` | `VARCHAR(255)` | UNIQUE, NOT NULL | Key lưu trên Docker Volume qua `StorageService` |
  | `file_name` | `VARCHAR(255)` | NOT NULL | Tên file |
  | `file_mime_type` | `VARCHAR(120)` | NOT NULL | MIME type thực tế |
  | `file_size_bytes` | `BIGINT` | NOT NULL | Dung lượng (bytes) |
  | `extracted_text` | `TEXT` | NULL | Nội dung text trích xuất (nếu là PDF/DOCX/MD/TXT) |
  | `created_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm lưu |

- **`storage_source_links`** *(lưu các đường link trích xuất được từ URL khi crawl thành công, gắn trực tiếp theo nguồn gốc)*:
  | Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
  |---|---|---|---|
  | `id` | `UUID` | PK | Định danh đường link trích xuất |
  | `source_id` | `UUID` | FK -> `storage_sources.id` ON DELETE CASCADE | Nguồn URL crawl gốc |
  | `url` | `TEXT` | NOT NULL | Đường link phát hiện trên trang |
  | `anchor_text` | `VARCHAR(300)` | NULL | Nhãn/tiêu đề của đường link |
  | `link_type` | `VARCHAR(16)` | NOT NULL | `'internal'` \| `'external'` \| `'asset'` |
  | `depth` | `INTEGER` | NOT NULL, DEFAULT `1` | Độ sâu phát hiện từ URL gốc |
  | `child_source_id` | `UUID` | FK -> `storage_sources.id` ON DELETE SET NULL, NULL | Trỏ tới nguồn con trong `storage_sources` nếu trang này được crawl sâu ở mức `subpages` (hoặc được user promote thành source riêng) |
  | `created_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm trích xuất |

- **`storage_source_tags`**: PK composite `(source_id, tag_id)`.

---

### 3.4. Hệ thống Bài viết (`Articles`, Links, Footnotes & Revisions)

#### `articles` & `article_tags`
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | PK | Định danh bài viết |
| `project_id` | `UUID` | FK -> `projects.id` ON DELETE CASCADE | Project |
| `folder_id` | `UUID` | FK -> `folders.id` ON DELETE SET NULL, NULL | Thư mục chứa bài viết |
| `title` | `VARCHAR(300)` | NOT NULL | Tiêu đề bài viết |
| `content_markdown` | `TEXT` | NOT NULL, DEFAULT `''` | Nội dung Markdown (chứa `[[...]]`, `[^1]`, ảnh) |
| `summary` | `TEXT` | NULL | Tóm tắt ngắn (tự trích hoặc nhập tay) |
| `color` | `VARCHAR(16)` | NULL | Màu đại diện (trên danh sách, Graph, Board) |
| `icon` | `VARCHAR(48)` | NULL | Icon tùy chọn |
| `is_pinned` | `BOOLEAN` | NOT NULL, DEFAULT `false` | Ghim bài viết |
| `sort_order` | `INTEGER` | NOT NULL, DEFAULT `0` | Thứ tự trong thư mục |
| `version` | `INTEGER` | NOT NULL, DEFAULT `1` | Số phiên bản hiện tại (tăng mỗi revision) |
| `search_vector` | `TSVECTOR` | NULL | Full-Text Search vector (GIN) |
| `embedding` | `VECTOR(1536)` | NULL | Semantic embedding (optional, HNSW) |
| `created_by_user_id` | `UUID` | FK -> `users.id` NULL | Người tạo |
| `created_by_bot_id` | `UUID` | FK -> `agent_bots.id` NULL | Bot tạo |
| `updated_by_user_id` | `UUID` | FK -> `users.id` NULL | Người sửa gần nhất |
| `updated_by_bot_id` | `UUID` | FK -> `agent_bots.id` NULL | Bot sửa gần nhất |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm tạo |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm cập nhật |

#### `article_links` (Động cơ của Obsidian Graph, Backlinks & Board Auto-Edges)
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | PK | Định danh liên kết |
| `source_article_id` | `UUID` | FK -> `articles.id` ON DELETE CASCADE | Bài viết chứa liên kết |
| `source_project_id` | `UUID` | FK -> `projects.id` ON DELETE CASCADE | Project của bài viết nguồn |
| `target_type` | `VARCHAR(16)` | NOT NULL | `'article'` \| `'source'` |
| `target_article_id` | `UUID` | FK -> `articles.id` ON DELETE SET NULL, NULL | Bài viết đích (NULL nếu đã bị xóa) |
| `target_source_id` | `UUID` | FK -> `storage_sources.id` ON DELETE SET NULL, NULL | Nguồn lưu trữ đích (NULL nếu đã bị xóa) |
| `target_project_id` | `UUID` | NULL | Project của thực thể đích (hỗ trợ lọc quyền) |
| `raw_target_id` | `UUID` | NOT NULL | UUID gốc ghi trong Markdown (để nhận diện `broken`) |
| `display_label` | `VARCHAR(300)` | NOT NULL | Nhãn hiển thị trong cú pháp `[[type:id|Label]]` |
| `link_kind` | `VARCHAR(16)` | NOT NULL | `'wikilink'` \| `'footnote'` |
| `footnote_key` | `VARCHAR(64)` | NULL | Khóa footnote (VD: `fn-1`, `1`) nếu là trích dẫn |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm đồng bộ |

#### `article_revisions`
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | PK | Định danh phiên bản |
| `article_id` | `UUID` | FK -> `articles.id` ON DELETE CASCADE | Bài viết |
| `version` | `INTEGER` | NOT NULL | Số phiên bản (`UNIQUE(article_id, version)`) |
| `title` | `VARCHAR(300)` | NOT NULL | Tiêu đề tại phiên bản |
| `content_markdown` | `TEXT` | NOT NULL | Snapshot nội dung Markdown |
| `change_summary` | `VARCHAR(300)` | NULL | Ghi chú thay đổi |
| `actor_type` | `VARCHAR(16)` | NOT NULL | `'user'` \| `'agent'` |
| `actor_user_id` | `UUID` | FK -> `users.id` NULL | Người sửa |
| `actor_bot_id` | `UUID` | FK -> `agent_bots.id` NULL | AI Agent sửa |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm lưu phiên bản |

---

### 3.5. Hệ thống Board Trực quan (`Visual Knowledge Boards`)

#### `boards`
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | PK | Định danh Board |
| `project_id` | `UUID` | FK -> `projects.id` ON DELETE CASCADE | Project |
| `folder_id` | `UUID` | FK -> `folders.id` ON DELETE SET NULL, NULL | Thư mục chứa Board |
| `name` | `VARCHAR(160)` | NOT NULL | Tên Board |
| `description` | `TEXT` | NULL | Mô tả Board |
| `color` | `VARCHAR(16)` | NULL | Màu nhận diện |
| `viewport_json` | `JSONB` | NOT NULL, DEFAULT `'{"x":0,"y":0,"zoom":1}'` | Trạng thái pan/zoom lưu lại |
| `is_pinned` | `BOOLEAN` | NOT NULL, DEFAULT `false` | Ghim lên Overview |
| `sort_order` | `INTEGER` | NOT NULL, DEFAULT `0` | Thứ tự trong thư mục |
| `created_by_user_id` | `UUID` | FK -> `users.id` NULL | Người tạo |
| `created_by_bot_id` | `UUID` | FK -> `agent_bots.id` NULL | Bot tạo |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm tạo |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm cập nhật |

#### `board_nodes`
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | PK | Định danh Node trên Board |
| `board_id` | `UUID` | FK -> `boards.id` ON DELETE CASCADE | Board chứa Node |
| `node_type` | `VARCHAR(16)` | NOT NULL | `'article'` \| `'source'` \| `'sticky_note'` \| `'group'` |
| `article_id` | `UUID` | FK -> `articles.id` ON DELETE SET NULL, NULL | Tham chiếu bài viết (nếu `node_type='article'`) |
| `source_id` | `UUID` | FK -> `storage_sources.id` ON DELETE SET NULL, NULL | Tham chiếu nguồn lưu trữ (nếu `node_type='source'`) |
| `raw_ref_id` | `UUID` | NULL | UUID gốc để nhận diện `broken` nếu bài/nguồn gốc bị xóa |
| `parent_group_id` | `UUID` | FK -> `board_nodes.id` ON DELETE SET NULL, NULL | Group Frame bao ngoài (nếu nằm trong nhóm) |
| `title` | `VARCHAR(255)` | NULL | Tiêu đề tùy chỉnh (cho `sticky_note` / `group`) |
| `content_markdown` | `TEXT` | NULL | Nội dung Markdown + ảnh (cho `sticky_note`) |
| `color` | `VARCHAR(16)` | NULL | Màu sắc node / viền / nền |
| `pos_x` | `DOUBLE PRECISION` | NOT NULL, DEFAULT `0` | Tọa độ X |
| `pos_y` | `DOUBLE PRECISION` | NOT NULL, DEFAULT `0` | Tọa độ Y |
| `width` | `DOUBLE PRECISION` | NULL | Chiều rộng tùy chỉnh (bắt buộc cho `group`/`sticky_note`) |
| `height` | `DOUBLE PRECISION` | NULL | Chiều cao tùy chỉnh |
| `z_index` | `INTEGER` | NOT NULL, DEFAULT `0` | Thứ tự lớp hiển thị |
| `style_json` | `JSONB` | NOT NULL, DEFAULT `'{}'` | Thuộc tính phụ (collapse, badge...) |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm thêm lên Board |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm cập nhật |

#### `board_edges`
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
|---|---|---|---|
| `id` | `UUID` | PK | Định danh cạnh tùy biến / thủ công |
| `board_id` | `UUID` | FK -> `boards.id` ON DELETE CASCADE | Board |
| `source_node_id` | `UUID` | FK -> `board_nodes.id` ON DELETE CASCADE | Node nguồn |
| `target_node_id` | `UUID` | FK -> `board_nodes.id` ON DELETE CASCADE | Node đích |
| `edge_kind` | `VARCHAR(16)` | NOT NULL | `'manual'` \| `'auto_override'` |
| `label` | `VARCHAR(160)` | NULL | Nhãn ngắn hiển thị trên cạnh |
| `note_markdown` | `TEXT` | NULL | Ghi chú Markdown chi tiết của liên kết |
| `color` | `VARCHAR(16)` | NULL | Màu đường nối |
| `line_style` | `VARCHAR(16)` | NOT NULL, DEFAULT `'dashed'` | `'solid'` \| `'dashed'` \| `'dotted'` |
| `arrow_type` | `VARCHAR(16)` | NOT NULL, DEFAULT `'end'` | `'end'` \| `'both'` \| `'none'` |
| `is_hidden` | `BOOLEAN` | NOT NULL, DEFAULT `false` | Cho phép ẩn `auto_edge` mà không sửa bài viết |
| `created_by_user_id` | `UUID` | FK -> `users.id` NULL | Người tạo |
| `created_by_bot_id` | `UUID` | FK -> `agent_bots.id` NULL | Bot tạo |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm tạo |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | Thời điểm cập nhật |

---

## 4. Chiến lược Indexing & Hiệu năng

- **Full-Text & Fuzzy Search:**
  - `GIN (search_vector)` trên `storage_sources` và `articles`.
  - `GIN (title gin_trgm_ops)` trên `storage_sources` và `articles` cho `[[` autocomplete & `Cmd+K` tức thời (< 50ms).
- **Vector Search (Optional):**
  - `HNSW (embedding vector_cosine_ops)` trên `storage_sources` và `articles` (partial index `WHERE embedding IS NOT NULL`).
- **Graph & Backlinks:**
  - `INDEX (source_article_id, target_type)` và `INDEX (target_article_id)` và `INDEX (target_source_id)` trên `article_links` giúp dựng Local Graph 1–3 hops và Backlinks không cần quét bảng.
- **Folder Tree, Kanban & Crawl Artifacts:**
  - `INDEX (project_id, module, parent_id, sort_order)` trên `folders`.
  - `INDEX (project_id, kanban_column_id, sort_order)`, `INDEX (parent_source_id)`, `INDEX (project_id, source_published_at DESC)` và `INDEX (project_id, uploaded_at DESC)` trên `storage_sources`.
  - `INDEX (source_id, created_at DESC)` trên `storage_source_files` và `INDEX (source_id, link_type)` trên `storage_source_links`.
- **Activity Feed:**
  - `INDEX (project_id, created_at DESC)` trên `activity_logs`.
