import React, { useRef, useState, useEffect } from 'react'
import { useTimelineStore } from '../../store/useTimelineStore'
import clsx from 'clsx'

export default function TimelineClip({ clip }) {
  const zoom = useTimelineStore((s) => s.zoom)
  const activeTool = useTimelineStore((s) => s.activeTool)
  const selectedClipId = useTimelineStore((s) => s.selectedClipId)
  const selectClip = useTimelineStore((s) => s.selectClip)
  const setPlayheadPosition = useTimelineStore((s) => s.setPlayheadPosition)
  const saveHistory = useTimelineStore((s) => s.saveHistory)
  const moveClipLive = useTimelineStore((s) => s.moveClipLive)
  const resizeClipLive = useTimelineStore((s) => s.resizeClipLive)
  const splitClipAt = useTimelineStore((s) => s.splitClipAt)
  const playheadPosition = useTimelineStore((s) => s.playheadPosition)

  const clipRef = useRef(null)
  const [isDragging, setIsDragging] = useState(false)

  const width = clip.duration * zoom
  const left = clip.start * zoom
  const isSelected = selectedClipId === clip.id
  const isRazor = activeTool === 'razor'

  const handlePointerDown = (e, actionType) => {
    e.stopPropagation()

    if (isRazor) {
      // Cut at click position within the clip (or playhead if near)
      const rect = e.currentTarget.getBoundingClientRect()
      const x = e.clientX - rect.left
      let cutAt = clip.start + x / zoom
      // Prefer playhead if it's inside this clip
      if (
        playheadPosition > clip.start &&
        playheadPosition < clip.start + clip.duration
      ) {
        cutAt = playheadPosition
      }
      splitClipAt(clip.id, cutAt)
      return
    }

    selectClip(clip.id)
    if (actionType === 'move') {
      const rect = e.currentTarget.getBoundingClientRect()
      const x = e.clientX - rect.left
      const seekTo = Math.min(clip.start + clip.duration - 0.01, clip.start + x / zoom)
      setPlayheadPosition(Math.max(clip.start, seekTo))
    }
    e.target.setPointerCapture(e.pointerId)

    if (actionType === 'move') setIsDragging(true)

    const startX = e.clientX
    const initialStart = clip.start
    const initialDuration = clip.duration
    saveHistory() // one undo step for the whole drag

    const handlePointerMove = (moveEvent) => {
      const deltaX = (moveEvent.clientX - startX) / zoom

      if (actionType === 'move') {
        moveClipLive(clip.id, Math.max(0, initialStart + deltaX), clip.trackId)
      } else if (actionType === 'left') {
        const newStart = Math.max(
          0,
          Math.min(initialStart + deltaX, initialStart + initialDuration - 20)
        )
        const newDuration = initialDuration - (newStart - initialStart)
        resizeClipLive(clip.id, newStart, newDuration, { edge: 'left' })
      } else if (actionType === 'right') {
        const newDuration = Math.max(20, initialDuration + deltaX)
        resizeClipLive(clip.id, initialStart, newDuration, { edge: 'right' })
      }
    }

    const handlePointerUp = (upEvent) => {
      upEvent.target.releasePointerCapture(upEvent.pointerId)
      setIsDragging(false)
      window.removeEventListener('pointermove', handlePointerMove)
      window.removeEventListener('pointerup', handlePointerUp)
    }

    window.addEventListener('pointermove', handlePointerMove)
    window.addEventListener('pointerup', handlePointerUp)
  }

  return (
    <div
      ref={clipRef}
      className={clsx(
        'absolute top-1 bottom-1 rounded-xl shadow-soft border select-none flex items-center overflow-hidden transition-all duration-150',
        clip.color,
        isSelected ? 'border-white ring-2 ring-primary-400 shadow-glow-primary z-20' : 'border-white/20',
        isRazor ? 'cursor-cell' : isDragging ? 'opacity-80 z-10 cursor-grabbing' : 'cursor-grab',
        'hover:shadow-md'
      )}
      style={{
        left: `${left}px`,
        width: `${width}px`,
      }}
      onPointerDown={(e) => handlePointerDown(e, 'move')}
      title={isRazor ? 'Click to cut clip' : clip.title}
    >
      {!isRazor && (
        <div
          className="absolute left-0 top-0 bottom-0 w-2 cursor-col-resize hover:bg-white/30 z-20 group"
          onPointerDown={(e) => handlePointerDown(e, 'left')}
        >
          <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 w-0.5 h-4 bg-white/50 group-hover:bg-white rounded-full" />
        </div>
      )}

      <span className="px-3 text-xs font-medium text-white truncate pointer-events-none">
        {clip.title}
      </span>

      {!isRazor && (
        <div
          className="absolute right-0 top-0 bottom-0 w-2 cursor-col-resize hover:bg-white/30 z-20 group"
          onPointerDown={(e) => handlePointerDown(e, 'right')}
        >
          <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 w-0.5 h-4 bg-white/50 group-hover:bg-white rounded-full" />
        </div>
      )}
    </div>
  )
}
