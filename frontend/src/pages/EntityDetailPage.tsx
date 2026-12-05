import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  ArrowUpRight,
  FileText,
  GitBranch,
  Link2,
  Pencil,
  Plus,
  StickyNote,
  Trash2,
} from "lucide-react";
import clsx from "clsx";
import { api, ApiError } from "@/services/api";
import { useAsync, useDebounced } from "@/hooks/useAsync";
import { LoadingBlock } from "@/components/ui/Spinner";
import { EmptyState } from "@/components/ui/EmptyState";
import { Modal } from "@/components/ui/Modal";
import { toast } from "@/store/ui";
import { ENTITY_TYPES, RELATIONSHIP_TYPES, entityMeta } from "@/lib/entityMeta";
import { formatDateTime, truncate } from "@/lib/format";
import type { Entity, Relationship } from "@/types";

type EntityDetailData = Entity & {
  mentions: Array<{ id: string; document_id: string | null; note_id: string | null; evidence: string; confidence: number; created_at: string; source_title: string | null }>;
  outgoing: Relationship[];
  incoming: Relationship[];
  documents: Array<{ id: string; title: string; status: string }>;
  notes: Array<{ id: string; title: string; category: string | null }>;
};

export function EntityDetailPage() {
  const { entityId = "" } = useParams();
  const navigate = useNavigate();
  const { data, loading, error, reload } = useAsync(() => api.getEntity(entityId), [entityId]);
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [linking, setLinking] = useState(false);

  if (loading && !data) return <LoadingBlock label="Loading entity…" />;
  if (error || !data) {
    return (
      <div className="panel p-8 text-center">
        <p className="text-sm text-rose">{error || "Entity not found"}</p>
        <Link to="/entities" className="btn-ghost mt-3">Back to entities</Link>
      </div>
    );
  }

  const detail = data as EntityDetailData;
  const meta = entityMeta(detail.type);
  const isSystem = detail.type === "Document" || detail.type === "Note";

  const remove = async () => {
    try {
      await api.deleteEntity(detail.id);
      toast.success("Entity deleted.");
      navigate("/entities");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Delete failed");
    }
  };

  return (
    <div className="animate-fade-up">
      <Link to="/entities" className="btn-subtle mb-4 px-1 text-xs">
        <ArrowLeft size={14} /> All entities
      </Link>

      <div className="panel mb-4 p-5">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex items-start gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl text-lg font-bold" style={{ background: meta.soft, color: meta.color }}>
              {detail.name.slice(0, 1).toUpperCase()}
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl font-bold tracking-tight text-white">{detail.name}</h1>
                <span className="rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide" style={{ color: meta.color, borderColor: `${meta.color}55`, background: meta.soft }}>
                  {meta.label}
                </span>
              </div>
              <p className="mt-1 text-xs text-ink-500">
                {detail.mention_count} mentions · {Math.round(detail.confidence * 100)}% confidence · added {formatDateTime(detail.created_at)}
              </p>
              {detail.aliases.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {detail.aliases.map((alias) => <span key={alias} className="chip">{alias}</span>)}
                </div>
              )}
            </div>
          </div>
          {!isSystem && (
            <div className="flex items-center gap-2">
              <button className="btn-ghost" onClick={() => setLinking(true)}><Link2 size={15} /> Link</button>
              <button className="btn-ghost" onClick={() => setEditing(true)}><Pencil size={15} /> Edit</button>
              <button className="btn-danger" onClick={() => setDeleting(true)}><Trash2 size={15} /></button>
            </div>
          )}
        </div>
        {detail.description && <p className="mt-3 max-w-3xl text-sm leading-relaxed text-ink-300">{detail.description}</p>}
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <RelationshipSection title="Outgoing relationships" relationships={detail.outgoing} direction="out" />
          <RelationshipSection title="Incoming relationships" relationships={detail.incoming} direction="in" />
          <div className="panel p-5">
            <div className="mb-3 flex items-center justify-between">
              <p className="section-title">Mentions & evidence</p>
              <span className="chip">{detail.mentions.length}</span>
            </div>
            {detail.mentions.length === 0 ? (
              <EmptyState icon={<GitBranch size={22} />} title="No mentions recorded" description="This entity was created manually or has not been re-extracted." />
            ) : (
              <div className="space-y-2">
                {detail.mentions.map((mention) => (
                  <div key={mention.id} className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
                    <div className="flex items-center justify-between gap-2">
                      {mention.document_id ? (
                        <Link to={`/documents/${mention.document_id}`} className="text-xs font-semibold text-accent-soft hover:text-white">{mention.source_title}</Link>
                      ) : mention.note_id ? (
                        <Link to={`/notes/${mention.note_id}`} className="text-xs font-semibold text-accent-soft hover:text-white">{mention.source_title}</Link>
                      ) : (
                        <span className="text-xs text-ink-400">Unknown source</span>
                      )}
                      <span className="text-[10px] text-ink-500">{Math.round(mention.confidence * 100)}%</span>
                    </div>
                    <p className="mt-1.5 border-l-2 border-white/[0.12] pl-2.5 text-xs italic text-ink-400">“{truncate(mention.evidence, 300)}”</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="space-y-4">
          <div className="panel p-5">
            <p className="section-title mb-3">Documents</p>
            {detail.documents.length === 0 ? (
              <p className="text-xs text-ink-500">No documents mention this entity.</p>
            ) : (
              <div className="space-y-1.5">
                {detail.documents.map((document) => (
                  <Link key={document.id} to={`/documents/${document.id}`} className="flex items-center gap-2 rounded-lg border border-white/[0.06] bg-white/[0.02] px-2.5 py-2 text-xs text-ink-200 transition hover:border-white/[0.14]">
                    <FileText size={13} className="text-sky" />
                    <span className="truncate">{document.title}</span>
                  </Link>
                ))}
              </div>
            )}
          </div>
          <div className="panel p-5">
            <p className="section-title mb-3">Notes</p>
            {detail.notes.length === 0 ? (
              <p className="text-xs text-ink-500">No notes mention this entity.</p>
            ) : (
              <div className="space-y-1.5">
                {detail.notes.map((note) => (
                  <Link key={note.id} to={`/notes/${note.id}`} className="flex items-center gap-2 rounded-lg border border-white/[0.06] bg-white/[0.02] px-2.5 py-2 text-xs text-ink-200 transition hover:border-white/[0.14]">
                    <StickyNote size={13} className="text-amber" />
                    <span className="truncate">{note.title}</span>
                  </Link>
                ))}
              </div>
            )}
          </div>
          <div className="panel p-5">
            <p className="section-title mb-3">Graph</p>
            <Link to={`/graph?center=${detail.id}`} className="btn-ghost w-full text-xs"><ArrowUpRight size={13} /> Open in explorer</Link>
          </div>
        </div>
      </div>

      <EditEntityModal open={editing} entity={detail} onClose={() => setEditing(false)} onSaved={() => void reload()} />
      <LinkEntityModal open={linking} entity={detail} onClose={() => setLinking(false)} onSaved={() => void reload()} />
      <Modal open={deleting} onClose={() => setDeleting(false)} title="Delete entity?" description="Relationships and mentions attached to this entity will be removed." size="sm" footer={<><button className="btn-ghost" onClick={() => setDeleting(false)}>Cancel</button><button className="btn-danger" onClick={remove}><Trash2 size={15} /> Delete</button></>}>
        <p className="text-sm text-ink-300">{detail.name}</p>
      </Modal>
    </div>
  );
}

function RelationshipSection({ title, relationships, direction }: { title: string; relationships: Relationship[]; direction: "in" | "out" }) {
  return (
    <div className="panel p-5">
      <div className="mb-3 flex items-center justify-between">
        <p className="section-title">{title}</p>
        <span className="chip">{relationships.length}</span>
      </div>
      {relationships.length === 0 ? (
        <p className="py-2 text-xs text-ink-500">None yet.</p>
      ) : (
        <div className="space-y-2">
          {relationships.map((rel) => {
            const other = direction === "out" ? { id: rel.target_id, name: rel.target_name, type: rel.target_type } : { id: rel.source_id, name: rel.source_name, type: rel.source_type };
            const otherMeta = entityMeta(other.type);
            return (
              <div key={rel.id} className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
                <div className="flex flex-wrap items-center gap-1.5 text-sm">
                  <span className={clsx("text-[10px] font-semibold uppercase tracking-wide text-ink-500")}>{direction === "out" ? "→" : "←"}</span>
                  <span className="rounded bg-accent/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-accent-soft">{rel.type.replace(/_/g, " ")}</span>
                  <Link to={`/entities/${other.id}`} className="font-semibold text-white hover:text-accent-soft" style={{ color: otherMeta.color }}>
                    {other.name}
                  </Link>
                  <span className="ml-auto text-[10px] text-ink-500">{Math.round(rel.confidence * 100)}%</span>
                </div>
                {rel.evidence && <p className="mt-1.5 border-l-2 border-white/[0.12] pl-2.5 text-xs italic text-ink-400">“{truncate(rel.evidence, 220)}”</p>}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

function EditEntityModal({ open, entity, onClose, onSaved }: { open: boolean; entity: Entity; onClose: () => void; onSaved: () => void }) {
  const [name, setName] = useState(entity.name);
  const [type, setType] = useState(entity.type);
  const [description, setDescription] = useState(entity.description || "");
  const [aliases, setAliases] = useState(entity.aliases.join(", "));
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (open) {
      setName(entity.name);
      setType(entity.type);
      setDescription(entity.description || "");
      setAliases(entity.aliases.join(", "));
    }
  }, [open, entity]);

  const submit = async () => {
    setBusy(true);
    try {
      await api.updateEntity(entity.id, {
        name: name.trim(),
        type,
        description,
        aliases: aliases.split(",").map((alias) => alias.trim()).filter(Boolean),
      });
      toast.success("Entity updated.");
      onSaved();
      onClose();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Update failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open={open} onClose={onClose} title="Edit entity" footer={<><button className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary" onClick={submit} disabled={busy}>{busy ? "Saving…" : "Save"}</button></>}>
      <div className="space-y-3">
        <div><label className="label">Name</label><input className="input" value={name} onChange={(event) => setName(event.target.value)} /></div>
        <div><label className="label">Type</label><select className="input" value={type} onChange={(event) => setType(event.target.value)}>{ENTITY_TYPES.map((item) => <option key={item} value={item}>{item}</option>)}</select></div>
        <div><label className="label">Description</label><textarea className="input min-h-[80px]" value={description} onChange={(event) => setDescription(event.target.value)} /></div>
        <div><label className="label">Aliases</label><input className="input" value={aliases} onChange={(event) => setAliases(event.target.value)} placeholder="comma, separated" /></div>
      </div>
    </Modal>
  );
}

function LinkEntityModal({ open, entity, onClose, onSaved }: { open: boolean; entity: Entity; onClose: () => void; onSaved: () => void }) {
  const [query, setQuery] = useState("");
  const debounced = useDebounced(query, 250);
  const [options, setOptions] = useState<Entity[]>([]);
  const [target, setTarget] = useState<Entity | null>(null);
  const [type, setType] = useState("RELATED_TO");
  const [evidence, setEvidence] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!open) return;
    setTarget(null);
    setQuery("");
    setEvidence("");
    setType("RELATED_TO");
  }, [open]);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    api
      .listEntities({ q: debounced || undefined, limit: 8 })
      .then((page) => {
        if (!cancelled) setOptions(page.items.filter((item) => item.id !== entity.id));
      })
      .catch(() => {
        if (!cancelled) setOptions([]);
      });
    return () => {
      cancelled = true;
    };
  }, [debounced, open, entity.id]);

  const submit = async () => {
    if (!target) {
      toast.error("Choose a target entity.");
      return;
    }
    if (!evidence.trim()) {
      toast.error("Evidence is required for a relationship.");
      return;
    }
    setBusy(true);
    try {
      await api.createRelationship({ source_id: entity.id, target_id: target.id, type, evidence: evidence.trim() });
      toast.success("Relationship created.");
      onSaved();
      onClose();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not create relationship");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open={open} onClose={onClose} title={`Link ${entity.name}`} description="Relationships require explicit evidence." size="lg" footer={<><button className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary" onClick={submit} disabled={busy}><Plus size={15} /> {busy ? "Creating…" : "Create link"}</button></>}>
      <div className="space-y-3">
        <div>
          <label className="label">Target entity</label>
          {target ? (
            <div className="flex items-center justify-between rounded-xl border border-accent/30 bg-accent/10 px-3 py-2.5">
              <span className="text-sm font-medium text-white">{target.name}</span>
              <button className="text-xs text-ink-400 hover:text-white" onClick={() => setTarget(null)}>Change</button>
            </div>
          ) : (
            <>
              <input className="input" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search entities…" />
              <div className="mt-2 max-h-40 space-y-1 overflow-y-auto">
                {options.map((option) => (
                  <button key={option.id} onClick={() => setTarget(option)} className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-sm text-ink-200 transition hover:bg-white/[0.06]">
                    <span className="h-2 w-2 rounded-full" style={{ background: entityMeta(option.type).color }} />
                    {option.name}
                    <span className="ml-auto text-[10px] text-ink-500">{option.type}</span>
                  </button>
                ))}
                {options.length === 0 && <p className="px-2 py-2 text-xs text-ink-500">No entities found.</p>}
              </div>
            </>
          )}
        </div>
        <div><label className="label">Relationship type</label><select className="input" value={type} onChange={(event) => setType(event.target.value)}>{RELATIONSHIP_TYPES.map((item) => <option key={item} value={item}>{item.replace(/_/g, " ")}</option>)}</select></div>
        <div><label className="label">Evidence</label><textarea className="input min-h-[90px]" value={evidence} onChange={(event) => setEvidence(event.target.value)} placeholder="Quote the sentence or explain why these are connected…" /></div>
      </div>
    </Modal>
  );
}
