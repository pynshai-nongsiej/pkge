import { create } from "zustand";

export type ToastKind = "success" | "error" | "info";

export interface Toast {
  id: string;
  kind: ToastKind;
  message: string;
}

interface UiState {
  toasts: Toast[];
  sidebarOpen: boolean;
  paletteOpen: boolean;
  pushToast: (kind: ToastKind, message: string) => void;
  dismissToast: (id: string) => void;
  setSidebar: (open: boolean) => void;
  setPalette: (open: boolean) => void;
}

let counter = 0;

export const useUiStore = create<UiState>((set) => ({
  toasts: [],
  sidebarOpen: false,
  paletteOpen: false,
  pushToast: (kind, message) => {
    const id = `toast-${++counter}`;
    set((state) => ({ toasts: [...state.toasts, { id, kind, message }] }));
    window.setTimeout(() => {
      set((state) => ({ toasts: state.toasts.filter((toast) => toast.id !== id) }));
    }, 4200);
  },
  dismissToast: (id) => set((state) => ({ toasts: state.toasts.filter((toast) => toast.id !== id) })),
  setSidebar: (sidebarOpen) => set({ sidebarOpen }),
  setPalette: (paletteOpen) => set({ paletteOpen }),
}));

export const toast = {
  success: (message: string) => useUiStore.getState().pushToast("success", message),
  error: (message: string) => useUiStore.getState().pushToast("error", message),
  info: (message: string) => useUiStore.getState().pushToast("info", message),
};
