import type {
  AnalyzeResponse,
  ChatResponse,
  Conversation,
  ConversationDetail,
  Dashboard,
  Discovery,
  DiscoveryAction,
  DocumentDetail,
  DocumentSummary,
  EdgeDetail,
  Entity,
  GraphNeighborsResponse,
  GraphNodeDetail,
  GraphPath,
  GraphResponse,
  Job,
  Note,
  NoteSummary,
  Page,
  Preferences,
  Revision,
  SearchResponse,
  SystemInfo,
  TimelineEvent,
  TokenResponse,
  User,
} from "@/types";

const BASE = import.meta.env.VITE_API_BASE || "/api";
const TOKEN_KEY = "pkge.token";

export class ApiError extends Error {
  status: number;
  detail: unknown;
  constructor(status: number, detail: unknown, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

function describeDetail(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object") {
    if ("message" in detail && typeof (detail as { message: unknown }).message === "string") {
      return (detail as { message: string }).message;
    }
    if (Array.isArray(detail)) {
      const first = detail[0];
      if (first && typeof first === "object" && "msg" in first) {
        const loc = Array.isArray((first as { loc?: unknown }).loc)
          ? (first as { loc: unknown[] }).loc.slice(1).join(".")
          : "";
        return loc ? `${loc}: ${String((first as { msg: unknown }).msg)}` : String((first as { msg: unknown }).msg);
      }
    }
  }
  return "Request failed";
}

async function request<T>(
  path: string,
  options: RequestInit & { raw?: boolean; query?: Record<string, unknown> } = {},
): Promise<T> {
  const { raw, query, ...init } = options;
  const url = new URL(`${BASE}${path}`, window.location.origin);
  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value === undefined || value === null || value === "") continue;
      if (Array.isArray(value)) {
        for (const item of value) if (item !== "" && item !== undefined) url.searchParams.append(key, String(item));
      } else {
        url.searchParams.set(key, String(value));
      }
    }
  }

  const headers = new Headers(init.headers);
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (!(init.body instanceof FormData) && init.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(url.toString(), { ...init, headers });
  } catch {
    throw new ApiError(0, null, "Cannot reach the API. Is the backend running?");
  }

  if (response.status === 401) {
    setToken(null);
    window.dispatchEvent(new CustomEvent("pkge:unauthorized"));
  }

  if (!response.ok) {
    let detail: unknown = null;
    try {
      const body = await response.json();
      detail = body?.detail ?? body;
    } catch {
      detail = await response.text().catch(() => null);
    }
    throw new ApiError(response.status, detail, describeDetail(detail));
  }

  if (raw) return undefined as T;
  if (response.status === 204) return undefined as T;
  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    return (await response.text()) as unknown as T;
  }
  return (await response.json()) as T;
}

function json<T>(path: string, method: string, body?: unknown): Promise<T> {
  return request<T>(path, {
    method,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

export const api = {
  // auth
  register: (payload: { email: string; password: string; display_name: string }) =>
    json<TokenResponse>("/auth/register", "POST", payload),
  login: (payload: { email: string; password: string }) =>
    json<TokenResponse>("/auth/login", "POST", payload),
  logout: () => json<{ message: string }>("/auth/logout", "POST"),
  me: () => request<User>("/auth/me"),
  updateMe: (display_name: string) =>
    request<User>("/auth/me", { method: "PATCH", query: { display_name } }),
  changePassword: (current_password: string, new_password: string) =>
    request<{ message: string }>("/auth/change-password", {
      method: "POST",
      query: { current_password, new_password },
    }),

  // documents
  listDocuments: (query: { q?: string; status?: string; source_type?: string; limit?: number; offset?: number }) =>
    request<Page<DocumentSummary>>("/documents", { query }),
  getDocument: (id: string) => request<DocumentDetail>(`/documents/${id}`),
  deleteDocument: (id: string) => request<void>(`/documents/${id}`, { method: "DELETE", raw: true }),
  reindexDocument: (id: string) => json<Job>(`/documents/${id}/reindex`, "POST"),
  pasteDocument: (payload: { title: string; text: string }) =>
    json<{ document: DocumentSummary; job: Job }>("/documents/paste", "POST", payload),
  importUrl: (url: string) =>
    json<{ document: DocumentSummary; job: Job }>("/documents/url", "POST", { url }),
  uploadDocuments: async (files: File[]) => {
    const form = new FormData();
    for (const file of files) form.append("files", file);
    return request<{
      documents: Array<{ document: DocumentSummary; job: Job }>;
      errors: Array<{ filename: string; error: string; existing_document_id?: string }>;
    }>("/documents/upload", { method: "POST", body: form });
  },

  // notes
  listNotes: (query: { q?: string; tag?: string; category?: string; pinned?: boolean; limit?: number; offset?: number }) =>
    request<Page<NoteSummary>>("/notes", { query }),
  getNote: (id: string) => request<Note>(`/notes/${id}`),
  createNote: (payload: { title: string; content_md: string; category?: string | null; tags?: string[]; pinned?: boolean }) =>
    json<Note>("/notes", "POST", payload),
  updateNote: (
    id: string,
    payload: { title?: string; content_md?: string; category?: string | null; tags?: string[]; pinned?: boolean },
  ) => json<Note>(`/notes/${id}`, "PUT", payload),
  deleteNote: (id: string) => request<void>(`/notes/${id}`, { method: "DELETE", raw: true }),
  noteRevisions: (id: string) => request<Revision[]>(`/notes/${id}/revisions`),
  restoreRevision: (id: string, revisionId: string) =>
    json<Note>(`/notes/${id}/revisions/${revisionId}/restore`, "POST"),

  // entities
  listEntities: (query: { q?: string; type?: string; include_system?: boolean; sort?: string; limit?: number; offset?: number }) =>
    request<Page<Entity>>("/entities", { query }),
  entityTypes: () => request<{ types: Record<string, number>; supported: string[] }>("/entities/types"),
  entityDuplicates: () =>
    request<Array<{ source: Entity; target: Entity; similarity: number; reason: string }>>("/entities/duplicates"),
  getEntity: (id: string) =>
    request<Entity & { mentions: import("@/types").Mention[]; outgoing: import("@/types").Relationship[]; incoming: import("@/types").Relationship[]; documents: Array<{ id: string; title: string; status: string }>; notes: Array<{ id: string; title: string; category: string | null }> }>(
      `/entities/${id}`,
    ),
  createEntity: (payload: { name: string; type: string; description?: string; aliases?: string[]; confidence?: number }) =>
    json<Entity>("/entities", "POST", payload),
  updateEntity: (id: string, payload: { name?: string; type?: string; description?: string; aliases?: string[]; confidence?: number }) =>
    json<Entity>(`/entities/${id}`, "PUT", payload),
  deleteEntity: (id: string) => request<void>(`/entities/${id}`, { method: "DELETE", raw: true }),
  mergeEntities: (payload: { source_id: string; target_id: string; keep_name?: string }) =>
    json<Entity>("/entities/merge", "POST", payload),

  // graph
  getGraph: (query: { q?: string; types?: string[]; rel_types?: string[]; limit?: number; center?: string; depth?: number }) =>
    request<GraphResponse>("/graph", { query }),
  graphStats: () => request<GraphStatsResponse>("/graph/stats"),
  graphNode: (id: string) => request<GraphNodeDetail>(`/graph/node/${id}`),
  graphNeighbors: (id: string, query: { depth?: number; limit?: number; types?: string[]; rel_types?: string[] }) =>
    request<GraphNeighborsResponse>(`/graph/neighbors/${id}`, { query }),
  graphPath: (source: string, target: string, max_depth = 6) =>
    request<GraphPath>("/graph/path", { query: { source, target, max_depth } }),
  relationshipDetail: (id: string) => request<EdgeDetail>(`/graph/relationships/${id}`),
  createRelationship: (payload: { source_id: string; target_id: string; type: string; evidence?: string; confidence?: number }) =>
    json<{ relationship: import("@/types").Relationship; message: string }>("/graph/relationships", "POST", payload),
  updateRelationship: (id: string, payload: { type?: string; confidence?: number; evidence?: string }) =>
    json<{ relationship: import("@/types").Relationship }>(`/graph/relationships/${id}`, "PUT", payload),
  deleteRelationship: (id: string) =>
    request<void>(`/graph/relationships/${id}`, { method: "DELETE", raw: true }),
  rebuildGraph: () => json<{ message: string; synced: number }>("/graph/rebuild", "POST"),

  // search
  search: (query: { q: string; mode?: string; limit?: number; entity_id?: string }) =>
    request<SearchResponse>("/search", { query }),
  semanticSearch: (payload: { query: string; limit?: number; entity_id?: string }) =>
    json<SearchResponse>("/search/semantic", "POST", payload),

  // assistant
  chat: (payload: { message: string; conversation_id?: string }) =>
    json<ChatResponse>("/assistant/chat", "POST", payload),
  conversations: () => request<Conversation[]>("/assistant/conversations"),
  conversation: (id: string) => request<ConversationDetail>(`/assistant/conversations/${id}`),
  deleteConversation: (id: string) =>
    request<{ message: string }>(`/assistant/conversations/${id}`, { method: "DELETE" }),

  // discoveries
  listDiscoveries: (query: { kind?: string; status?: string; limit?: number; offset?: number }) =>
    request<Page<Discovery>>("/discoveries", { query }),
  analyzeDiscoveries: () => json<AnalyzeResponse>("/discoveries/analyze", "POST"),
  acceptDiscovery: (id: string) => json<DiscoveryAction>(`/discoveries/${id}/accept`, "POST"),
  dismissDiscovery: (id: string) => json<DiscoveryAction>(`/discoveries/${id}/dismiss`, "POST"),

  // timeline / dashboard
  timeline: (query: { from?: string; to?: string; event_type?: string; limit?: number; offset?: number }) =>
    request<Page<TimelineEvent>>("/timeline", { query }),
  dashboard: () => request<Dashboard>("/dashboard"),

  // settings
  preferences: () => request<Preferences>("/settings/preferences"),
  updatePreferences: (payload: Partial<Preferences>) =>
    json<Preferences>("/settings/preferences", "PUT", payload),
  systemInfo: () => request<SystemInfo>("/settings/system"),

  // jobs
  jobs: (query: { status?: string; limit?: number; offset?: number }) =>
    request<Page<Job>>("/jobs", { query }),
  job: (id: string) => request<Job>(`/jobs/${id}`),

  health: () => request<{ status: string; database: boolean; graph_store: string; version: string }>("/health"),
};

export interface GraphStatsResponse {
  total_nodes: number;
  total_edges: number;
  types: Record<string, number>;
  relationship_types: Record<string, number>;
  store: string;
}
