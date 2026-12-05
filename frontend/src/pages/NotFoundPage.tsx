import { Link } from "react-router-dom";
import { Compass } from "lucide-react";

export function NotFoundPage() {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 text-center">
      <div className="flex h-16 w-16 items-center justify-center rounded-2xl border border-white/[0.08] bg-white/[0.03] text-ink-400">
        <Compass size={28} />
      </div>
      <div>
        <p className="text-4xl font-bold text-white">404</p>
        <p className="mt-1 text-sm text-ink-400">This part of the graph does not exist.</p>
      </div>
      <Link to="/" className="btn-primary">Back to dashboard</Link>
    </div>
  );
}
