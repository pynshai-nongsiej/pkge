import { useState } from "react";
import { Compass, Loader2, Sparkles, ThumbsDown, ThumbsUp } from "lucide-react";
import clsx from "clsx";
import { api, ApiError } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { PageHeader } from "@/components/ui/PageHeader";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingBlock } from "@/components/ui/Spinner";
import { Pagination } from "@/components/ui/Pagination";
import { StatusBadge } from "@/components/ui/Badge";
import { toast } from "@/store/ui";
import { DISCOVERY_META, discoveryMeta } from "@/lib/entityMeta";
import { timeAgo, titleCase } from "@/lib/format";
import type { Discovery } from "@/types";

const STATUSES = ["new", "accepted", "dismissed"];
const KINDS = [
  { value: "", label: "All kinds" },
  ...Object.entries(DISCOVERY_META).map(([value, meta]) => ({ value, label: meta.label })),
];

export function DiscoveriesPage() {
  const [status, setStatus] = useState("new");
  const [kind, setKind] = useState("");
  const [offset, setOffset] = useState(0);
  const [analyzing, setAnalyzing] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const limit = 20;

  const { data, loading, error, reload } = useAsync(
    () => api.listDiscoveries({ status, kind: kind || undefined, limit, offset }),
    [status, kind, offset],
  );

  const analyze = async () => {
    setAnalyzing(true);
    try {
      const result = await api.analyzeDiscoveries();
      toast.success(
        result.created > 0
          ? `Analysis found ${result.created} new insight${result.created === 1 ? "" : "s"}.`
          : "Analysis complete — no new insights right now.",
      );
      setStatus("new");
      setOffset(0);
      void reload();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Analysis failed");
    } finally {
      setAnalyzing(false);
    }
  };

  const act = async (discovery: Discovery, action: "accept" | "dismiss") => {
    setBusyId(discovery.id);
    try {
      const result = action === "accept" ? await api.acceptDiscovery(discovery.id) : await api.dismissDiscovery(discovery.id);
      toast.success(result.message || (action === "accept" ? "Accepted." : "Dismissed."));
      void reload();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Action failed");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow="Serendipity"
        title="Discoveries"
        description="Hidden connections, bridge entities, and emerging topics surfaced from your graph."
        actions={
          <button className="btn-primary" onClick={analyze} disabled={analyzing}>
            {analyzing ? <Loader2 size={16} className="animate-spin" /> : <Sparkles size={16} />}
            {analyzing ? "Analyzing…" : "Run analysis"}
          </button>
        }
      />

      <div className="mb-4 flex flex-wrap items-center gap-1.5">
        {STATUSES.map((item) => (
          <button
            key={item}
            onClick={() => {
              setStatus(item);
              setOffset(0);
            }}
            className={clsx(
              "rounded-lg border px-3 py-1.5 text-xs font-semibold capitalize transition",
              status === item
                ? "border-accent/40 bg-accent/15 text-white"
                : "border-white/[0.07] bg-white/[0.02] text-ink-400 hover:text-ink-200",
            )}
          >
            {item}
          </button>
        ))}
        <select
          value={kind}
          onChange={(event) => {
            setKind(event.target.value);
            setOffset(0);
          }}
          className="input ml-auto w-auto py-1.5 text-xs"
          aria-label="Filter by discovery kind"
        >
          {KINDS.map((item) => (
            <option key={item.value} value={item.value}>{item.label}</option>
          ))}
        </select>
      </div>

      {loading && !data ? (
        <LoadingBlock label="Loading discoveries…" />
      ) : error && !data ? (
        <div className="panel p-8 text-center text-sm text-rose">{error}</div>
      ) : data && data.items.length === 0 ? (
        <div className="panel">
          <EmptyState
            icon={<Compass size={24} />}
            title={status === "new" ? "No new discoveries" : `No ${status} discoveries`}
            description={
              status === "new"
                ? "Run an analysis to surface hidden connections and emerging topics."
                : "Try a different filter or run a fresh analysis."
            }
            action={<button className="btn-primary" onClick={analyze} disabled={analyzing}><Sparkles size={15} /> Run analysis</button>}
          />
        </div>
      ) : (
        <>
          <div className="grid gap-3 md:grid-cols-2">
            {data?.items.map((discovery) => {
              const meta = discoveryMeta(discovery.kind);
              return (
                <div key={discovery.id} className="panel flex flex-col p-4">
                  <div className="mb-2 flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="flex h-8 w-8 items-center justify-center rounded-lg" style={{ background: `${meta.color}1f`, color: meta.color }}>
                        <Compass size={16} />
                      </span>
                      <div>
                        <p className="text-[10px] font-semibold uppercase tracking-wide" style={{ color: meta.color }}>{meta.label}</p>
                        <h3 className="text-sm font-semibold text-white">{discovery.title}</h3>
                      </div>
                    </div>
                    <StatusBadge status={discovery.status} />
                  </div>
                  <p className="text-xs leading-relaxed text-ink-400">{discovery.description}</p>

                  <div className="mt-2 flex flex-wrap items-center gap-1.5">
                    <span className="chip">score {discovery.score.toFixed(2)}</span>
                    <span className="chip">{timeAgo(discovery.created_at)}</span>
                    {Object.entries(discovery.payload || {}).slice(0, 3).map(([key, value]) => (
                      typeof value === "string" || typeof value === "number" ? (
                        <span key={key} className="chip">{titleCase(key)}: {String(value).slice(0, 40)}</span>
                      ) : null
                    ))}
                  </div>

                  {discovery.status === "new" && (
                    <div className="mt-3 flex gap-2 border-t border-white/[0.06] pt-3">
                      <button className="btn-primary flex-1 px-2.5 py-1.5 text-xs" disabled={busyId === discovery.id} onClick={() => act(discovery, "accept")}>
                        <ThumbsUp size={13} /> Accept
                      </button>
                      <button className="btn-ghost flex-1 px-2.5 py-1.5 text-xs" disabled={busyId === discovery.id} onClick={() => act(discovery, "dismiss")}>
                        <ThumbsDown size={13} /> Dismiss
                      </button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
          {data && <Pagination total={data.total} limit={limit} offset={offset} onChange={setOffset} />}
        </>
      )}
    </div>
  );
}
