from __future__ import annotations

import json
import re
from difflib import SequenceMatcher

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models import Document, Entity, Mention, Note, Relationship
from app.nlp.normalize import normalize_name

logger = get_logger(__name__)

SYSTEM_TYPES = {"Document", "Note"}
MAX_ALIASES = 20


def _aliases(entity: Entity) -> list[str]:
    try:
        value = json.loads(entity.aliases_json or "[]")
        return [str(v) for v in value] if isinstance(value, list) else []
    except json.JSONDecodeError:
        return []


def _save_aliases(entity: Entity, aliases: list[str]) -> None:
    unique: list[str] = []
    for alias in aliases:
        alias = alias.strip()[:300]
        if alias and alias.lower() != entity.name.lower() and alias not in unique:
            unique.append(alias)
    entity.aliases_json = json.dumps(unique[:MAX_ALIASES])


def resolve_entity(
    db: Session,
    user_id: str,
    name: str,
    entity_type: str,
    confidence: float = 0.7,
    aliases: list[str] | None = None,
    description: str | None = None,
) -> Entity:
    """Exact-normalized and alias resolution only.

    Similar-looking names are never auto-merged; they are surfaced as
    duplicate suggestions for explicit user confirmation.
    """
    normalized = normalize_name(name)
    if not normalized:
        raise ValueError("Entity name is empty after normalization")

    existing = db.scalar(
        select(Entity).where(
            Entity.user_id == user_id,
            Entity.normalized_name == normalized,
            Entity.type == entity_type,
        )
    )
    if existing is None:
        # Alias match: only an exact alias for the same type is merged.
        candidates = db.scalars(
            select(Entity).where(Entity.user_id == user_id, Entity.type == entity_type)
        ).all()
        for candidate in candidates:
            candidate_aliases = {normalize_name(a) for a in _aliases(candidate)}
            if normalized in candidate_aliases:
                existing = candidate
                break

    if existing:
        existing.confidence = max(existing.confidence, confidence)
        current_aliases = _aliases(existing)
        changed = False
        for alias in [name, *(aliases or [])]:
            if alias and alias.lower() != existing.name.lower() and alias not in current_aliases:
                current_aliases.append(alias)
                changed = True
        if changed:
            _save_aliases(existing, current_aliases)
        if description and not existing.description:
            existing.description = description[:5000]
        return existing

    entity = Entity(
        user_id=user_id,
        name=name.strip()[:300],
        normalized_name=normalized,
        type=entity_type,
        confidence=max(0.0, min(1.0, confidence)),
        description=(description or "")[:5000] or None,
        aliases_json=json.dumps(aliases or []),
    )
    db.add(entity)
    db.flush()
    return entity


def record_mention(
    db: Session,
    entity: Entity,
    user_id: str,
    evidence: str,
    confidence: float,
    document_id: str | None = None,
    note_id: str | None = None,
    chunk_id: str | None = None,
) -> Mention:
    mention = Mention(
        entity_id=entity.id,
        user_id=user_id,
        document_id=document_id,
        note_id=note_id,
        chunk_id=chunk_id,
        evidence=evidence[:2000],
        confidence=confidence,
    )
    db.add(mention)
    entity.mention_count += 1
    if not entity.description and evidence:
        entity.description = evidence[:500]
    return mention


def ensure_source_entity(
    db: Session,
    user_id: str,
    source_type: str,
    source_id: str,
    title: str,
    description: str = "",
) -> Entity:
    """Get or create the graph node representing a Document or Note itself."""
    if source_type == "Document":
        entity = db.scalar(
            select(Entity).where(
                Entity.user_id == user_id, Entity.document_id == source_id, Entity.type == "Document"
            )
        )
    else:
        entity = db.scalar(
            select(Entity).where(
                Entity.user_id == user_id, Entity.note_id == source_id, Entity.type == "Note"
            )
        )
    if entity:
        entity.name = title[:300]
        if description:
            entity.description = description[:5000]
        return entity

    suffix = source_id[:8]
    normalized = f"{normalize_name(title)}::{source_type.lower()}::{suffix}"
    entity = Entity(
        user_id=user_id,
        name=title[:300],
        normalized_name=normalized[:300],
        type=source_type,
        description=(description or f"{source_type}: {title}")[:5000],
        aliases_json="[]",
        confidence=1.0,
        mention_count=1,
        document_id=source_id if source_type == "Document" else None,
        note_id=source_id if source_type == "Note" else None,
    )
    db.add(entity)
    db.flush()
    return entity


def find_duplicate_entities(db: Session, user_id: str, threshold: float = 0.86) -> list[dict]:
    entities = db.scalars(
        select(Entity)
        .where(Entity.user_id == user_id, Entity.type.notin_(SYSTEM_TYPES))
        .order_by(Entity.type, Entity.name)
    ).all()
    by_type: dict[str, list[Entity]] = {}
    for entity in entities:
        by_type.setdefault(entity.type, []).append(entity)

    suggestions: list[dict] = []
    for entity_type, group in by_type.items():
        for index, left in enumerate(group):
            for right in group[index + 1 :]:
                if left.normalized_name == right.normalized_name:
                    continue
                similarity = SequenceMatcher(None, left.normalized_name, right.normalized_name).ratio()
                left_aliases = {normalize_name(a) for a in _aliases(left)}
                right_aliases = {normalize_name(a) for a in _aliases(right)}
                alias_match = (
                    right.normalized_name in left_aliases
                    or left.normalized_name in right_aliases
                    or bool(left_aliases & right_aliases)
                )
                if similarity >= threshold or alias_match:
                    suggestions.append(
                        {
                            "source": left,
                            "target": right,
                            "similarity": round(similarity, 3),
                            "reason": "alias match" if alias_match else "similar normalized name",
                        }
                    )
    suggestions.sort(key=lambda item: item["similarity"], reverse=True)
    return suggestions[:50]


def merge_entities(db: Session, user_id: str, source_id: str, target_id: str) -> Entity:
    if source_id == target_id:
        raise ValueError("Cannot merge an entity into itself")
    source = db.scalar(select(Entity).where(Entity.id == source_id, Entity.user_id == user_id))
    target = db.scalar(select(Entity).where(Entity.id == target_id, Entity.user_id == user_id))
    if not source or not target:
        raise LookupError("Entity not found")
    if source.type != target.type:
        raise ValueError("Only entities of the same type can be merged")

    aliases = [*_aliases(target), source.name, *_aliases(source)]
    _save_aliases(target, aliases)
    target.confidence = max(source.confidence, target.confidence)
    target.mention_count += source.mention_count
    if not target.description and source.description:
        target.description = source.description

    db.execute(
        delete(Mention).where(Mention.entity_id == source.id)
    )
    # Move relationships, dropping self-loops and exact duplicates.
    relationships = db.scalars(
        select(Relationship).where(
            or_(Relationship.source_id == source.id, Relationship.target_id == source.id)
        )
    ).all()
    existing_keys = {
        (r.source_id, r.target_id, r.type)
        for r in db.scalars(select(Relationship).where(Relationship.user_id == user_id)).all()
    }
    for rel in relationships:
        new_source = target.id if rel.source_id == source.id else rel.source_id
        new_target = target.id if rel.target_id == source.id else rel.target_id
        if new_source == new_target:
            db.delete(rel)
            continue
        key = (new_source, new_target, rel.type)
        if key in existing_keys and (rel.source_id != target.id or rel.target_id != target.id):
            db.delete(rel)
            continue
        rel.source_id = new_source
        rel.target_id = new_target
        existing_keys.add(key)

    db.delete(source)
    db.flush()
    return target
