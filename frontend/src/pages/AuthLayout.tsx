import type { ReactNode } from "react";
import { GitBranch, Network, Search, Sparkles } from "lucide-react";

const FEATURES = [
  { icon: Network, title: "Evidence-backed graph", text: "Every relationship carries the sentence that proves it." },
  { icon: Search, title: "Hybrid retrieval", text: "Keyword, semantic, entity, and graph search in one place." },
  { icon: Sparkles, title: "Grounded assistant", text: "Answers cite your sources — never invented facts." },
];

export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <div className="relative hidden overflow-hidden border-r border-white/[0.06] lg:flex lg:flex-col lg:justify-between lg:p-12">
        <div className="absolute inset-0 bg-grid-faint bg-grid opacity-60" />
        <div className="absolute -left-24 top-1/4 h-72 w-72 rounded-full bg-accent/25 blur-[120px]" />
        <div className="absolute -right-16 bottom-10 h-64 w-64 rounded-full bg-mint/15 blur-[120px]" />
        <div className="relative flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-accent to-accent-deep shadow-glow">
            <GitBranch size={20} className="text-white" />
          </div>
          <div>
            <p className="text-base font-bold text-white">PKGE</p>
            <p className="text-[10px] font-medium uppercase tracking-[0.2em] text-ink-500">Knowledge Graph Engine</p>
          </div>
        </div>

        <div className="relative max-w-md">
          <h1 className="text-4xl font-bold leading-tight tracking-tight text-white">
            Turn scattered notes into a{" "}
            <span className="bg-gradient-to-r from-accent-soft to-mint bg-clip-text text-transparent">
              living knowledge graph
            </span>
            .
          </h1>
          <p className="mt-4 text-sm leading-relaxed text-ink-400">
            Ingest documents, notes, and web pages. PKGE extracts entities and evidence-backed
            relationships, then lets you explore, search, and question everything you know.
          </p>
          <div className="mt-8 space-y-3">
            {FEATURES.map((feature) => (
              <div key={feature.title} className="flex items-start gap-3 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3.5">
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent/15 text-accent-soft">
                  <feature.icon size={16} />
                </div>
                <div>
                  <p className="text-sm font-semibold text-white">{feature.title}</p>
                  <p className="text-xs text-ink-400">{feature.text}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <p className="relative text-[11px] text-ink-600">
          Local-first · SQLite or PostgreSQL · Optional Neo4j & LLM integrations
        </p>
      </div>

      <div className="flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-sm animate-fade-up">{children}</div>
      </div>
    </div>
  );
}
