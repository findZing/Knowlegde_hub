"""Article, wiki-link/footnote reference, and revision history ORM models."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, EmbeddingVectorType, TSVectorType

if TYPE_CHECKING:
    from app.models.project import Tag


def _utcnow() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(UTC)


class Article(Base):
    """Synthesized knowledge article written in Markdown with links and footnotes."""

    __tablename__ = "articles"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    folder_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("folders.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    content_markdown: Mapped[str] = mapped_column(Text, nullable=False, default="")
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    color: Mapped[str | None] = mapped_column(String(16), nullable=True)
    icon: Mapped[str | None] = mapped_column(String(48), nullable=True)
    is_pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    search_vector: Mapped[str | None] = mapped_column(TSVectorType, nullable=True)
    embedding: Mapped[Any | None] = mapped_column(EmbeddingVectorType, nullable=True)
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_by_bot_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_bots.id", ondelete="SET NULL"), nullable=True
    )
    updated_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_by_bot_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_bots.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    tags: Mapped[list["Tag"]] = relationship(secondary="article_tags", lazy="selectin")
    outgoing_links: Mapped[list["ArticleLink"]] = relationship(
        back_populates="source_article",
        foreign_keys="ArticleLink.source_article_id",
        cascade="all, delete-orphan",
    )
    revisions: Mapped[list["ArticleRevision"]] = relationship(
        back_populates="article", cascade="all, delete-orphan"
    )

    __table_args__ = (Index("ix_articles_project_folder", "project_id", "folder_id", "sort_order"),)


class ArticleTag(Base):
    """Association table between articles and project tags."""

    __tablename__ = "article_tags"

    article_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("articles.id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True
    )


class ArticleLink(Base):
    """Parsed wiki-link or footnote citation linking an article to another article or source."""

    __tablename__ = "article_links"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    source_article_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("articles.id", ondelete="CASCADE"), nullable=False
    )
    source_project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    target_type: Mapped[str] = mapped_column(String(16), nullable=False)
    target_article_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("articles.id", ondelete="SET NULL"), nullable=True
    )
    target_source_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("storage_sources.id", ondelete="SET NULL"), nullable=True
    )
    target_project_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    raw_target_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    display_label: Mapped[str] = mapped_column(String(300), nullable=False)
    link_kind: Mapped[str] = mapped_column(String(16), nullable=False, default="wikilink")
    footnote_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    source_article: Mapped["Article"] = relationship(
        back_populates="outgoing_links", foreign_keys=[source_article_id]
    )

    __table_args__ = (
        CheckConstraint(
            "target_type IN ('article', 'source')", name="ck_article_links_target_type"
        ),
        CheckConstraint("link_kind IN ('wikilink', 'footnote')", name="ck_article_links_kind"),
        Index("ix_article_links_source_type", "source_article_id", "target_type"),
        Index("ix_article_links_target_article", "target_article_id"),
        Index("ix_article_links_target_source", "target_source_id"),
    )


class ArticleRevision(Base):
    """Immutable historical snapshot of an article version."""

    __tablename__ = "article_revisions"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    article_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("articles.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    content_markdown: Mapped[str] = mapped_column(Text, nullable=False)
    change_summary: Mapped[str | None] = mapped_column(String(300), nullable=True)
    actor_type: Mapped[str] = mapped_column(String(16), nullable=False)
    actor_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_bot_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_bots.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    article: Mapped["Article"] = relationship(back_populates="revisions")

    __table_args__ = (
        UniqueConstraint("article_id", "version", name="uq_article_revisions_article_version"),
        Index("ix_article_revisions_article_version", "article_id", "version"),
    )
