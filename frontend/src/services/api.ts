/**
 * Domain-grouped REST API service wrappers matching Knowledge Hub backend `/api/v1/*`.
 */

import { apiRequest } from "@/lib/api-client";
import type {
  AgentBot,
  ArticleDetail,
  ArticleRevision,
  ArticleRevisionDetail,
  ArticleSummary,
  AuthSessionResponse,
  BoardDetail,
  BoardEdgeItem,
  BoardSummary,
  CitationResponse,
  CrawlConfig,
  FolderModule,
  FolderNode,
  GraphPayload,
  HealthResponse,
  KanbanColumn,
  MCPToken,
  MCPTokenCreated,
  MediaAsset,
  PaginatedResponse,
  Project,
  ProjectMember,
  ProjectOverview,
  SearchResponse,
  StorageSourceDetail,
  StorageSourceSummary,
  TagResponse,
  UserProfile,
} from "@/types/api";

export const healthApi = {
  get: () => apiRequest<HealthResponse>("/health", { auth: false }),
};

export const authApi = {
  register: (payload: {
    email: string;
    username: string;
    display_name: string;
    password: string;
    locale?: "en" | "vi";
    theme?: "light" | "dark";
  }) =>
    apiRequest<AuthSessionResponse>("/auth/register", {
      method: "POST",
      body: payload,
      auth: false,
    }),

  login: (payload: { username_or_email: string; password: string }) =>
    apiRequest<AuthSessionResponse>("/auth/login", {
      method: "POST",
      body: payload,
      auth: false,
    }),

  logout: (refreshToken: string) =>
    apiRequest<void>("/auth/logout", {
      method: "POST",
      body: { refresh_token: refreshToken },
    }),

  getMe: () => apiRequest<UserProfile>("/users/me"),

  updateMe: (payload: {
    display_name?: string;
    avatar_url?: string | null;
    locale?: "en" | "vi";
    theme?: "light" | "dark";
    current_password?: string;
    new_password?: string;
  }) => apiRequest<UserProfile>("/users/me", { method: "PATCH", body: payload }),

  listBots: () => apiRequest<AgentBot[]>("/agent-bots"),

  createBot: (payload: {
    handle: string;
    display_name: string;
    description?: string;
    color?: string;
  }) => apiRequest<AgentBot>("/agent-bots", { method: "POST", body: payload }),

  updateBot: (
    botId: string,
    payload: {
      display_name?: string;
      description?: string;
      color?: string;
      is_active?: boolean;
    },
  ) => apiRequest<AgentBot>(`/agent-bots/${botId}`, { method: "PATCH", body: payload }),

  deleteBot: (botId: string) =>
    apiRequest<void>(`/agent-bots/${botId}`, { method: "DELETE" }),

  listMcpTokens: () => apiRequest<MCPToken[]>("/mcp-tokens"),

  createMcpToken: (payload: {
    name: string;
    acting_bot_id?: string | null;
    acting_self?: boolean;
    scopes: ("mcp:read" | "mcp:write")[];
    project_scope_mode: "all" | "selected";
    project_ids?: string[];
    expires_in_days?: number | null;
  }) => apiRequest<MCPTokenCreated>("/mcp-tokens", { method: "POST", body: payload }),

  revokeMcpToken: (tokenId: string) =>
    apiRequest<void>(`/mcp-tokens/${tokenId}`, { method: "DELETE" }),
};

export const projectsApi = {
  list: (params?: {
    filter?: "all" | "owned" | "shared" | "starred" | "archived";
    q?: string;
    sort?: "last_opened" | "updated" | "name";
  }) => apiRequest<Project[]>("/projects", { params }),

  create: (payload: {
    name: string;
    description?: string;
    color?: string;
    icon?: string;
  }) => apiRequest<Project>("/projects", { method: "POST", body: payload }),

  get: (projectId: string) => apiRequest<Project>(`/projects/${projectId}`),

  update: (
    projectId: string,
    payload: {
      name?: string;
      description?: string;
      color?: string;
      icon?: string;
      is_archived?: boolean;
      is_starred?: boolean;
    },
  ) => apiRequest<Project>(`/projects/${projectId}`, { method: "PATCH", body: payload }),

  delete: (projectId: string) =>
    apiRequest<void>(`/projects/${projectId}`, { method: "DELETE" }),

  overview: (projectId: string) =>
    apiRequest<ProjectOverview>(`/projects/${projectId}/overview`),

  listMembers: (projectId: string) =>
    apiRequest<ProjectMember[]>(`/projects/${projectId}/members`),

  addMember: (
    projectId: string,
    payload: { username_or_email?: string; bot_id?: string; role: "editor" | "viewer" | "agent" },
  ) =>
    apiRequest<ProjectMember>(`/projects/${projectId}/members`, {
      method: "POST",
      body: payload,
    }),

  updateMemberRole: (projectId: string, memberId: string, role: "editor" | "viewer") =>
    apiRequest<ProjectMember>(`/projects/${projectId}/members/${memberId}`, {
      method: "PATCH",
      body: { role },
    }),

  removeMember: (projectId: string, memberId: string) =>
    apiRequest<void>(`/projects/${projectId}/members/${memberId}`, { method: "DELETE" }),

  listTags: (projectId: string) =>
    apiRequest<TagResponse[]>(`/projects/${projectId}/tags`),

  createTag: (projectId: string, payload: { name: string; color: string }) =>
    apiRequest<TagResponse>(`/projects/${projectId}/tags`, { method: "POST", body: payload }),

  deleteTag: (projectId: string, tagId: string) =>
    apiRequest<void>(`/projects/${projectId}/tags/${tagId}`, { method: "DELETE" }),
};

export const searchApi = {
  search: (params: {
    q: string;
    scope?: "current_project" | "my_projects" | "shared" | "all";
    project_id?: string;
    types?: string;
    mode?: "hybrid" | "fts" | "semantic";
    limit?: number;
  }) => apiRequest<SearchResponse>("/search", { params }),
};

export const foldersApi = {
  list: (projectId: string, module: FolderModule) =>
    apiRequest<FolderNode[]>(`/projects/${projectId}/folders`, { params: { module } }),

  create: (
    projectId: string,
    payload: {
      module: FolderModule;
      parent_id?: string | null;
      name: string;
      color?: string;
    },
  ) => apiRequest<FolderNode>(`/projects/${projectId}/folders`, { method: "POST", body: payload }),

  update: (
    projectId: string,
    folderId: string,
    payload: {
      name?: string;
      parent_id?: string | null;
      move_to_root?: boolean;
      color?: string;
      sort_order?: number;
    },
  ) =>
    apiRequest<FolderNode>(`/projects/${projectId}/folders/${folderId}`, {
      method: "PATCH",
      body: payload,
    }),

  delete: (
    projectId: string,
    folderId: string,
    mode: "move_to_parent" | "cascade_items" = "move_to_parent",
  ) =>
    apiRequest<void>(`/projects/${projectId}/folders/${folderId}`, {
      method: "DELETE",
      params: { mode },
    }),
};

export const storageApi = {
  listColumns: (projectId: string) =>
    apiRequest<KanbanColumn[]>(`/projects/${projectId}/storage/columns`),

  createColumn: (projectId: string, payload: { name: string; color: string }) =>
    apiRequest<KanbanColumn>(`/projects/${projectId}/storage/columns`, {
      method: "POST",
      body: payload,
    }),

  updateColumn: (
    projectId: string,
    columnId: string,
    payload: { name?: string; color?: string; sort_order?: number },
  ) =>
    apiRequest<KanbanColumn>(`/projects/${projectId}/storage/columns/${columnId}`, {
      method: "PATCH",
      body: payload,
    }),

  deleteColumn: (projectId: string, columnId: string, fallbackColumnId?: string) =>
    apiRequest<void>(`/projects/${projectId}/storage/columns/${columnId}`, {
      method: "DELETE",
      params: fallbackColumnId ? { fallback_column_id: fallbackColumnId } : undefined,
    }),

  listSources: (
    projectId: string,
    params?: {
      folder_id?: string;
      column_id?: string;
      source_type?: string;
      crawl_status?: string;
      q?: string;
      sort?: "uploaded_at" | "source_published_at" | "title";
      order?: "asc" | "desc";
      limit?: number;
      offset?: number;
    },
  ) =>
    apiRequest<PaginatedResponse<StorageSourceSummary>>(
      `/projects/${projectId}/storage/sources`,
      { params },
    ),

  createSource: (
    projectId: string,
    payload: {
      source_type: "url" | "snippet";
      title?: string;
      url?: string;
      author?: string;
      summary?: string;
      content_markdown?: string;
      source_published_at?: string | null;
      folder_id?: string | null;
      kanban_column_id?: string | null;
      color?: string;
      tag_ids?: string[];
      enable_crawl?: boolean;
      crawl_config?: Partial<CrawlConfig>;
    },
  ) =>
    apiRequest<StorageSourceDetail>(`/projects/${projectId}/storage/sources`, {
      method: "POST",
      body: payload,
    }),

  uploadFile: (
    projectId: string,
    payload: {
      file: File;
      title?: string;
      folder_id?: string | null;
      kanban_column_id?: string | null;
      source_published_at?: string | null;
      color?: string;
    },
  ) => {
    const fd = new FormData();
    fd.append("file", payload.file);
    if (payload.title) fd.append("title", payload.title);
    if (payload.folder_id) fd.append("folder_id", payload.folder_id);
    if (payload.kanban_column_id) fd.append("kanban_column_id", payload.kanban_column_id);
    if (payload.source_published_at) fd.append("source_published_at", payload.source_published_at);
    if (payload.color) fd.append("color", payload.color);
    return apiRequest<StorageSourceDetail>(`/projects/${projectId}/storage/sources/upload`, {
      method: "POST",
      formData: fd,
    });
  },

  getSource: (projectId: string, sourceId: string) =>
    apiRequest<StorageSourceDetail>(`/projects/${projectId}/storage/sources/${sourceId}`),

  updateSource: (
    projectId: string,
    sourceId: string,
    payload: {
      title?: string;
      author?: string;
      summary?: string;
      content_markdown?: string;
      source_published_at?: string | null;
      folder_id?: string | null;
      clear_folder?: boolean;
      kanban_column_id?: string | null;
      color?: string;
      tag_ids?: string[];
      is_pinned?: boolean;
      sort_order?: number;
    },
  ) =>
    apiRequest<StorageSourceDetail>(`/projects/${projectId}/storage/sources/${sourceId}`, {
      method: "PATCH",
      body: payload,
    }),

  deleteSource: (projectId: string, sourceId: string) =>
    apiRequest<void>(`/projects/${projectId}/storage/sources/${sourceId}`, {
      method: "DELETE",
    }),

  triggerCrawl: (
    projectId: string,
    sourceId: string,
    payload: { crawl_config?: Partial<CrawlConfig>; wait_for_crawl?: boolean },
  ) =>
    apiRequest<StorageSourceDetail>(`/projects/${projectId}/storage/sources/${sourceId}/crawl`, {
      method: "POST",
      body: payload,
    }),

  promoteLink: (
    projectId: string,
    sourceId: string,
    linkId: string,
    payload: {
      folder_id?: string | null;
      kanban_column_id?: string | null;
      enable_crawl?: boolean;
      crawl_config?: Partial<CrawlConfig>;
    },
  ) =>
    apiRequest<StorageSourceDetail>(
      `/projects/${projectId}/storage/sources/${sourceId}/links/${linkId}/promote`,
      { method: "POST", body: payload },
    ),

  buildCitation: (
    projectId: string,
    sourceId: string,
    payload: { excerpt?: string; next_footnote_index?: number },
  ) =>
    apiRequest<CitationResponse>(`/projects/${projectId}/storage/sources/${sourceId}/citation`, {
      method: "POST",
      body: payload,
    }),
};

export const articlesApi = {
  list: (
    projectId: string,
    params?: {
      folder_id?: string;
      q?: string;
      pinned_only?: boolean;
      sort?: "updated_at" | "created_at" | "title";
      limit?: number;
      offset?: number;
    },
  ) =>
    apiRequest<PaginatedResponse<ArticleSummary>>(`/projects/${projectId}/articles`, { params }),

  create: (
    projectId: string,
    payload: {
      title: string;
      content_markdown?: string;
      folder_id?: string | null;
      summary?: string;
      color?: string;
      tag_ids?: string[];
    },
  ) =>
    apiRequest<ArticleDetail>(`/projects/${projectId}/articles`, {
      method: "POST",
      body: payload,
    }),

  get: (projectId: string, articleId: string) =>
    apiRequest<ArticleDetail>(`/projects/${projectId}/articles/${articleId}`),

  update: (
    projectId: string,
    articleId: string,
    payload: {
      title?: string;
      content_markdown?: string;
      folder_id?: string | null;
      clear_folder?: boolean;
      summary?: string;
      color?: string;
      is_pinned?: boolean;
      tag_ids?: string[];
      create_revision?: boolean;
      change_summary?: string;
      expected_version?: number;
    },
  ) =>
    apiRequest<ArticleDetail>(`/projects/${projectId}/articles/${articleId}`, {
      method: "PATCH",
      body: payload,
    }),

  delete: (projectId: string, articleId: string) =>
    apiRequest<void>(`/projects/${projectId}/articles/${articleId}`, { method: "DELETE" }),

  localGraph: (
    projectId: string,
    articleId: string,
    params?: { depth?: number; include_sources?: boolean; include_cross_project?: boolean },
  ) =>
    apiRequest<GraphPayload>(`/projects/${projectId}/articles/${articleId}/graph`, { params }),

  globalGraph: (
    projectId: string,
    params?: { include_sources?: boolean; include_cross_project?: boolean; folder_id?: string },
  ) => apiRequest<GraphPayload>(`/projects/${projectId}/graph`, { params }),

  listRevisions: (projectId: string, articleId: string) =>
    apiRequest<ArticleRevision[]>(`/projects/${projectId}/articles/${articleId}/revisions`),

  getRevision: (projectId: string, articleId: string, version: number) =>
    apiRequest<ArticleRevisionDetail>(
      `/projects/${projectId}/articles/${articleId}/revisions/${version}`,
    ),

  restoreRevision: (projectId: string, articleId: string, version: number) =>
    apiRequest<ArticleDetail>(
      `/projects/${projectId}/articles/${articleId}/revisions/${version}/restore`,
      { method: "POST" },
    ),

  uploadMedia: (projectId: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiRequest<MediaAsset>(`/projects/${projectId}/media`, {
      method: "POST",
      formData: fd,
    });
  },
};

export const boardsApi = {
  list: (projectId: string, params?: { folder_id?: string; q?: string }) =>
    apiRequest<BoardSummary[]>(`/projects/${projectId}/boards`, { params }),

  create: (
    projectId: string,
    payload: { name: string; folder_id?: string | null; description?: string; color?: string },
  ) =>
    apiRequest<BoardDetail>(`/projects/${projectId}/boards`, { method: "POST", body: payload }),

  get: (projectId: string, boardId: string) =>
    apiRequest<BoardDetail>(`/projects/${projectId}/boards/${boardId}`),

  update: (
    projectId: string,
    boardId: string,
    payload: {
      name?: string;
      folder_id?: string | null;
      clear_folder?: boolean;
      description?: string;
      color?: string;
      viewport_json?: Record<string, number>;
      is_pinned?: boolean;
    },
  ) =>
    apiRequest<BoardDetail>(`/projects/${projectId}/boards/${boardId}`, {
      method: "PATCH",
      body: payload,
    }),

  delete: (projectId: string, boardId: string) =>
    apiRequest<void>(`/projects/${projectId}/boards/${boardId}`, { method: "DELETE" }),

  addNodes: (
    projectId: string,
    boardId: string,
    nodes: Array<{
      node_type: "article" | "source" | "sticky_note" | "group";
      article_id?: string;
      source_id?: string;
      parent_group_id?: string | null;
      title?: string;
      content_markdown?: string;
      color?: string;
      pos_x?: number;
      pos_y?: number;
      width?: number;
      height?: number;
    }>,
  ) =>
    apiRequest<BoardDetail>(`/projects/${projectId}/boards/${boardId}/nodes`, {
      method: "POST",
      body: { nodes },
    }),

  batchUpdateNodes: (
    projectId: string,
    boardId: string,
    nodes: Array<{
      id: string;
      parent_group_id?: string | null;
      clear_parent_group?: boolean;
      title?: string;
      content_markdown?: string;
      color?: string;
      pos_x?: number;
      pos_y?: number;
      width?: number;
      height?: number;
      z_index?: number;
    }>,
  ) =>
    apiRequest<BoardDetail>(`/projects/${projectId}/boards/${boardId}/nodes/batch`, {
      method: "PATCH",
      body: { nodes },
    }),

  removeNode: (projectId: string, boardId: string, nodeId: string) =>
    apiRequest<void>(`/projects/${projectId}/boards/${boardId}/nodes/${nodeId}`, {
      method: "DELETE",
    }),

  createEdge: (
    projectId: string,
    boardId: string,
    payload: {
      source_node_id: string;
      target_node_id: string;
      label?: string;
      note_markdown?: string;
      color?: string;
      line_style?: "solid" | "dashed" | "dotted";
      arrow_type?: "end" | "both" | "none";
    },
  ) =>
    apiRequest<BoardEdgeItem>(`/projects/${projectId}/boards/${boardId}/edges`, {
      method: "POST",
      body: payload,
    }),

  updateEdge: (
    projectId: string,
    boardId: string,
    edgeId: string,
    payload: {
      edge_kind?: "manual" | "auto_override";
      source_node_id?: string;
      target_node_id?: string;
      label?: string;
      note_markdown?: string;
      color?: string;
      line_style?: "solid" | "dashed" | "dotted";
      arrow_type?: "end" | "both" | "none";
      is_hidden?: boolean;
    },
  ) =>
    apiRequest<BoardEdgeItem>(`/projects/${projectId}/boards/${boardId}/edges/${edgeId}`, {
      method: "PATCH",
      body: payload,
    }),

  deleteEdge: (projectId: string, boardId: string, edgeId: string) =>
    apiRequest<void>(`/projects/${projectId}/boards/${boardId}/edges/${edgeId}`, {
      method: "DELETE",
    }),
};
