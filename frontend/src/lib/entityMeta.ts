export interface EntityTypeMeta {
  label: string;
  color: string;
  soft: string;
  ring: string;
}

const META: Record<string, EntityTypeMeta> = {
  Person: { label: "Person", color: "#7c5cff", soft: "rgba(124,92,255,0.16)", ring: "rgba(124,92,255,0.5)" },
  Organization: { label: "Organization", color: "#38bdf8", soft: "rgba(56,189,248,0.15)", ring: "rgba(56,189,248,0.5)" },
  Company: { label: "Company", color: "#38bdf8", soft: "rgba(56,189,248,0.15)", ring: "rgba(56,189,248,0.5)" },
  Location: { label: "Location", color: "#34d399", soft: "rgba(52,211,153,0.15)", ring: "rgba(52,211,153,0.5)" },
  Technology: { label: "Technology", color: "#2dd4bf", soft: "rgba(45,212,191,0.15)", ring: "rgba(45,212,191,0.5)" },
  ProgrammingLanguage: { label: "Language", color: "#f5b34a", soft: "rgba(245,179,74,0.15)", ring: "rgba(245,179,74,0.5)" },
  Book: { label: "Book", color: "#f472b6", soft: "rgba(244,114,182,0.15)", ring: "rgba(244,114,182,0.5)" },
  Event: { label: "Event", color: "#fb7185", soft: "rgba(251,113,133,0.15)", ring: "rgba(251,113,133,0.5)" },
  Concept: { label: "Concept", color: "#a78bfa", soft: "rgba(167,139,250,0.15)", ring: "rgba(167,139,250,0.5)" },
  Topic: { label: "Topic", color: "#c084fc", soft: "rgba(192,132,252,0.15)", ring: "rgba(192,132,252,0.5)" },
  Project: { label: "Project", color: "#22d3ee", soft: "rgba(34,211,238,0.15)", ring: "rgba(34,211,238,0.5)" },
  Date: { label: "Date", color: "#94a3b8", soft: "rgba(148,163,184,0.15)", ring: "rgba(148,163,184,0.5)" },
  Keyword: { label: "Keyword", color: "#8b98ad", soft: "rgba(139,152,173,0.15)", ring: "rgba(139,152,173,0.5)" },
  Document: { label: "Document", color: "#64748b", soft: "rgba(100,116,139,0.15)", ring: "rgba(100,116,139,0.5)" },
  Note: { label: "Note", color: "#facc15", soft: "rgba(250,204,21,0.15)", ring: "rgba(250,204,21,0.5)" },
};

export function entityMeta(type: string | undefined | null): EntityTypeMeta {
  return (type && META[type]) || { label: type || "Unknown", color: "#8b98ad", soft: "rgba(139,152,173,0.15)", ring: "rgba(139,152,173,0.5)" };
}

export const ENTITY_TYPES = [
  "Person", "Organization", "Company", "Location", "Technology", "ProgrammingLanguage",
  "Book", "Event", "Concept", "Topic", "Project", "Date", "Keyword",
];

export const RELATIONSHIP_TYPES = [
  "RELATED_TO", "MENTIONS", "DISCUSSES", "CREATED", "AUTHORED", "WORKS_AT", "USES",
  "BELONGS_TO", "LOCATED_IN", "PART_OF", "CONNECTED_TO", "DERIVED_FROM", "FOUNDED",
  "ACQUIRED", "KNOWS", "OCCURRED_AT", "DEPENDS_ON", "IS_A",
];

export function relationshipLabel(type: string): string {
  return type.replace(/_/g, " ").toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());
}

export const DISCOVERY_META: Record<string, { label: string; color: string; icon: string }> = {
  important_entity: { label: "Important entity", color: "#f5b34a", icon: "star" },
  connected_component: { label: "Connected component", color: "#34d399", icon: "network" },
  repeated_topic: { label: "Repeated topic", color: "#c084fc", icon: "repeat" },
  similar_documents: { label: "Similar documents", color: "#38bdf8", icon: "files" },
  entity_merge: { label: "Entity merge", color: "#f472b6", icon: "copy" },
  suggested_connection: { label: "Suggested connection", color: "#7c5cff", icon: "link" },
  missing_relationship: { label: "Missing relationship", color: "#2dd4bf", icon: "git-branch" },
  bridge_entity: { label: "Bridge entity", color: "#f5b34a", icon: "waypoints" },
  emerging_topic: { label: "Emerging topic", color: "#38bdf8", icon: "sparkles" },
  isolated_entity: { label: "Isolated entity", color: "#fb7185", icon: "circle-dashed" },
  community: { label: "Community", color: "#a78bfa", icon: "network" },
  duplicate_entity: { label: "Possible duplicate", color: "#f472b6", icon: "copy" },
};

export function discoveryMeta(kind: string) {
  return DISCOVERY_META[kind] || { label: kind.replace(/_/g, " "), color: "#8b98ad", icon: "sparkles" };
}
