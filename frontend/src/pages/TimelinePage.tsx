import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  Boxes,
  FileText,
  GitBranch,
  History,
  StickyNote,
  Sparkles,
} from "lucide-react";
import clsx from "clsx";
import { api } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { PageHeader } from "@/components/ui/PageHeader";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingBlock } from "@/components/ui/Spinner";
import { Pagination } from "@/components/ui/Pagination";
import { formatDate, formatDateTime } from "@/lib/format";
import type { TimelineEvent } from "@/types";

const FILTERS = [
  { value: "", label: "All activity" },
  { value: "document", label: "Documents" },
  { value: "note", label: "Notes" },
  { value: "entity", label: "Entities" },
  { value: "relationship", label: "Relationships" },
  { value: "discovery", label: "Discoveries" },
];

function eventMeta(type: string) {
  if (type.startsWith("document")) return { icon: FileText, color: "#38bdf8" };
  if (type.startsWith("note")) return { icon: StickyNote, color: "#f5b34a" };
  if (type.startsWith("entity")) return { icon: Boxes, color: "#7c5cff" };
  if (type.startsWith("relationship")) return { icon: GitBranch, color: "#2dd4bf" };
  if (type.startsWith("discovery")) return { icon: Sparkles, color: "#a78bfa" };
  return { icon: Activity, color: "#8b98ad" };
}

function eventLink(event: TimelineEvent): string | null {
  if (!event.resource_id) return null;
  if (event.resource_type === "document") return `/documents/${event.resource_id}`;
  if (event.resource_type === "note") return `/notes/${event.resource_id}`;
  if (event.resource_type === "entity") return `/entities/${event.resource_id}`;
  return null;
}

export function TimelinePage() {
  const [filter, setFilter] = useState("");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [offset, setOffset] = useState(0);
  const limit = 40;

  const { data, loading, error } = useAsync(
    () =>
      api.timeline({
        event_type: filter || undefined,
        from: fromDate ? `${fromDate}T00:00:00` : undefined,
        to: toDate ? `${toDate}T23:59:59` : undefined,
        limit,
        offset,
      }),
    [filter, fromDate, toDate, offset],
  );

  const grouped = useMemo(() => {
    const groups: Array<{ date: string; events: TimelineEvent[] }> = [];
    for (const event of data?.items || []) {
      const day = (event.occurred_at || event.created_at).slice(0, 10);
      const last = groups[groups.length - 1];
      if (last && last.date === day) last.events.push(event);
      else groups.push({ date: day, events: [event] });
    }
    return groups;
  }, [data]);

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow="History"
        title="Timeline"
        description="A chronological record of ingestion, extraction, editing, and discovery."
      />

      <div className="mb-3 flex flex-wrap gap-1.5">
        {FILTERS.map((item) => (
          <button
            key={item.value}
            onClick={() => {
              setFilter(item.value);
              setOffset(0);
            }}
            className={clsx(
              "rounded-lg border px-3 py-1.5 text-xs font-semibold transition",
              filter === item.value
                ? "border-accent/40 bg-accent/15 text-white"
                : "border-white/[0.07] bg-white/[0.02] text-ink-400 hover:text-ink-200",
            )}
          >
            {item.label}
          </button>
        ))}
      </div>

      <div className="mb-4 flex flex-wrap items-end gap-2">
        <div>
          <label className="label" htmlFor="timeline-from">From</label>
          <input
            id="timeline-from"
            type="date"
            className="input w-auto py-1.5 text-xs"
            value={fromDate}
            max={toDate || undefined}
            onChange={(event) => {
              setFromDate(event.target.value);
              setOffset(0);
            }}
          />
        </div>
        <div>
          <label className="label" htmlFor="timeline-to">To</label>
          <input
            id="timeline-to"
            type="date"
            className="input w-auto py-1.5 text-xs"
            value={toDate}
            min={fromDate || undefined}
            onChange={(event) => {
              setToDate(event.target.value);
              setOffset(0);
            }}
          />
        </div>
        {(fromDate || toDate) && (
          <button
            className="btn-ghost mb-0.5 px-2.5 py-1.5 text-xs"
            onClick={() => {
              setFromDate("");
              setToDate("");
              setOffset(0);
            }}
          >
            Clear dates
          </button>
        )}
      </div>

      {loading && !data ? (
        <LoadingBlock label="Loading timeline…" />
      ) : error && !data ? (
        <div className="panel p-8 text-center text-sm text-rose">{error}</div>
      ) : data && data.items.length === 0 ? (
        <div className="panel">
          <EmptyState icon={<History size={24} />} title="No activity yet" description="Events appear as you ingest content, edit notes, and run analyses." />
        </div>
      ) : (
        <>
          <div className="space-y-6">
            {grouped.map((group) => (
              <div key={group.date}>
                <div className="mb-2 flex items-center gap-3">
                  <span className="text-xs font-semibold text-ink-300">{formatDate(group.date)}</span>
                  <span className="h-px flex-1 bg-white/[0.06]" />
                  <span className="text-[10px] text-ink-600">{group.events.length} events</span>
                </div>
                <div className="relative space-y-1.5 before:absolute before:bottom-2 before:left-[19px] before:top-2 before:w-px before:bg-white/[0.06]">
                  {group.events.map((event) => {
                    const meta = eventMeta(event.event_type);
                    const link = eventLink(event);
                    const content = (
                      <div className="flex items-start gap-3 rounded-xl border border-transparent px-1 py-2 transition hover:border-white/[0.06] hover:bg-white/[0.02]">
                        <div
                          className="z-10 flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-white/[0.08] bg-ink-850"
                          style={{ color: meta.color }}
                        >
                          <meta.icon size={15} />
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <p className="text-sm font-medium text-ink-100">{event.title}</p>
                            <span className="chip">{event.event_type.replace(/_/g, " ")}</span>
                          </div>
                          {event.description && <p className="mt-0.5 text-xs text-ink-500">{event.description}</p>}
                        </div>
                        <span className="shrink-0 text-[10px] text-ink-600">{formatDateTime(event.occurred_at || event.created_at)}</span>
                      </div>
                    );
                    return link ? (
                      <Link key={event.id} to={link}>{content}</Link>
                    ) : (
                      <div key={event.id}>{content}</div>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
          {data && <Pagination total={data.total} limit={limit} offset={offset} onChange={setOffset} />}
        </>
      )}
    </div>
  );
}
