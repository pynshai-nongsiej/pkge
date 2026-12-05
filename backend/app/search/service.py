from __future__ import annotations

import json
import re
import time
from collections import defaultdict

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.embeddings.provider import cosine_similarity, get_embedder
from app.models import Chunk, Document, Embedding, Entity, Mention, Note, Relationship
from app.nlp.normalize import STOPWORDS, word_tokens
from app.schemas.search import SearchResponse, SearchResult

WORD_RE = re.compile(r"[A-Za-z0-9_\-]+")


def content_tokens(text: str) -> set[str]:
    """Meaningful query words, used to reject lexical-only hash matches."""
    return {
        token
        for token in word_tokens(text or "")
        if len(token) >= 3 and token not in STOPWORDS
    }


def _snippet(text: str, query: str, length: int = 240) -> str:
    text = (text or "").strip()
    if not text:
        return ""
    lowered = text.lower()
    needle = query.lower().strip()
    index = lowered.find(needle) if needle else -1
    if index < 0 and needle:
        for word in WORD_RE.findall(needle):
            if len(word) < 3:
                continue
            index = lowered.find(word)
            if index >= 0:
                break
    if index < 0:
        return text[:length] + ("…" if len(text) > length else "")
    start = max(0, index - length // 3)
    end = min(len(text), start + length)
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(text) else ""
    return prefix + re.sub(r"\s+", " ", text[start:end]).strip() + suffix


class SearchService:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ---- keyword -----------------------------------------------------------
    def keyword(self, user_id: str, query: str, limit: int = 20) -> list[SearchResult]:
        needle = f"%{query.strip()}%"
        results: list[SearchResult] = []

        documents = self.db.scalars(
            select(Document)
            .where(
                Document.user_id == user_id,
                or_(Document.title.ilike(needle), Document.cleaned_text.ilike(needle)),
            )
            .order_by(Document.created_at.desc())
            .limit(limit)
        ).all()
        for document in documents:
            title_hit = query.lower() in (document.title or "").lower()
            occurrences = (document.cleaned_text or "").lower().count(query.lower())
            results.append(
                SearchResult(
                    id=document.id,
                    kind="document",
                    title=document.title,
                    snippet=_snippet(document.cleaned_text, query),
                    score=round((3.0 if title_hit else 1.0) + min(occurrences, 10) * 0.1, 3),
                    document_id=document.id,
                    source_type=document.source_type,
                    metadata={"status": document.status},
                )
            )

        notes = self.db.scalars(
            select(Note)
            .where(
                Note.user_id == user_id,
                or_(Note.title.ilike(needle), Note.content_md.ilike(needle)),
            )
            .order_by(Note.updated_at.desc())
            .limit(limit)
        ).all()
        for note in notes:
            title_hit = query.lower() in (note.title or "").lower()
            occurrences = (note.content_md or "").lower().count(query.lower())
            results.append(
                SearchResult(
                    id=note.id,
                    kind="note",
                    title=note.title,
                    snippet=_snippet(note.content_text, query),
                    score=round((3.0 if title_hit else 1.0) + min(occurrences, 10) * 0.1, 3),
                    note_id=note.id,
                    metadata={"category": note.category},
                )
            )

        entities = self.db.scalars(
            select(Entity)
            .where(
                Entity.user_id == user_id,
                Entity.type.notin_(["Document", "Note"]),
                or_(
                    Entity.name.ilike(needle),
                    Entity.description.ilike(needle),
                    Entity.aliases_json.ilike(needle),
                ),
            )
            .order_by(Entity.mention_count.desc())
            .limit(limit)
        ).all()
        for entity in entities:
            results.append(
                SearchResult(
                    id=entity.id,
                    kind="entity",
                    title=entity.name,
                    snippet=_snippet(entity.description or "", query),
                    score=round(2.0 + min(entity.mention_count, 20) * 0.05, 3),
                    entity_id=entity.id,
                    metadata={"type": entity.type, "mention_count": entity.mention_count},
                )
            )

        results.sort(key=lambda item: item.score, reverse=True)
        return results[:limit]

    # ---- semantic ----------------------------------------------------------
    def semantic(
        self, user_id: str, query: str, limit: int = 20, entity_id: str | None = None
    ) -> list[SearchResult]:
        embedder = get_embedder()
        query_vector = embedder.encode([query])[0]
        hash_provider = embedder.name.startswith("hash")
        query_words = content_tokens(query)
        embeddings = self.db.scalars(
            select(Embedding).where(
                Embedding.user_id == user_id, Embedding.owner_type == "chunk"
            ).limit(20_000)
        ).all()
        if not embeddings:
            return []

        owner_filter: tuple[set[str], set[str]] | None = None
        if entity_id:
            mentions = self.db.scalars(
                select(Mention).where(
                    Mention.user_id == user_id, Mention.entity_id == entity_id
                )
            ).all()
            owner_filter = (
                {m.document_id for m in mentions if m.document_id},
                {m.note_id for m in mentions if m.note_id},
            )

        vector_rows: list[tuple[str, list[float]]] = []
        for row in embeddings:
            try:
                vector = json.loads(row.vector_json)
                if isinstance(vector, list) and len(vector) == len(query_vector):
                    vector_rows.append((row.owner_id, vector))
            except json.JSONDecodeError:
                continue
        if not vector_rows:
            return []

        import numpy as np

        matrix = np.asarray([v for _, v in vector_rows], dtype=np.float32)
        scores = cosine_similarity(query_vector, matrix)
        chunk_ids = [chunk_id for chunk_id, _ in vector_rows]
        chunks = self.db.scalars(select(Chunk).where(Chunk.id.in_(chunk_ids))).all()
        chunk_map = {chunk.id: chunk for chunk in chunks}

        best: dict[tuple[str, str], tuple[float, str]] = {}
        for (chunk_id, _), score in zip(vector_rows, scores, strict=False):
            chunk = chunk_map.get(chunk_id)
            if not chunk:
                continue
            if hash_provider and query_words:
                chunk_words = set(word_tokens(chunk.text or ""))
                if not (query_words & chunk_words):
                    continue
            if owner_filter:
                doc_ids, note_ids = owner_filter
                if chunk.document_id not in doc_ids and chunk.note_id not in note_ids:
                    continue
            key = ("document", chunk.document_id) if chunk.document_id else ("note", chunk.note_id)
            if not key[1]:
                continue
            current = best.get(key)
            if current is None or float(score) > current[0]:
                best[key] = (float(score), chunk.text)

        document_ids = [key[1] for key in best if key[0] == "document"]
        note_ids = [key[1] for key in best if key[0] == "note"]
        documents = {
            doc.id: doc
            for doc in self.db.scalars(
                select(Document).where(Document.id.in_(document_ids))
            ).all()
        } if document_ids else {}
        notes = {
            note.id: note
            for note in self.db.scalars(select(Note).where(Note.id.in_(note_ids))).all()
        } if note_ids else {}

        results: list[SearchResult] = []
        for (kind, owner_id), (score, text) in best.items():
            if score < settings.semantic_min_score:
                continue
            if kind == "document" and owner_id in documents:
                document = documents[owner_id]
                results.append(
                    SearchResult(
                        id=document.id,
                        kind="document",
                        title=document.title,
                        snippet=text[:500],
                        score=round(score, 4),
                        document_id=document.id,
                        source_type=document.source_type,
                        metadata={"status": document.status, "semantic": True},
                    )
                )
            elif kind == "note" and owner_id in notes:
                note = notes[owner_id]
                results.append(
                    SearchResult(
                        id=note.id,
                        kind="note",
                        title=note.title,
                        snippet=text[:500],
                        score=round(score, 4),
                        note_id=note.id,
                        metadata={"semantic": True},
                    )
                )
        results.sort(key=lambda item: item.score, reverse=True)
        return results[:limit]

    # ---- entity ------------------------------------------------------------
    def entities(self, user_id: str, query: str, limit: int = 20) -> list[SearchResult]:
        needle = f"%{query.strip()}%"
        entities = self.db.scalars(
            select(Entity)
            .where(
                Entity.user_id == user_id,
                Entity.type.notin_(["Document", "Note"]),
                or_(
                    Entity.name.ilike(needle),
                    Entity.description.ilike(needle),
                    Entity.aliases_json.ilike(needle),
                ),
            )
            .order_by(Entity.mention_count.desc())
            .limit(limit)
        ).all()
        return [
            SearchResult(
                id=entity.id,
                kind="entity",
                title=entity.name,
                snippet=_snippet(entity.description or "", query),
                score=round(1.0 + entity.confidence + min(entity.mention_count, 20) * 0.02, 3),
                entity_id=entity.id,
                metadata={"type": entity.type, "mention_count": entity.mention_count},
            )
            for entity in entities
        ]

    # ---- graph -------------------------------------------------------------
    def graph(
        self,
        user_id: str,
        query: str = "",
        entity_id: str | None = None,
        limit: int = 20,
    ) -> list[SearchResult]:
        seed_ids: list[str] = []
        if entity_id:
            entity = self.db.scalar(
                select(Entity).where(Entity.id == entity_id, Entity.user_id == user_id)
            )
            if entity:
                seed_ids.append(entity.id)
        elif query:
            seeds = self.db.scalars(
                select(Entity)
                .where(
                    Entity.user_id == user_id,
                    Entity.type.notin_(["Document", "Note"]),
                    or_(Entity.name.ilike(f"%{query}%"), Entity.aliases_json.ilike(f"%{query}%")),
                )
                .order_by(Entity.mention_count.desc())
                .limit(5)
            ).all()
            seed_ids = [entity.id for entity in seeds]
        if not seed_ids:
            return []

        relationships = self.db.scalars(
            select(Relationship).where(
                Relationship.user_id == user_id,
                Relationship.status == "accepted",
                or_(
                    Relationship.source_id.in_(seed_ids),
                    Relationship.target_id.in_(seed_ids),
                ),
            ).limit(limit * 4)
        ).all()
        node_ids = set(seed_ids)
        for rel in relationships:
            node_ids.add(rel.source_id)
            node_ids.add(rel.target_id)
        nodes = {
            entity.id: entity
            for entity in self.db.scalars(
                select(Entity).where(Entity.id.in_(node_ids), Entity.user_id == user_id)
            ).all()
        }
        results: list[SearchResult] = []
        seen: set[str] = set()
        for rel in relationships:
            neighbor_id = rel.target_id if rel.source_id in seed_ids else rel.source_id
            if neighbor_id in seen or neighbor_id not in nodes:
                continue
            seen.add(neighbor_id)
            entity = nodes[neighbor_id]
            direction = "outgoing" if rel.source_id in seed_ids else "incoming"
            results.append(
                SearchResult(
                    id=entity.id,
                    kind="entity",
                    title=entity.name,
                    snippet=rel.evidence[:300],
                    score=round(rel.confidence, 3),
                    entity_id=entity.id,
                    metadata={
                        "type": entity.type,
                        "relationship": rel.type,
                        "direction": direction,
                        "via": [nodes[seed_id].name for seed_id in seed_ids if seed_id in nodes],
                        "relationship_id": rel.id,
                    },
                )
            )
            if len(results) >= limit:
                break
        return results

    # ---- hybrid ------------------------------------------------------------
    def hybrid(
        self,
        user_id: str,
        query: str,
        limit: int = 20,
        entity_id: str | None = None,
    ) -> SearchResponse:
        started = time.perf_counter()
        if not query.strip():
            graph = self.graph(user_id, "", entity_id, limit)
            return SearchResponse(
                query=query, mode="hybrid", results=graph, total=len(graph),
                took_ms=round((time.perf_counter() - started) * 1000, 2),
                facets={"entity": len(graph)} if graph else {},
            )
        keyword = self.keyword(user_id, query, limit * 2)
        semantic = self.semantic(user_id, query, limit * 2, entity_id)
        entity = self.entities(user_id, query, limit)
        graph = self.graph(user_id, query, entity_id, limit) if entity_id else []

        lists = [keyword, semantic, entity, graph]
        merged: dict[tuple[str, str], dict] = {}
        for results in lists:
            for rank, result in enumerate(results):
                key = (result.kind, result.id)
                contribution = 1.0 / (60 + rank + 1)
                if key not in merged:
                    merged[key] = {"result": result, "rrf": contribution, "hits": 1}
                else:
                    merged[key]["rrf"] += contribution
                    merged[key]["hits"] += 1
        ranked = sorted(
            merged.values(),
            key=lambda item: (item["rrf"], item["result"].score),
            reverse=True,
        )[:limit]
        final_results = []
        for item in ranked:
            result: SearchResult = item["result"]
            result.score = round(item["rrf"] * 100, 4)
            result.metadata = {
                **result.metadata,
                "matched_by": item["hits"],
                "rrf": round(item["rrf"], 5),
            }
            final_results.append(result)
        facets: dict[str, int] = defaultdict(int)
        for result in final_results:
            facets[result.kind] += 1
        return SearchResponse(
            query=query,
            mode="hybrid",
            results=final_results,
            total=len(final_results),
            took_ms=round((time.perf_counter() - started) * 1000, 2),
            facets=dict(facets),
        )

    def run(
        self,
        user_id: str,
        query: str,
        mode: str = "hybrid",
        limit: int = 20,
        entity_id: str | None = None,
    ) -> SearchResponse:
        started = time.perf_counter()
        if mode == "keyword":
            results = self.keyword(user_id, query, limit)
        elif mode == "semantic":
            results = self.semantic(user_id, query, limit, entity_id)
        elif mode == "entity":
            results = self.entities(user_id, query, limit)
        elif mode == "graph":
            results = self.graph(user_id, query, entity_id, limit)
        else:
            return self.hybrid(user_id, query, limit, entity_id)
        facets: dict[str, int] = defaultdict(int)
        for result in results:
            facets[result.kind] += 1
        return SearchResponse(
            query=query,
            mode=mode,
            results=results,
            total=len(results),
            took_ms=round((time.perf_counter() - started) * 1000, 2),
            facets=dict(facets),
        )
