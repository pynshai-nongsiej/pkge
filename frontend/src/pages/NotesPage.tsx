import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Pin, Plus, Search, StickyNote, Tag } from "lucide-react";
import { api } from "@/services/api";
import { useAsync, useDebounced } from "@/hooks/useAsync";
import { PageHeader } from "@/components/ui/PageHeader";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingBlock } from "@/components/ui/Spinner";
import { Pagination } from "@/components/ui/Pagination";
import { timeAgo, truncate } from "@/lib/format";

export function NotesPage() {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const debounced = useDebounced(query, 300);
  const [tag, setTag] = useState("");
  const [pinnedOnly, setPinnedOnly] = useState(false);
  const [offset, setOffset] = useState(0);
  const limit = 12;

  const { data, loading, error } = useAsync(
    () =>
      api.listNotes({
        q: debounced || undefined,
        tag: tag || undefined,
        pinned: pinnedOnly ? true : undefined,
        limit,
        offset,
      }),
    [debounced, tag, pinnedOnly, offset],
  );

  useEffect(() => setOffset(0), [debounced, tag, pinnedOnly]);

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow="Writing"
        title="Notes"
        description="Markdown notes with wikilinks, backlinks, tags, and revision history."
        actions={
          <button className="btn-primary" onClick={() => navigate("/notes/new")}>
            <Plus size={16} /> New note
          </button>
        }
      />

      <div className="panel mb-4 flex flex-col gap-3 p-3 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search size={16} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-ink-500" />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search notes…"
            className="input pl-10"
          />
        </div>
        <div className="flex items-center gap-2">
          <div className="relative">
            <Tag size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-500" />
            <input
              value={tag}
              onChange={(event) => setTag(event.target.value)}
              placeholder="Filter by tag"
              className="input w-40 pl-9"
            />
          </div>
          <button
            onClick={() => setPinnedOnly((value) => !value)}
            className={pinnedOnly ? "btn-primary" : "btn-ghost"}
          >
            <Pin size={15} /> Pinned
          </button>
        </div>
      </div>

      {loading && !data ? (
        <LoadingBlock label="Loading notes…" />
      ) : error && !data ? (
        <div className="panel p-8 text-center text-sm text-rose">{error}</div>
      ) : data && data.items.length === 0 ? (
        <div className="panel">
          <EmptyState
            icon={<StickyNote size={24} />}
            title={query || tag || pinnedOnly ? "No matching notes" : "No notes yet"}
            description={
              query || tag || pinnedOnly
                ? "Try a different search or clear the filters."
                : "Write your first note. Use [[double brackets]] to link to other notes."
            }
            action={
              <button className="btn-primary" onClick={() => navigate("/notes/new")}>
                <Plus size={15} /> New note
              </button>
            }
          />
        </div>
      ) : (
        <>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {data?.items.map((note) => (
              <Link
                key={note.id}
                to={`/notes/${note.id}`}
                className="panel panel-hover flex flex-col p-4"
              >
                <div className="mb-2 flex items-start justify-between gap-2">
                  <h3 className="line-clamp-2 text-sm font-semibold text-white">{note.title}</h3>
                  {note.pinned && <Pin size={14} className="shrink-0 text-amber" />}
                </div>
                <p className="line-clamp-3 min-h-[48px] text-xs leading-relaxed text-ink-400">
                  {truncate(note.excerpt || "Empty note", 180)}
                </p>
                <div className="mt-3 flex flex-wrap items-center gap-1.5">
                  {note.category && <span className="chip capitalize">{note.category}</span>}
                  {note.tags.slice(0, 4).map((item) => (
                    <span key={item} className="chip">#{item}</span>
                  ))}
                </div>
                <div className="mt-3 border-t border-white/[0.06] pt-2.5 text-[11px] text-ink-500">
                  Updated {timeAgo(note.updated_at)}
                </div>
              </Link>
            ))}
          </div>
          {data && <Pagination total={data.total} limit={limit} offset={offset} onChange={setOffset} />}
        </>
      )}
    </div>
  );
}
