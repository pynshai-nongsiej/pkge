import { create } from "zustand";
import { ApiError, api, getToken, setToken } from "@/services/api";
import type { User } from "@/types";

interface AuthState {
  user: User | null;
  token: string | null;
  status: "idle" | "loading" | "authenticated" | "anonymous";
  error: string | null;
  bootstrap: () => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, displayName: string) => Promise<void>;
  logout: () => Promise<void>;
  setUser: (user: User) => void;
  clearError: () => void;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  user: null,
  token: getToken(),
  status: "idle",
  error: null,

  bootstrap: async () => {
    const token = getToken();
    if (!token) {
      set({ status: "anonymous", user: null, token: null });
      return;
    }
    set({ status: "loading", token });
    try {
      const user = await api.me();
      set({ user, status: "authenticated", token });
    } catch {
      setToken(null);
      set({ user: null, token: null, status: "anonymous" });
    }
  },

  login: async (email, password) => {
    set({ error: null });
    try {
      const result = await api.login({ email, password });
      setToken(result.access_token);
      set({ token: result.access_token, user: result.user, status: "authenticated" });
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Unable to sign in";
      set({ error: message });
      throw error;
    }
  },

  register: async (email, password, displayName) => {
    set({ error: null });
    try {
      const result = await api.register({ email, password, display_name: displayName });
      setToken(result.access_token);
      set({ token: result.access_token, user: result.user, status: "authenticated" });
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Unable to create account";
      set({ error: message });
      throw error;
    }
  },

  logout: async () => {
    try {
      if (get().token) await api.logout();
    } catch {
      /* session may already be invalid */
    }
    setToken(null);
    set({ user: null, token: null, status: "anonymous", error: null });
  },

  setUser: (user) => set({ user }),
  clearError: () => set({ error: null }),
}));

if (typeof window !== "undefined") {
  window.addEventListener("pkge:unauthorized", () => {
    const state = useAuthStore.getState();
    if (state.status === "authenticated") {
      useAuthStore.setState({ user: null, token: null, status: "anonymous" });
    }
  });
}
