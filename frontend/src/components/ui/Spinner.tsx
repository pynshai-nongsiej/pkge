import clsx from "clsx";

export function Spinner({ className, size = 18 }: { className?: string; size?: number }) {
  return (
    <span
      className={clsx("inline-block animate-spin rounded-full border-2 border-white/20 border-t-white/80", className)}
      style={{ width: size, height: size }}
      role="status"
      aria-label="Loading"
    />
  );
}

export function LoadingBlock({ label = "Loading…", className }: { label?: string; className?: string }) {
  return (
    <div className={clsx("flex flex-col items-center justify-center gap-3 py-16 text-ink-400", className)}>
      <Spinner size={26} />
      <p className="text-sm">{label}</p>
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={clsx("skeleton", className)} />;
}
