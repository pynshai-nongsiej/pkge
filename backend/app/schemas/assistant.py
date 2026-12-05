from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None


class Citation(BaseModel):
    index: int
    kind: str
    id: str
    title: str
    snippet: str = ""


class Evidence(BaseModel):
    source_id: str
    title: str
    kind: str
    text: str
    score: float = 0.0
    document_id: str | None = None
    note_id: str | None = None


class GraphFact(BaseModel):
    source: str
    relationship: str
    target: str
    confidence: float
    evidence: str = ""


class ChatResponse(BaseModel):
    conversation_id: str
    message_id: str
    answer: str
    mode: str
    grounded: bool
    interpretation: str | None = None
    citations: list[Citation] = []
    evidence: list[Evidence] = []
    graph_facts: list[GraphFact] = []
    created_at: datetime


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    mode: str
    citations: list[Citation] = []
    evidence: list[Evidence] = []
    created_at: datetime


class ConversationOut(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class ConversationDetail(ConversationOut):
    messages: list[MessageOut] = []
