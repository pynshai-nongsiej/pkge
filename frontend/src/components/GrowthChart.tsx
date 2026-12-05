import { useMemo, useState } from "react";

export function GrowthChart({ data }: { data: Array<{ date: string; documents: number; notes: number }> }) {
  const [hover, setHover] = useState<number | null>(null);
  const max = useMemo(
    () => Math.max(1, ...data.map((point) => point.documents + point.notes)),
    [data],
  );
  const total = data.reduce((sum, point) => sum + point.documents + point.notes, 0);

  return (
    <div>
      <div className="mb-4 flex items-end justify-between">
        <div>
          <p className="section-title">Ingestion activity</p>
          <p className="mt-1 text-sm text-ink-400">Documents and notes added over the last 14 days</p>
        </div>
        <div className="text-right">
          <p className="text-xl font-bold text-white">{total}</p>
          <p className="text-[11px] text-ink-500">items this period</p>
        </div>
      </div>
      <div className="flex h-36 items-end gap-1.5">
        {data.map((point, index) => {
          const totalHeight = ((point.documents + point.notes) / max) * 100;
          const docHeight = point.documents + point.notes > 0 ? (point.documents / (point.documents + point.notes)) * 100 : 0;
          return (
            <div
              key={point.date}
              className="group relative flex flex-1 flex-col items-center justify-end"
              onMouseEnter={() => setHover(index)}
              onMouseLeave={() => setHover(null)}
            >
              {hover === index && (
                <div className="absolute bottom-full z-10 mb-1.5 whitespace-nowrap rounded-lg border border-white/10 bg-ink-800 px-2.5 py-1.5 text-[11px] shadow-xl">
                  <p className="font-semibold text-white">{point.date}</p>
                  <p className="text-sky">{point.documents} docs</p>
                  <p className="text-amber">{point.notes} notes</p>
                </div>
              )}
              <div
                className="flex w-full flex-col justify-end overflow-hidden rounded-md bg-white/[0.03] transition group-hover:bg-white/[0.06]"
                style={{ height: `${Math.max(4, totalHeight)}%` }}
              >
                <div className="w-full bg-amber/80" style={{ height: `${docHeight}%` }} />
                <div className="w-full bg-sky/80" style={{ height: `${100 - docHeight}%` }} />
              </div>
              {index % 3 === 0 && (
                <span className="mt-2 text-[9px] text-ink-600">{point.date.slice(5)}</span>
              )}
            </div>
          );
        })}
      </div>
      <div className="mt-3 flex items-center gap-4 text-[11px] text-ink-400">
        <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-sm bg-amber/80" />Documents</span>
        <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-sm bg-sky/80" />Notes</span>
      </div>
    </div>
  );
}
