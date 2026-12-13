"""Storage subsystem ORM models: Kanban columns, sources, crawled files, and links."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, EmbeddingVectorType, JSONBType, TSVectorType

if TYPE_CHECKING:
    from app.models.project import Tag


def _utcnow() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(UTC)


class StorageKanbanColumn(Base):
    """Customizable workflow column for Storage Kanban view."""

    __tablename__ = "storage_kanban_columns"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), nullable=False)
    color: Mapped[str] = mapped_column(String(16), nullable=False, default="neutral")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    __table_args__ = (Index("ix_storage_kanban_columns_project_order", "project_id", "sort_order"),)


class StorageSource(Base):
    """Stored information source (Web URL, uploaded file, or manual snippet)."""

    __tablename__ = "storage_sources"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    folder_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("folders.id", ondelete="SET NULL"), nullable=True
    )
    kanban_column_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("storage_kanban_columns.id", ondelete="SET NULL"),
        nullable=True,
    )
    parent_source_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("storage_sources.id", ondelete="CASCADE"), nullable=True
    )
    source_type: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    author: Mapped[str | None] = mapped_column(String(200), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_markdown: Mapped[str] = mapped_column(Text, nullable=False, default="")
    color: Mapped[str | None] = mapped_column(String(16), nullable=True)
    favicon_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    cover_image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    crawl_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    crawl_config: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    crawl_status: Mapped[str] = mapped_column(String(16), nullable=False, default="none")
    crawl_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    crawl_provider: Mapped[str | None] = mapped_column(String(32), nullable=True)
    crawled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    file_storage_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    file_mime_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    is_pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    search_vector: Mapped[str | None] = mapped_column(TSVectorType, nullable=True)
    embedding: Mapped[Any | None] = mapped_column(EmbeddingVectorType, nullable=True)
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

    tags: Mapped[list["Tag"]] = relationship(secondary="storage_source_tags", lazy="selectin")
    crawled_files: Mapped[list["StorageSourceFile"]] = relationship(
        back_populates="source", cascade="all, delete-orphan"
    )
    extracted_links: Mapped[list["StorageSourceLink"]] = relationship(
        back_populates="source",
        foreign_keys="StorageSourceLink.source_id",
        cascade="all, delete-orphan",
    )
    child_sources: Mapped[list["StorageSource"]] = relationship(
        back_populates="parent_source",
        cascade="all, delete-orphan",
    )
    parent_source: Mapped["StorageSource | None"] = relationship(
        back_populates="child_sources",
        remote_side=[id],
    )

    __table_args__ = (
        CheckConstraint(
            "source_type IN ('url', 'file', 'snippet')",
            name="ck_storage_sources_type",
        ),
        CheckConstraint(
            "crawl_status IN ('none', 'pending', 'crawling', 'ready', 'failed')",
            name="ck_storage_sources_crawl_status",
        ),
        Index("ix_storage_sources_project_column", "project_id", "kanban_column_id", "sort_order"),
        Index("ix_storage_sources_parent_source", "parent_source_id"),
        Index("ix_storage_sources_source_published", "project_id", "source_published_at"),
        Index("ix_storage_sources_uploaded_at", "project_id", "uploaded_at"),
    )


class StorageSourceFile(Base):
    """File or document downloaded and saved under a crawled URL source."""

    __tablename__ = "storage_source_files"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("storage_sources.id", ondelete="CASCADE"), nullable=False
    )
    original_url: Mapped[str] = mapped_column(Text, nullable=False)
    file_storage_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    source: Mapped["StorageSource"] = relationship(back_populates="crawled_files")

    __table_args__ = (Index("ix_storage_source_files_source_created", "source_id", "created_at"),)


class StorageSourceLink(Base):
    """Hyperlink extracted from a crawled URL source."""

    __tablename__ = "storage_source_links"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("storage_sources.id", ondelete="CASCADE"), nullable=False
    )
    url: Mapped[str] = mapped_column(Text, nullable=False)
    anchor_text: Mapped[str | None] = mapped_column(String(300), nullable=True)
    link_type: Mapped[str] = mapped_column(String(16), nullable=False, default="internal")
    depth: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    child_source_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("storage_sources.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    source: Mapped["StorageSource"] = relationship(
        back_populates="extracted_links",
        foreign_keys=[source_id],
    )

    __table_args__ = (
        CheckConstraint(
            "link_type IN ('internal', 'external', 'asset')",
            name="ck_storage_source_links_type",
        ),
        Index("ix_storage_source_links_source_type", "source_id", "link_type"),
    )


class StorageSourceTag(Base):
    """Association table between storage sources and project tags."""

    __tablename__ = "storage_source_tags"

    source_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("storage_sources.id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True
    )
