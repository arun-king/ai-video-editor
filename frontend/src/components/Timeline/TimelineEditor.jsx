import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import { clsx } from 'clsx'
import {
  Film,
  Music2,
  RefreshCw,
  FolderOpen,
  AlertCircle,
  ChevronLeft,
  Clapperboard,
  Upload,
} from 'lucide-react'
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

  const projectId = useUploadStore((s) => s.projectId)
  const setProjectId = useUploadStore((s) => s.setProjectId)
  const { data: projectsData } = useProjects()

  const [selectedId, setSelectedId] = useState(projectId || '')

  useEffect(() => {
    if (projectId) setSelectedId(projectId)
  }, [projectId])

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
  const selectedProject = projects.find((p) => p.id === selectedId)

  return (
    <div className="flex flex-col h-screen bg-surface text-white font-sans overflow-hidden">
      {/* Ambient glow */}
      <div
        className="pointer-events-none fixed inset-0 bg-gradient-radial opacity-40"
        aria-hidden="true"
      />

      {/* ── Top bar ─────────────────────────────────────────── */}
      <header className="relative z-20 flex items-center gap-3 px-4 py-2.5 border-b border-white/[0.06] bg-surface-soft/90 backdrop-blur-glass shrink-0">
        <Link
          to="/dashboard"
          className={clsx(
            'inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl text-xs font-medium',
            'text-zinc-500 hover:text-zinc-200 hover:bg-white/[0.04] transition-all duration-150',
          )}
        >
          <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
          Back
        </Link>

        <div className="w-px h-5 bg-white/[0.08]" aria-hidden="true" />

        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-xl bg-primary-500/10 border border-primary-500/20 flex items-center justify-center">
            <Clapperboard className="w-4 h-4 text-primary-400" aria-hidden="true" />
          </div>
          <div className="hidden sm:block">
            <p className="text-xs font-semibold text-zinc-200 leading-none">Timeline Editor</p>
            {selectedProject && (
              <p className="text-[10px] text-zinc-600 mt-0.5 truncate max-w-[140px]">
                {selectedProject.title}
              </p>
            )}
          </div>
        </div>

        <div className="w-px h-5 bg-white/[0.08] hidden md:block" aria-hidden="true" />

        <div className="flex items-center gap-2 flex-1 min-w-0">
          <label htmlFor="timeline-project-select" className="sr-only">
            Select project
          </label>
          <Film className="w-4 h-4 text-zinc-600 flex-shrink-0 hidden md:block" aria-hidden="true" />
          <select
            id="timeline-project-select"
            value={selectedId || ''}
            onChange={(e) => {
              const id = e.target.value
              setSelectedId(id)
              setProjectId(id || null)
            }}
            className="input-field py-1.5 text-sm max-w-[220px] min-w-0"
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
            disabled={!selectedId || isLoadingMedia}
            className={clsx(
              'inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1.5 rounded-xl',
              'text-zinc-500 border border-white/[0.08] bg-surface-card/50',
              'hover:text-zinc-200 hover:bg-white/[0.04] hover:border-white/[0.12]',
              'transition-all duration-150 active:scale-95',
              'disabled:opacity-40 disabled:cursor-not-allowed',
            )}
            title="Reload media"
          >
            <RefreshCw
              className={clsx('w-3.5 h-3.5', isLoadingMedia && 'animate-spin')}
              aria-hidden="true"
            />
            <span className="hidden sm:inline">Reload</span>
          </button>

          <GenerateReelButton projectId={selectedId} disabled={!selectedId} />
        </div>

        <Link
          to="/uploads"
          className={clsx(
            'inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1.5 rounded-xl flex-shrink-0',
            'text-primary-400 hover:text-primary-300 hover:bg-primary-500/10 transition-all duration-150',
          )}
        >
          <Upload className="w-3.5 h-3.5" aria-hidden="true" />
          <span className="hidden sm:inline">Uploads</span>
        </Link>
      </header>

      {/* ── Preview panel ───────────────────────────────────── */}
      <div className="relative flex-[0.55] flex flex-col min-h-0 border-b border-white/[0.06] bg-surface-soft/30">
        <TimelinePreview />
        {isLoadingMedia && (
          <div className="absolute inset-0 flex items-center justify-center bg-surface/60 backdrop-blur-sm z-10">
            <div className="flex flex-col items-center gap-3">
              <RefreshCw className="w-8 h-8 text-primary-400 animate-spin" aria-hidden="true" />
              <p className="text-sm text-zinc-500 font-medium">Loading media…</p>
            </div>
          </div>
        )}
      </div>

      {/* ── Status banners ──────────────────────────────────── */}
      <AnimatePresence>
        {!selectedId && (
          <StatusBanner
            key="no-project"
            variant="warning"
            icon={FolderOpen}
            message="Select a project that has uploaded video/audio, or upload files first."
          />
        )}
        {selectedId && loadError && (
          <StatusBanner
            key="load-error"
            variant="error"
            icon={AlertCircle}
            message={String(loadError)}
          />
        )}
        {selectedId && !isLoadingMedia && !loadError && !hasClips && (
          <StatusBanner
            key="no-media"
            variant="info"
            icon={Music2}
            message="No media in this project yet. Upload a video and music track, then click Reload."
          />
        )}
      </AnimatePresence>

      {/* ── Timeline panel ──────────────────────────────────── */}
      <div className="relative flex-[0.45] flex flex-col min-h-0 bg-surface-soft/50 border-t border-white/[0.06]">
        <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-primary-500/20 to-transparent pointer-events-none" aria-hidden="true" />
        <TimelineToolbar />
        <TimelineRuler />
        <TimelineTracks />
        <ClipPropertiesPanel />
      </div>
    </div>
  )
}

function StatusBanner({ variant, icon: Icon, message }) {
  const styles = {
    warning: 'bg-warning-muted border-warning/25 text-warning',
    error:   'bg-danger-muted border-danger/25 text-danger',
    info:    'bg-surface-elevated/80 border-white/[0.08] text-zinc-400',
  }

  return (
    <motion.div
      initial={{ opacity: 0, height: 0 }}
      animate={{ opacity: 1, height: 'auto' }}
      exit={{ opacity: 0, height: 0 }}
      transition={{ duration: 0.25 }}
      className={clsx(
        'px-4 py-2.5 border-b text-sm flex items-center gap-2.5 shrink-0 overflow-hidden',
        styles[variant],
      )}
      role="status"
    >
      <Icon className="w-4 h-4 flex-shrink-0" aria-hidden="true" />
      {message}
    </motion.div>
  )
}
