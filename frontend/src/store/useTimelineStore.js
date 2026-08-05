import { create } from 'zustand'

const MAX_HISTORY = 50
const SNAP_THRESHOLD = 12 // timeline units

/** Timeline units: 100 units = 1 second (matches TimelineRuler labels). */
export const UNITS_PER_SECOND = 100

const emptyTracks = [
  { id: 'track-video', name: 'Video', type: 'video', muted: false },
  { id: 'track-audio', name: 'Audio', type: 'audio', muted: false },
]

const initialState = {
  clips: [],
  tracks: emptyTracks,
  zoom: 1,
  playheadPosition: 0,
  isPlaying: false,
  projectId: null,
  loadError: null,
  isLoadingMedia: false,
  activeTool: 'select', // 'select' | 'razor'
  snapEnabled: true,
  selectedClipId: null,
  clipboard: null,
  beatMarkers: [], // seconds
}

function uniqueByKey(items, keyFn) {
  const seen = new Set()
  return items.filter((item) => {
    const key = keyFn(item)
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })
}

export const useTimelineStore = create((set, get) => ({
  ...initialState,
  past: [],
  future: [],

  saveHistory: () => {
    const { clips, tracks, past } = get()
    const newPast = [...past, { clips, tracks }]
    if (newPast.length > MAX_HISTORY) newPast.shift()
    set({ past: newPast, future: [] })
  },

  undo: () => {
    const { past, future, clips, tracks } = get()
    if (past.length === 0) return
    const previousState = past[past.length - 1]
    set({
      past: past.slice(0, -1),
      future: [{ clips, tracks }, ...future],
      clips: previousState.clips,
      tracks: previousState.tracks,
      selectedClipId: null,
    })
  },

  redo: () => {
    const { past, future, clips, tracks } = get()
    if (future.length === 0) return
    const nextState = future[0]
    set({
      past: [...past, { clips, tracks }],
      future: future.slice(1),
      clips: nextState.clips,
      tracks: nextState.tracks,
      selectedClipId: null,
    })
  },

  setZoom: (zoom) => set({ zoom }),
  setPlayheadPosition: (position) => set({ playheadPosition: Math.max(0, position) }),
  togglePlaying: () => set((state) => ({ isPlaying: !state.isPlaying })),
  setPlaying: (isPlaying) => set({ isPlaying }),

  setActiveTool: (activeTool) => set({ activeTool }),
  toggleSnap: () => set((s) => ({ snapEnabled: !s.snapEnabled })),
  setSnapEnabled: (snapEnabled) => set({ snapEnabled }),
  selectClip: (selectedClipId) => set({ selectedClipId }),

  /**
   * Build timeline clips from API project media.
   * Dedupes by media id / filename so re-uploads don't stack duplicates.
   */
  loadFromMedia: (projectId, media, { defaultVideoSec = 8, defaultAudioSec = 30 } = {}) => {
    const videos = uniqueByKey(media?.videos || [], (v) => v.original_filename || v.filename || v.id)
    const music = uniqueByKey(media?.music || [], (m) => m.original_filename || m.filename || m.id)

    let cursor = 0
    const videoClips = videos.map((v, i) => {
      const durationSec = v.duration && v.duration > 0 ? v.duration : defaultVideoSec
      const duration = durationSec * UNITS_PER_SECOND
      const clip = {
        id: `video-${v.id}`,
        mediaId: v.id,
        trackId: 'track-video',
        start: cursor,
        duration,
        color: 'bg-blue-600',
        title: v.original_filename || v.filename || `Video ${i + 1}`,
        url: v.url,
        mimeType: v.mime_type,
        mediaType: 'video',
        sourceIn: 0,
        volume: 1,
        opacity: 1,
        speed: 1,
      }
      cursor += duration
      return clip
    })

    const audioClips = music.map((m, i) => {
      const durationSec = m.duration && m.duration > 0 ? m.duration : defaultAudioSec
      return {
        id: `audio-${m.id}`,
        mediaId: m.id,
        trackId: 'track-audio',
        start: 0,
        duration: durationSec * UNITS_PER_SECOND,
        color: 'bg-purple-600',
        title: m.original_filename || m.filename || `Audio ${i + 1}`,
        url: m.url,
        mimeType: m.mime_type,
        mediaType: 'audio',
        sourceIn: 0,
        volume: 1,
        opacity: 1,
        speed: 1,
      }
    })

    set({
      projectId,
      clips: [...videoClips, ...audioClips],
      tracks: emptyTracks,
      playheadPosition: 0,
      isPlaying: false,
      past: [],
      future: [],
      loadError: null,
      isLoadingMedia: false,
      selectedClipId: null,
    })
  },

  setLoadState: (patch) => set(patch),

  clearMedia: () =>
    set({
      ...initialState,
      past: [],
      future: [],
    }),

  /** Snap a start position to nearby clip edges / playhead when enabled. */
  snapPosition: (position, ignoreClipId = null) => {
    const { clips, playheadPosition, snapEnabled } = get()
    if (!snapEnabled) return Math.max(0, position)

    const targets = [0, playheadPosition]
    clips.forEach((c) => {
      if (c.id === ignoreClipId) return
      targets.push(c.start, c.start + c.duration)
    })

    let best = position
    let bestDist = SNAP_THRESHOLD
    for (const t of targets) {
      const d = Math.abs(position - t)
      if (d < bestDist) {
        bestDist = d
        best = t
      }
    }
    return Math.max(0, best)
  },

  /** Live drag update — does not push undo history. */
  moveClipLive: (id, newStart, newTrackId) => {
    const snapped = get().snapPosition(newStart, id)
    set((state) => ({
      clips: state.clips.map((clip) =>
        clip.id === id
          ? { ...clip, start: snapped, trackId: newTrackId || clip.trackId }
          : clip
      ),
    }))
  },

  moveClip: (id, newStart, newTrackId) => {
    get().saveHistory()
    get().moveClipLive(id, newStart, newTrackId)
  },

  resizeClipLive: (id, newStart, newDuration, { edge = 'right' } = {}) => {
    set((state) => ({
      clips: state.clips.map((clip) => {
        if (clip.id !== id) return clip
        const duration = Math.max(UNITS_PER_SECOND * 0.2, newDuration)
        const start = Math.max(0, newStart)
        const next = { ...clip, start, duration }
        // Left trim must advance sourceIn so preview stays in sync
        if (edge === 'left') {
          const deltaUnits = start - clip.start
          const deltaSec = deltaUnits / UNITS_PER_SECOND
          next.sourceIn = Math.max(0, (clip.sourceIn || 0) + deltaSec)
        }
        return next
      }),
    }))
  },

  resizeClip: (id, newStart, newDuration, opts) => {
    get().saveHistory()
    get().resizeClipLive(id, newStart, newDuration, opts)
  },

  addClip: (clip) => {
    get().saveHistory()
    set((state) => ({
      clips: [
        ...state.clips,
        {
          volume: 1,
          opacity: 1,
          speed: 1,
          sourceIn: 0,
          ...clip,
        },
      ],
    }))
  },

  removeClip: (id) => {
    get().saveHistory()
    set((state) => ({
      clips: state.clips.filter((clip) => clip.id !== id),
      selectedClipId: state.selectedClipId === id ? null : state.selectedClipId,
    }))
  },

  removeSelectedClip: () => {
    const { selectedClipId } = get()
    if (selectedClipId) get().removeClip(selectedClipId)
  },

  duplicateSelectedClip: () => {
    const { selectedClipId, clips } = get()
    const clip = clips.find((c) => c.id === selectedClipId)
    if (!clip) return
    get().saveHistory()
    const copy = {
      ...clip,
      id: `${clip.id}-dup-${Date.now()}`,
      start: clip.start + clip.duration + 4,
      title: `${clip.title} (copy)`,
    }
    set((state) => ({
      clips: [...state.clips, copy],
      selectedClipId: copy.id,
    }))
  },

  copySelectedClip: () => {
    const { selectedClipId, clips } = get()
    const clip = clips.find((c) => c.id === selectedClipId)
    if (!clip) return
    set({ clipboard: { ...clip } })
  },

  pasteClipboard: () => {
    const { clipboard, playheadPosition } = get()
    if (!clipboard) return
    get().saveHistory()
    const copy = {
      ...clipboard,
      id: `${clipboard.mediaType || 'clip'}-paste-${Date.now()}`,
      start: playheadPosition,
      title: clipboard.title,
    }
    set((state) => ({
      clips: [...state.clips, copy],
      selectedClipId: copy.id,
    }))
  },

  toggleTrackMute: (trackId) => {
    set((state) => ({
      tracks: state.tracks.map((t) =>
        t.id === trackId ? { ...t, muted: !t.muted } : t
      ),
    }))
  },

  setBeatMarkers: (beatMarkers) => set({ beatMarkers: beatMarkers || [] }),

  nudgePlayhead: (deltaUnits) => {
    set((state) => ({
      playheadPosition: Math.max(0, state.playheadPosition + deltaUnits),
      isPlaying: false,
    }))
  },

  /**
   * Split a clip at an absolute timeline position.
   * Keeps sourceIn offsets so preview stays in sync.
   */
  splitClipAt: (clipId, absolutePos) => {
    const { clips } = get()
    const clip = clips.find((c) => c.id === clipId)
    if (!clip) return false

    const minPiece = UNITS_PER_SECOND * 0.15
    if (
      absolutePos <= clip.start + minPiece ||
      absolutePos >= clip.start + clip.duration - minPiece
    ) {
      return false
    }

    const leftDuration = absolutePos - clip.start
    const rightDuration = clip.duration - leftDuration
    const sourceIn = clip.sourceIn || 0

    const left = {
      ...clip,
      id: `${clip.id}-a-${Date.now()}`,
      duration: leftDuration,
    }
    const right = {
      ...clip,
      id: `${clip.id}-b-${Date.now()}`,
      start: absolutePos,
      duration: rightDuration,
      sourceIn: sourceIn + leftDuration / UNITS_PER_SECOND,
    }

    get().saveHistory()
    set((state) => ({
      clips: [...state.clips.filter((c) => c.id !== clipId), left, right],
      selectedClipId: right.id,
    }))
    return true
  },

  /** Split selected clip (or any clip under playhead) at the playhead. */
  splitAtPlayhead: () => {
    const { clips, playheadPosition, selectedClipId } = get()
    const candidates = selectedClipId
      ? clips.filter((c) => c.id === selectedClipId)
      : clips.filter(
          (c) =>
            playheadPosition > c.start &&
            playheadPosition < c.start + c.duration
        )

    let splitAny = false
    // Split from the end so we don't mutate while iterating oddly
    ;[...candidates].reverse().forEach((c) => {
      if (get().splitClipAt(c.id, playheadPosition)) splitAny = true
    })
    return splitAny
  },

  updateClipMeta: (id, patch) => {
    set((state) => ({
      clips: state.clips.map((clip) => (clip.id === id ? { ...clip, ...patch } : clip)),
    }))
  },
}))
