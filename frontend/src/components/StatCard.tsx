import type { ReactNode } from "react";
import clsx from "clsx";

export function StatCard({
  label,
  value,
  icon,
  hint,
  accent = "accent",
  to,
  onClick,
}: {
  label: string;
  value: string | number;
  icon: ReactNode;
  hint?: string;
  accent?: "accent" | "mint" | "amber" | "sky" | "rose";
  to?: string;
  onClick?: () => void;
}) {
  const accents: Record<string, string> = {
    accent: "from-accent/20 text-accent-soft",
    mint: "from-mint/20 text-mint",
    amber: "from-amber/20 text-amber",
    sky: "from-sky/20 text-sky",
    rose: "from-rose/20 text-rose",
  };
  const Comp: any = to ? "a" : onClick ? "button" : "div";
  return (
    <Comp
      href={to}
      onClick={onClick}
      className={clsx(
        "panel panel-hover group flex flex-col gap-3 p-4 text-left",
        (to || onClick) && "cursor-pointer",
      )}
    >
      <div className="flex items-center justify-between">
        <span className="text-[11px] font-semibold uppercase tracking-[0.12em] text-ink-400">{label}</span>
        <span className={clsx("flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br to-transparent", accents[accent])}>
          {icon}
        </span>
      </div>
      <div>
        <p className="text-[26px] font-bold leading-none tracking-tight text-white">{value}</p>
        {hint && <p className="mt-1.5 text-[11px] text-ink-500">{hint}</p>}
      </div>
    </Comp>
  );
}
