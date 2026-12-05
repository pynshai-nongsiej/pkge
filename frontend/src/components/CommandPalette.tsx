import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Boxes, CornerDownLeft, FileText, Search, Sparkles, StickyNote, X } from "lucide-react";
import clsx from "clsx";
import { api } from "@/services/api";
import { useUiStore } from "@/store/ui";
import type { SearchResult } from "@/types";

const QUICK = [
  { label: "Go to Dashboard", to: "/", icon: Sparkles },
  { label: "Open Graph Explorer", to: "/graph", icon: Boxes },
  { label: "Browse Documents", to: "/documents", icon: FileText },
  { label: "Open Notes", to: "/notes", icon: StickyNote },
  { label: "Ask the Assistant", to: "/assistant", icon: Sparkles },
];

function resultIcon(kind: string) {
  if (kind === "document") return FileText;
  if (kind === "note") return StickyNote;
  return Boxes;
}

export function CommandPalette() {
  const open = useUiStore((state) => state.paletteOpen);
  const setPalette = useUiStore((state) => state.setPalette);
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPalette(!open);
      }
      if (event.key === "Escape") setPalette(false);
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [open, setPalette]);

  useEffect(() => {
    if (open) {
      setQuery("");
      setResults([]);
      setActive(0);
      window.setTimeout(() => inputRef.current?.focus(), 30);
    }
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const term = query.trim();
    if (term.length < 2) {
      setResults([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    let cancelled = false;
    const timer = window.setTimeout(async () => {
      try {
        const response = await api.search({ q: term, mode: "hybrid", limit: 8 });
        if (!cancelled) setResults(response.results);
      } catch {
        if (!cancelled) setResults([]);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }, 220);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [query, open]);

  const items = useMemo(() => {
    const navItems = QUICK.filter((item) =>
      item.label.toLowerCase().includes(query.trim().toLowerCase()),
    );
    return [
      ...results.map((result) => ({
        key: `result-${result.kind}-${result.id}`,
        label: result.title,
        sub: result.snippet,
        to:
          result.kind === "document"
            ? `/documents/${result.document_id || result.id}`
            : result.kind === "note"
              ? `/notes/${result.note_id || result.id}`
              : `/entities/${result.entity_id || result.id}`,
        icon: resultIcon(result.kind),
        kind: result.kind,
      })),
      ...navItems.map((item) => ({
        key: `nav-${item.to}`,
        label: item.label,
        sub: "Navigation",
        to: item.to,
        icon: item.icon,
        kind: "nav",
      })),
    ];
  }, [results, query]);

  useEffect(() => setActive(0), [items.length]);

  if (!open) return null;

  const go = (to: string) => {
    setPalette(false);
    navigate(to);
  };

  return (
    <div className="fixed inset-0 z-[55] flex items-start justify-center p-4 pt-[12vh]">
      <div className="fixed inset-0 bg-black/70 backdrop-blur-sm" onClick={() => setPalette(false)} />
      <div className="relative z-10 w-full max-w-xl overflow-hidden rounded-2xl border border-white/[0.1] bg-ink-850 shadow-2xl">
        <div className="flex items-center gap-3 border-b border-white/[0.07] px-4">
          <Search size={17} className="text-ink-500" />
          <input
            ref={inputRef}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "ArrowDown") {
                event.preventDefault();
                setActive((prev) => Math.min(prev + 1, items.length - 1));
              } else if (event.key === "ArrowUp") {
                event.preventDefault();
                setActive((prev) => Math.max(prev - 1, 0));
              } else if (event.key === "Enter" && items[active]) {
                go(items[active].to);
              }
            }}
            placeholder="Search knowledge or jump to a page…"
            className="w-full bg-transparent py-4 text-sm text-white placeholder:text-ink-500 focus:outline-none"
          />
          {loading && <span className="text-[11px] text-ink-500">searching…</span>}
          <button onClick={() => setPalette(false)} className="text-ink-500 hover:text-white" aria-label="Close">
            <X size={16} />
          </button>
        </div>
        <div className="max-h-[50vh] overflow-y-auto p-2">
          {items.length === 0 && (
            <p className="px-3 py-6 text-center text-sm text-ink-500">
              {query.trim().length < 2 ? "Type to search your knowledge graph." : "No matches found."}
            </p>
          )}
          {items.map((item, index) => (
            <button
              key={item.key}
              onMouseEnter={() => setActive(index)}
              onClick={() => go(item.to)}
              className={clsx(
                "flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition",
                index === active ? "bg-white/[0.07]" : "hover:bg-white/[0.04]",
              )}
            >
              <item.icon size={16} className="shrink-0 text-ink-400" />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-white">{item.label}</p>
                {item.sub && <p className="truncate text-[11px] text-ink-500">{item.sub}</p>}
              </div>
              <span className="rounded-md border border-white/[0.07] px-1.5 py-0.5 text-[10px] uppercase text-ink-500">
                {item.kind}
              </span>
              {index === active && <CornerDownLeft size={13} className="text-ink-500" />}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
