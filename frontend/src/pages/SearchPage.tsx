import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  Boxes,
  FileText,
  GitBranch,
  Search,
  Sparkles,
  StickyNote,
  Timer,
  Layers,
} from "lucide-react";
import clsx from "clsx";
import { api } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { PageHeader } from "@/components/ui/PageHeader";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingBlock } from "@/components/ui/Spinner";
import { entityMeta } from "@/lib/entityMeta";
import type { SearchResult } from "@/types";

const MODES = [
  { id: "hybrid", label: "Hybrid", icon: Layers, hint: "Ranked fusion of every signal" },
  { id: "keyword", label: "Keyword", icon: Search, hint: "Exact text matches" },
  { id: "semantic", label: "Semantic", icon: Sparkles, hint: "Vector similarity" },
  { id: "entity", label: "Entity", icon: Boxes, hint: "Names, aliases, descriptions" },
  { id: "graph", label: "Graph", icon: GitBranch, hint: "Neighbours of matching entities" },
];

function resultLink(result: SearchResult): string {
  if (result.kind === "document") return `/documents/${result.document_id || result.id}`;
  if (result.kind === "note") return `/notes/${result.note_id || result.id}`;
  return `/entities/${result.entity_id || result.id}`;
}

function ResultIcon({ result }: { result: SearchResult }) {
  if (result.kind === "document") return <FileText size={17} />;
  if (result.kind === "note") return <StickyNote size={17} />;
  return <Boxes size={17} />;
}

export function SearchPage() {
  const [params, setParams] = useSearchParams();
  const [input, setInput] = useState(params.get("q") || "");
  const [submitted, setSubmitted] = useState(params.get("q") || "");
  const [mode, setMode] = useState(params.get("mode") || "hybrid");

  const { data, loading, error } = useAsync(
    () => (submitted.trim() ? api.search({ q: submitted.trim(), mode, limit: 30 }) : Promise.resolve(null)),
    [submitted, mode],
  );

  useEffect(() => {
    if (submitted.trim()) {
      setParams({ q: submitted, mode }, { replace: true });
    } else {
      setParams({}, { replace: true });
    }
  }, [submitted, mode, setParams]);

  const maxScore = useMemo(
    () => Math.max(0.0001, ...(data?.results.map((result) => result.score) || [0])),
    [data],
  );

  const submit = (event?: React.FormEvent) => {
    event?.preventDefault();
    setSubmitted(input);
  };

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow="Retrieval"
        title="Search"
        description="One query, five retrieval strategies. Results always link back to their source."
      />

      <div className="panel mb-4 p-4">
        <form onSubmit={submit} className="flex flex-col gap-2 sm:flex-row">
          <div className="relative flex-1">
            <Search size={18} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-ink-500" />
            <input
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder="Search documents, notes, entities, and connections…"
              className="input py-3 pl-11 text-base"
              autoFocus
            />
          </div>
          <button type="submit" className="btn-primary px-6">
            <Search size={16} /> Search
          </button>
        </form>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {MODES.map((item) => (
            <button
              key={item.id}
              onClick={() => setMode(item.id)}
              title={item.hint}
              className={clsx(
                "flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition",
                mode === item.id
                  ? "border-accent/40 bg-accent/15 text-white"
                  : "border-white/[0.07] bg-white/[0.02] text-ink-400 hover:text-ink-200",
              )}
            >
              <item.icon size={13} /> {item.label}
            </button>
          ))}
        </div>
        <p className="mt-2 text-[11px] text-ink-500">
          {MODES.find((item) => item.id === mode)?.hint}
          {mode === "semantic" && " · uses the configured embedding provider"}
        </p>
      </div>

      {loading ? (
        <LoadingBlock label="Searching…" />
      ) : error ? (
        <div className="panel p-8 text-center text-sm text-rose">{error}</div>
      ) : !submitted.trim() ? (
        <div className="panel">
          <EmptyState
            icon={<Search size={24} />}
            title="Search your knowledge"
            description="Try a person, a technology, a concept, or a phrase. Hybrid mode blends every signal."
            action={
              <div className="flex flex-wrap justify-center gap-2">
                {["Python", "machine learning", "knowledge graph"].map((suggestion) => (
                  <button
                    key={suggestion}
                    className="chip hover:text-white"
                    onClick={() => {
                      setInput(suggestion);
                      setSubmitted(suggestion);
                    }}
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            }
          />
        </div>
      ) : data && data.results.length === 0 ? (
        <div className="panel">
          <EmptyState
            icon={<Search size={24} />}
            title="No results"
            description={`Nothing matched “${submitted}” in ${mode} mode. Try another mode or a broader query.`}
          />
        </div>
      ) : data ? (
        <div>
          <div className="mb-3 flex flex-wrap items-center gap-3 text-xs text-ink-400">
            <span className="font-semibold text-white">{data.total} result{data.total === 1 ? "" : "s"}</span>
            <span className="flex items-center gap-1"><Timer size={12} /> {data.took_ms.toFixed(1)} ms</span>
            {Object.entries(data.facets).map(([kind, count]) => (
              <span key={kind} className="chip capitalize">{kind}: {count}</span>
            ))}
          </div>
          <div className="space-y-2.5">
            {data.results.map((result) => {
              const meta = result.kind === "entity" ? entityMeta(result.metadata?.type as string) : null;
              return (
                <Link
                  key={`${result.kind}-${result.id}`}
                  to={resultLink(result)}
                  className="panel panel-hover block p-4"
                >
                  <div className="flex items-start gap-3">
                    <div
                      className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg"
                      style={
                        meta
                          ? { background: meta.soft, color: meta.color }
                          : { background: "rgba(56,189,248,0.1)", color: "#38bdf8" }
                      }
                    >
                      <ResultIcon result={result} />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-sm font-semibold text-white">{result.title}</h3>
                        <span className="chip capitalize">{result.kind}</span>
                        {meta && <span className="chip" style={{ color: meta.color }}>{meta.label}</span>}
                        {typeof result.metadata?.relationship === "string" && (
                          <span className="chip uppercase">{String(result.metadata.relationship).replace(/_/g, " ")}</span>
                        )}
                      </div>
                      {result.snippet && (
                        <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-ink-400">{result.snippet}</p>
                      )}
                      {Array.isArray(result.metadata?.via) && (
                        <p className="mt-1 text-[10px] text-ink-500">
                          via {String((result.metadata.via as string[]).join(", "))}
                        </p>
                      )}
                      <div className="mt-2 flex items-center gap-2">
                        <div className="h-1 w-24 overflow-hidden rounded-full bg-white/[0.06]">
                          <div
                            className="h-full rounded-full bg-gradient-to-r from-accent to-mint"
                            style={{ width: `${Math.max(4, (result.score / maxScore) * 100)}%` }}
                          />
                        </div>
                        <span className="text-[10px] text-ink-500">score {result.score.toFixed(3)}</span>
                      </div>
                    </div>
                  </div>
                </Link>
              );
            })}
          </div>
        </div>
      ) : null}
    </div>
  );
}
