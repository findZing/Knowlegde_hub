"""Visual Knowledge Board, node, and edge ORM models."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONBType


def _utcnow() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(UTC)


class Board(Base):
    """Visual knowledge board canvas organizing selective articles, sources, notes, and edges."""

    __tablename__ = "boards"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    folder_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("folders.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    color: Mapped[str | None] = mapped_column(String(16), nullable=True)
    viewport_json: Mapped[dict[str, Any]] = mapped_column(
        JSONBType, nullable=False, default=lambda: {"x": 0.0, "y": 0.0, "zoom": 1.0}
    )
    is_pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_by_bot_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_bots.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    nodes: Mapped[list["BoardNode"]] = relationship(
        back_populates="board", cascade="all, delete-orphan"
    )
    edges: Mapped[list["BoardEdge"]] = relationship(
        back_populates="board", cascade="all, delete-orphan"
    )

    __table_args__ = (Index("ix_boards_project_folder", "project_id", "folder_id", "sort_order"),)


class BoardNode(Base):
    """Node placed on a Visual Board (`article`, `source`, `sticky_note`, or `group`)."""

    __tablename__ = "board_nodes"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    board_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("boards.id", ondelete="CASCADE"), nullable=False
    )
    node_type: Mapped[str] = mapped_column(String(16), nullable=False)
    article_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("articles.id", ondelete="SET NULL"), nullable=True
    )
    source_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("storage_sources.id", ondelete="SET NULL"), nullable=True
    )
    raw_ref_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    parent_group_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("board_nodes.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    content_markdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    color: Mapped[str | None] = mapped_column(String(16), nullable=True)
    pos_x: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    pos_y: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    width: Mapped[float | None] = mapped_column(Float, nullable=True)
    height: Mapped[float | None] = mapped_column(Float, nullable=True)
    z_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    style_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    board: Mapped["Board"] = relationship(back_populates="nodes")

    __table_args__ = (
        CheckConstraint(
            "node_type IN ('article', 'source', 'sticky_note', 'group')",
            name="ck_board_nodes_type",
        ),
        Index("ix_board_nodes_board_id", "board_id"),
    )


class BoardEdge(Base):
    """Board-scoped manual edge or annotation/visibility override on an auto-edge."""

    __tablename__ = "board_edges"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    board_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("boards.id", ondelete="CASCADE"), nullable=False
    )
    source_node_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("board_nodes.id", ondelete="CASCADE"), nullable=False
    )
    target_node_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("board_nodes.id", ondelete="CASCADE"), nullable=False
    )
    edge_kind: Mapped[str] = mapped_column(String(16), nullable=False, default="manual")
    label: Mapped[str | None] = mapped_column(String(160), nullable=True)
    note_markdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    color: Mapped[str | None] = mapped_column(String(16), nullable=True)
    line_style: Mapped[str] = mapped_column(String(16), nullable=False, default="dashed")
    arrow_type: Mapped[str] = mapped_column(String(16), nullable=False, default="end")
    is_hidden: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_by_bot_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_bots.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    board: Mapped["Board"] = relationship(back_populates="edges")

    __table_args__ = (
        CheckConstraint(
            "edge_kind IN ('manual', 'auto_override')",
            name="ck_board_edges_kind",
        ),
        CheckConstraint(
            "line_style IN ('solid', 'dashed', 'dotted')",
            name="ck_board_edges_line_style",
        ),
        CheckConstraint(
            "arrow_type IN ('end', 'both', 'none')",
            name="ck_board_edges_arrow_type",
        ),
        Index("ix_board_edges_board_id", "board_id"),
    )
