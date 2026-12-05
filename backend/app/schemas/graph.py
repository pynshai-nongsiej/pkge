from __future__ import annotations

from pydantic import BaseModel, Field


class GraphNode(BaseModel):
    id: str
    name: str
    type: str
    description: str | None = None
    confidence: float = 0.7
    mention_count: int = 0


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    type: str
    confidence: float
    evidence: str = ""
    document_id: str | None = None
    note_id: str | None = None
    status: str = "accepted"
    origin: str = "extracted"


class GraphStats(BaseModel):
    total_nodes: int = 0
    total_edges: int = 0
    returned_nodes: int = 0
    returned_edges: int = 0
    truncated: bool = False
    types: dict[str, int] = {}
    relationship_types: dict[str, int] = {}


class GraphResponse(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    stats: GraphStats


class GraphPath(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    length: int


class GraphNeighborsResponse(GraphResponse):
    center: GraphNode


class GraphSearchQuery(BaseModel):
    q: str | None = None
    types: list[str] = []
    relationship_types: list[str] = []
    limit: int = Field(default=150, ge=1, le=500)
    center: str | None = None
    depth: int = Field(default=1, ge=1, le=3)


class EdgeDetail(BaseModel):
    edge: GraphEdge
    source: GraphNode
    target: GraphNode
    document_title: str | None = None
    note_title: str | None = None


class GraphNodeDetail(BaseModel):
    node: GraphNode
    incoming: list[GraphEdge] = []
    outgoing: list[GraphEdge] = []
    documents: list[dict] = []
    notes: list[dict] = []
    degree: int = 0
