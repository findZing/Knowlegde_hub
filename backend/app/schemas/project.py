"""Project, member, tag, activity, and overview schemas."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ActorSummary


class ProjectCreateRequest(BaseModel):
    """Payload to create a new Project."""

    name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    color: str = "neutral"
    icon: str | None = Field(default=None, max_length=48)


class ProjectUpdateRequest(BaseModel):
    """Payload to update project metadata or personal star state."""

    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    color: str | None = None
    icon: str | None = Field(default=None, max_length=48)
    is_archived: bool | None = None
    is_starred: bool | None = None


class ProjectCounts(BaseModel):
    """Entity counts inside a project."""

    sources_count: int = 0
    articles_count: int = 0
    boards_count: int = 0
    links_count: int = 0
    members_count: int = 0


class ProjectResponse(BaseModel):
    """Project summary and current caller membership state."""

    id: UUID
    owner_id: UUID
    name: str
    slug: str
    description: str | None = None
    color: str
    icon: str | None = None
    is_archived: bool
    role: str
    is_starred: bool = False
    last_opened_at: datetime | None = None
    counts: ProjectCounts = Field(default_factory=ProjectCounts)
    created_at: datetime
    updated_at: datetime


class ProjectMemberAddRequest(BaseModel):
    """Payload to invite a user or attach an AI Agent Bot to a project."""

    username_or_email: str | None = Field(default=None, max_length=255)
    bot_id: UUID | None = None
    role: Literal["editor", "viewer", "agent"] = "editor"


class ProjectMemberUpdateRequest(BaseModel):
    """Payload to change a human member's role."""

    role: Literal["editor", "viewer"]


class ProjectMemberResponse(BaseModel):
    """Project member or attached AI Agent Bot details."""

    id: UUID
    project_id: UUID
    member_type: Literal["user", "agent"]
    user_id: UUID | None = None
    bot_id: UUID | None = None
    role: str
    username_or_handle: str
    display_name: str
    email: str | None = None
    color: str | None = None
    created_at: datetime


class TagCreateRequest(BaseModel):
    """Payload to create a colored project tag."""

    name: str = Field(min_length=1, max_length=64)
    color: str = "neutral"


class TagUpdateRequest(BaseModel):
    """Payload to update a project tag."""

    name: str | None = Field(default=None, min_length=1, max_length=64)
    color: str | None = None


class TagResponse(BaseModel):
    """Project tag details."""

    id: UUID
    project_id: UUID
    name: str
    color: str
    created_at: datetime


class ActivityLogResponse(BaseModel):
    """Recorded project activity entry attributed to a User or AI Agent."""

    id: UUID
    project_id: UUID
    actor: ActorSummary
    action: str
    entity_type: str
    entity_id: UUID
    entity_title: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class OverviewItemSummary(BaseModel):
    """Compact pinned or recently updated item shown on the Overview tab."""

    entity_type: Literal["source", "article", "board"]
    id: UUID
    title: str
    color: str | None = None
    subtitle: str | None = None
    updated_at: datetime


class GraphNodeDTO(BaseModel):
    """Node entry in Local, Global, or Overview Knowledge Graph."""

    id: UUID
    node_type: Literal["article", "source"]
    project_id: UUID
    title: str
    color: str | None = None
    is_cross_project: bool = False
    status: Literal["valid", "broken", "restricted"] = "valid"
    degree: int = 0


class GraphEdgeDTO(BaseModel):
    """Directed edge in Local, Global, or Overview Knowledge Graph."""

    id: UUID
    source_id: UUID
    target_id: UUID
    target_type: Literal["article", "source"]
    link_kind: Literal["wikilink", "footnote"]


class GraphPayloadResponse(BaseModel):
    """Knowledge Graph nodes and edges payload."""

    nodes: list[GraphNodeDTO] = Field(default_factory=list)
    edges: list[GraphEdgeDTO] = Field(default_factory=list)


class ProjectOverviewResponse(BaseModel):
    """Aggregated payload for the Project Overview tab."""

    project: ProjectResponse
    counts: ProjectCounts
    members: list[ProjectMemberResponse]
    pinned_items: list[OverviewItemSummary]
    recent_items: list[OverviewItemSummary]
    recent_activities: list[ActivityLogResponse]
    mini_graph: GraphPayloadResponse
