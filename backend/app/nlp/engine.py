from __future__ import annotations

from app.core.logging import get_logger
from app.nlp.heuristic import extract_heuristic
from app.nlp.spacy_engine import extract_with_spacy, spacy_available
from app.nlp.types import ExtractionResult

logger = get_logger(__name__)

__all__ = ["extract_knowledge", "spacy_available"]


def extract_knowledge(raw_text: str) -> ExtractionResult:
    """Combine deterministic extraction with spaCy when a model is available.

    The deterministic pass is always run so the application has full
    functionality on a lightweight machine without a downloaded spaCy model.
    """
    result = extract_heuristic(raw_text)
    spacy_result = extract_with_spacy(raw_text)
    if spacy_result.entities:
        result.merge(spacy_result)

    # Deduplicate relationships (spaCy adds entities that may create new
    # sentence matches, but we never derive relationships from co-occurrence).
    unique: list = []
    seen: set[tuple[str, str, str, str]] = set()
    for rel in result.relationships:
        key = (rel.source_name.lower(), rel.target_name.lower(), rel.type, rel.evidence.lower())
        if key in seen:
            continue
        seen.add(key)
        unique.append(rel)
    result.relationships = unique[:200]
    return result
