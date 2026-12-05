export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface User {
  id: string;
  email: string;
  display_name: string;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_at: string;
  user: User;
}

export type DocumentStatus = "pending" | "processing" | "ready" | "failed";

export interface DocumentSummary {
  id: string;
  title: string;
  source_type: string;
  filename: string | null;
  mime_type: string | null;
  size_bytes: number;
  status: DocumentStatus;
  error: string | null;
  summary: string | null;
  source_url: string | null;
  published_at: string | null;
  created_at: string;
  updated_at: string;
  processed_at: string | null;
  metadata: Record<string, unknown>;
  entity_count: number;
  relationship_count: number;
  chunk_count: number;
}

export interface Entity {
  id: string;
  name: string;
  type: string;
  description: string | null;
  aliases: string[];
  confidence: number;
  mention_count: number;
  created_at: string;
  updated_at: string;
}

export interface Mention {
  id: string;
  document_id: string | null;
  note_id: string | null;
  evidence: string;
  confidence: number;
  created_at: string;
  source_title: string | null;
}

export interface Relationship {
  id: string;
  source_id: string;
  source_name: string;
  source_type: string;
  target_id: string;
  target_name: string;
  target_type: string;
  type: string;
  confidence: number;
  evidence: string;
  document_id: string | null;
  note_id: string | null;
  status: string;
  origin: string;
  created_at: string;
}

export interface DocumentDetail extends DocumentSummary {
  entities: Entity[];
  relationships: Relationship[];
  text_preview: string;
  note_id: string | null;
}

export interface NoteLink {
  id: string;
  target_note_id: string | null;
  target_title: string;
}

export interface Backlink {
  note_id: string;
  title: string;
  snippet: string;
}

export interface Note {
  id: string;
  title: string;
  content_md: string;
  content_text: string;
  category: string | null;
  pinned: boolean;
  tags: string[];
  links: NoteLink[];
  backlinks: Backlink[];
  created_at: string;
  updated_at: string;
}

export interface NoteSummary {
  id: string;
  title: string;
  category: string | null;
  pinned: boolean;
  tags: string[];
  excerpt: string;
  created_at: string;
  updated_at: string;
}

export interface Revision {
  id: string;
  note_id: string;
  title: string;
  content_md: string;
  created_at: string;
}

export interface GraphNode {
  id: string;
  name: string;
  type: string;
  description: string | null;
  confidence: number;
  mention_count: number;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  type: string;
  confidence: number;
  evidence: string;
  document_id: string | null;
  note_id: string | null;
  status: string;
  origin: string;
}

export interface GraphStats {
  total_nodes: number;
  total_edges: number;
  returned_nodes: number;
  returned_edges: number;
  truncated: boolean;
  types: Record<string, number>;
  relationship_types: Record<string, number>;
}

export interface GraphResponse {
  nodes: GraphNode[];
  edges: GraphEdge[];
  stats: GraphStats;
}

export interface GraphNeighborsResponse extends GraphResponse {
  center: GraphNode;
}

export interface GraphPath {
  nodes: GraphNode[];
  edges: GraphEdge[];
  length: number;
}

export interface EdgeDetail {
  edge: GraphEdge;
  source: GraphNode;
  target: GraphNode;
  document_title: string | null;
  note_title: string | null;
}

export interface GraphNodeDetail {
  node: GraphNode;
  incoming: GraphEdge[];
  outgoing: GraphEdge[];
  documents: Array<{ id: string; title: string; status?: string }>;
  notes: Array<{ id: string; title: string }>;
  degree: number;
}

export interface SearchResult {
  id: string;
  kind: "document" | "note" | "entity" | "chunk";
  title: string;
  snippet: string;
  score: number;
  document_id: string | null;
  note_id: string | null;
  entity_id: string | null;
  source_type: string | null;
  metadata: Record<string, unknown>;
}

export interface SearchResponse {
  query: string;
  mode: string;
  results: SearchResult[];
  total: number;
  took_ms: number;
  facets: Record<string, number>;
}

export interface Citation {
  index: number;
  kind: string;
  id: string;
  title: string;
  snippet: string;
}

export interface Evidence {
  source_id: string;
  title: string;
  kind: string;
  text: string;
  score: number;
  document_id: string | null;
  note_id: string | null;
}

export interface GraphFact {
  source: string;
  relationship: string;
  target: string;
  confidence: number;
  evidence: string;
}

export interface ChatResponse {
  conversation_id: string;
  message_id: string;
  answer: string;
  mode: string;
  grounded: boolean;
  interpretation: string | null;
  citations: Citation[];
  evidence: Evidence[];
  graph_facts: GraphFact[];
  created_at: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  mode: string;
  citations: Citation[];
  evidence: Evidence[];
  graph_facts?: GraphFact[];
  created_at: string;
}

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ConversationDetail extends Conversation {
  messages: ChatMessage[];
}

export interface Discovery {
  id: string;
  kind: string;
  title: string;
  description: string;
  payload: Record<string, unknown>;
  status: "new" | "accepted" | "dismissed";
  score: number;
  created_at: string;
}

export interface DiscoveryAction {
  discovery: Discovery;
  relationship_id: string | null;
  message: string;
}

export interface AnalyzeResponse {
  created: number;
  by_kind: Record<string, number>;
  took_ms: number;
}

export interface TimelineEvent {
  id: string;
  event_type: string;
  resource_type: string | null;
  resource_id: string | null;
  title: string;
  description: string;
  occurred_at: string | null;
  created_at: string;
}

export interface Dashboard {
  counts: Record<string, number>;
  recent_documents: Array<{
    id: string;
    title: string;
    status: string;
    source_type: string;
    created_at: string;
  }>;
  recent_notes: Array<{
    id: string;
    title: string;
    category: string | null;
    updated_at: string;
  }>;
  recent_activity: TimelineEvent[];
  top_entities: Array<{
    id: string;
    name: string;
    type: string;
    mention_count: number;
    description: string | null;
  }>;
  growth: Array<{ date: string; documents: number; notes: number }>;
  discoveries: Array<{ id: string; kind: string; title: string; description: string; score: number }>;
  graph: GraphStats;
  system: {
    graph_store: string;
    embedding_provider: string;
    llm_provider: string;
    llm_configured: boolean;
    spacy_available: boolean;
    database: string;
  };
}

export interface Preferences {
  theme: string;
  default_layout: string;
  graph_limit: number;
  settings: Record<string, unknown>;
}

export interface SystemInfo {
  app_name: string;
  environment: string;
  database: string;
  graph_store: string;
  embedding_provider: string;
  embedding_model: string;
  llm_provider: string;
  llm_model: string;
  spacy_available: boolean;
  sentence_transformers_available: boolean;
  background_concurrency: number;
  features: Record<string, boolean>;
}

export interface Job {
  id: string;
  type: string;
  status: string;
  progress: number;
  error: string | null;
  attempts: number;
  max_attempts: number;
  payload: Record<string, unknown>;
  result: Record<string, unknown> | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}
