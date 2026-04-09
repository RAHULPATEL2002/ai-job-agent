import { create } from "zustand";
import { User } from "@/types";
import {
  clearTokens,
  normalizeTokenStorage,
  persistTokens,
  readAccessToken,
  readRefreshToken,
} from "@/lib/auth";

interface AuthStore {
  user: User | null;
  token: string | null;
  refreshToken: string | null;
  isLoading: boolean;
  error: string | null;
  isHydrated: boolean;

  // Actions
  setUser: (user: User | null) => void;
  setToken: (token: string | null) => void;
  setRefreshToken: (token: string | null) => void;
  setIsLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;
  login: (token: string, refreshToken: string, user: User) => void;
  logout: () => void;
  hydrate: () => Promise<void>;
}

export const useAuthStore = create<AuthStore>((set) => ({
  user: null,
  token: null,
  refreshToken: null,
  isLoading: false,
  error: null,
  isHydrated: false,

  setUser: (user) => set({ user }),
  setToken: (token) => set({ token }),
  setRefreshToken: (token) => set({ refreshToken: token }),
  setIsLoading: (loading) => set({ isLoading: loading }),
  setError: (error) => set({ error }),

  login: (token, refreshToken, user) => {
    set({ token, refreshToken, user, error: null });
    persistTokens(token, refreshToken);
  },

  logout: () => {
    set({ user: null, token: null, refreshToken: null, error: null });
    clearTokens();
  },

  hydrate: async () => {
    if (typeof window === "undefined") {
      set({ isHydrated: true });
      return;
    }

    try {
      const token = readAccessToken();
      const refreshToken = readRefreshToken();
      normalizeTokenStorage(token, refreshToken);

      set({
        token: token || null,
        refreshToken: refreshToken || null,
      });
    } catch {
      // Always release the app shell even if local storage/cookies are unavailable.
      set({ token: null, refreshToken: null });
    } finally {
      set({ isHydrated: true });
    }
  },
}));
