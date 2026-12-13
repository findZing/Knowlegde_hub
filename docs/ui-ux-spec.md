# Đặc tả Giao diện & Trải nghiệm (UI/UX) — Knowledge Hub

Thiết kế kế thừa trực tiếp hệ thống thị giác **Planx** (Monochrome High-Contrast, Light/Dark, song ngữ `EN/VI`, bố cục đa tab Project kiểu trình duyệt, tối ưu độ sắc nét ở màn hình `1440×900` trở lên), đồng thời mở rộng hệ thống **bảng màu accent linh hoạt** cho các thành phần bên trong kho tri thức.

---

## 1. Hệ thống Thiết kế (Design System Tokens)

### 1.1. Shell Monochrome High-Contrast
| Token | Light Mode | Dark Mode | Vai trò |
|---|---|---|---|
| `--bg-canvas` | `#FFFFFF` | `#09090B` | Nền vùng nội dung chính |
| `--bg-subtle` | `#FAFAFA` | `#111111` | Nền sidebar, cột Kanban, vùng đệm |
| `--bg-muted` | `#F4F4F5` | `#18181B` | Nền input, tab phụ, hover nhẹ |
| `--border-subtle` | `#E4E4E7` | `#27272A` | Đường kẻ chia panel, viền card |
| `--border-strong` | `#D4D4D8` | `#3F3F46` | Viền khung cửa sổ, nút Secondary |
| `--text-primary` | `#111111` | `#FAFAFA` | Tiêu đề, chữ chính, nút Primary (nền) |
| `--text-secondary` | `#52525B` | `#A1A1AA` | Nhãn phụ, mô tả, metadata |
| `--text-muted` | `#71717A` | `#71717A` | Eyebrow uppercase, placeholder, timestamp |
| `--primary-bg` / `--primary-fg` | `#111111` / `#FFFFFF` | `#FAFAFA` / `#09090B` | Nút hành động chính, tab đang chọn |
| `--danger` | `#DC2626` | `#EF4444` | Hành động xóa, lỗi, broken link |

### 1.2. Typography & Geometry
- **Font chữ:** `Inter` (UI & bài viết), `JetBrains Mono` (code block, MCP token, cú pháp Markdown/ID).
- **Scale:** Eyebrow `11px` Bold Uppercase (`letter-spacing: 0.06em`), Page Title `24px–28px` Bold (`letter-spacing: -0.02em`), Section Heading `15px–16px` SemiBold, Body `13px–14px`, Meta/Badge `11px–12px`.
- **Bo góc (Radius):** Frame/Modal `12px`, Card/Node/Panel `10px`, Button/Input/Active Nav `8px`, Badge/Pill `6px`.

### 1.3. Bảng 12 Màu Accent Tương thích Light/Dark (+ Neutral & Custom Hex)
Áp dụng cho: **Thư mục**, **Tag**, **Cột Kanban**, **Callout bài viết**, **Article/Source Node**, **Sticky Note**, **Group Frame**, **Board Edge**.

| Key | Tên | Light (Bg / Border / Text) | Dark (Bg / Border / Text) |
|---|---|---|---|
| `neutral` | Monochrome (Mặc định) | `#F4F4F5` / `#D4D4D8` / `#111111` | `#18181B` / `#3F3F46` / `#FAFAFA` |
| `blue` | Cobalt Blue | `#EFF6FF` / `#93C5FD` / `#1D4ED8` | `#172554` / `#1D4ED8` / `#93C5FD` |
| `emerald` | Emerald | `#ECFDF5` / `#6EE7B7` / `#047857` | `#022C22` / `#059669` / `#6EE7B7` |
| `amber` | Amber | `#FFFBEB` / `#FCD34D` / `#B45309` | `#451A03` / `#D97706` / `#FCD34D` |
| `rose` | Rose | `#FFF1F2` / `#FDA4AF` / `#BE123C` | `#4C0519` / `#E11D48` / `#FDA4AF` |
| `violet` | Violet | `#F5F3FF` / `#C4B5FD` / `#6D28D9` | `#2E1065` / `#7C3AED` / `#C4B5FD` |
| `cyan` | Cyan | `#ECFEFF` / `#67E8F9` / `#0E7490` | `#083344` / `#0891B2` / `#67E8F9` |
| `orange` | Orange | `#FFF7ED` / `#FDBA74` / `#C2410C` | `#431407` / `#EA580C` / `#FDBA74` |
| `teal` | Teal | `#F0FDFA` / `#5EEAD4` / `#0F766E` | `#042F2E` / `#0D9488` / `#5EEAD4` |
| `indigo` | Indigo | `#EEF2FF` / `#A5B4FC` / `#4338CA` | `#1E1B4B` / `#4F46E5` / `#A5B4FC` |
| `pink` | Pink | `#FDF2F8` / `#F9A8D4` / `#BE185D` | `#500724` / `#DB2777` / `#F9A8D4` |
| `lime` | Lime | `#F7FEE7` / `#BEF264` / `#4D7C0F` | `#1A2E05` / `#65A30D` / `#BEF264` |
| `slate` | Slate | `#F8FAFC` / `#CBD5E1` / `#334155` | `#0F172A` / `#475569` / `#CBD5E1` |
| `#RRGGBB` | Custom Hex | Tự tính alpha surface (`12%`) & border (`45%`) từ mã hex | Tự tính alpha surface (`18%`) & border (`55%`) đảm bảo tương phản |

---

## 2. Sơ đồ Phân cấp Màn hình & Điều hướng

```mermaid
flowchart TD
    TopBar["Top Browser-Tab Bar\n(Home | Open Project Tabs + | Cmd+K | SSE Synced | EN/VI | Theme | User)"]
    TopBar --> Auth["/login & /register\n(Email/Password + Google OAuth)"]
    TopBar --> Home["/ (Home Screen)\nLeft Sidebar + Projects Grid/List"]
    TopBar --> Settings["/settings\n(MCP Access Tokens | AI Agent Bots | Profile & Security)"]
    TopBar --> Project["/projects/:id (Project Workspace)\nLeft Nav Sidebar (200px) + Right Content"]

    Project --> Overview["Tab 1: Tổng quan (Overview)\nStats, Members/Bots, Activity, Pinned/Recent, Mini Graph"]
    Project --> Storage["Tab 2: Hệ thống Lưu trữ\nFolder Tree (240px) + List / Kanban / Grid + Detail Drawer"]
    Project --> Articles["Tab 3: Hệ thống Bài viết\nFolder Tree (240px) + Editor/Preview + Right Panel (Graph/Backlinks/Sources)"]
    Project --> Boards["Tab 4: Hệ thống Board Trực quan\nFolder Tree (240px) + React Flow Canvas + Inspector Panel"]
```

---

## 3. Đặc tả Chi tiết Từng Màn hình & Component

### 3.1. Global Top Bar & Command Palette (`Cmd/Ctrl + K`)
- **Trái:** Nút `Home` + danh sách các Project đang mở dạng browser tabs (có dấu chấm màu Project, nút đóng `×`) + nút `+` mở/tạo Project.
- **Giữa/Phải:** Nút tìm kiếm nhanh `Search... ⌘K`, trạng thái realtime `● SSE Synced` (chấm xanh emerald khi live, vàng khi reconnecting), chuyển `EN | VI`, nút chuyển `Light / Dark`, nút User pill (mở dropdown `Settings`, `MCP Tokens`, `Sign out`).
- **Command Palette (`Cmd/Ctrl + K`):** Tìm tức thì xuyên Project, Nguồn lưu trữ, Bài viết, Board (nhóm kết quả rõ theo loại + badge Project + phím mũi tên lên/xuống & Enter).

### 3.2. Màn Home (`/`)
- **Left Sidebar (`220px`):**
  - Ô `Search projects...`
  - Bộ lọc: `All projects`, `Shared with me`, `Starred`, `Archived` (kèm bộ đếm).
  - Thẻ trạng thái `MCP Server` (`Ready · /mcp`, bấm để nhảy tới Settings -> MCP Tokens).
  - Chân sidebar: logo **Knowledge Hub**, nút `Settings`, phiên bản.
- **Main Content:**
  - Header: Tiêu đề `All projects` + mô tả ngắn + nút `+ New project` (Primary đen/trắng).
  - Khu vực `Pinned / Recent` (3–4 Project cards có hình minh họa mini knowledge graph/stats, dấu sao `★`, bộ đếm `Sources · Articles · Boards`, avatar thành viên + AI Agent badge).
  - Khu vực `Projects` (danh sách dạng hàng có sắp xếp `Last opened` / `Updated` / `Name`, nút `...` gồm `Edit`, `Share / Members`, `Archive`, `Delete`).

### 3.3. Màn Auth (`/login`, `/register`) & Settings (`/settings`)
- **Auth:** Card trung tâm Monochrome gọn gàng giống Planx: nút `Continue with Google` (ẩn khi backend báo `google_oauth_enabled=false`), đường phân cách `or`, form Email/Username + Password, liên kết chuyển Sign in / Create account.
- **Settings:** 3 tab ngang dạng pill:
  1. `MCP Access Tokens`: Banner đen nổi bật hiển thị token mới sinh (copy 1 lần + JSON config mẫu `mcpServers`), form `Generate MCP Bearer Token` (Tên token, Acting Identity: bản thân hoặc AI Agent Bot, Scope `mcp:read` / `mcp:write`, Project Scope `All` / `Selected`, Expiry), danh sách Active Tokens có `Last used` và nút `Revoke`.
  2. `AI Agent Bots`: Tạo/sửa/vô hiệu hóa Bot (`@handle`, tên, mô tả, màu huy hiệu), xem danh sách Project Bot đang được gắn.
  3. `Profile & Security`: Cập nhật tên, avatar, đổi mật khẩu, mặc định ngôn ngữ/theme.
- **Project Share / Members Modal:** Thêm thành viên bằng username/email + chọn vai trò (`editor` / `viewer`), gắn AI Agent Bot (`agent`), danh sách thành viên hiện tại có đổi quyền / gỡ.

### 3.4. Màn Project — Bố cục 2 Tầng Sidebar
- **Left Navigation Rail/Sidebar cấp 1 (`200px`, thu gọn được thành icon rail `56px`):**
  - Tên Project + badge màu + nút `Share / Members`.
  - 4 Tab chính:
    1. `Tổng quan` (`Overview`)
    2. `Lưu trữ` (`Storage`)
    3. `Bài viết` (`Articles`)
    4. `Board` (`Visual Board`)
  - Khối tóm tắt nhanh ở đáy: số lượng `Sources`, `Articles`, `Boards` và trạng thái `AI Agent active`.
- **Left Folder Sidebar cấp 2 (`240px`, xuất hiện ở 3 tab `Lưu trữ`, `Bài viết`, `Board`, có nút thu gọn):**
  - Nút `+ New folder` và tìm nhanh thư mục.
  - Mục đặc biệt trên cùng: `All items` (tất cả), `Pinned`, `Unfiled`.
  - Cây thư mục đa cấp (expand/collapse, icon thư mục có màu chọn được, bộ đếm item, kéo thả đổi thư mục cha, menu `...`: Rename, Change color, New subfolder, Delete).
  - Riêng ở tab **Bài viết** & **Board**: ngay dưới cây thư mục hoặc bung trực tiếp dưới mỗi thư mục sẽ hiển thị danh sách bài viết / Board tương ứng (bấm chọn mở tức thì bên vùng phải).

### 3.5. Tab Tổng quan (`Overview`)
- **Header:** Tên Project, mô tả (inline edit cho `owner`/`editor`), nút `Share`, `Project Settings`, hành động nhanh (`+ Add Source`, `+ New Article`, `+ New Board`).
- **4 Thẻ thống kê (KPI Cards):** `Storage Sources`, `Articles`, `Visual Boards`, `Knowledge Links`.
- **Lưới 2 cột chính:**
  - **Trái:** `Mini Knowledge Graph` tương tác toàn Project (nút mở rộng sang Global Graph) + khối `Pinned & Recent Items`.
  - **Phải:** `Members & AI Agent Bots` + `Recent Activity Feed` (phân biệt rõ avatar User vs badge đen `AI Agent · MCP`).

### 3.6. Tab Hệ thống Lưu trữ (`Storage`)
- **Top Toolbar:** Thanh tìm kiếm nguồn, bộ lọc (`Source type`: URL/File/Snippet, `Tag màu`, `Crawl status`: `Link Only` / `Ready` / `Crawling` / `Failed`), sắp xếp (`Uploaded time` / `Source time` / `Title`), chuyển 3 chế độ xem (`List` | `Kanban` | `Grid`), nút `+ Add Source` (mở modal gồm 3 tab: `Web URL`, `Upload File`, `Manual Snippet`).
- **Add Source Modal -> Tab `Web URL` (Optional Crawl & Crawl Level Settings):**
  - Có nút bật/tắt tùy chọn **`Crawl this URL` (`OFF` / `ON`)**:
    - **Khi `OFF` (Chỉ lưu đường link):** Chỉ lưu URL + tiêu đề + `source_published_at` (tùy chọn) + thư mục/cột Kanban/màu (`crawl_status = none`), nút xác nhận là **`Save Link Only`** — không gọi mạng/crawl.
    - **Khi `ON` (Bật Crawl dữ liệu):** Mở phần **Crawl Level & Artifacts Settings**:
      - Chọn **Mức độ crawl (`level`)**: `Page Only` (chỉ nội dung Markdown trang hiện tại) | `Page + Files & Links` (nội dung + tải lưu file/PDF/ảnh & trích xuất đường link theo nguồn) | `Deep Subpages` (crawl sâu trang con cùng domain theo `Max Depth: 1–3` & `Max Pages`).
      - Tùy chọn chi tiết: `Save files (PDF, docs, images)`, `Save extracted links`, `Same domain only`, và `Use JS fallback crawler` (khi bật trong `.env`).
      - Nút xác nhận là **`Add & Crawl Source`**.
- **Chế độ List:** Bảng rõ ràng hiển thị: Icon loại nguồn + chấm màu, Tiêu đề & domain/file name (kèm tóm tắt tài nguyên crawl nếu có như `3 files · 12 links`), Tags màu, trạng thái Kanban (badge màu), trạng thái Crawl (`Link Only` / `Ready` / `Crawling...` / `Failed` + nút Crawl/Re-crawl), **Thời gian nguồn (`Source date`)**, **Thời gian upload (`Uploaded`)**, nút nhanh `Copy Citation`.
- **Chế độ Kanban:** Các cột trạng thái có màu header (`Inbox`, `Reading`, `Processed`, `Archived` + nút `+ Add column` & đổi tên/màu cột). Card hiển thị tiêu đề, domain/loại file, tag màu, 2 mốc thời gian ngắn gọn, badge `Link Only` hoặc trạng thái crawl & số file/link đính kèm, kéo thả đổi cột mượt mà.
- **Chế độ Grid:** Lưới 3 cột thẻ trực quan có cover/icon loại nguồn, tóm tắt 2 dòng, tags màu và 2 mốc thời gian.
- **Source Detail & Reader Drawer (mở bên phải khi click nguồn):**
  - Hiển thị đầy đủ metadata (URL gốc, tác giả, `source_published_at`, `uploaded_at`, trạng thái `Link Only` hoặc `Ready (level)` + nút `Configure & Crawl` / `Re-crawl`).
  - Đối với nguồn URL đã crawl thành công, hiển thị **3 sub-tab trực quan** gắn theo nguồn crawl gốc:
    1. **`Content`**: Nội dung Markdown sạch đã trích xuất (bôi đen đoạn bất kỳ -> nút `Copy as Footnote [^]`).
    2. **`Files (N)`**: Danh sách file, PDF, tài liệu, ảnh đã tự động lưu từ nguồn crawl về Docker Volume (xem dung lượng, tải xuống hoặc trích dẫn).
    3. **`Links (M)`**: Danh sách đường link và trang con trích xuất từ URL gốc (`Internal` / `External` / `Crawled Subpage`), cho phép mở nhanh hoặc bấm `Save as Source` để tách thành nguồn riêng.
  - Phần đáy hiển thị danh sách `Cited by Articles`.

### 3.7. Tab Hệ thống Bài viết (`Articles`)
- **Article Header:** Breadcrumb thư mục, Tiêu đề bài viết (editable), chọn màu & tags bài viết, nút chuyển chế độ vùng chính (`Split` | `Editor` | `Preview`), nút `History` (xem & restore Revisions), nút bật/tắt **Right Panel** (`Graph` | `Links & Footnotes` | `Sources`).
- **Thành phần 1 — Markdown Editor:**
  - Thanh công cụ phía trên: `H1–H3`, `B`, `I`, `S`, `Code`, `List`, `Checklist`, `Quote`, `Callout màu`, `Table`, `Upload/Insert Image` (hỗ trợ paste/drag-drop ảnh hiển thị trực tiếp), `Insert [[Link]]`, `Cite from Storage [^]`.
  - Gõ `[[` bật popover Autocomplete chia tab `This Project` / `My Projects` / `Shared`, có icon phân biệt `Article` vs `Storage Source` và chấm màu.
  - Trạng thái lưu (`Saved` / `Saving...` / `Updated by AI Agent`).
- **Thành phần 2 — Live Preview (tự động tạo & đồng bộ real-time):**
  - Render đầy đủ Markdown, ảnh, syntax code, Mermaid, Callout màu.
  - Wiki-links hiển thị dạng inline chip có màu: click để điều hướng, hover xem trích đoạn; link lỗi/không có quyền hiển thị rõ badge `Broken` (đỏ) hoặc `Restricted` (khóa xám).
  - Khu vực **Footnotes** tự động ở cuối trang có số tham chiếu nhảy qua lại và nút mở nhanh nguồn trong Storage.
- **Thành phần 3 — Right Panel (Collapsible `340px`, mặc định mở tab `Graph`):**
  - **Tab `Graph` (Obsidian-style):** Canvas đồ thị tương tác tự động cập nhật ngay khi soạn bài; công tắc `Local (1–3 hops)` / `Global Project`, toggle `Show Sources`, toggle `Show Cross-Project`, chú thích màu, zoom/fit, bấm vào node mở bài viết hoặc nguồn tương ứng.
  - **Tab `Links & Footnotes`:** Danh sách `Outgoing links`, `Backlinks` (ai đang trỏ tới bài này), và `Footnotes`.
  - **Tab `Sources` (Quick Source Picker):** Tìm nhanh tài liệu trong Hệ thống Lưu trữ mà không cần rời tab Bài viết; bấm `Insert Citation` để chèn trích dẫn + footnote `[^N]` trực tiếp vào vị trí con trỏ Editor!

### 3.8. Tab Hệ thống Board Trực quan (`Visual Knowledge Board`)
- **Canvas Toolbar phía trên (giống Planx Whiteboard):**
  - Chế độ chuột: `Select` | `Pan`.
  - Nút thêm phần tử: `+ Article` (modal chọn nhiều bài viết từ Project hiện tại & Project được chia sẻ), `+ Source` (chọn nguồn từ Storage), `+ Sticky Note`, `+ Group Frame`.
  - Công cụ bố cục: `Auto-layout`, bộ lọc `Show/Hide Auto-Edges`, thanh Zoom (`- 100% +`, `Fit view`).
- **Các loại Node trên Canvas:**
  - **Article Node:** Viền/header theo màu tùy chọn, badge `Article` (hoặc tên Project nếu cross-project), tiêu đề, tóm tắt 2 dòng, số lượng link/footnote, nút nhanh mở bài viết & nút gỡ khỏi Board.
  - **Storage Source Node:** Viền nét tinh tế + badge loại nguồn (`URL`/`PDF`/`Snippet`), tiêu đề, `source_published_at`, màu tùy chọn.
  - **Sticky Note:** Nền pastel theo màu chọn (vàng amber mặc định như Planx hoặc 12 màu preset), hỗ trợ Markdown + ảnh.
  - **Group Frame:** Khung gom nhóm có tiêu đề, màu viền/nền mờ, kéo di chuyển cùng các node con.
- **Liên kết (Edges):**
  - **Auto-Edge:** Nét liền thanh mảnh, tự động xuất hiện khi 2 Article liên kết nhau hoặc Article trích dẫn Source; hiển thị nhãn `Auto` hoặc nhãn tùy biến nếu người dùng thêm note.
  - **Manual-Edge:** Nét đứt (hoặc chọn `solid`/`dashed`/`dotted` + màu + mũi tên), pill nhãn ngắn nổi ở giữa cạnh (giống Planx Whiteboard).
- **Right Inspector Panel (mở khi click Node hoặc Edge):**
  - Khi chọn **Edge**: Chọn màu, kiểu nét, mũi tên, nhập **Nhãn ngắn trên cạnh**, trình soạn thảo **Edge Note (Markdown)**, nút `Hide Auto-Edge` (với Auto-Edge) hoặc `Delete Edge` (với Manual-Edge).
  - Khi chọn **Node**: Đổi màu, xem tóm tắt, nhảy tới bài viết/nguồn gốc, nút `Remove from Board` (có chú thích rõ không xóa bản gốc).

---

## 4. Ma trận Trạng thái Hiển thị (UI States — Bắt buộc đủ mọi màn hình)

| Trạng thái | Quy chuẩn hiển thị |
|---|---|
| **`Loading`** | Skeleton monochrome mềm (`animate-pulse`, tôn trọng `prefers-reduced-motion`) khớp đúng bố cục thật (cards, table rows, folder tree, editor split, canvas placeholder). |
| **`Empty`** | Khung minh họa tối giản nét mảnh + tiêu đề rõ ràng + nút CTA hành động chính (VD: "Chưa có nguồn lưu trữ nào -> Thêm URL hoặc Upload file", "Board chưa có node -> Chọn bài viết để thêm"). |
| **`Error`** | Inline alert hoặc Error boundary thân thiện (mã lỗi gọn, thông báo dễ hiểu, không lộ stack trace) kèm nút `Thử lại (Retry)`. |
| **`Crawl Failed`** | Badge đỏ trên nguồn lưu trữ + hiển thị lý do ngắn gọn + nút `Re-crawl` hoặc `Nhập nội dung thủ công`. |
| **`Broken / Restricted Ref`** | Chip cảnh báo đỏ (`Broken: đã xóa`) hoặc xám có biểu tượng khóa (`Restricted: không có quyền truy cập`) trong cả Preview, Graph và Board Node. |
| **`SSE Reconnecting`** | Chấm trạng thái trên Top Bar đổi sang màu hổ phách `Reconnecting...` và tự phục hồi đồng bộ khi có mạng lại. |
