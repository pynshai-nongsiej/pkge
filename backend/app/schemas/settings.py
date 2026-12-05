from __future__ import annotations

from pydantic import BaseModel, Field


class PreferenceOut(BaseModel):
    theme: str = "dark"
    default_layout: str = "force"
    graph_limit: int = 150
    settings: dict = {}


class PreferenceUpdate(BaseModel):
    theme: str | None = Field(default=None, pattern="^(dark|light)$")
    default_layout: str | None = Field(default=None, pattern="^(force|radial|grid|hierarchical)$")
    graph_limit: int | None = Field(default=None, ge=25, le=500)
    settings: dict | None = None


class SystemInfo(BaseModel):
    app_name: str
    environment: str
    database: str
    graph_store: str
    embedding_provider: str
    embedding_model: str
    llm_provider: str
    llm_model: str
    spacy_available: bool
    sentence_transformers_available: bool
    background_concurrency: int
    features: dict[str, bool]
