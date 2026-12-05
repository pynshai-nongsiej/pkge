import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Boxes, Copy, Merge, Plus, Search, SlidersHorizontal } from "lucide-react";
import { api, ApiError } from "@/services/api";
import { useAsync, useDebounced } from "@/hooks/useAsync";
import { PageHeader } from "@/components/ui/PageHeader";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingBlock } from "@/components/ui/Spinner";
import { Pagination } from "@/components/ui/Pagination";
import { Modal } from "@/components/ui/Modal";
import { toast } from "@/store/ui";
import { ENTITY_TYPES, entityMeta } from "@/lib/entityMeta";
import { formatNumber, truncate } from "@/lib/format";
import type { Entity } from "@/types";

export function EntitiesPage() {
  const [query, setQuery] = useState("");
  const debounced = useDebounced(query, 300);
  const [type, setType] = useState("");
  const [sort, setSort] = useState("mentions");
  const [offset, setOffset] = useState(0);
  const [createOpen, setCreateOpen] = useState(false);
  const [dupesOpen, setDupesOpen] = useState(false);
  const [dupes, setDupes] = useState<Array<{ source: Entity; target: Entity; similarity: number; reason: string }> | null>(null);
  const [merging, setMerging] = useState<string | null>(null);
  const limit = 24;

  const { data, loading, error, reload } = useAsync(
    () =>
      api.listEntities({
        q: debounced || undefined,
        type: type || undefined,
        sort,
        limit,
        offset,
      }),
    [debounced, type, sort, offset],
  );

  useEffect(() => setOffset(0), [debounced, type, sort]);

  const openDuplicates = async () => {
    setDupesOpen(true);
    setDupes(null);
    try {
      setDupes(await api.entityDuplicates());
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not load duplicates");
      setDupes([]);
    }
  };

  const merge = async (source: Entity, target: Entity) => {
    setMerging(source.id);
    try {
      await api.mergeEntities({ source_id: source.id, target_id: target.id });
      toast.success(`Merged “${source.name}” into “${target.name}”.`);
      setDupes((current) => current?.filter((item) => item.source.id !== source.id) ?? null);
      void reload();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Merge failed");
    } finally {
      setMerging(null);
    }
  };

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow="Knowledge"
        title="Entities"
        description="People, organizations, technologies, and concepts extracted from your sources."
        actions={
          <>
            <button className="btn-ghost" onClick={openDuplicates}>
              <Copy size={15} /> Duplicates
            </button>
            <button className="btn-primary" onClick={() => setCreateOpen(true)}>
              <Plus size={16} /> New entity
            </button>
          </>
        }
      />

      <div className="panel mb-4 flex flex-col gap-3 p-3 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search size={16} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-ink-500" />
          <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search entities…" className="input pl-10" />
        </div>
        <div className="flex items-center gap-2">
          <div className="relative">
            <SlidersHorizontal size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-500" />
            <select value={type} onChange={(event) => setType(event.target.value)} className="input appearance-none pl-9 pr-8">
              <option value="">All types</option>
              {ENTITY_TYPES.map((item) => <option key={item} value={item}>{item}</option>)}
            </select>
          </div>
          <select value={sort} onChange={(event) => setSort(event.target.value)} className="input w-auto appearance-none pr-8">
            <option value="mentions">Most mentioned</option>
            <option value="name">Name A–Z</option>
            <option value="recent">Newest</option>
            <option value="confidence">Confidence</option>
          </select>
        </div>
      </div>

      {loading && !data ? (
        <LoadingBlock label="Loading entities…" />
      ) : error && !data ? (
        <div className="panel p-8 text-center text-sm text-rose">{error}</div>
      ) : data && data.items.length === 0 ? (
        <div className="panel">
          <EmptyState icon={<Boxes size={24} />} title="No entities found" description="Ingest documents or notes to extract entities, or add one manually." action={<button className="btn-primary" onClick={() => setCreateOpen(true)}><Plus size={15} /> New entity</button>} />
        </div>
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {data?.items.map((entity) => {
              const meta = entityMeta(entity.type);
              return (
                <Link key={entity.id} to={`/entities/${entity.id}`} className="panel panel-hover flex flex-col p-4">
                  <div className="mb-2 flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="flex h-8 w-8 items-center justify-center rounded-lg text-xs font-bold" style={{ background: meta.soft, color: meta.color }}>
                        {entity.name.slice(0, 1).toUpperCase()}
                      </span>
                      <div>
                        <p className="text-sm font-semibold text-white">{entity.name}</p>
                        <p className="text-[10px] uppercase tracking-wide" style={{ color: meta.color }}>{meta.label}</p>
                      </div>
                    </div>
                    <span className="rounded-md bg-white/[0.05] px-1.5 py-0.5 text-[10px] font-semibold text-ink-300">
                      {formatNumber(entity.mention_count)}
                    </span>
                  </div>
                  <p className="line-clamp-2 min-h-[32px] text-xs text-ink-400">
                    {entity.description ? truncate(entity.description, 130) : "No description yet."}
                  </p>
                  <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                    <span className="chip">{Math.round(entity.confidence * 100)}% confidence</span>
                    {entity.aliases.slice(0, 2).map((alias) => <span key={alias} className="chip">{alias}</span>)}
                  </div>
                </Link>
              );
            })}
          </div>
          {data && <Pagination total={data.total} limit={limit} offset={offset} onChange={setOffset} />}
        </>
      )}

      <CreateEntityModal open={createOpen} onClose={() => setCreateOpen(false)} onCreated={() => void reload()} />

      <Modal open={dupesOpen} onClose={() => setDupesOpen(false)} title="Possible duplicates" description="Merge only when you are sure. Similarity alone never merges entities automatically." size="lg">
        {dupes === null ? (
          <LoadingBlock label="Scanning for duplicates…" />
        ) : dupes.length === 0 ? (
          <p className="py-6 text-center text-sm text-ink-500">No duplicate candidates found.</p>
        ) : (
          <div className="space-y-2">
            {dupes.map((item) => (
              <div key={`${item.source.id}-${item.target.id}`} className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  <span className="font-semibold text-white">{item.source.name}</span>
                  <Merge size={14} className="text-ink-500" />
                  <span className="font-semibold text-white">{item.target.name}</span>
                  <span className="ml-auto chip">{Math.round(item.similarity * 100)}% similar</span>
                </div>
                <p className="mt-1 text-[11px] text-ink-500">{item.reason}</p>
                <div className="mt-2 flex gap-2">
                  <button className="btn-primary px-2.5 py-1 text-xs" disabled={merging === item.source.id} onClick={() => merge(item.source, item.target)}>
                    Merge into {item.target.name}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Modal>
    </div>
  );
}

function CreateEntityModal({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: () => void }) {
  const [name, setName] = useState("");
  const [type, setType] = useState("Person");
  const [description, setDescription] = useState("");
  const [aliases, setAliases] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async () => {
    if (!name.trim()) {
      toast.error("Entity name is required.");
      return;
    }
    setBusy(true);
    try {
      await api.createEntity({
        name: name.trim(),
        type,
        description: description.trim() || undefined,
        aliases: aliases.split(",").map((alias) => alias.trim()).filter(Boolean),
      });
      toast.success("Entity created.");
      setName("");
      setDescription("");
      setAliases("");
      onCreated();
      onClose();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Create failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Create entity"
      description="Add an entity manually. Relationships still require evidence."
      footer={
        <>
          <button className="btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn-primary" onClick={submit} disabled={busy}>{busy ? "Creating…" : "Create"}</button>
        </>
      }
    >
      <div className="space-y-3">
        <div>
          <label className="label">Name</label>
          <input className="input" value={name} onChange={(event) => setName(event.target.value)} placeholder="Ada Lovelace" />
        </div>
        <div>
          <label className="label">Type</label>
          <select className="input" value={type} onChange={(event) => setType(event.target.value)}>
            {ENTITY_TYPES.map((item) => <option key={item} value={item}>{item}</option>)}
          </select>
        </div>
        <div>
          <label className="label">Description</label>
          <textarea className="input min-h-[80px]" value={description} onChange={(event) => setDescription(event.target.value)} placeholder="Optional context…" />
        </div>
        <div>
          <label className="label">Aliases</label>
          <input className="input" value={aliases} onChange={(event) => setAliases(event.target.value)} placeholder="comma, separated" />
        </div>
      </div>
    </Modal>
  );
}
