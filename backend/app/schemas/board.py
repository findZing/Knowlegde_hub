"""Visual Knowledge Board, node, edge, and edge-note schemas."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class BoardCreateRequest(BaseModel):
    """Payload to create a Visual Board in a project folder."""

    name: str = Field(min_length=1, max_length=160)
    folder_id: UUID | None = None
    description: str | None = None
    color: str | None = None


class BoardUpdateRequest(BaseModel):
    """Payload to update Visual Board metadata or saved viewport."""

    name: str | None = Field(default=None, min_length=1, max_length=160)
    folder_id: UUID | None = None
    clear_folder: bool = False
    description: str | None = None
    color: str | None = None
    viewport_json: dict[str, Any] | None = None
    is_pinned: bool | None = None
    sort_order: int | None = None


class BoardSummaryResponse(BaseModel):
    """Compact Visual Board representation."""

    id: UUID
    project_id: UUID
    folder_id: UUID | None = None
    name: str
    description: str | None = None
    color: str | None = None
    is_pinned: bool
    sort_order: int
    nodes_count: int = 0
    created_at: datetime
    updated_at: datetime


class BoardNodeCreateItem(BaseModel):
    """Single node specification when adding elements to a Board."""

    node_type: Literal["article", "source", "sticky_note", "group"]
    article_id: UUID | None = None
    source_id: UUID | None = None
    parent_group_id: UUID | None = None
    title: str | None = Field(default=None, max_length=255)
    content_markdown: str | None = None
    color: str | None = None
    pos_x: float = 0.0
    pos_y: float = 0.0
    width: float | None = None
    height: float | None = None
    z_index: int = 0
    style_json: dict[str, Any] = Field(default_factory=dict)


class BoardNodesAddRequest(BaseModel):
    """Batch request to add one or more nodes onto a Board."""

    nodes: list[BoardNodeCreateItem] = Field(min_length=1, max_length=100)


class BoardNodeBatchUpdateItem(BaseModel):
    """Position/size/style update item for an existing BoardNode."""

    id: UUID
    parent_group_id: UUID | None = None
    clear_parent_group: bool = False
    title: str | None = Field(default=None, max_length=255)
    content_markdown: str | None = None
    color: str | None = None
    pos_x: float | None = None
    pos_y: float | None = None
    width: float | None = None
    height: float | None = None
    z_index: int | None = None
    style_json: dict[str, Any] | None = None


class BoardNodesBatchUpdateRequest(BaseModel):
    """Batch update payload after dragging nodes or running auto-layout."""

    nodes: list[BoardNodeBatchUpdateItem] = Field(min_length=1, max_length=200)


class BoardNodeResponse(BaseModel):
    """Resolved node state rendered on a Visual Board canvas."""

    id: UUID
    board_id: UUID
    node_type: Literal["article", "source", "sticky_note", "group"]
    article_id: UUID | None = None
    source_id: UUID | None = None
    raw_ref_id: UUID | None = None
    ref_status: Literal["valid", "broken", "restricted"] | None = None
    ref_project_id: UUID | None = None
    is_cross_project: bool = False
    parent_group_id: UUID | None = None
    title: str | None = None
    summary: str | None = None
    content_markdown: str | None = None
    source_type: str | None = None
    source_published_at: datetime | None = None
    links_count: int = 0
    color: str | None = None
    pos_x: float
    pos_y: float
    width: float | None = None
    height: float | None = None
    z_index: int
    style_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class BoardEdgeCreateRequest(BaseModel):
    """Payload to create a manual edge (with optional label and Markdown note)."""

    source_node_id: UUID
    target_node_id: UUID
    label: str | None = Field(default=None, max_length=160)
    note_markdown: str | None = None
    color: str | None = None
    line_style: Literal["solid", "dashed", "dotted"] = "dashed"
    arrow_type: Literal["end", "both", "none"] = "end"


class BoardEdgeUpdateRequest(BaseModel):
    """Payload to update a manual edge or create/update an auto-edge override."""

    edge_kind: Literal["manual", "auto_override"] | None = None
    source_node_id: UUID | None = None
    target_node_id: UUID | None = None
    label: str | None = Field(default=None, max_length=160)
    note_markdown: str | None = None
    color: str | None = None
    line_style: Literal["solid", "dashed", "dotted"] | None = None
    arrow_type: Literal["end", "both", "none"] | None = None
    is_hidden: bool | None = None


class BoardEdgeResponse(BaseModel):
    """Unified Board edge payload covering both computed `auto` edges and `manual` edges."""

    id: str
    persisted_edge_id: UUID | None = None
    board_id: UUID
    source_node_id: UUID
    target_node_id: UUID
    edge_kind: Literal["auto", "manual"]
    link_kind: Literal["wikilink", "footnote"] | None = None
    label: str | None = None
    note_markdown: str | None = None
    color: str | None = None
    line_style: Literal["solid", "dashed", "dotted"] = "solid"
    arrow_type: Literal["end", "both", "none"] = "end"
    is_hidden: bool = False


class BoardDetailResponse(BoardSummaryResponse):
    """Complete Visual Board state with resolved nodes and computed/manual edges."""

    viewport_json: dict[str, Any]
    nodes: list[BoardNodeResponse] = Field(default_factory=list)
    auto_edges: list[BoardEdgeResponse] = Field(default_factory=list)
    manual_edges: list[BoardEdgeResponse] = Field(default_factory=list)
