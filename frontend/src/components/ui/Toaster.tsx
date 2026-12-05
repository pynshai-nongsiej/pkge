import { AlertTriangle, CheckCircle2, Info, X } from "lucide-react";
import clsx from "clsx";
import { useUiStore } from "@/store/ui";

const ICONS = {
  success: CheckCircle2,
  error: AlertTriangle,
  info: Info,
};

const STYLES = {
  success: "border-mint/30 bg-mint/10 text-mint",
  error: "border-rose/30 bg-rose/10 text-rose",
  info: "border-sky/30 bg-sky/10 text-sky",
};

export function Toaster() {
  const toasts = useUiStore((state) => state.toasts);
  const dismiss = useUiStore((state) => state.dismissToast);
  return (
    <div className="pointer-events-none fixed bottom-5 right-5 z-[60] flex w-full max-w-sm flex-col gap-2">
      {toasts.map((toast) => {
        const Icon = ICONS[toast.kind];
        return (
          <div
            key={toast.id}
            className={clsx(
              "pointer-events-auto flex animate-fade-up items-start gap-3 rounded-xl border px-4 py-3 shadow-xl backdrop-blur-xl",
              STYLES[toast.kind],
            )}
          >
            <Icon size={18} className="mt-0.5 shrink-0" />
            <p className="flex-1 text-sm font-medium text-ink-100">{toast.message}</p>
            <button onClick={() => dismiss(toast.id)} className="text-ink-400 hover:text-white" aria-label="Dismiss">
              <X size={15} />
            </button>
          </div>
        );
      })}
    </div>
  );
}
