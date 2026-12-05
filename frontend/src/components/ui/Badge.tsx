import clsx from "clsx";
import type { ReactNode } from "react";

export function Badge({
  children,
  color,
  soft,
  className,
  dot,
}: {
  children: ReactNode;
  color?: string;
  soft?: string;
  className?: string;
  dot?: boolean;
}) {
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold",
        className,
      )}
      style={
        color
          ? { color, borderColor: `${color}55`, background: soft || `${color}18` }
          : undefined
      }
    >
      {dot && <span className="h-1.5 w-1.5 rounded-full" style={{ background: color || "currentColor" }} />}
      {children}
    </span>
  );
}

const STATUS_STYLES: Record<string, string> = {
  ready: "border-mint/30 bg-mint/10 text-mint",
  completed: "border-mint/30 bg-mint/10 text-mint",
  processing: "border-amber/30 bg-amber/10 text-amber",
  queued: "border-sky/30 bg-sky/10 text-sky",
  retry: "border-amber/30 bg-amber/10 text-amber",
  pending: "border-sky/30 bg-sky/10 text-sky",
  failed: "border-rose/30 bg-rose/10 text-rose",
  accepted: "border-mint/30 bg-mint/10 text-mint",
  new: "border-accent/30 bg-accent/10 text-accent-soft",
  dismissed: "border-white/10 bg-white/5 text-ink-400",
};

export function StatusBadge({ status }: { status: string }) {
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold capitalize",
        STATUS_STYLES[status] || "border-white/10 bg-white/5 text-ink-300",
      )}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {status}
    </span>
  );
}
