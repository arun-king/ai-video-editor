import { create } from 'zustand'
import { persist, createJSONStorage } from 'zustand/middleware'

let _id = 0
const nextId = () => ++_id

/**
 * Factory — creates a fresh upload item object from a File.
 */
export function createUploadItem(file, mediaType) {
  return {
    id:           `${mediaType}-${nextId()}-${Date.now()}`,
    file,
    mediaType,        // 'video' | 'audio'
    name:         file.name,
    size:         file.size,
    mimeType:     file.type,

    // Upload state
    status:       'idle',   // idle | uploading | paused | completed | failed | cancelled
    progress:     0,        // 0 – 100
    uploadedBytes: 0,
    currentChunk: 0,
    totalChunks:  0,
    uploadId:     null,
    assetId:      null,     // server video_id / music_id after complete

    // Preview
    thumbnail:    null,     // data URL for video frames
    error:        null,
  }
}

/**
 * useUploadStore — central Zustand store for the upload queue.
 * Persists the active project id so Timeline can load the right media.
 */
export const useUploadStore = create(
  persist(
    (set, get) => ({
      uploads:   [],
      projectId: null,

      setProjectId: (id) => set({ projectId: id }),

      addUpload: (item) =>
        set((s) => ({ uploads: [...s.uploads, item] })),

      updateUpload: (id, patch) =>
        set((s) => ({
          uploads: s.uploads.map((u) => (u.id === id ? { ...u, ...patch } : u)),
        })),

      removeUpload: (id) =>
        set((s) => ({ uploads: s.uploads.filter((u) => u.id !== id) })),

      clearFinished: () =>
        set((s) => ({
          uploads: s.uploads.filter(
            (u) => u.status !== 'completed' && u.status !== 'cancelled'
          ),
        })),

      getById: (id) => get().uploads.find((u) => u.id === id),
    }),
    {
      name: 'wedding-editor-upload',
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({ projectId: state.projectId }),
    }
  )
)
