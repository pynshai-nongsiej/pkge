from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin
from app.models.tag import note_tags


class Note(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "notes"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    content_md: Mapped[str] = mapped_column(Text, default="", nullable=False)
    content_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    category: Mapped[str | None] = mapped_column(String(120))
    pinned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    tags = relationship("Tag", secondary=note_tags, back_populates="notes")
    revisions = relationship(
        "NoteRevision", back_populates="note", cascade="all, delete-orphan",
        order_by="NoteRevision.created_at.desc()",
    )
    links = relationship(
        "NoteLink", back_populates="note", cascade="all, delete-orphan",
        foreign_keys="NoteLink.note_id",
    )


class NoteRevision(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "note_revisions"

    note_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("notes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    content_md: Mapped[str] = mapped_column(Text, nullable=False)

    note = relationship("Note", back_populates="revisions")


class NoteLink(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "note_links"

    note_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("notes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    target_note_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("notes.id", ondelete="SET NULL"), index=True
    )
    target_title: Mapped[str] = mapped_column(String(500), nullable=False)

    note = relationship("Note", back_populates="links", foreign_keys=[note_id])
