from __future__ import annotations

from functools import lru_cache

from app.core.logging import get_logger
from app.nlp.normalize import split_sentences
from app.nlp.types import ExtractedEntity, ExtractionResult

logger = get_logger(__name__)

LABEL_MAP = {
    "PERSON": "Person",
    "ORG": "Organization",
    "GPE": "Location",
    "LOC": "Location",
    "FAC": "Location",
    "DATE": "Date",
    "EVENT": "Event",
    "WORK_OF_ART": "Book",
    "PRODUCT": "Technology",
    "LANGUAGE": "Technology",
    "LAW": "Concept",
    "NORP": "Organization",
}


@lru_cache(maxsize=1)
def _load_model():  # type: ignore[no-untyped-def]
    try:
        import spacy  # type: ignore

        try:
            return spacy.load("en_core_web_sm")
        except OSError:
            logger.warning(
                "spaCy is installed but en_core_web_sm is missing; using heuristic NLP. "
                "Run: python -m spacy download en_core_web_sm"
            )
            return None
    except ImportError:
        logger.info("spaCy not installed; using deterministic heuristic NLP.")
        return None


def spacy_available() -> bool:
    return _load_model() is not None


def extract_with_spacy(raw_text: str) -> ExtractionResult:
    model = _load_model()
    if model is None or not raw_text.strip():
        return ExtractionResult()

    result = ExtractionResult()
    seen: set[tuple[str, str]] = set()
    try:
        doc = model(raw_text[:200_000])
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("spaCy extraction failed: %s", exc)
        return result

    sentences = split_sentences(raw_text[:200_000])
    for ent in doc.ents:
        entity_type = LABEL_MAP.get(ent.label_)
        if not entity_type:
            continue
        name = ent.text.strip()
        if len(name) < 2 or len(name) > 120:
            continue
        key = (name.lower(), entity_type)
        if key in seen:
            continue
        seen.add(key)
        sentence = ent.sent.text.strip() if ent.sent is not None else ""
        if not sentence:
            sentence = next((s for s in sentences if name.lower() in s.lower()), "")[:500]
        result.entities.append(
            ExtractedEntity(
                name=name,
                type=entity_type,
                confidence=0.85,
                evidence=sentence[:600],
            )
        )
        if len(result.entities) >= 100:
            break
    return result
