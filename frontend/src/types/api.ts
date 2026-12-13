/**
 * TypeScript interfaces mirroring the Knowledge Hub FastAPI OpenAPI contract.
 */

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details: Record<string, unknown>;
  };
}

export interface ActorSummary {
  type: "user" | "agent";
  id: string | null;
  name: string;
  handle: string | null;
  color: string | null;
}

export interface TagSummary {
  id: string;
  name: string;
  color: string;
}

export interface TagResponse extends TagSummary {
  project_id: string;
  created_at: string;
}

export interface RuntimeLimits {
  max_upload_size_mb: number;
  allowed_upload_extensions: string[];
  allowed_media_extensions: string[];
  crawler_max_depth: number;
  crawler_max_pages: number;
  mcp_default_token_expire_days: number;
}

export interface HealthFeatures {
  google_oauth_enabled: boolean;
  semantic_search_enabled: boolean;
  crawler_fallback_provider: string;
}

export interface HealthResponse {
  status: string;
  database: string;
  mcp_endpoint: string;
  features: HealthFeatures;
  limits: RuntimeLimits;
}

export interface UserProfile {
  id: string;
  email: string;
  username: string;
  display_name: string;
  avatar_url: string | null;
  locale: "en" | "vi";
  theme: "light" | "dark";
  is_active: boolean;
  created_at: string;
}

export interface AuthSessionResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in_seconds: number;
  user: UserProfile;
}

export interface AgentBot {
  id: string;
  owner_user_id: string;
  handle: string;
  display_name: string;
  description: string | null;
  color: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface MCPToken {
  id: string;
  name: string;
  token_prefix: string;
  acting_type: "user" | "agent";
  acting_user_id: string | null;
  acting_bot_id: string | null;
  acting_name: string;
  scopes: ("mcp:read" | "mcp:write")[];
  project_scope_mode: "all" | "selected";
  project_ids: string[];
  expires_at: string | null;
  last_used_at: string | null;
  revoked_at: string | null;
  created_at: string;
}

export interface MCPTokenCreated extends MCPToken {
  raw_token: string;
  mcp_config_snippet: Record<string, unknown>;
}

export interface ProjectCounts {
  sources_count: number;
  articles_count: number;
  boards_count: number;
  links_count: number;
  members_count: number;
}

export type ProjectRole = "owner" | "editor" | "viewer" | "agent";

export interface Project {
  id: string;
  owner_id: string;
  name: string;
  slug: string;
  description: string | null;
  color: string;
  icon: string | null;
  is_archived: boolean;
  role: ProjectRole;
  is_starred: boolean;
  last_opened_at: string | null;
  counts: ProjectCounts;
  created_at: string;
  updated_at: string;
}

export interface ProjectMember {
  id: string;
  project_id: string;
  member_type: "user" | "agent";
  user_id: string | null;
  bot_id: string | null;
  role: ProjectRole;
  username_or_handle: string;
  display_name: string;
  email: string | null;
  color: string | null;
  created_at: string;
}

export interface ActivityLog {
  id: string;
  project_id: string;
  actor: ActorSummary;
  action: string;
  entity_type: string;
  entity_id: string | null;
  entity_title: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface OverviewItemSummary {
  entity_type: "source" | "article" | "board";
  id: string;
  title: string;
  color: string | null;
  subtitle: string | null;
  updated_at: string;
}

export interface GraphNodeDTO {
  id: string;
  node_type: "article" | "source";
  project_id: string | null;
  title: string;
  color: string | null;
  is_cross_project: boolean;
  status: "valid" | "broken" | "restricted";
  degree: number;
}

export interface GraphEdgeDTO {
  id: string;
  source_id: string;
  target_id: string;
  target_type: "article" | "source";
  link_kind: "wikilink" | "footnote";
}

export interface GraphPayload {
  nodes: GraphNodeDTO[];
  edges: GraphEdgeDTO[];
}

export interface ProjectOverview {
  project: Project;
  counts: ProjectCounts;
  members: ProjectMember[];
  pinned_items: OverviewItemSummary[];
  recent_items: OverviewItemSummary[];
  recent_activities: ActivityLog[];
  mini_graph: GraphPayload;
}

export type FolderModule = "storage" | "articles" | "boards";

export interface FolderNode {
  id: string;
  project_id: string;
  module: FolderModule;
  parent_id: string | null;
  name: string;
  color: string;
  icon: string | null;
  sort_order: number;
  item_count: number;
  children: FolderNode[];
  created_at: string;
  updated_at: string;
}

export interface CrawlConfig {
  level: "page_only" | "page_with_assets" | "subpages";
  save_files: boolean;
  save_links: boolean;
  max_depth: number;
  max_pages: number;
  same_domain_only: boolean;
  use_fallback: boolean;
}

export interface KanbanColumn {
  id: string;
  project_id: string;
  name: string;
  slug: string;
  color: string;
  sort_order: number;
  is_default: boolean;
  source_count: number;
  created_at: string;
  updated_at: string;
}

export interface StorageSourceFile {
  id: string;
  source_id: string;
  original_url: string;
  file_name: string;
  file_mime_type: string | null;
  file_size_bytes: number;
  has_extracted_text: boolean;
  download_url: string;
  created_at: string;
}

export interface StorageSourceLink {
  id: string;
  source_id: string;
  url: string;
  anchor_text: string | null;
  link_type: "internal" | "external" | "asset";
  depth: number;
  child_source_id: string | null;
  created_at: string;
}

export interface CitedByArticleSummary {
  article_id: string;
  title: string;
  link_kind: "wikilink" | "footnote";
  footnote_key: string | null;
}

export interface StorageSourceSummary {
  id: string;
  project_id: string;
  folder_id: string | null;
  kanban_column_id: string | null;
  parent_source_id: string | null;
  source_type: "url" | "file" | "snippet";
  title: string;
  url: string | null;
  author: string | null;
  summary: string | null;
  color: string | null;
  favicon_url: string | null;
  cover_image_url: string | null;
  source_published_at: string | null;
  uploaded_at: string;
  crawl_enabled: boolean;
  crawl_config: CrawlConfig | Record<string, unknown>;
  crawl_status: "none" | "pending" | "crawling" | "ready" | "failed";
  crawl_error: string | null;
  crawl_provider: string | null;
  crawled_at: string | null;
  file_name: string | null;
  file_mime_type: string | null;
  file_size_bytes: number | null;
  is_pinned: boolean;
  sort_order: number;
  files_count: number;
  links_count: number;
  child_sources_count: number;
  tags: TagSummary[];
  created_at: string;
  updated_at: string;
}

export interface StorageSourceDetail extends StorageSourceSummary {
  content_markdown: string;
  crawled_files: StorageSourceFile[];
  extracted_links: StorageSourceLink[];
  child_sources: StorageSourceSummary[];
  cited_by_articles: CitedByArticleSummary[];
}

export interface CitationResponse {
  footnote_key: string;
  inline_markdown: string;
  footnote_definition: string;
  combined_snippet: string;
}

export interface ResolvedLink {
  target_type: "article" | "source";
  raw_target_id: string;
  display_label: string;
  link_kind: "wikilink" | "footnote";
  footnote_key: string | null;
  status: "valid" | "broken" | "restricted";
  target_project_id: string | null;
  is_cross_project: boolean;
  resolved_title: string | null;
  resolved_color: string | null;
  resolved_summary: string | null;
}

export interface Backlink {
  source_article_id: string;
  source_project_id: string;
  title: string;
  color: string | null;
  is_cross_project: boolean;
  link_kind: "wikilink" | "footnote";
  footnote_key: string | null;
}

export interface FootnoteItem {
  key: string;
  raw_text: string;
  source_id: string | null;
  source_title: string | null;
  source_status: "valid" | "broken" | "restricted" | null;
}

export interface ArticleSummary {
  id: string;
  project_id: string;
  folder_id: string | null;
  title: string;
  summary: string | null;
  color: string | null;
  icon: string | null;
  is_pinned: boolean;
  sort_order: number;
  version: number;
  tags: TagSummary[];
  created_at: string;
  updated_at: string;
}

export interface ArticleDetail extends ArticleSummary {
  content_markdown: string;
  resolved_links: ResolvedLink[];
  backlinks: Backlink[];
  footnotes: FootnoteItem[];
  last_editor: ActorSummary | null;
}

export interface ArticleRevision {
  id: string;
  article_id: string;
  version: number;
  title: string;
  change_summary: string | null;
  actor: ActorSummary;
  created_at: string;
}

export interface ArticleRevisionDetail extends ArticleRevision {
  content_markdown: string;
}

export interface MediaAsset {
  id: string;
  project_id: string;
  file_name: string;
  mime_type: string;
  size_bytes: number;
  width: number | null;
  height: number | null;
  url: string;
  created_at: string;
}

export interface BoardSummary {
  id: string;
  project_id: string;
  folder_id: string | null;
  name: string;
  description: string | null;
  color: string | null;
  is_pinned: boolean;
  sort_order: number;
  nodes_count: number;
  created_at: string;
  updated_at: string;
}

export interface BoardNodeItem {
  id: string;
  board_id: string;
  node_type: "article" | "source" | "sticky_note" | "group";
  article_id: string | null;
  source_id: string | null;
  raw_ref_id: string | null;
  ref_status: "valid" | "broken" | "restricted" | null;
  ref_project_id: string | null;
  is_cross_project: boolean;
  parent_group_id: string | null;
  title: string | null;
  summary: string | null;
  content_markdown: string | null;
  source_type: string | null;
  source_published_at: string | null;
  links_count: number;
  color: string | null;
  pos_x: number;
  pos_y: number;
  width: number;
  height: number;
  z_index: number;
  style_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface BoardEdgeItem {
  id: string;
  persisted_edge_id: string | null;
  board_id: string;
  source_node_id: string;
  target_node_id: string;
  edge_kind: "auto" | "manual";
  link_kind: "wikilink" | "footnote" | null;
  label: string | null;
  note_markdown: string | null;
  color: string | null;
  line_style: "solid" | "dashed" | "dotted";
  arrow_type: "end" | "both" | "none";
  is_hidden: boolean;
}

export interface BoardDetail extends BoardSummary {
  viewport_json: { x: number; y: number; zoom: number } | Record<string, number>;
  nodes: BoardNodeItem[];
  auto_edges: BoardEdgeItem[];
  manual_edges: BoardEdgeItem[];
}

export interface SearchHit {
  entity_type: "project" | "source" | "article" | "board";
  id: string;
  project_id: string;
  project_name: string;
  title: string;
  snippet: string | null;
  color: string | null;
  is_cross_project: boolean;
  score: number;
  source_published_at: string | null;
  updated_at: string | null;
}

export interface SearchResponse {
  query: string;
  mode_used: string;
  items: SearchHit[];
  total: number;
}
