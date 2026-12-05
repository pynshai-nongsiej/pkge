import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Eye,
  History,
  Loader2,
  Pin,
  Save,
  Trash2,
  Pencil,
  Link2,
  CornerDownRight,
} from "lucide-react";
import clsx from "clsx";
import { api, ApiError } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { LoadingBlock } from "@/components/ui/Spinner";
import { Markdown } from "@/components/ui/Markdown";
import { Modal } from "@/components/ui/Modal";
import { toast } from "@/store/ui";
import { formatDateTime, timeAgo } from "@/lib/format";
import type { Note, Revision } from "@/types";

export function NoteDetailPage() {
  const { noteId = "" } = useParams();
  const isNew = noteId === "new";
  const navigate = useNavigate();

  const { data, loading, error, reload } = useAsync(
    () => (isNew ? Promise.resolve(null) : api.getNote(noteId)),
    [noteId, isNew],
  );

  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [category, setCategory] = useState("");
  const [tags, setTags] = useState("");
  const [pinned, setPinned] = useState(false);
  const [tab, setTab] = useState<"write" | "preview">("write");
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [revisions, setRevisions] = useState<Revision[] | null>(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    if (data) {
      setTitle(data.title);
      setContent(data.content_md);
      setCategory(data.category || "");
      setTags(data.tags.join(", "));
      setPinned(data.pinned);
      setDirty(false);
    }
  }, [data]);

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "s") {
        event.preventDefault();
        void save();
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [title, content, category, tags, pinned]);

  const save = async () => {
    if (!title.trim()) {
      toast.error("A note needs a title.");
      return;
    }
    setSaving(true);
    const payload = {
      title: title.trim(),
      content_md: content,
      category: category.trim() || null,
      tags: tags.split(",").map((tag) => tag.trim()).filter(Boolean),
      pinned,
    };
    try {
      if (isNew) {
        const created = await api.createNote(payload);
        toast.success("Note created.");
        navigate(`/notes/${created.id}`, { replace: true });
      } else {
        await api.updateNote(noteId, payload);
        toast.success("Note saved.");
        setDirty(false);
        void reload();
      }
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Save failed");
    } finally {
      setSaving(false);
    }
  };

  const openRevisions = async () => {
    try {
      setRevisions(await api.noteRevisions(noteId));
    } catch {
      toast.error("Could not load revisions.");
    }
  };

  const restore = async (revision: Revision) => {
    try {
      await api.restoreRevision(noteId, revision.id);
      toast.success("Revision restored.");
      setRevisions(null);
      void reload();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Restore failed");
    }
  };

  const remove = async () => {
    try {
      await api.deleteNote(noteId);
      toast.success("Note deleted.");
      navigate("/notes");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Delete failed");
    }
  };

  const followWikilink = async (target: string) => {
    const match = data?.links.find((link) => link.target_title.toLowerCase() === target.toLowerCase());
    if (match?.target_note_id) {
      navigate(`/notes/${match.target_note_id}`);
      return;
    }
    try {
      const results = await api.listNotes({ q: target, limit: 5 });
      const exact = results.items.find((note) => note.title.toLowerCase() === target.toLowerCase());
      if (exact) navigate(`/notes/${exact.id}`);
      else {
        toast.info(`No note titled “${target}” yet. Save this note to create the link.`);
      }
    } catch {
      toast.error("Could not resolve that link.");
    }
  };

  const links = useMemo(() => {
    const matches = [...content.matchAll(/\[\[([^\]|]+)(?:\|[^\]]+)?\]\]/g)];
    return Array.from(new Set(matches.map((match) => match[1].trim())));
  }, [content]);

  if (!isNew && loading && !data) return <LoadingBlock label="Opening note…" />;
  if (!isNew && (error || !data)) {
    return (
      <div className="panel p-8 text-center">
        <p className="text-sm text-rose">{error || "Note not found"}</p>
        <Link to="/notes" className="btn-ghost mt-3">Back to notes</Link>
      </div>
    );
  }

  const note: Note | null = data;

  return (
    <div className="animate-fade-up">
      <div className="mb-4 flex items-center justify-between">
        <Link to="/notes" className="btn-subtle px-1 text-xs">
          <ArrowLeft size={14} /> All notes
        </Link>
        <div className="flex items-center gap-2">
          {!isNew && (
            <button className="btn-ghost" onClick={openRevisions}>
              <History size={15} /> History
            </button>
          )}
          {!isNew && (
            <button className="btn-danger" onClick={() => setDeleting(true)}>
              <Trash2 size={15} />
            </button>
          )}
          <button className="btn-primary" onClick={save} disabled={saving}>
            {saving ? <Loader2 size={16} className="animate-spin" /> : <Save size={16} />}
            {isNew ? "Create note" : "Save"}
          </button>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
        <div className="panel flex min-h-[70vh] flex-col p-5">
          <input
            value={title}
            onChange={(event) => {
              setTitle(event.target.value);
              setDirty(true);
            }}
            placeholder="Untitled note"
            className="w-full border-0 bg-transparent text-2xl font-bold tracking-tight text-white placeholder:text-ink-600 focus:outline-none"
          />
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <input
              value={category}
              onChange={(event) => {
                setCategory(event.target.value);
                setDirty(true);
              }}
              placeholder="Category"
              className="rounded-lg border border-white/[0.08] bg-white/[0.02] px-2.5 py-1 text-xs text-ink-300 placeholder:text-ink-600 focus:border-accent/50 focus:outline-none"
            />
            <input
              value={tags}
              onChange={(event) => {
                setTags(event.target.value);
                setDirty(true);
              }}
              placeholder="tags, comma, separated"
              className="flex-1 rounded-lg border border-white/[0.08] bg-white/[0.02] px-2.5 py-1 text-xs text-ink-300 placeholder:text-ink-600 focus:border-accent/50 focus:outline-none"
            />
            <button
              onClick={() => {
                setPinned((value) => !value);
                setDirty(true);
              }}
              className={clsx("rounded-lg border px-2.5 py-1 text-xs transition", pinned ? "border-amber/40 bg-amber/10 text-amber" : "border-white/[0.08] text-ink-400 hover:text-white")}
            >
              <Pin size={12} className="mr-1 inline" /> {pinned ? "Pinned" : "Pin"}
            </button>
          </div>

          <div className="mt-4 flex items-center gap-1 border-b border-white/[0.07]">
            <button
              onClick={() => setTab("write")}
              className={clsx("flex items-center gap-1.5 px-3 py-2 text-xs font-semibold transition", tab === "write" ? "border-b-2 border-accent text-white" : "text-ink-400 hover:text-ink-200")}
            >
              <Pencil size={13} /> Write
            </button>
            <button
              onClick={() => setTab("preview")}
              className={clsx("flex items-center gap-1.5 px-3 py-2 text-xs font-semibold transition", tab === "preview" ? "border-b-2 border-accent text-white" : "text-ink-400 hover:text-ink-200")}
            >
              <Eye size={13} /> Preview
            </button>
            <span className="ml-auto flex items-center gap-2 pr-1 text-[10px] text-ink-600">
              {dirty ? "Unsaved changes" : note ? `Saved ${timeAgo(note.updated_at)}` : "New note"}
              <span className="hidden sm:inline">· ⌘S to save</span>
            </span>
          </div>

          {tab === "write" ? (
            <textarea
              value={content}
              onChange={(event) => {
                setContent(event.target.value);
                setDirty(true);
              }}
              placeholder="Write in Markdown. Link notes with [[Wikilinks]]."
              className="mt-3 min-h-[50vh] flex-1 resize-none border-0 bg-transparent font-mono text-[13px] leading-relaxed text-ink-200 placeholder:text-ink-600 focus:outline-none"
            />
          ) : (
            <div className="mt-4 flex-1">
              {content.trim() ? (
                <Markdown content={content} onWikilink={followWikilink} />
              ) : (
                <p className="py-10 text-center text-sm text-ink-500">Nothing to preview yet.</p>
              )}
            </div>
          )}
        </div>

        <div className="space-y-4">
          <div className="panel p-4">
            <p className="section-title mb-2 flex items-center gap-1.5"><Link2 size={13} /> Outgoing links</p>
            {links.length === 0 ? (
              <p className="text-xs text-ink-500">No wikilinks. Wrap a title in [[double brackets]].</p>
            ) : (
              <div className="space-y-1">
                {links.map((target) => {
                  const match = note?.links.find((link) => link.target_title.toLowerCase() === target.toLowerCase());
                  return (
                    <button
                      key={target}
                      onClick={() => followWikilink(target)}
                      className="flex w-full items-center gap-1.5 rounded-lg px-2 py-1.5 text-left text-xs text-accent-soft transition hover:bg-white/[0.05]"
                    >
                      <CornerDownRight size={12} /> {target}
                      {!match?.target_note_id && <span className="ml-auto text-[9px] text-ink-600">unresolved</span>}
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          <div className="panel p-4">
            <p className="section-title mb-2">Backlinks</p>
            {!note || note.backlinks.length === 0 ? (
              <p className="text-xs text-ink-500">No other notes link here yet.</p>
            ) : (
              <div className="space-y-1.5">
                {note.backlinks.map((backlink) => (
                  <Link key={backlink.note_id} to={`/notes/${backlink.note_id}`} className="block rounded-lg border border-white/[0.06] bg-white/[0.02] px-2.5 py-2 transition hover:border-white/[0.14]">
                    <p className="text-xs font-semibold text-white">{backlink.title}</p>
                    <p className="mt-0.5 line-clamp-2 text-[10px] text-ink-500">{backlink.snippet}</p>
                  </Link>
                ))}
              </div>
            )}
          </div>

          {note && (
            <div className="panel p-4 text-[11px] text-ink-500">
              <p>Created {formatDateTime(note.created_at)}</p>
              <p className="mt-1">Updated {formatDateTime(note.updated_at)}</p>
            </div>
          )}
        </div>
      </div>

      <Modal
        open={revisions !== null}
        onClose={() => setRevisions(null)}
        title="Revision history"
        description="Restoring a revision saves the current version first."
        size="lg"
      >
        {!revisions || revisions.length === 0 ? (
          <p className="py-6 text-center text-sm text-ink-500">No revisions recorded yet.</p>
        ) : (
          <div className="space-y-2">
            {revisions.map((revision) => (
              <div key={revision.id} className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-sm font-semibold text-white">{revision.title}</p>
                  <span className="text-[10px] text-ink-500">{formatDateTime(revision.created_at)}</span>
                </div>
                <p className="mt-1 line-clamp-2 text-xs text-ink-400">{revision.content_md.slice(0, 220)}</p>
                <button className="btn-ghost mt-2 px-2 py-1 text-xs" onClick={() => restore(revision)}>
                  Restore this version
                </button>
              </div>
            ))}
          </div>
        )}
      </Modal>

      <Modal
        open={deleting}
        onClose={() => setDeleting(false)}
        title="Delete note?"
        description="This permanently removes the note, its revisions, and its links."
        size="sm"
        footer={
          <>
            <button className="btn-ghost" onClick={() => setDeleting(false)}>Cancel</button>
            <button className="btn-danger" onClick={remove}><Trash2 size={15} /> Delete</button>
          </>
        }
      >
        <p className="text-sm text-ink-300">{title}</p>
      </Modal>
    </div>
  );
}
