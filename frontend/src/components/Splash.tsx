import { GitBranch } from "lucide-react";

export function Splash() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-5">
      <div className="relative flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-accent to-accent-deep shadow-glow">
        <GitBranch size={26} className="text-white" />
        <span className="absolute inset-0 animate-ping rounded-2xl border border-accent/40" />
      </div>
      <p className="text-sm font-medium tracking-wide text-ink-400">Waking the knowledge graph…</p>
    </div>
  );
}
