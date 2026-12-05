import { Link } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  Boxes,
  Cpu,
  FileText,
  GitBranch,
  Network,
  Plus,
  Sparkles,
  StickyNote,
  Upload,
  Waypoints,
} from "lucide-react";
import { api } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { PageHeader } from "@/components/ui/PageHeader";
import { StatCard } from "@/components/StatCard";
import { GrowthChart } from "@/components/GrowthChart";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingBlock } from "@/components/ui/Spinner";
import { StatusBadge } from "@/components/ui/Badge";
import { entityMeta, discoveryMeta } from "@/lib/entityMeta";
import { timeAgo, formatNumber } from "@/lib/format";
import type { TimelineEvent } from "@/types";

function eventIcon(type: string) {
  if (type.startsWith("document")) return FileText;
  if (type.startsWith("note")) return StickyNote;
  if (type.startsWith("entity")) return Boxes;
  if (type.startsWith("relationship")) return GitBranch;
  return Activity;
}

export function DashboardPage() {
  const { data, loading, error, reload } = useAsync(() => api.dashboard(), []);

  if (loading && !data) return <LoadingBlock label="Assembling your knowledge graph…" />;
  if (error && !data) {
    return (
      <div className="panel p-8 text-center">
        <p className="text-sm text-rose">{error}</p>
        <button className="btn-ghost mt-3" onClick={() => reload()}>Retry</button>
      </div>
    );
  }
  if (!data) return null;

  const { counts, system } = data;

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow="Overview"
        title="Your knowledge, connected"
        description="A live view of everything you have ingested, extracted, and discovered."
        actions={
          <>
            <Link to="/notes" className="btn-ghost">
              <Plus size={16} /> New note
            </Link>
            <Link to="/documents" className="btn-primary">
              <Upload size={16} /> Ingest content
            </Link>
          </>
        }
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Documents" value={formatNumber(counts.documents)} icon={<FileText size={16} />} hint={`${counts.chunks} indexed chunks`} to="/documents" accent="sky" />
        <StatCard label="Notes" value={formatNumber(counts.notes)} icon={<StickyNote size={16} />} hint={`${counts.tags} tags`} to="/notes" accent="amber" />
        <StatCard label="Entities" value={formatNumber(counts.entities)} icon={<Boxes size={16} />} hint={`${counts.entities} extracted concepts`} to="/entities" accent="accent" />
        <StatCard label="Relationships" value={formatNumber(counts.relationships)} icon={<GitBranch size={16} />} hint="Evidence-backed edges" to="/graph" accent="mint" />
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <div className="panel p-5">
            <GrowthChart data={data.growth} />
          </div>

          <div className="panel p-5">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <p className="section-title">Recent documents</p>
                <p className="mt-1 text-sm text-ink-400">Latest sources entering the graph</p>
              </div>
              <Link to="/documents" className="btn-subtle text-xs">
                View all <ArrowRight size={14} />
              </Link>
            </div>
            {data.recent_documents.length === 0 ? (
              <EmptyState
                icon={<FileText size={22} />}
                title="No documents yet"
                description="Upload a PDF, paste text, or import a URL to get started."
                action={<Link to="/documents" className="btn-primary"><Upload size={15} /> Add content</Link>}
              />
            ) : (
              <div className="space-y-2">
                {data.recent_documents.map((doc) => (
                  <Link
                    key={doc.id}
                    to={`/documents/${doc.id}`}
                    className="flex items-center gap-3 rounded-xl border border-white/[0.05] bg-white/[0.02] px-3.5 py-3 transition hover:border-white/[0.12] hover:bg-white/[0.04]"
                  >
                    <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky/10 text-sky">
                      <FileText size={16} />
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium text-white">{doc.title}</p>
                      <p className="text-[11px] text-ink-500">{doc.source_type} · {timeAgo(doc.created_at)}</p>
                    </div>
                    <StatusBadge status={doc.status} />
                  </Link>
                ))}
              </div>
            )}
          </div>

          <div className="panel p-5">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <p className="section-title">Recent activity</p>
                <p className="mt-1 text-sm text-ink-400">Everything that changed recently</p>
              </div>
              <Link to="/timeline" className="btn-subtle text-xs">
                Timeline <ArrowRight size={14} />
              </Link>
            </div>
            {data.recent_activity.length === 0 ? (
              <EmptyState icon={<Activity size={22} />} title="No activity yet" description="Your ingestion and editing history will appear here." />
            ) : (
              <div className="relative space-y-1 before:absolute before:bottom-2 before:left-[15px] before:top-2 before:w-px before:bg-white/[0.07]">
                {data.recent_activity.slice(0, 8).map((event: TimelineEvent) => {
                  const Icon = eventIcon(event.event_type);
                  return (
                    <div key={event.id} className="relative flex items-start gap-3 rounded-lg px-1 py-1.5">
                      <div className="z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-white/[0.08] bg-ink-850 text-ink-400">
                        <Icon size={14} />
                      </div>
                      <div className="min-w-0 flex-1 pt-1">
                        <p className="truncate text-sm text-ink-200">{event.title}</p>
                        <p className="truncate text-[11px] text-ink-500">{event.description || event.event_type}</p>
                      </div>
                      <span className="pt-1 text-[10px] text-ink-600">{timeAgo(event.created_at)}</span>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        <div className="space-y-4">
          <div className="panel p-5">
            <div className="mb-3 flex items-center justify-between">
              <p className="section-title">Top entities</p>
              <Link to="/entities" className="text-xs text-accent-soft hover:text-white">All</Link>
            </div>
            {data.top_entities.length === 0 ? (
              <p className="py-6 text-center text-sm text-ink-500">Entities appear after you ingest content.</p>
            ) : (
              <div className="space-y-1.5">
                {data.top_entities.map((entity) => {
                  const meta = entityMeta(entity.type);
                  return (
                    <Link
                      key={entity.id}
                      to={`/entities/${entity.id}`}
                      className="flex items-center gap-2.5 rounded-lg px-2 py-2 transition hover:bg-white/[0.04]"
                    >
                      <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: meta.color }} />
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-medium text-white">{entity.name}</p>
                        <p className="text-[11px] text-ink-500">{meta.label}</p>
                      </div>
                      <span className="rounded-md bg-white/[0.05] px-1.5 py-0.5 text-[10px] font-semibold text-ink-300">
                        {entity.mention_count}
                      </span>
                    </Link>
                  );
                })}
              </div>
            )}
          </div>

          <div className="panel p-5">
            <div className="mb-3 flex items-center justify-between">
              <p className="section-title">Discoveries</p>
              <Link to="/discoveries" className="text-xs text-accent-soft hover:text-white">Open</Link>
            </div>
            {data.discoveries.length === 0 ? (
              <p className="py-4 text-center text-sm text-ink-500">
                Run an analysis to surface hidden connections.
              </p>
            ) : (
              <div className="space-y-2">
                {data.discoveries.map((discovery) => {
                  const meta = discoveryMeta(discovery.kind);
                  return (
                    <Link
                      key={discovery.id}
                      to="/discoveries"
                      className="block rounded-lg border border-white/[0.05] bg-white/[0.02] px-3 py-2.5 transition hover:border-white/[0.12]"
                    >
                      <p className="text-[10px] font-semibold uppercase tracking-wide" style={{ color: meta.color }}>
                        {meta.label}
                      </p>
                      <p className="mt-0.5 line-clamp-2 text-sm text-ink-200">{discovery.title}</p>
                    </Link>
                  );
                })}
              </div>
            )}
          </div>

          <div className="panel p-5">
            <div className="mb-3 flex items-center gap-2">
              <Cpu size={15} className="text-ink-400" />
              <p className="section-title">System</p>
            </div>
            <div className="space-y-2.5 text-xs">
              <Row label="Graph store" value={system.graph_store === "neo4j" ? "Neo4j" : "SQL fallback"} icon={<Network size={12} />} />
              <Row label="Embeddings" value={system.embedding_provider} icon={<Waypoints size={12} />} />
              <Row label="Assistant" value={system.llm_configured ? system.llm_provider : "Extractive"} icon={<Sparkles size={12} />} />
              <Row label="NLP" value={system.spacy_available ? "spaCy" : "Heuristic"} icon={<Boxes size={12} />} />
              <Row label="Database" value={system.database} icon={<GitBranch size={12} />} />
            </div>
            <Link to="/settings" className="btn-ghost mt-4 w-full text-xs">
              View system details
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}

function Row({ label, value, icon }: { label: string; value: string; icon: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <span className="flex items-center gap-1.5 text-ink-500">{icon}{label}</span>
      <span className="truncate font-medium capitalize text-ink-200">{value}</span>
    </div>
  );
}
