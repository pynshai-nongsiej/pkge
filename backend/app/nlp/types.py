from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ExtractedEntity:
    name: str
    type: str
    confidence: float = 0.7
    aliases: list[str] = field(default_factory=list)
    evidence: str = ""


@dataclass
class ExtractedRelationship:
    source_name: str
    source_type: str
    target_name: str
    target_type: str
    type: str
    confidence: float
    evidence: str


@dataclass
class ExtractionResult:
    entities: list[ExtractedEntity] = field(default_factory=list)
    relationships: list[ExtractedRelationship] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    summary: str = ""

    def merge(self, other: "ExtractionResult") -> None:
        by_key = {(e.name.lower(), e.type): e for e in self.entities}
        for entity in other.entities:
            key = (entity.name.lower(), entity.type)
            if key in by_key:
                existing = by_key[key]
                existing.confidence = max(existing.confidence, entity.confidence)
                if not existing.evidence and entity.evidence:
                    existing.evidence = entity.evidence
            else:
                self.entities.append(entity)
                by_key[key] = entity
        self.relationships.extend(other.relationships)
        self.keywords = list(dict.fromkeys([*self.keywords, *other.keywords]))[:12]
