# API reference

Base URL: `http://localhost:8000/api`

Interactive OpenAPI docs are served at **`/api/docs`** and the raw schema at
`/api/openapi.json`.

All endpoints except `/health`, `/auth/register`, and `/auth/login` require a
bearer token:

```http
Authorization: Bearer <access_token>
```

Every resource is scoped to the authenticated user. Requesting another user's
resource returns `404`, never `403`, so existence is not leaked.

## Conventions

- **Pagination** — list endpoints return `{ "items": [...], "total": n, "limit": l, "offset": o }`.
- **Errors** — JSON body `{ "detail": "message" }`. Validation errors use FastAPI's `422` shape.
- **IDs** — opaque strings (UUID hex).
- **Timestamps** — ISO-8601 UTC.
- **Rate limits** — per-IP sliding window; `429` with `Retry-After` when exceeded.

---

## Health

### `GET /health`
No auth. Returns service status and version. Used by Docker healthchecks.

```json
{ "status": "ok", "app": "PKGE", "version": "1.0.0" }
```

---

## Auth

### `POST /auth/register`
```json
{ "email": "ada@example.com", "password": "at-least-8-chars", "display_name": "Ada" }
```
`201` → `TokenResponse` (`access_token`, `token_type`, `expires_at`, `user`).
`409` if the email already exists.

### `POST /auth/login`
```json
{ "email": "ada@example.com", "password": "..." }
```
`200` → `TokenResponse`. `401` on bad credentials.

### `POST /auth/logout`
Revokes the current session. `200` → `{ "message": "..." }`.

### `GET /auth/me`
Returns the current `UserOut`.

### `PATCH /auth/me`
```json
{ "display_name": "Ada Lovelace" }
```

### `POST /auth/change-password`
```json
{ "current_password": "...", "new_password": "..." }
```
Revokes all *other* sessions. `400` if the current password is wrong.

---

## Documents

### `POST /documents/upload`
`multipart/form-data` with one or more `files`. Accepted extensions:
`.txt .md .markdown .pdf .docx .html .htm`. Max size `MAX_UPLOAD_MB` (default 25).

Returns `{ "documents": [...], "duplicates": [...] }`. Each new document is queued
for background processing unless `SYNC_PROCESSING=true`.

### `POST /documents/paste`
```json
{ "title": "My note", "text": "Full text content…" }
```
Returns `{ "document": DocumentOut }` (or `409` for duplicate content). Pasted
text is processed inline so entities are available immediately.

### `POST /documents/url`
```json
{ "url": "https://example.com/article" }
```
Fetches and extracts HTML text with SSRF protection (private/loopback/link-local
addresses are rejected). Returns `{ "document": DocumentOut }`.

### `GET /documents`
Query params: `q`, `status` (`queued|processing|ready|failed`), `source_type`,
`limit` (1–100), `offset`. Returns `Page[DocumentOut]`.

### `GET /documents/{id}`
`DocumentDetail` — includes `entities`, `relationships`, `text_preview`,
`note_id`, and processing metadata.

### `DELETE /documents/{id}`
`204`. Removes the document, its chunks, embeddings, mentions, and orphaned edges.

### `POST /documents/{id}/reindex`
Re-queues extraction for a document. `200` → `JobOut`.

---

## Notes

### `POST /notes`
```json
{
  "title": "Reading list",
  "content_md": "# Heading\n\nSee [[Knowledge graphs]].",
  "category": "research",
  "tags": ["graphs", "rag"],
  "pinned": false
}
```
`201` → `NoteOut`. Wikilinks are resolved, backlinks computed, entities and
relationships extracted synchronously.

### `GET /notes`
Query params: `q`, `tag`, `category`, `pinned`, `limit`, `offset`.
Returns `Page[NoteSummary]` with an `excerpt`.

### `GET /notes/{id}`
`NoteOut` — includes `links` (with optional `target_note_id`) and `backlinks`.

### `PUT /notes/{id}`
Any subset of `title`, `content_md`, `category`, `tags`, `pinned`. Creates a
revision snapshot before applying the change.

### `DELETE /notes/{id}`
`204`.

### `GET /notes/{id}/backlinks`
`BacklinkOut[]` — `note_id`, `title`, `snippet`.

### `GET /notes/{id}/revisions`
`RevisionOut[]` — newest first.

### `POST /notes/{id}/revisions/{revision_id}/restore`
Restores content from a revision (and snapshots the current state first).

---

## Entities

### `GET /entities`
Query params: `q`, `type`, `include_system` (excludes `Document`/`Note` when
false), `sort` (`mentions|name|recent|confidence`), `limit` (1–200), `offset`.
Returns `Page[EntityOut]`.

### `GET /entities/types`
Counts per entity type.

### `GET /entities/duplicates`
`DuplicateSuggestion[]` — `{ source, target, similarity, reason }`. Similarity is
advisory only; nothing is merged automatically.

### `POST /entities`
```json
{ "name": "Ada Lovelace", "type": "Person", "description": "…", "aliases": ["Ada"] }
```
`201` → `EntityOut`. `409` if an entity with the same normalized name and type
exists.

### `GET /entities/{id}`
`EntityDetail` — the entity plus `mentions` (with evidence and source title),
`outgoing`/`incoming` relationships, `documents`, and `notes`.

### `PUT /entities/{id}`
Any subset of `name`, `type`, `description`, `aliases`.

### `DELETE /entities/{id}`
`204`. Cascades relationships and mentions. System `Document`/`Note` nodes are
protected and return `400`.

### `POST /entities/merge`
```json
{ "source_id": "...", "target_id": "..." }
```
Moves mentions, relationships, and aliases from source to target, then deletes
the source. Returns the merged `EntityOut`. This is always an explicit action.

---

## Graph

### `GET /graph`
Query params:

| Param | Meaning |
| --- | --- |
| `q` | filter nodes by name |
| `types` | repeatable entity-type filter |
| `rel_types` | repeatable relationship-type filter |
| `limit` | max nodes (1–500, default 150) |
| `center` | node id to focus the view around |
| `depth` | neighbourhood depth (1–3) when `center` is set |

Returns `GraphResponse`:
```json
{
  "nodes": [{ "id": "...", "name": "...", "type": "Person", "mention_count": 4,
              "confidence": 0.9, "description": "..." }],
  "edges": [{ "id": "...", "source": "...", "target": "...", "type": "WORKS_AT",
              "confidence": 0.8, "evidence": "..." }],
  "stats": { "total_nodes": 42, "returned_nodes": 42, "total_edges": 90,
             "returned_edges": 90, "truncated": false,
             "types": { "Person": 5 }, "relationship_types": { "WORKS_AT": 3 } }
}
```

### `GET /graph/stats`
Totals and per-type counts.

### `GET /graph/node/{entity_id}`
`GraphNodeDetail` — node, `degree`, `incoming`/`outgoing` `GraphEdge`s,
`documents`, `notes`.

### `GET /graph/neighbors/{entity_id}`
Query params: `depth` (1–3), `limit` (1–500), `types`, `rel_types`.
Returns `{ nodes, edges }` for lazy expansion in the explorer.

### `GET /graph/path`
Query params: `source`, `target`, `max_depth` (1–10).
Returns `{ nodes, edges, length }`. `404` when no path exists.

### `GET /graph/relationships/{id}`
`EdgeDetail` — edge plus `source`/`target` entity summaries, `document_title`,
`note_title`.

### `POST /graph/relationships`
```json
{ "source_id": "...", "target_id": "...", "type": "RELATED_TO",
  "evidence": "Required supporting sentence", "confidence": 1.0 }
```
`201`. Evidence defaults to a manual-link note but should be supplied. Rejects
self-links, unknown types, and duplicate edges.

### `PUT /graph/relationships/{id}`
Update `type`, `confidence`, or `evidence`.

### `DELETE /graph/relationships/{id}`
`204`.

### `POST /graph/rebuild`
Repopulates the Neo4j projection from SQL (no-op with a message when Neo4j is not
configured).

---

## Search

### `GET /search`
Query params: `q` (required for useful results), `mode`
(`hybrid|keyword|semantic|entity|graph`), `limit` (1–100), `entity_id` (bias
graph mode around one node).

Returns `SearchResponse`:
```json
{
  "query": "python",
  "mode": "hybrid",
  "total": 12,
  "took_ms": 4.2,
  "facets": { "document": 4, "entity": 6, "note": 2 },
  "results": [
    { "kind": "entity", "id": "...", "title": "Python", "snippet": "...",
      "score": 0.91, "entity_id": "...", "document_id": null, "note_id": null,
      "metadata": { "type": "ProgrammingLanguage" } }
  ]
}
```
`kind` is one of `document`, `note`, `entity`, `chunk`.

### `POST /search/semantic`
```json
{ "q": "vector databases", "limit": 20 }
```
Semantic-only variant for clients that prefer a POST body.

---

## Assistant

### `POST /assistant/chat`
```json
{ "message": "What do I know about Python?", "conversation_id": "optional" }
```
Returns `ChatResponse`:
```json
{
  "conversation_id": "...",
  "message_id": "...",
  "answer": "…[S1]…",
  "mode": "extractive",
  "grounded": true,
  "citations": [{ "index": 1, "kind": "document", "id": "...",
                  "title": "...", "snippet": "..." }],
  "evidence": [{ "source_id": "...", "title": "...", "text": "...", "score": 0.82 }],
  "graph_facts": [{ "source": "Python", "type": "CREATED_BY", "target": "Guido" }],
  "created_at": "2026-01-01T00:00:00Z"
}
```
When retrieval finds no relevant evidence, `grounded` is `false`, `citations` is
empty, and the answer states that the knowledge base has no supporting evidence.

### `GET /assistant/conversations`
`ConversationOut[]` — `id`, `title`, `message_count`, `created_at`, `updated_at`.

### `GET /assistant/conversations/{id}`
`ConversationDetail` — conversation plus ordered `messages`, each with citations
and evidence.

### `DELETE /assistant/conversations/{id}`
`200` → `{ "message": "..." }`.

### `GET /assistant/history`
Convenience alias: latest conversation detail when no `conversation_id` is given,
otherwise the list of conversations.

---

## Discoveries

### `GET /discoveries`
Query params: `kind`, `status` (`new|accepted|dismissed`), `limit` (1–200),
`offset`. Returns `Page[DiscoveryOut]`.

Discovery kinds include `bridge_entity`, `emerging_topic`, `community`,
`missing_relationship`, and `duplicate_entity`.

### `POST /discoveries/analyze`
Runs the analytics pass and stores new insights. Returns
`{ "created": n, "by_kind": { "important_entity": 3, ... }, "took_ms": 12.4 }`.
Re-running does not duplicate existing discoveries.

### `GET /discoveries/{id}`
A single `DiscoveryOut`.

### `POST /discoveries/{id}/accept`
Applies the insight. Relationship discoveries create a `RELATED_TO` edge with
`origin="user_verified"` and the stored evidence. Returns
`{ "message": "...", "discovery": {...} }`.

### `POST /discoveries/{id}/dismiss`
Marks the insight dismissed. Nothing is applied.

---

## Timeline

### `GET /timeline`
Query params: `from`, `to` (ISO datetimes), `event_type`, `limit` (1–200),
`offset`. Returns `Page[TimelineOut]` ordered newest first.

Event types include `document_ingested`, `note_created`, `note_updated`,
`entity_created`, `relationship_created`, `discovery_accepted`, and
`document_failed`.

---

## Dashboard

### `GET /dashboard`
Returns aggregate stats for the home screen:

```json
{
  "counts": { "documents": 12, "notes": 8, "entities": 140,
              "relationships": 220, "discoveries": 6 },
  "recent_documents": [ ... ],
  "recent_notes": [ ... ],
  "top_entities": [ ... ],
  "growth": [ { "date": "2026-01-01", "documents": 1, "entities": 10 } ],
  "system": { "llm_provider": "extractive", "graph_store": "sql", ... }
}
```

---

## Settings

### `GET /settings/preferences`
```json
{ "theme": "dark", "default_layout": "force", "graph_limit": 150 }
```

### `PUT /settings/preferences`
Any subset of the above.

### `GET /settings/system`
Runtime integration status:
```json
{
  "app_name": "PKGE",
  "environment": "development",
  "database": "sqlite",
  "graph_store": "sql",
  "embedding_provider": "hash-ngram-384",
  "embedding_model": "hash-ngram",
  "llm_provider": "extractive",
  "llm_model": "none",
  "spacy_available": false,
  "sentence_transformers_available": false,
  "background_concurrency": 2,
  "features": { "neo4j": false, "redis": false, "llm": false,
                "sentence_transformers": false, "spacy": false }
}
```

---

## Jobs

### `GET /jobs`
Query params: `status` (`queued|processing|completed|failed`), `limit`, `offset`.
Returns `Page[JobOut]` with `progress`, `attempts`, `error`.

### `GET /jobs/{id}`
A single `JobOut`.

---

## Status codes

| Code | Meaning |
| --- | --- |
| `200` | Success |
| `201` | Created |
| `204` | Deleted (no body) |
| `400` | Invalid operation (e.g. merging into itself, deleting a system node) |
| `401` | Missing/expired/revoked token |
| `404` | Not found or not owned by the caller |
| `409` | Duplicate content, email, entity, or relationship |
| `413` | Upload too large |
| `422` | Validation error |
| `429` | Rate limited |
| `502` | Optional upstream (LLM/URL fetch) failed |
