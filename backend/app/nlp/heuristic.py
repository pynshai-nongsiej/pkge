from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from app.nlp.lexicon import (
    BOOKS,
    COMMON_CAPITALIZED,
    CONCEPT_SUFFIXES,
    CONCEPTS,
    DATE_RE,
    LOCATIONS,
    ORG_SUFFIXES,
    ORGANIZATIONS,
    PEOPLE,
    PERSON_CUES,
    PROGRAMMING_LANGUAGES,
    TECHNOLOGIES,
)
from app.nlp.normalize import (
    extract_keywords,
    normalize_name,
    normalize_text,
    split_sentences,
    summarize_text,
)
from app.nlp.types import ExtractedEntity, ExtractedRelationship, ExtractionResult

# A token may contain internal dots (Next.js, D3.js) but never a trailing dot,
# which prevents names from spanning sentence boundaries.
_NAME_TOKEN = r"[A-Z][A-Za-z0-9'’\-]*(?:\.[A-Za-z0-9]+)*"
CAPITAL_RUN = re.compile(
    r"(?<![\w])("
    + _NAME_TOKEN
    + r"(?:\s+(?:(?:of|the|de|van|von|der|la|le|da|&)\s+)?"
    + _NAME_TOKEN
    + r"){0,4}"
    r")(?![\w])"
)

CASE_SENSITIVE_TECHS = {"Go", "R", "C"}

GENERIC_KEYWORDS = {
    "framework", "project", "system", "example", "using", "used", "based", "data",
    "information", "content", "document", "note", "section", "chapter", "thing",
    "things", "work", "works", "case", "cases", "part", "parts", "way", "ways",
}
CONCEPT_PHRASE = re.compile(
    r"(?<![\w])([a-z][a-z\-]+(?:\s+[a-z][a-z\-]+){0,2}\s+"
    r"(?:" + "|".join(CONCEPT_SUFFIXES) + r"))(?![\w])",
    re.IGNORECASE,
)
PROJECT_RE = re.compile(r"(?<![\w])Project\s+([A-Z][A-Za-z0-9\-]{1,40})")

MAX_ENTITIES = 120
MAX_RELATIONSHIPS = 200
MAX_SENTENCES = 600

STOP_CAPS = COMMON_CAPITALIZED | {
    "It", "Its", "Their", "Our", "Your", "His", "Her", "My", "Not", "No", "Yes",
    "One", "Two", "Three", "First", "Second", "Third", "Next", "Finally", "Also",
    "Thus", "Therefore", "For", "With", "Without", "Within", "Between", "Among",
}


@dataclass(frozen=True)
class RelationRule:
    type: str
    pattern: re.Pattern[str]
    direction: str  # active | passive
    confidence: float


RELATION_RULES = [
    RelationRule("AUTHORED", re.compile(r"\b(?:was|were|is|are)\s+(?:written|authored|published)\s+by\b", re.I), "passive", 0.88),
    RelationRule("CREATED", re.compile(r"\b(?:was|were|is|are|had been)\s+(?:created|developed|built|designed|invented|co-created)\s+by\b", re.I), "passive", 0.88),
    RelationRule("FOUNDED", re.compile(r"\b(?:was|were)\s+(?:founded|co-founded|established)\s+by\b", re.I), "passive", 0.87),
    RelationRule("USES", re.compile(r"\b(?:is|was|are|were)\s+(?:built|implemented|powered)\s+(?:with|using|by|on)\b", re.I), "passive", 0.8),
    RelationRule("CREATED", re.compile(r"\b(?:created|developed|built|designed|invented|co-created)\b", re.I), "active", 0.82),
    RelationRule("FOUNDED", re.compile(r"\b(?:founded|co-founded|established)\b", re.I), "active", 0.82),
    RelationRule("AUTHORED", re.compile(r"\b(?:authored|wrote|published)\b", re.I), "active", 0.82),
    RelationRule("WORKS_AT", re.compile(r"\b(?:works?|worked|working|is employed|was employed|joined)\s+(?:at|for)\b", re.I), "active", 0.8),
    RelationRule("USES", re.compile(r"\b(?:uses?|used|using|depends on|relies on)\b", re.I), "active", 0.78),
    RelationRule("ACQUIRED", re.compile(r"\b(?:acquired|bought)\b", re.I), "active", 0.82),
    RelationRule("PART_OF", re.compile(r"\b(?:is|are|was|were)\s+(?:part of|a component of|included in)\b", re.I), "active", 0.8),
    RelationRule("BELONGS_TO", re.compile(r"\b(?:belongs? to|is a member of|is affiliated with)\b", re.I), "active", 0.78),
    RelationRule("LOCATED_IN", re.compile(r"\b(?:is|are|was|were)\s+(?:located in|based in|headquartered in|situated in)\b", re.I), "active", 0.8),
    RelationRule("OCCURRED_AT", re.compile(r"\b(?:occurred|happened|took place|was held)\s+(?:at|in|on)\b", re.I), "active", 0.76),
    RelationRule("KNOWS", re.compile(r"\b(?:knows|knew|met|worked with|collaborated with)\b", re.I), "active", 0.72),
    RelationRule("DERIVED_FROM", re.compile(r"\b(?:derived from|based on|inspired by|adapted from)\b", re.I), "active", 0.76),
    RelationRule("DISCUSSES", re.compile(r"\b(?:discusses|discussed|covers|explores|explains|describes)\b", re.I), "active", 0.72),
    RelationRule("RELATED_TO", re.compile(r"\b(?:is|are|was|were)\s+(?:related to|associated with|connected to)\b", re.I), "active", 0.68),
]


def _sentence_at(text: str, offset: int) -> str:
    start = text.rfind("\n", 0, offset)
    start = max(start, text.rfind(". ", 0, offset), text.rfind("! ", 0, offset), text.rfind("? ", 0, offset))
    start = max(start + 1, 0)
    ends = [pos for pos in (text.find(". ", offset), text.find("! ", offset), text.find("? ", offset), text.find("\n", offset)) if pos != -1]
    end = min(ends) + 1 if ends else min(len(text), offset + 400)
    return text[start:end].strip()[:600]


def _add_entity(
    found: dict[tuple[str, str], ExtractedEntity],
    name: str,
    entity_type: str,
    confidence: float,
    evidence: str,
) -> None:
    name = re.sub(r"\s+", " ", name).strip(" \t\n,;:.()[]\"'“”")
    if not name or len(name) < 2 or len(name) > 120:
        return
    key = (normalize_name(name), entity_type)
    if not key[0]:
        return
    existing = found.get(key)
    if existing:
        existing.confidence = max(existing.confidence, confidence)
        if not existing.evidence and evidence:
            existing.evidence = evidence
        return
    if len(found) >= MAX_ENTITIES:
        return
    found[key] = ExtractedEntity(
        name=name, type=entity_type, confidence=confidence, evidence=evidence[:600]
    )


def _scan_lexicon(
    text: str,
    found: dict[tuple[str, str], ExtractedEntity],
    mapping: dict[str, str] | set[str],
    entity_type: str,
    confidence: float,
) -> None:
    items = mapping.items() if isinstance(mapping, dict) else [(item, item) for item in mapping]
    # longest first so "machine learning" wins over "learning"
    for key, canonical in sorted(items, key=lambda pair: len(pair[0]), reverse=True):
        flags = 0 if canonical in CASE_SENSITIVE_TECHS else re.IGNORECASE
        pattern = re.compile(r"(?<![\w])" + re.escape(key) + r"(?![\w])", flags)
        match = pattern.search(text)
        if match:
            _add_entity(found, canonical, entity_type, confidence, _sentence_at(text, match.start()))


def _is_org(name: str) -> tuple[bool, str]:
    lowered = name.lower().strip(" .,")
    last = lowered.split()[-1] if lowered.split() else ""
    if last in ORG_SUFFIXES:
        if last in {"inc", "inc.", "corp", "corp.", "corporation", "ltd", "ltd.", "llc", "gmbh"}:
            return True, "Company"
        return True, "Organization"
    return False, "Organization"


def _classify_capitalized(name: str, sentence: str) -> tuple[str, float] | None:
    cleaned = name.strip()
    lowered = cleaned.lower()
    if lowered in TECHNOLOGIES:
        canonical = TECHNOLOGIES[lowered]
        return ("ProgrammingLanguage" if canonical in PROGRAMMING_LANGUAGES else "Technology", 0.9)
    if cleaned in PEOPLE:
        return "Person", 0.92
    if cleaned in LOCATIONS:
        return "Location", 0.85
    if lowered in ORGANIZATIONS:
        return "Organization", 0.9
    if cleaned in BOOKS:
        return "Book", 0.85

    is_org, org_type = _is_org(cleaned)
    if is_org:
        return org_type, 0.78

    if any(suffix in lowered.split() for suffix in ("learning", "intelligence", "graph", "database", "computing", "analytics")):
        return "Concept", 0.68

    tokens = cleaned.split()
    connectors = {"van", "von", "de", "der", "la", "le", "da"}
    if any(token.lower() in connectors for token in tokens):
        return "Person", 0.7

    sentence_lower = sentence.lower()
    has_person_cue = any(cue in sentence_lower for cue in PERSON_CUES)
    if has_person_cue and 2 <= len(tokens) <= 4:
        # Unknown two-part names in a person context are likely people, but keep
        # confidence modest and never auto-merge them with other entities.
        return "Person", 0.6

    if lowered.startswith("project "):
        return "Project", 0.8

    if 2 <= len(tokens) <= 4:
        return "Concept", 0.6
    if cleaned.isupper() and 2 <= len(cleaned) <= 8:
        return "Concept", 0.55
    return None


def _extract_entities(text: str) -> tuple[dict[tuple[str, str], ExtractedEntity], list[str]]:
    found: dict[tuple[str, str], ExtractedEntity] = {}

    technologies = {
        key: value for key, value in TECHNOLOGIES.items() if value not in PROGRAMMING_LANGUAGES
    }
    languages = {
        key: value for key, value in TECHNOLOGIES.items() if value in PROGRAMMING_LANGUAGES
    }
    _scan_lexicon(text, found, technologies, "Technology", 0.9)
    _scan_lexicon(text, found, languages, "ProgrammingLanguage", 0.92)
    _scan_lexicon(text, found, PEOPLE, "Person", 0.92)
    _scan_lexicon(text, found, ORGANIZATIONS, "Organization", 0.88)
    _scan_lexicon(text, found, LOCATIONS, "Location", 0.84)
    _scan_lexicon(text, found, BOOKS, "Book", 0.84)
    _scan_lexicon(text, found, CONCEPTS, "Concept", 0.86)

    counts = Counter()
    for match in CAPITAL_RUN.finditer(text):
        raw = match.group(1).strip()
        cleaned = re.sub(r"^(?:The|A|An)\s+", "", raw).strip(" .,:;!?()[]\"'“”")
        if not cleaned:
            continue
        tokens = cleaned.split()
        if all(token in STOP_CAPS for token in tokens):
            continue
        if len(tokens) == 1 and cleaned in STOP_CAPS:
            continue
        counts[cleaned.lower()] += 1
        if len(tokens) == 1 and counts[cleaned.lower()] < 2 and not cleaned.isupper():
            # Single capitalized words are usually sentence starts; require repetition.
            continue
        sentence = _sentence_at(text, match.start())
        classification = _classify_capitalized(cleaned, sentence)
        if not classification:
            continue
        entity_type, confidence = classification
        _add_entity(found, cleaned, entity_type, confidence, sentence)

    for match in PROJECT_RE.finditer(text):
        _add_entity(found, f"Project {match.group(1)}", "Project", 0.82, _sentence_at(text, match.start()))

    date_count = 0
    for match in re.finditer(DATE_RE, text):
        if date_count >= 5:
            break
        _add_entity(found, match.group(0), "Date", 0.9, _sentence_at(text, match.start()))
        date_count += 1

    keywords = extract_keywords(text, limit=10)
    existing_names = {key[0] for key in found}
    entity_tokens = {
        token
        for key in found
        for token in re.findall(r"[a-z0-9]+", key[0])
    }
    added_keywords = 0
    for word in keywords:
        normalized = normalize_name(word)
        if (
            not normalized
            or normalized in existing_names
            or normalized in entity_tokens
            or normalized in GENERIC_KEYWORDS
            or len(word) < 4
        ):
            continue
        pattern = re.compile(r"(?<![\w])" + re.escape(word) + r"(?![\w])", re.IGNORECASE)
        occurrences = len(pattern.findall(text))
        if occurrences < 2:
            continue
        _add_entity(found, word.capitalize(), "Keyword", 0.5, _sentence_at(text, pattern.search(text).start()))  # type: ignore[union-attr]
        added_keywords += 1
        if added_keywords >= 3:
            break

    return found, keywords


def _entity_spans(sentence: str, entities: list[ExtractedEntity]) -> list[tuple[int, int, ExtractedEntity]]:
    spans: list[tuple[int, int, ExtractedEntity]] = []
    lowered = sentence.lower()
    for entity in entities:
        names = [entity.name, *entity.aliases]
        for name in names:
            if not name or len(name) < 2:
                continue
            pattern = re.compile(r"(?<![\w])" + re.escape(name) + r"(?![\w])", re.IGNORECASE)
            for match in pattern.finditer(sentence):
                spans.append((match.start(), match.end(), entity))
    # longest match wins on overlap
    spans.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    chosen: list[tuple[int, int, ExtractedEntity]] = []
    for span in spans:
        if any(not (span[1] <= existing[0] or span[0] >= existing[1]) for existing in chosen):
            continue
        chosen.append(span)
    chosen.sort(key=lambda item: item[0])
    return chosen


def _extract_relationships(
    text: str, entities: list[ExtractedEntity]
) -> list[ExtractedRelationship]:
    by_name = {(normalize_name(e.name), e.type): e for e in entities}
    candidate_entities = [e for e in entities if e.type not in {"Date", "Keyword"}]
    if not candidate_entities:
        return []

    relationships: list[ExtractedRelationship] = []
    seen: set[tuple[str, str, str, str]] = set()

    for sentence in split_sentences(text)[:MAX_SENTENCES]:
        spans = _entity_spans(sentence, candidate_entities)
        if len(spans) < 2:
            continue
        for rule in RELATION_RULES:
            for cue in rule.pattern.finditer(sentence):
                if rule.direction == "active":
                    # Do not also emit the active direction of a passive
                    # construction ("X was created by Y").
                    prefix = sentence[max(0, cue.start() - 30) : cue.start()].lower()
                    if re.search(r"\b(was|were|is|are|had been|been)\s+$", prefix):
                        continue
                    if re.match(r"\s+by\b", sentence[cue.end() :], re.IGNORECASE):
                        continue
                before = [s for s in spans if s[1] <= cue.start()]
                after = [s for s in spans if s[0] >= cue.end()]
                if not before or not after:
                    continue
                left = max(before, key=lambda s: s[1])
                right = min(after, key=lambda s: s[0])
                if left[2].name.lower() == right[2].name.lower():
                    continue
                if rule.direction == "passive":
                    source, target = right[2], left[2]
                else:
                    source, target = left[2], right[2]
                evidence = sentence.strip()[:500]
                key = (source.name.lower(), target.name.lower(), rule.type, evidence.lower())
                if key in seen:
                    continue
                seen.add(key)
                relationships.append(
                    ExtractedRelationship(
                        source_name=source.name,
                        source_type=source.type,
                        target_name=target.name,
                        target_type=target.type,
                        type=rule.type,
                        confidence=round(rule.confidence, 2),
                        evidence=evidence,
                    )
                )
                if len(relationships) >= MAX_RELATIONSHIPS:
                    return relationships

    # Ensure every relationship endpoint exists as an entity (guards against
    # a span coming from an alias that was not itself registered).
    for rel in relationships:
        for name, entity_type in ((rel.source_name, rel.source_type), (rel.target_name, rel.target_type)):
            key = (normalize_name(name), entity_type)
            if key not in by_name:
                by_name[key] = ExtractedEntity(name=name, type=entity_type, confidence=0.6)
    return relationships


def extract_heuristic(raw_text: str) -> ExtractionResult:
    text = normalize_text(raw_text)
    if not text:
        return ExtractionResult()
    found, keywords = _extract_entities(text)
    entities = list(found.values())
    relationships = _extract_relationships(text, entities)
    entity_names = [e.name for e in entities]
    summary = summarize_text(text, entity_names)
    return ExtractionResult(
        entities=entities,
        relationships=relationships,
        keywords=keywords[:12],
        summary=summary,
    )
