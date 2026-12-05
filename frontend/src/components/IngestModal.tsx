import { useRef, useState } from "react";
import { FileUp, Link2, Loader2, Plus, UploadCloud, X } from "lucide-react";
import clsx from "clsx";
import { Modal } from "@/components/ui/Modal";
import { api, ApiError } from "@/services/api";
import { toast } from "@/store/ui";
import { formatBytes } from "@/lib/format";

type Tab = "upload" | "paste" | "url";

const ACCEPTED = ".pdf,.docx,.txt,.md,.markdown,.html,.htm";

export function IngestModal({
  open,
  onClose,
  onIngested,
}: {
  open: boolean;
  onClose: () => void;
  onIngested: () => void;
}) {
  const [tab, setTab] = useState<Tab>("upload");
  const [files, setFiles] = useState<File[]>([]);
  const [dragging, setDragging] = useState(false);
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<Array<{ filename: string; error: string }>>([]);
  const inputRef = useRef<HTMLInputElement>(null);

  const reset = () => {
    setFiles([]);
    setTitle("");
    setText("");
    setUrl("");
    setErrors([]);
    setBusy(false);
  };

  const close = () => {
    reset();
    onClose();
  };

  const addFiles = (incoming: FileList | File[]) => {
    const list = Array.from(incoming);
    setFiles((current) => {
      const merged = [...current];
      for (const file of list) {
        if (!merged.some((existing) => existing.name === file.name && existing.size === file.size)) {
          merged.push(file);
        }
      }
      return merged.slice(0, 20);
    });
  };

  const submit = async () => {
    setBusy(true);
    setErrors([]);
    try {
      if (tab === "upload") {
        if (files.length === 0) {
          toast.error("Choose at least one file to upload.");
          setBusy(false);
          return;
        }
        const result = await api.uploadDocuments(files);
        if (result.errors.length) {
          setErrors(result.errors);
          if (result.documents.length === 0) {
            setBusy(false);
            return;
          }
        }
        if (result.documents.length) {
          toast.success(`Ingested ${result.documents.length} document${result.documents.length === 1 ? "" : "s"}.`);
        }
      } else if (tab === "paste") {
        if (!title.trim() || !text.trim()) {
          toast.error("A title and body text are required.");
          setBusy(false);
          return;
        }
        await api.pasteDocument({ title: title.trim(), text });
        toast.success("Text ingested and queued for extraction.");
      } else {
        if (!url.trim()) {
          toast.error("Enter a URL to import.");
          setBusy(false);
          return;
        }
        await api.importUrl(url.trim());
        toast.success("Web page imported.");
      }
      onIngested();
      if (errors.length === 0) close();
      else setBusy(false);
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Ingestion failed";
      toast.error(message);
      setBusy(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={close}
      title="Ingest content"
      description="Add documents, notes, or web pages to your knowledge graph."
      size="lg"
      footer={
        <>
          <button className="btn-ghost" onClick={close} disabled={busy}>Cancel</button>
          <button className="btn-primary" onClick={submit} disabled={busy}>
            {busy ? <Loader2 size={16} className="animate-spin" /> : <Plus size={16} />}
            {busy ? "Ingesting…" : "Ingest"}
          </button>
        </>
      }
    >
      <div className="mb-4 flex gap-1 rounded-xl border border-white/[0.07] bg-white/[0.02] p-1">
        {[
          { id: "upload" as Tab, label: "Upload files", icon: UploadCloud },
          { id: "paste" as Tab, label: "Paste text", icon: FileUp },
          { id: "url" as Tab, label: "Import URL", icon: Link2 },
        ].map((item) => (
          <button
            key={item.id}
            onClick={() => setTab(item.id)}
            className={clsx(
              "flex flex-1 items-center justify-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition",
              tab === item.id ? "bg-accent/20 text-white" : "text-ink-400 hover:text-ink-200",
            )}
          >
            <item.icon size={15} /> {item.label}
          </button>
        ))}
      </div>

      {tab === "upload" && (
        <div>
          <div
            onDragOver={(event) => {
              event.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => {
              event.preventDefault();
              setDragging(false);
              if (event.dataTransfer.files) addFiles(event.dataTransfer.files);
            }}
            onClick={() => inputRef.current?.click()}
            className={clsx(
              "flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed px-6 py-10 text-center transition",
              dragging ? "border-accent/60 bg-accent/10" : "border-white/[0.1] bg-white/[0.02] hover:border-white/[0.2]",
            )}
          >
            <UploadCloud size={30} className="text-accent-soft" />
            <p className="text-sm font-medium text-white">Drop files here or click to browse</p>
            <p className="text-xs text-ink-500">PDF, DOCX, TXT, Markdown, HTML · up to 20 files</p>
            <input
              ref={inputRef}
              type="file"
              multiple
              accept={ACCEPTED}
              className="hidden"
              onChange={(event) => event.target.files && addFiles(event.target.files)}
            />
          </div>

          {files.length > 0 && (
            <div className="mt-3 space-y-1.5">
              {files.map((file) => (
                <div key={`${file.name}-${file.size}`} className="flex items-center gap-2 rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2">
                  <FileUp size={14} className="text-ink-400" />
                  <span className="min-w-0 flex-1 truncate text-sm text-ink-200">{file.name}</span>
                  <span className="text-[11px] text-ink-500">{formatBytes(file.size)}</span>
                  <button
                    className="text-ink-500 hover:text-rose"
                    onClick={() => setFiles((current) => current.filter((item) => item !== file))}
                    aria-label={`Remove ${file.name}`}
                  >
                    <X size={14} />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {tab === "paste" && (
        <div className="space-y-3">
          <div>
            <label className="label" htmlFor="paste-title">Title</label>
            <input id="paste-title" className="input" value={title} onChange={(event) => setTitle(event.target.value)} placeholder="Research notes on graph databases" />
          </div>
          <div>
            <label className="label" htmlFor="paste-body">Content</label>
            <textarea
              id="paste-body"
              className="input min-h-[220px] resize-y font-mono text-[13px] leading-relaxed"
              value={text}
              onChange={(event) => setText(event.target.value)}
              placeholder="Paste an article, meeting notes, or any text…"
            />
          </div>
        </div>
      )}

      {tab === "url" && (
        <div>
          <label className="label" htmlFor="url-input">Page URL</label>
          <input
            id="url-input"
            className="input"
            value={url}
            onChange={(event) => setUrl(event.target.value)}
            placeholder="https://example.com/article"
          />
          <p className="mt-2 text-xs text-ink-500">
            Private and internal addresses are blocked. Only public HTTP(S) pages are fetched.
          </p>
        </div>
      )}

      {errors.length > 0 && (
        <div className="mt-3 space-y-1 rounded-xl border border-rose/30 bg-rose/10 p-3">
          {errors.map((item) => (
            <p key={item.filename} className="text-xs text-rose">
              <span className="font-semibold">{item.filename}:</span> {item.error}
            </p>
          ))}
        </div>
      )}
    </Modal>
  );
}
