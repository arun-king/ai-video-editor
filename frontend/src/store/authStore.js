import { create } from 'zustand'
import { persist, createJSONStorage } from 'zustand/middleware'

/**
 * Auth store — persists tokens in localStorage.
 * Tokens are read by the Axios interceptor in services/api.js.
 */
export const useAuthStore = create(
  persist(
    (set, get) => ({
      // ── State ─────────────────────────────────────────
      user: null,
      accessToken: null,
      refreshToken: null,
      isLoading: false,
      error: null,

      // ── Actions ───────────────────────────────────────
      setTokens: (accessToken, refreshToken) =>
        set({ accessToken, refreshToken, error: null }),

      setUser: (user) => set({ user }),

      setLoading: (isLoading) => set({ isLoading }),

      setError: (error) => set({ error }),

      clearError: () => set({ error: null }),

      logout: () =>
        set({
          user: null,
          accessToken: null,
          refreshToken: null,
          error: null,
        }),

      // ── Computed ──────────────────────────────────────
      isAuthenticated: () => Boolean(get().accessToken),
    }),
    {
      name: 'wedding-editor-auth',
      storage: createJSONStorage(() => localStorage),
      // Only persist tokens and user — not loading/error state
      partialize: (state) => ({
        user: state.user,
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
      }),
    }
  )
)
