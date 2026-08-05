import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Film, Music2, RefreshCw, FolderOpen, AlertCircle } from 'lucide-react'
import TimelinePreview from './TimelinePreview'
import TimelineToolbar from './TimelineToolbar'
import TimelineRuler from './TimelineRuler'
import TimelineTracks from './TimelineTracks'
import ClipPropertiesPanel from './ClipPropertiesPanel'
import GenerateReelButton from './GenerateReelButton'
import { useTimelineStore, UNITS_PER_SECOND } from '../../store/useTimelineStore'
import { useUploadStore } from '../../store/uploadStore'
import { useProjects } from '../../hooks/useProjects'
import mediaService from '../../services/mediaService'

export default function TimelineEditor() {
  const isPlaying = useTimelineStore((s) => s.isPlaying)
  const setPlayheadPosition = useTimelineStore((s) => s.setPlayheadPosition)
  const loadFromMedia = useTimelineStore((s) => s.loadFromMedia)
  const setLoadState = useTimelineStore((s) => s.setLoadState)
  const clearMedia = useTimelineStore((s) => s.clearMedia)
  const updateClipMeta = useTimelineStore((s) => s.updateClipMeta)
  const clips = useTimelineStore((s) => s.clips)
  const isLoadingMedia = useTimelineStore((s) => s.isLoadingMedia)
  const loadError = useTimelineStore((s) => s.loadError)
  const timelineProjectId = useTimelineStore((s) => s.projectId)

  const projectId = useUploadStore((s) => s.projectId)
  const setProjectId = useUploadStore((s) => s.setProjectId)
  const { data: projectsData } = useProjects()

  const [selectedId, setSelectedId] = useState(projectId || '')

  // Keep local selector in sync with store
  useEffect(() => {
    if (projectId) setSelectedId(projectId)
  }, [projectId])

  // Auto-pick first project if none selected
  useEffect(() => {
    if (!projectId && projectsData?.items?.length) {
      const first = projectsData.items[0].id
      setProjectId(first)
      setSelectedId(first)
    }
  }, [projectId, projectsData, setProjectId])

  const loadMedia = async (pid) => {
    if (!pid) {
      clearMedia()
      return
    }
    setLoadState({ isLoadingMedia: true, loadError: null })
    try {
      const media = await mediaService.getProjectMedia(pid)
      loadFromMedia(pid, media)
    } catch (err) {
      clearMedia()
      setLoadState({
        isLoadingMedia: false,
        loadError:
          err.response?.data?.detail ||
          err.message ||
          'Failed to load project media',
      })
    }
  }

  useEffect(() => {
    if (selectedId) loadMedia(selectedId)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId])

  // Probe real durations from media elements once URLs are known
  useEffect(() => {
    clips.forEach((clip) => {
      if (!clip.url || clip._probed) return
      const el = document.createElement(clip.mediaType === 'audio' ? 'audio' : 'video')
      el.preload = 'metadata'
      el.src = clip.url
      el.onloadedmetadata = () => {
        if (el.duration && Number.isFinite(el.duration)) {
          updateClipMeta(clip.id, {
            duration: el.duration * UNITS_PER_SECOND,
            _probed: true,
          })
        } else {
          updateClipMeta(clip.id, { _probed: true })
        }
      }
      el.onerror = () => updateClipMeta(clip.id, { _probed: true })
    })
  }, [clips, updateClipMeta])

  // Playback clock
  useEffect(() => {
    let animationFrameId
    let lastTime

    const loop = (time) => {
      if (!lastTime) lastTime = time
      const deltaTime = time - lastTime
      if (isPlaying) {
        setPlayheadPosition(
          useTimelineStore.getState().playheadPosition + (deltaTime / 1000) * UNITS_PER_SECOND
        )
      }
      lastTime = time
      animationFrameId = requestAnimationFrame(loop)
    }

    if (isPlaying) animationFrameId = requestAnimationFrame(loop)
    return () => cancelAnimationFrame(animationFrameId)
  }, [isPlaying, setPlayheadPosition])

  const projects = projectsData?.items ?? []
  const hasClips = clips.length > 0

  return (
    <div className="flex flex-col h-screen bg-gray-950 text-white font-sans overflow-hidden">
      {/* Project bar */}
      <div className="flex items-center gap-3 px-4 py-2 border-b border-gray-800 bg-gray-900/80 shrink-0">
        <Film className="w-4 h-4 text-brand-400" />
        <label className="text-xs text-gray-500 uppercase tracking-wide">Project</label>
        <select
          value={selectedId || ''}
          onChange={(e) => {
            const id = e.target.value
            setSelectedId(id)
            setProjectId(id || null)
          }}
          className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-1.5 text-sm text-white max-w-xs"
        >
          <option value="">Select a project…</option>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.title}
            </option>
          ))}
        </select>
        <button
          type="button"
          onClick={() => selectedId && loadMedia(selectedId)}
          className="inline-flex items-center gap-1.5 text-xs text-gray-400 hover:text-white px-2 py-1.5 rounded-lg hover:bg-white/5"
          title="Reload media"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isLoadingMedia ? 'animate-spin' : ''}`} />
          Reload
        </button>
        <GenerateReelButton projectId={selectedId} disabled={!selectedId} />
        <div className="flex-1" />
        <Link
          to="/uploads"
          className="text-xs text-brand-400 hover:text-brand-300"
        >
          Go to Uploads →
        </Link>
      </div>

      {/* Top half: Preview */}
      <div className="flex-[0.55] flex flex-col min-h-0 border-b border-gray-800">
        <TimelinePreview />
      </div>

      {/* Empty / error states above timeline */}
      {!selectedId && (
        <div className="px-4 py-3 bg-amber-500/10 border-b border-amber-500/20 text-amber-200 text-sm flex items-center gap-2">
          <FolderOpen className="w-4 h-4" />
          Select a project that has uploaded video/audio, or upload files first.
        </div>
      )}
      {selectedId && loadError && (
        <div className="px-4 py-3 bg-red-500/10 border-b border-red-500/20 text-red-300 text-sm flex items-center gap-2">
          <AlertCircle className="w-4 h-4" />
          {String(loadError)}
        </div>
      )}
      {selectedId && !isLoadingMedia && !loadError && !hasClips && (
        <div className="px-4 py-3 bg-gray-800/80 border-b border-gray-700 text-gray-400 text-sm flex items-center gap-2">
          <Music2 className="w-4 h-4" />
          No media in this project yet. Upload a video and music track, then click Reload.
        </div>
      )}

      {/* Bottom half: Timeline */}
      <div className="flex-[0.45] flex flex-col min-h-0 bg-gray-900 border-t border-black">
        <TimelineToolbar />
        <TimelineRuler />
        <TimelineTracks />
        <ClipPropertiesPanel />
      </div>
    </div>
  )
}
