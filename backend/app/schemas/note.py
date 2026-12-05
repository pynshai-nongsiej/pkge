from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMModel


class NoteCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    content_md: str = Field(default="", max_length=1_000_000)
    category: str | None = Field(default=None, max_length=120)
    tags: list[str] = []
    pinned: bool = False

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, value: list[str]) -> list[str]:
        cleaned = []
        for tag in value:
            name = tag.strip().lower()[:80]
            if name and name not in cleaned:
                cleaned.append(name)
        return cleaned[:20]


class NoteUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=500)
    content_md: str | None = Field(default=None, max_length=1_000_000)
    category: str | None = Field(default=None, max_length=120)
    tags: list[str] | None = None
    pinned: bool | None = None


class NoteLinkOut(BaseModel):
    id: str
    target_note_id: str | None = None
    target_title: str


class BacklinkOut(BaseModel):
    note_id: str
    title: str
    snippet: str


class NoteOut(ORMModel):
    id: str
    title: str
    content_md: str
    content_text: str
    category: str | None = None
    pinned: bool
    tags: list[str] = []
    links: list[NoteLinkOut] = []
    backlinks: list[BacklinkOut] = []
    created_at: datetime
    updated_at: datetime


class NoteSummary(ORMModel):
    id: str
    title: str
    category: str | None = None
    pinned: bool
    tags: list[str] = []
    excerpt: str = ""
    created_at: datetime
    updated_at: datetime


class RevisionOut(ORMModel):
    id: str
    note_id: str
    title: str
    content_md: str
    created_at: datetime
