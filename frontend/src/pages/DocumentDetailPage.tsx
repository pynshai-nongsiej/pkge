import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  ExternalLink,
  FileText,
  GitBranch,
  RefreshCw,
  Trash2,
  Boxes,
} from "lucide-react";
import { api, ApiError } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { StatusBadge } from "@/components/ui/Badge";
import { LoadingBlock } from "@/components/ui/Spinner";
import { EmptyState } from "@/components/ui/EmptyState";
import { Modal } from "@/components/ui/Modal";
import { toast } from "@/store/ui";
import { entityMeta } from "@/lib/entityMeta";
import { formatBytes, formatDateTime, truncate } from "@/lib/format";

export function DocumentDetailPage() {
  const { documentId = "" } = useParams();
  const navigate = useNavigate();
  const { data, loading, error, reload } = useAsync(() => api.getDocument(documentId), [documentId]);
  const [deleting, setDeleting] = useState(false);
  const [reindexing, setReindexing] = useState(false);

  if (loading && !data) return <LoadingBlock label="Loading document…" />;
  if (error || !data) {
    return (
      <div className="panel p-8 text-center">
        <p className="text-sm text-rose">{error || "Document not found"}</p>
        <Link to="/documents" className="btn-ghost mt-3">Back to documents</Link>
      </div>
    );
  }

  const reindex = async () => {
    setReindexing(true);
    try {
      await api.reindexDocument(data.id);
      toast.success("Re-index queued.");
      window.setTimeout(() => void reload(), 1200);
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Re-index failed");
    } finally {
      setReindexing(false);
    }
  };

  const remove = async () => {
    try {
      await api.deleteDocument(data.id);
      toast.success("Document deleted.");
      navigate("/documents");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Delete failed");
    }
  };

  return (
    <div className="animate-fade-up">
      <Link to="/documents" className="btn-subtle mb-4 px-1 text-xs">
        <ArrowLeft size={14} /> All documents
      </Link>

      <div className="panel mb-4 p-5">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex items-start gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-sky/10 text-sky">
              <FileText size={20} />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight text-white">{data.title}</h1>
              <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[11px] text-ink-500">
                <StatusBadge status={data.status} />
                <span className="chip capitalize">{data.source_type}</span>
                {data.filename && <span className="chip">{data.filename}</span>}
                {data.size_bytes > 0 && <span className="chip">{formatBytes(data.size_bytes)}</span>}
                <span>Added {formatDateTime(data.created_at)}</span>
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {data.source_url && (
              <a href={data.source_url} target="_blank" rel="noreferrer" className="btn-ghost">
                <ExternalLink size={15} /> Source
              </a>
            )}
            <button className="btn-ghost" onClick={reindex} disabled={reindexing}>
              <RefreshCw size={15} className={reindexing ? "animate-spin" : ""} /> Re-index
            </button>
            <button className="btn-danger" onClick={() => setDeleting(true)}>
              <Trash2 size={15} />
            </button>
          </div>
        </div>
        {data.error && (
          <p className="mt-3 rounded-lg border border-rose/30 bg-rose/10 px-3 py-2 text-xs text-rose">{data.error}</p>
        )}
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          {data.summary && (
            <div className="panel p-5">
              <p className="section-title mb-2">Summary</p>
              <p className="text-sm leading-relaxed text-ink-200">{data.summary}</p>
            </div>
          )}

          <div className="panel p-5">
            <div className="mb-3 flex items-center justify-between">
              <p className="section-title">Extracted relationships</p>
              <span className="chip">{data.relationships.length}</span>
            </div>
            {data.relationships.length === 0 ? (
              <EmptyState icon={<GitBranch size={22} />} title="No relationships found" description="Relationships require explicit sentence-level evidence." />
            ) : (
              <div className="space-y-2">
                {data.relationships.map((rel) => (
                  <div key={rel.id} className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
                    <div className="flex flex-wrap items-center gap-1.5 text-sm">
                      <Link to={`/entities/${rel.source_id}`} className="font-semibold text-white hover:text-accent-soft">{rel.source_name}</Link>
                      <span className="rounded-md bg-accent/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-accent-soft">
                        {rel.type.replace(/_/g, " ")}
                      </span>
                      <Link to={`/entities/${rel.target_id}`} className="font-semibold text-white hover:text-accent-soft">{rel.target_name}</Link>
                      <span className="ml-auto text-[10px] text-ink-500">{Math.round(rel.confidence * 100)}%</span>
                    </div>
                    {rel.evidence && (
                      <p className="mt-1.5 border-l-2 border-accent/40 pl-2.5 text-xs italic text-ink-400">
                        “{truncate(rel.evidence, 240)}”
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="panel p-5">
            <p className="section-title mb-3">Text preview</p>
            <div className="max-h-[420px] overflow-y-auto whitespace-pre-wrap rounded-xl border border-white/[0.06] bg-ink-900/60 p-4 text-[13px] leading-relaxed text-ink-300">
              {data.text_preview || "No text extracted."}
            </div>
          </div>
        </div>

        <div className="space-y-4">
          <div className="panel p-5">
            <div className="mb-3 flex items-center justify-between">
              <p className="section-title">Entities</p>
              <span className="chip">{data.entities.length}</span>
            </div>
            {data.entities.length === 0 ? (
              <p className="py-4 text-center text-sm text-ink-500">No entities extracted.</p>
            ) : (
              <div className="flex flex-wrap gap-1.5">
                {data.entities.map((entity) => {
                  const meta = entityMeta(entity.type);
                  return (
                    <Link
                      key={entity.id}
                      to={`/entities/${entity.id}`}
                      className="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium transition hover:brightness-125"
                      style={{ color: meta.color, borderColor: `${meta.color}44`, background: meta.soft }}
                    >
                      <span className="h-1.5 w-1.5 rounded-full" style={{ background: meta.color }} />
                      {entity.name}
                    </Link>
                  );
                })}
              </div>
            )}
          </div>

          <div className="panel p-5">
            <p className="section-title mb-3">Details</p>
            <dl className="space-y-2.5 text-xs">
              <Row label="Entities" value={String(data.entity_count)} icon={<Boxes size={12} />} />
              <Row label="Relationships" value={String(data.relationship_count)} icon={<GitBranch size={12} />} />
              <Row label="Chunks" value={String(data.chunk_count)} icon={<FileText size={12} />} />
              <Row label="Processed" value={formatDateTime(data.processed_at)} icon={<RefreshCw size={12} />} />
              {data.mime_type && <Row label="MIME" value={data.mime_type} icon={<FileText size={12} />} />}
            </dl>
            {Object.keys(data.metadata).length > 0 && (
              <div className="mt-4 border-t border-white/[0.06] pt-3">
                <p className="mb-2 text-[10px] font-semibold uppercase tracking-wide text-ink-500">Metadata</p>
                <pre className="max-h-40 overflow-auto rounded-lg bg-ink-900/70 p-2.5 text-[10px] leading-relaxed text-ink-400">
                  {JSON.stringify(data.metadata, null, 2)}
                </pre>
              </div>
            )}
          </div>
        </div>
      </div>

      <Modal
        open={deleting}
        onClose={() => setDeleting(false)}
        title="Delete document?"
        description="This removes the document and its derived mentions and relationships. This cannot be undone."
        size="sm"
        footer={
          <>
            <button className="btn-ghost" onClick={() => setDeleting(false)}>Cancel</button>
            <button className="btn-danger" onClick={remove}><Trash2 size={15} /> Delete</button>
          </>
        }
      >
        <p className="text-sm text-ink-300">{data.title}</p>
      </Modal>
    </div>
  );
}

function Row({ label, value, icon }: { label: string; value: string; icon: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <span className="flex items-center gap-1.5 text-ink-500">{icon}{label}</span>
      <span className="truncate text-right font-medium text-ink-200">{value}</span>
    </div>
  );
}
