# Architecture

This document describes how PKGE is put together and, importantly, which parts
are authoritative versus optional.

## Design principles

1. **The relational database is the source of truth.** SQLite or PostgreSQL holds
   every document, entity, relationship, chunk, embedding, note, discovery, and
   audit event. Neo4j is a rebuildable projection.
2. **Evidence before assertion.** A relationship exists only if a sentence-level
   cue supports it. The sentence is stored on the edge.
3. **Never silently merge.** Similarity produces a suggestion; a human accepts it.
4. **Degrade, don't fail.** Missing Neo4j, Redis, spaCy, Sentence Transformers, or
   an LLM each fall back to a working path.
5. **Ground the assistant.** Answers are built from retrieved evidence; with no
   evidence there are no citations and no fabricated claims.

## Component map

```
┌──────────────────────────── Frontend (React) ────────────────────────────┐
│ Auth · Dashboard · Documents · Notes · Graph · Entities · Search ·        │
│ Assistant · Discoveries · Timeline · Settings                            │
│ Typed API client · Zustand stores · React Flow canvas · Markdown renderer │
└───────────────────────────────────┬──────────────────────────────────────┘
                                    │ /api (Bearer JWT)
┌───────────────────────────────────▼──────────────────────────────────────┐
│ FastAPI application                                                      │
│  middleware: CORS, security headers, rate limiting                       │
│  routers: auth, documents, notes, entities, graph, search, assistant,    │
│           discoveries, timeline, dashboard, settings, jobs               │
│  deps: bearer auth → AuthSession → User (per-request)                    │
└──────┬───────────────┬────────────────┬────────────────┬─────────────────┘
       │               │                │                │
       ▼               ▼                ▼                ▼
  Ingestion       Search service    Assistant        Discovery service
  + NLP engine    (hybrid)          (RAG)            (graph analytics)
       │               │                │                │
       └───────────────┴────────┬───────┴────────────────┘
                                ▼
                    GraphService (facade)
                     │                │
              SQLGraphStore     Neo4jGraphStore (optional)
                     │                │
                     └───────┬────────┘
                             ▼
                  SQLAlchemy models → SQLite / PostgreSQL
```

## Data model

| Table | Purpose |
| --- | --- |
| `users` | Accounts, scrypt password hashes, active flag |
| `auth_sessions` | Server-side JWT sessions with `jti`, expiry, revocation |
| `documents` | Source records, extracted text, content hash, status |
| `chunks` | Sentence-aware text windows with offsets |
| `embeddings` | Vectors per chunk (provider name + dimension) |
| `entities` | Resolved entities, normalized name, type, aliases, mention count |
| `mentions` | Entity occurrence in a document/note with the evidence sentence |
| `relationships` | Directed, typed edges with confidence, evidence, origin |
| `notes` | Markdown content, category, pinned, tags |
| `note_revisions` | Snapshot history for restore |
| `note_links` | Resolved `[[wikilinks]]` and backlinks |
| `tags` / `note_tags` | Normalized tags |
| `discoveries` | Suggested insights with status (new/accepted/dismissed) |
| `timeline_events` | Human-readable activity log |
| `audit_logs` | Security-relevant actions with IP |
| `processing_jobs` | Persisted job queue with progress/retries |
| `conversations` / `messages` | Assistant threads and citations |
| `user_preferences` | Theme, layout, graph limit |

System graph nodes: each document and note also gets an `Entity` of type
`Document`/`Note` so the graph can show provenance edges (`MENTIONS`,
`DISCUSSES`). Their normalized names include the source id to avoid collisions.

## Ingestion pipeline

```
upload / paste / URL
        │
        ▼
  validate (extension, size, SSRF)
        │
        ▼
  extract text (pdf / docx / html / md / txt)
        │
        ▼
  normalize whitespace, hash content
        │
        ├── duplicate? → report existing document, stop
        ▼
  chunk (sentence-aware, overlapping)
        │
        ▼
  embed chunks (hash or sentence-transformers)
        │
        ▼
  extract entities
        │
        ▼
  resolve entities (normalized name + type + aliases)
        │
        ▼
  extract relationships (cue + two entities + one sentence)
        │
        ▼
  persist mentions, relationships, provenance edges
        │
        ▼
  sync to Neo4j if configured
```

Documents are processed by a background job (`ingest_document`) unless
`SYNC_PROCESSING=true`, in which case they run inline. Notes are processed
synchronously so the editor immediately reflects extracted entities and links.

### Entity resolution

`normalize_name` lowercases, transliterates to ASCII, strips leading articles,
treats hyphens as spaces, and preserves meaningful technical symbols (`+`, `#`,
`.`). Resolution matches on `(normalized_name, type)`. Aliases are merged into the
existing entity. Similar-but-different names are surfaced by
`find_duplicate_entities` with a similarity score and a reason; they are never
merged automatically.

### Relationship extraction

Cue patterns are grouped by direction:

- active: `X created Y`, `X works at Y`, `X uses Y`
- passive: `X was created by Y`, `X is developed by Y`

For each sentence, entity spans are found first. A cue must sit *between* the
source span and target span. Passive and active constructions are disambiguated
so `Python was created by Guido` does not also yield `Python CREATED Guido`.
Every accepted edge stores the full sentence as `evidence` and a confidence
derived from the cue strength and entity confidence.

## Graph layer

`GraphService` is a facade over two stores:

- `SQLGraphStore` — adjacency queries over the `relationships` table. Always
  available. Implements graph view, neighbours, shortest path (BFS), stats,
  community detection, centrality, and PageRank.
- `Neo4jGraphStore` — mirrors nodes/edges with Cypher, used for traversal when
  `NEO4J_URI` is set and the driver connects.

Mutations are written to SQL first. The service then best-effort syncs to Neo4j.
`POST /api/graph/rebuild` repopulates the projection from SQL. If Neo4j is
unreachable, operations transparently use SQL.

## Search

`SearchService` exposes five strategies and a fusion mode:

| Mode | Implementation |
| --- | --- |
| `keyword` | SQL `ILIKE` over documents, notes, entities |
| `semantic` | cosine similarity over chunk embeddings; best chunk per source |
| `entity` | name / alias / description match |
| `graph` | neighbours of matching entities with connecting evidence |
| `hybrid` | reciprocal-rank fusion over all four |

Embeddings are stored as JSON vectors. The default `hash` provider produces
384-dimensional signed hashing n-gram vectors — deterministic, offline, and
lexical. `sentence-transformers` can be enabled for dense semantics.

## Assistant

1. Retrieve the top evidence passages (semantic + keyword) and relevant graph facts.
2. Reject passages that share no meaningful word with the question. This matters
   for the default hashing embeddings, where character n-grams alone can make an
   unrelated passage look similar. A passage must contain a shared content word
   (or an entity named in the question must have stored relationships).
3. If nothing passes the relevance gate, return a grounded refusal with zero citations.
4. If an LLM is configured (`ollama`/`openai`), send only the evidence and require citations.
5. Otherwise, produce an extractive answer by selecting and stitching evidence sentences with `[S#]` markers.
6. Persist the conversation and message with citations and evidence.

The response includes `grounded`, `mode`, `citations`, `evidence`, and
`graph_facts` so the UI can show exactly what supported the answer.

## Discoveries

`services/discoveries.py` computes, per user:

- degree and PageRank centrality
- connected components and label-propagation communities
- bridge entities (high betweenness / cross-community)
- emerging topics (recent entities with rising mentions)
- missing relationships (co-mentioned entities without an edge, with evidence)
- duplicate-entity candidates (delegated to entity resolution)

Each insight becomes a `Discovery` row with a score and payload. Accepting a
relationship discovery creates a `RELATED_TO` edge with `origin="user_verified"`
and the stored evidence. Dismissing marks it hidden. Re-running analysis does not
duplicate existing insights.

## Background jobs

`processing_jobs` is the queue. The worker (`services/worker.py`) claims queued
jobs with a bounded concurrency, updates progress, retries failures up to
`JOB_MAX_ATTEMPTS`, and recovers stale `processing` jobs on startup. Redis is not
required; the design is single-node by default.

## Security model

- scrypt password hashing with per-user salt.
- Hand-rolled HS256 JWT (subject + `jti` + expiry) backed by a revocable
  `auth_sessions` row.
- Every query is scoped by `user_id`; missing/foreign resources return `404`.
- URL import validates scheme, host, resolved IPs, and redirect targets, then
  connects to the exact address it validated with the original `Host` header and
  TLS SNI (so a second DNS answer cannot reach a private network).
- Uploads are extension/size limited; content is extracted, never executed.
- Sliding-window rate limits per IP, with a stricter bucket for auth endpoints.
- Global security headers and a JSON error handler that never leaks tracebacks.

## Frontend architecture

- **Routing** — React Router with a protected shell.
- **State** — Zustand for auth and UI (toasts, command palette, sidebar).
- **Data** — a typed `fetch` client with bearer injection, error normalization,
  and automatic sign-out on `401`.
- **Graph** — React Flow with a synchronous d3-force layout (`src/graph/layout.ts`)
  plus radial/grid/concentric alternatives; custom nodes coloured by entity type.
- **Markdown** — `marked` + `DOMPurify`, with `[[wikilinks]]` converted to
  clickable, resolvable links.
- **UX** — command palette (`⌘K`), toasts, skeleton/empty states, polling while
  documents process, and mobile-responsive navigation.

## Degradation matrix

| Integration | Absent behaviour |
| --- | --- |
| PostgreSQL | SQLite file in `backend/data/` |
| Neo4j | SQL graph store |
| Redis | in-process rate limiter / worker |
| spaCy | deterministic heuristic NLP |
| Sentence Transformers | hashing n-gram embeddings |
| LLM | extractive grounded synthesis |

## Resource profile

The default configuration is tuned for a laptop: one process, two worker
coroutines, SQLite, hash embeddings, and no model downloads. Enabling Sentence
Transformers loads a small model (~90 MB) and benefits from more RAM; enabling an
LLM is delegated to Ollama or a remote API rather than run in-process.
