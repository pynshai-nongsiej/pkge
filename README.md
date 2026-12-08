# PKGE — Personal Knowledge Graph Engine

Turn scattered documents and notes into a connected, searchable, **evidence-backed**
knowledge graph — then query it with a grounded assistant that cites its sources.

PKGE is a complete, local-first application: FastAPI + SQLAlchemy backend, optional
Neo4j graph projection, React + TypeScript frontend, background ingestion jobs,
hybrid retrieval, and a retrieval-augmented assistant. It runs on a laptop with
8 GB of RAM and no GPU.

```
Documents · Notes · URLs
        │
        ▼
  Ingestion pipeline ──► chunks ──► embeddings
        │                              │
        ▼                              ▼
  Entity extraction            Hybrid search
        │                      (keyword / semantic /
        ▼                       entity / graph)
  Evidence-backed
  relationships
        │
        ├──────────► SQL graph (source of truth)
        │                    │
        │                    ▼
        │            Optional Neo4j projection
        ▼
  Graph explorer · Discoveries · Grounded assistant
```

---

## Highlights

- **Real ingestion** — PDF, DOCX, TXT, Markdown, HTML, pasted text, and URL import
  that validates every hop and connects to the checked address (DNS-rebinding
  resistant).
- **Entity extraction** — deterministic heuristic NLP that always runs, with optional spaCy enrichment.
- **Evidence, not guesses** — relationships are only created when a sentence-level cue supports them; every edge stores its evidence quote.
- **Safe deduplication** — similar names are *suggested* for merging, never auto-merged on similarity alone.
- **Hybrid search** — keyword, semantic (embeddings), entity, graph-neighbourhood, and reciprocal-rank fusion.
- **Grounded assistant** — retrieval-augmented answers with numbered citations; explicitly refuses when no evidence exists. Optional Ollama / OpenAI-compatible LLM, with a deterministic extractive fallback.
- **Graph explorer** — React Flow canvas with force/radial/grid layouts, filters, lazy neighbourhood loading, path finding, and edge evidence.
- **Discovery dashboard** — PageRank, centrality, communities, bridge entities, emerging topics, and missing relationships.
- **Notes that connect** — Markdown editor, `[[wikilinks]]`, backlinks, tags, revisions, and restore.
- **Timeline & dashboard** — activity feed, ingestion growth, top entities, system status.
- **Auth & security** — scrypt password hashing, HS256 JWT sessions with revocation, per-IP rate limiting, security headers, user isolation on every query.
- **Graceful degradation** — SQLite and a SQL graph store work out of the box; Neo4j, Redis, spaCy, Sentence Transformers, and LLMs are opt-in.

---

## Tech stack

| Layer | Choice |
| --- | --- |
| API | Python 3.12+, FastAPI, Pydantic v2 |
| Persistence | SQLAlchemy 2, SQLite (default) or PostgreSQL |
| Graph | SQL adjacency store + optional Neo4j/Cypher projection |
| Jobs | DB-persisted queue with an in-process async worker |
| NLP | Deterministic heuristics, optional spaCy |
| Embeddings | Signed hashing n-gram vectors (default), optional Sentence Transformers |
| Assistant | Extractive synthesis (default), optional Ollama / OpenAI-compatible |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, React Flow, Zustand |
| Tests | Pytest, Vitest, Testing Library |

---

## Quick start (local, no Docker)

### 1. Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

The API is now at `http://localhost:8000`, with interactive docs at
`http://localhost:8000/api/docs`. On first run it creates `backend/data/pkge.db`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**. The Vite dev server proxies `/api` to port 8000.

### 3. Seed demo knowledge (optional)

With the backend running:

```bash
python3 scripts/seed.py
```

This creates a demo account (`demo@pkge.local` / `demo-password-123`), ingests
the sample documents in `samples/`, writes a few linked notes, and runs a
discovery analysis.

---

## Quick start (Docker Compose)

```bash
cp .env.example .env
# Edit SECRET_KEY at minimum.
docker compose up --build
```

- Frontend: **http://localhost:3000**
- API: **http://localhost:8000/api/docs**

The default stack runs PostgreSQL, the backend, and an nginx-served frontend.
Optional profiles add Neo4j and Redis:

```bash
# PostgreSQL + Neo4j + Redis + backend + frontend
NEO4J_URI=bolt://neo4j:7687 docker compose --profile full up --build
```

> Neo4j is a **projection**, not the source of truth. If it is unavailable, the
> app automatically uses the SQL graph store. Set `NEO4J_URI` to enable it.

---

## Configuration

All settings are environment variables (see `.env.example`). The most important:

| Variable | Default | Purpose |
| --- | --- | --- |
| `SECRET_KEY` | dev placeholder | JWT signing key — **change in production** |
| `DATABASE_URL` | SQLite file | `sqlite:///...` or `postgresql+psycopg://...` |
| `NEO4J_URI` | empty | Enable Neo4j projection (e.g. `bolt://localhost:7687`) |
| `REDIS_URL` | empty | Reserved for multi-node rate limiting/queues |
| `EMBEDDING_PROVIDER` | `hash` | `hash` or `sentence-transformers` |
| `SEMANTIC_MIN_SCORE` | `0.1` | Minimum cosine similarity for semantic results |
| `LLM_PROVIDER` | `none` | `none`, `ollama`, or `openai` |
| `SYNC_PROCESSING` | `false` | Process jobs inline (tests) |
| `BACKGROUND_CONCURRENCY` | `2` | Worker concurrency |
| `RATE_LIMIT_ENABLED` | `true` | Per-IP sliding-window limiter |
| `CORS_ORIGINS` | localhost:5173 | Comma-separated allowed origins |

### Optional integrations

**spaCy** (better entity recall):

```bash
pip install spacy
python -m spacy download en_core_web_sm
```

**Sentence Transformers** (denser semantic search; downloads a model):

```bash
pip install sentence-transformers
EMBEDDING_PROVIDER=sentence-transformers
```

**Ollama** (natural-language answers over retrieved evidence):

```bash
ollama pull llama3.2
LLM_PROVIDER=ollama LLM_MODEL=llama3.2
```

**PostgreSQL / Neo4j / Redis drivers** are commented in `backend/requirements.txt`;
the Docker image installs them automatically.

---

## How it works

### Ingestion

1. Files are validated by extension and size, then text is extracted (PDF, DOCX, HTML, Markdown, plain text).
2. Content is hashed for duplicate detection and split into overlapping sentence-aware chunks.
3. Chunks are embedded with the configured provider.
4. Entities are extracted (lexicons + capitalized-span rules + optional spaCy), then resolved against existing entities by normalized name, type, and aliases.
5. Relationships are extracted **only** when a cue pattern (`created`, `works at`, `uses`, `is a`, `part of`, …) links two entities inside one sentence. The sentence becomes the edge's evidence.
6. All of this is persisted transactionally; jobs are tracked with progress and retries.

### Search

- **Keyword** — SQL `ILIKE` across documents, notes, and entities.
- **Semantic** — cosine similarity over chunk embeddings, best chunk per source.
- **Entity** — names, aliases, and descriptions.
- **Graph** — neighbours of matching entities, including the connecting evidence.
- **Hybrid** — reciprocal-rank fusion across all of the above.

### Assistant

Retrieval gathers the strongest chunks plus graph facts. If an LLM is configured,
it receives only that evidence and is instructed to cite it. With no LLM, PKGE
synthesises an extractive answer from the retrieved sentences. If retrieval finds
nothing relevant, the assistant says so and returns **zero citations** — it does
not invent facts.

### Discovery

- **PageRank** and degree/betweenness centrality highlight important entities.
- **Connected components** and label propagation surface communities.
- **Bridge entities** connect otherwise separate clusters.
- **Emerging topics** are recent, fast-growing entities.
- **Missing relationships** suggest evidence-backed links between co-mentioned entities.
- Suggestions are stored as discoveries. Accepting one creates a `RELATED_TO`
  edge with `origin="user_verified"`; dismissing one hides it. Nothing is applied silently.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full design and
[`docs/API.md`](docs/API.md) for the endpoint reference.

---

## Testing

```bash
# Backend (54 tests: auth, ingestion, extraction, dedup, graph, search, assistant, discoveries, security, recovery)
cd backend && python3 -m pytest -q

# Frontend (typecheck, unit tests, production build)
cd frontend && npm run typecheck && npm run test && npm run build

# Or run everything:
./scripts/test_all.sh
```

Backend tests use a temporary SQLite database and inline processing. They do not
require Neo4j, spaCy, Redis, or an LLM. The same checks run in
`.github/workflows/ci.yml` on every push and pull request.

---

## Project structure

```
backend/
  app/
    api/routes/      REST endpoints (auth, documents, notes, entities, graph, …)
    assistant/       retrieval + grounded synthesis
    core/            config, security, deps, rate limiting, logging
    database/        engine, session, init
    embeddings/      hash and Sentence Transformers providers
    graph/           SQL graph store, Neo4j store, GraphService
    ingestion/       extractors, chunking, SSRF-safe URL fetch
    models/          SQLAlchemy tables
    nlp/             normalization, lexicons, heuristic + spaCy extraction
    schemas/         Pydantic request/response contracts
    search/          hybrid retrieval
    services/        ingestion, jobs, worker, entities, discoveries, dashboard
  tests/             Pytest suite
frontend/
  src/
    components/      UI kit, ingest modal, command palette, charts
    graph/           layout engine + custom React Flow nodes
    layouts/         app shell + sidebar
    lib/             formatting, entity metadata, markdown rendering
    pages/           all application screens
    services/        typed API client
    store/           auth + UI state (Zustand)
  src/test/          Vitest suite
samples/             demo documents
scripts/             dev runner, test runner, seed script
docs/                architecture + API reference
infrastructure/      PostgreSQL bootstrap
```

---

## Honest limitations

PKGE is designed to be transparent about what is and isn't real:

- **Hash embeddings are not deep semantic understanding.** The default provider is
  a deterministic signed hashing n-gram model — it is fast, offline, and stable,
  but it is lexical. Semantic search and the assistant therefore also require a
  meaningful shared word before treating a passage as evidence; enable Sentence
  Transformers for true dense semantics (the lexical gate still favours precision
  over recall).
- **Heuristic NLP is not a trained NER model.** It favours precision and evidence
  over recall. Optional spaCy improves coverage; both remain imperfect.
- **No LLM by default.** The assistant is extractive. With `LLM_PROVIDER=none` it
  quotes and stitches retrieved evidence rather than generating prose.
- **Neo4j is optional.** Without it, all graph operations run against SQL. Cypher
  traversal is only used when Neo4j is configured and reachable.
- **Redis is optional and currently reserved.** Rate limiting is in-process, which
  is correct for a single node but not a horizontally scaled cluster.
- **There are no schema migrations yet.** `init_db()` creates missing tables;
  changing an existing column currently means recreating the database.
- **The light theme preference is stored but not rendered.** The UI is dark-first.
- **Automatic merge never happens.** Duplicate suggestions require a user decision.

---

## Security notes

- Passwords are hashed with `scrypt` and per-user salts.
- Sessions are server-side records with revocation; logout and password changes invalidate tokens.
- Every data query is scoped by `user_id`; cross-user access returns `404`.
- URL import resolves and rejects private/loopback/link-local addresses on every
  redirect and then connects to the exact address it checked, with the original
  `Host` header and TLS SNI, so a second DNS answer cannot redirect the request
  into a private network.
- Uploads are extension- and size-limited; extracted text is stored, not executed.
- Security headers (`nosniff`, `DENY`, referrer policy, permissions policy) are set globally.
- For production, set a strong `SECRET_KEY`, terminate TLS in front of the app, and
  use PostgreSQL rather than SQLite.

---

## License

MIT — use it, fork it, build your own second brain.
