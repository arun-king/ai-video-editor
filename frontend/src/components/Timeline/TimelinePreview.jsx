import React, { useEffect, useRef } from 'react'
import { Play, Pause, SkipBack } from 'lucide-react'
import { useTimelineStore, UNITS_PER_SECOND } from '../../store/useTimelineStore'

function formatTime(units) {
  const totalSec = Math.max(0, Math.floor(units / UNITS_PER_SECOND))
  const m = Math.floor(totalSec / 60)
  const s = totalSec % 60
  return `${m}:${s.toString().padStart(2, '0')}`
}

export default function TimelinePreview() {
  const playheadPosition = useTimelineStore((s) => s.playheadPosition)
  const isPlaying = useTimelineStore((s) => s.isPlaying)
  const togglePlaying = useTimelineStore((s) => s.togglePlaying)
  const setPlayheadPosition = useTimelineStore((s) => s.setPlayheadPosition)
  const setPlaying = useTimelineStore((s) => s.setPlaying)
  const clips = useTimelineStore((s) => s.clips)
  const tracks = useTimelineStore((s) => s.tracks)
  const videoRef = useRef(null)
  const audioRef = useRef(null)

  const activeVideoClip = clips.find(
    (clip) =>
      clip.mediaType === 'video' &&
      playheadPosition >= clip.start &&
      playheadPosition < clip.start + clip.duration
  )

  const activeAudioClip = clips.find(
    (clip) =>
      clip.mediaType === 'audio' &&
      playheadPosition >= clip.start &&
      playheadPosition < clip.start + clip.duration
  )

  const videoMuted = tracks.find((t) => t.id === 'track-video')?.muted
  const audioMuted = tracks.find((t) => t.id === 'track-audio')?.muted

  const endUnits = clips.reduce(
    (max, c) => Math.max(max, c.start + c.duration),
    0
  )

  // Sync video element to playhead
  useEffect(() => {
    const video = videoRef.current
    if (!video || !activeVideoClip?.url) return

    const localTime =
      (playheadPosition - activeVideoClip.start) / UNITS_PER_SECOND +
      (activeVideoClip.sourceIn || 0)

    const abs = new URL(activeVideoClip.url, window.location.origin).href
    if (video.src !== abs) {
      video.src = activeVideoClip.url
    }

    if (Math.abs(video.currentTime - localTime) > 0.25) {
      try {
        video.currentTime = Math.max(0, localTime)
      } catch {
        /* ignore seek errors while loading */
      }
    }

    video.muted = Boolean(videoMuted)
    video.volume = Math.max(0, Math.min(1, activeVideoClip.volume ?? 1))
    video.playbackRate = Math.max(0.25, Math.min(2, activeVideoClip.speed ?? 1))
    video.style.opacity = String(Math.max(0, Math.min(1, activeVideoClip.opacity ?? 1)))

    if (isPlaying) {
      video.play().catch(() => {})
    } else {
      video.pause()
    }
  }, [activeVideoClip, playheadPosition, isPlaying, videoMuted])

  // Sync audio BGM
  useEffect(() => {
    const audio = audioRef.current
    if (!audio) return

    if (!activeAudioClip?.url) {
      audio.pause()
      return
    }

    if (audio.getAttribute('data-src') !== activeAudioClip.url) {
      audio.src = activeAudioClip.url
      audio.setAttribute('data-src', activeAudioClip.url)
    }

    const localTime =
      (playheadPosition - activeAudioClip.start) / UNITS_PER_SECOND +
      (activeAudioClip.sourceIn || 0)

    if (Math.abs(audio.currentTime - localTime) > 0.35) {
      try {
        audio.currentTime = Math.max(0, localTime)
      } catch {
        /* ignore */
      }
    }

    audio.muted = Boolean(audioMuted)
    audio.volume = Math.max(0, Math.min(1, activeAudioClip.volume ?? 1))
    audio.playbackRate = Math.max(0.25, Math.min(2, activeAudioClip.speed ?? 1))

    if (isPlaying) {
      audio.play().catch(() => {})
    } else {
      audio.pause()
    }
  }, [activeAudioClip, playheadPosition, isPlaying, audioMuted])

  // Stop at end of timeline
  useEffect(() => {
    if (isPlaying && endUnits > 0 && playheadPosition >= endUnits) {
      setPlaying(false)
      setPlayheadPosition(endUnits)
    }
  }, [isPlaying, playheadPosition, endUnits, setPlaying, setPlayheadPosition])

  return (
    <div className="flex-1 bg-black flex flex-col items-center justify-center gap-3 p-4 min-h-0">
      <div className="aspect-video w-full max-w-3xl bg-gray-900 rounded-lg shadow-2xl border border-gray-800 flex items-center justify-center overflow-hidden relative group">
        {activeVideoClip?.url ? (
          <video
            ref={videoRef}
            className="w-full h-full object-contain bg-black"
            playsInline
            onClick={togglePlaying}
          />
        ) : activeVideoClip ? (
          <div
            className={`w-full h-full flex items-center justify-center ${activeVideoClip.color}`}
            onClick={togglePlaying}
          >
            <span className="text-white text-2xl font-bold opacity-60 px-6 text-center truncate max-w-full">
              {activeVideoClip.title}
            </span>
          </div>
        ) : (
          <span className="text-gray-600 text-sm">
            No video at playhead — upload media and select a project
          </span>
        )}

        <audio ref={audioRef} preload="metadata" className="hidden" />

        {/* Center play overlay — always visible when paused */}
        <button
          type="button"
          onClick={togglePlaying}
          className={`absolute inset-0 flex items-center justify-center transition-opacity ${
            isPlaying
              ? 'opacity-0 group-hover:opacity-100'
              : 'opacity-100'
          }`}
          aria-label={isPlaying ? 'Pause' : 'Play'}
        >
          <span className="w-16 h-16 rounded-full bg-black/70 border border-white/20 flex items-center justify-center text-white shadow-lg hover:bg-brand-600/90 hover:scale-105 transition-all">
            {isPlaying ? (
              <Pause className="w-7 h-7" fill="currentColor" />
            ) : (
              <Play className="w-7 h-7 ml-1" fill="currentColor" />
            )}
          </span>
        </button>

        <div className="absolute bottom-3 right-3 bg-black/70 px-2 py-1 rounded text-white font-mono text-sm pointer-events-none">
          {formatTime(playheadPosition)}
          {endUnits > 0 && (
            <span className="text-gray-400"> / {formatTime(endUnits)}</span>
          )}
        </div>

        {activeVideoClip && (
          <div className="absolute top-3 left-3 bg-black/70 px-2 py-1 rounded text-white text-xs max-w-[70%] truncate pointer-events-none">
            {activeVideoClip.title}
          </div>
        )}
      </div>

      {/* Explicit transport controls under the preview */}
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={() => {
            setPlaying(false)
            setPlayheadPosition(0)
          }}
          className="w-10 h-10 rounded-full bg-gray-800 hover:bg-gray-700 border border-gray-700 flex items-center justify-center text-gray-200"
          title="Go to start"
          aria-label="Go to start"
        >
          <SkipBack className="w-4 h-4" />
        </button>
        <button
          type="button"
          onClick={togglePlaying}
          className="w-14 h-14 rounded-full bg-gradient-to-br from-brand-500 to-pink-600 hover:brightness-110 text-white flex items-center justify-center shadow-glow-brand"
          title={isPlaying ? 'Pause' : 'Play'}
          aria-label={isPlaying ? 'Pause' : 'Play'}
        >
          {isPlaying ? (
            <Pause className="w-6 h-6" fill="currentColor" />
          ) : (
            <Play className="w-6 h-6 ml-0.5" fill="currentColor" />
          )}
        </button>
        <div className="min-w-[4.5rem] text-center font-mono text-sm text-gray-400">
          {formatTime(playheadPosition)}
        </div>
      </div>
    </div>
  )
}
