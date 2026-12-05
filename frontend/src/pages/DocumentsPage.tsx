import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowUpRight,
  FileText,
  Filter,
  RefreshCw,
  Search,
  Trash2,
  Upload,
} from "lucide-react";
import { api, ApiError } from "@/services/api";
import { useAsync, useDebounced } from "@/hooks/useAsync";
import { PageHeader } from "@/components/ui/PageHeader";
import { IngestModal } from "@/components/IngestModal";
import { StatusBadge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingBlock } from "@/components/ui/Spinner";
import { Pagination } from "@/components/ui/Pagination";
import { Modal } from "@/components/ui/Modal";
import { toast } from "@/store/ui";
import { formatDate, formatBytes, truncate } from "@/lib/format";
import type { DocumentSummary } from "@/types";

const SOURCE_TYPES = ["", "upload", "paste", "url"];

export function DocumentsPage() {
  const [query, setQuery] = useState("");
  const debouncedQuery = useDebounced(query, 300);
  const [status, setStatus] = useState("");
  const [sourceType, setSourceType] = useState("");
  const [offset, setOffset] = useState(0);
  const [ingestOpen, setIngestOpen] = useState(false);
  const [deleting, setDeleting] = useState<DocumentSummary | null>(null);
  const limit = 12;

  const { data, loading, error, reload } = useAsync(
    () =>
      api.listDocuments({
        q: debouncedQuery || undefined,
        status: status || undefined,
        source_type: sourceType || undefined,
        limit,
        offset,
      }),
    [debouncedQuery, status, sourceType, offset],
  );

  useEffect(() => setOffset(0), [debouncedQuery, status, sourceType]);

  const hasProcessing = useMemo(
    () => data?.items.some((doc) => doc.status === "pending" || doc.status === "processing") ?? false,
    [data],
  );

  useEffect(() => {
    if (!hasProcessing) return;
    const timer = window.setInterval(() => void reload(), 3000);
    return () => window.clearInterval(timer);
  }, [hasProcessing, reload]);

  const remove = async () => {
    if (!deleting) return;
    try {
      await api.deleteDocument(deleting.id);
      toast.success("Document deleted.");
      setDeleting(null);
      void reload();
    } catch (error) {
      toast.error(error instanceof ApiError ? error.message : "Delete failed");
    }
  };

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow="Library"
        title="Documents"
        description="Upload files, paste text, or import pages. Extraction runs automatically."
        actions={
          <>
            <button className="btn-ghost" onClick={() => void reload()}>
              <RefreshCw size={15} /> Refresh
            </button>
            <button className="btn-primary" onClick={() => setIngestOpen(true)}>
              <Upload size={16} /> Ingest content
            </button>
          </>
        }
      />

      <div className="panel mb-4 flex flex-col gap-3 p-3 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search size={16} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-ink-500" />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search by title or content…"
            className="input pl-10"
          />
        </div>
        <div className="flex items-center gap-2">
          <div className="relative">
            <Filter size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-500" />
            <select value={status} onChange={(event) => setStatus(event.target.value)} className="input appearance-none pl-9 pr-8">
              <option value="">All statuses</option>
              <option value="ready">Ready</option>
              <option value="processing">Processing</option>
              <option value="pending">Pending</option>
              <option value="failed">Failed</option>
            </select>
          </div>
          <select value={sourceType} onChange={(event) => setSourceType(event.target.value)} className="input appearance-none pr-8">
            <option value="">All sources</option>
            {SOURCE_TYPES.filter(Boolean).map((source) => (
              <option key={source} value={source}>{source}</option>
            ))}
          </select>
        </div>
      </div>

      {loading && !data ? (
        <LoadingBlock label="Loading documents…" />
      ) : error && !data ? (
        <div className="panel p-8 text-center text-sm text-rose">{error}</div>
      ) : data && data.items.length === 0 ? (
        <div className="panel">
          <EmptyState
            icon={<FileText size={24} />}
            title={query || status || sourceType ? "No matching documents" : "Your library is empty"}
            description={
              query || status || sourceType
                ? "Try adjusting your search or filters."
                : "Ingest a PDF, paste an article, or import a URL to start building your graph."
            }
            action={
              <button className="btn-primary" onClick={() => setIngestOpen(true)}>
                <Upload size={15} /> Ingest content
              </button>
            }
          />
        </div>
      ) : (
        <>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {data?.items.map((doc) => (
              <div key={doc.id} className="panel panel-hover group flex flex-col p-4">
                <div className="mb-3 flex items-start justify-between gap-2">
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky/10 text-sky">
                    <FileText size={17} />
                  </div>
                  <StatusBadge status={doc.status} />
                </div>
                <Link to={`/documents/${doc.id}`} className="group/title">
                  <h3 className="line-clamp-2 text-sm font-semibold text-white group-hover/title:text-accent-soft">
                    {doc.title}
                  </h3>
                </Link>
                <p className="mt-1.5 line-clamp-2 min-h-[32px] text-xs text-ink-400">
                  {doc.summary ? truncate(doc.summary, 120) : doc.error || "No summary available yet."}
                </p>
                <div className="mt-3 flex flex-wrap items-center gap-1.5">
                  <span className="chip capitalize">{doc.source_type}</span>
                  {doc.filename && <span className="chip max-w-[150px] truncate">{doc.filename}</span>}
                  {doc.size_bytes > 0 && <span className="chip">{formatBytes(doc.size_bytes)}</span>}
                </div>
                <div className="mt-3 flex items-center justify-between border-t border-white/[0.06] pt-3 text-[11px] text-ink-500">
                  <span>{doc.entity_count} entities · {doc.relationship_count} links</span>
                  <span>{formatDate(doc.created_at)}</span>
                </div>
                <div className="mt-2 flex items-center justify-between">
                  <Link to={`/documents/${doc.id}`} className="btn-subtle px-2 py-1 text-xs">
                    Open <ArrowUpRight size={13} />
                  </Link>
                  <button
                    className="rounded-lg p-1.5 text-ink-500 transition hover:bg-rose/10 hover:text-rose"
                    onClick={() => setDeleting(doc)}
                    aria-label={`Delete ${doc.title}`}
                  >
                    <Trash2 size={15} />
                  </button>
                </div>
              </div>
            ))}
          </div>
          {data && <Pagination total={data.total} limit={limit} offset={offset} onChange={setOffset} />}
        </>
      )}

      <IngestModal open={ingestOpen} onClose={() => setIngestOpen(false)} onIngested={() => void reload()} />

      <Modal
        open={!!deleting}
        onClose={() => setDeleting(null)}
        title="Delete document?"
        description="This removes the document, its chunks, mentions, and relationships it sourced. This cannot be undone."
        size="sm"
        footer={
          <>
            <button className="btn-ghost" onClick={() => setDeleting(null)}>Cancel</button>
            <button className="btn-danger" onClick={remove}><Trash2 size={15} /> Delete</button>
          </>
        }
      >
        <p className="text-sm text-ink-300">{deleting?.title}</p>
      </Modal>
    </div>
  );
}
