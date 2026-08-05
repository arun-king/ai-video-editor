import { create } from 'zustand'
import { persist } from 'zustand/middleware'

export const useEventWizardStore = create(
  persist(
    (set) => ({
      projectId: null,
      eventType: null,
      styleId: 'cinematic',
      session: null,
      busy: false,
      message: '',
      error: '',
      uploadProgress: { video: 0, music: 0 },

      setProjectId: (projectId) => set({ projectId }),
      setEventType: (eventType) => set({ eventType }),
      setStyleId: (styleId) => set({ styleId }),
      setSession: (session) => set({ session, error: '' }),
      setBusy: (busy) => set({ busy }),
      setMessage: (message) => set({ message }),
      // Clearing error must NOT clear busy — that made Generate look like a no-op
      setError: (error) => set({ error: error || '' }),
      setUploadProgress: (uploadProgress) => set({ uploadProgress }),
      reset: () =>
        set({
          session: null,
          busy: false,
          message: '',
          error: '',
          uploadProgress: { video: 0, music: 0 },
        }),
    }),
    {
      name: 'event-wizard',
      partialize: (s) => ({
        projectId: s.projectId,
        eventType: s.eventType,
        styleId: s.styleId,
      }),
    },
  ),
)
