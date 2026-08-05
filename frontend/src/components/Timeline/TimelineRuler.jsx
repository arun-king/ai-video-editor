import React from 'react'
import { useTimelineStore, UNITS_PER_SECOND } from '../../store/useTimelineStore'

export default function TimelineRuler() {
  const zoom = useTimelineStore((s) => s.zoom)
  const setPlayheadPosition = useTimelineStore((s) => s.setPlayheadPosition)
  const beatMarkers = useTimelineStore((s) => s.beatMarkers)
  const rulerRef = React.useRef(null)

  const handlePointerDown = (e) => {
    if (!rulerRef.current) return
    e.target.setPointerCapture(e.pointerId)

    const updatePlayhead = (moveEvent) => {
      const rect = rulerRef.current.getBoundingClientRect()
      const x = Math.max(0, moveEvent.clientX - rect.left - 192)
      setPlayheadPosition(x / zoom)
    }

    updatePlayhead(e)

    const handlePointerMove = (moveEvent) => updatePlayhead(moveEvent)
    const handlePointerUp = (upEvent) => {
      upEvent.target.releasePointerCapture(upEvent.pointerId)
      window.removeEventListener('pointermove', handlePointerMove)
      window.removeEventListener('pointerup', handlePointerUp)
    }

    window.addEventListener('pointermove', handlePointerMove)
    window.addEventListener('pointerup', handlePointerUp)
  }

  const ticks = Array.from({ length: 80 }).map((_, i) => i * 100)

  return (
    <div
      className="h-9 bg-surface-soft border-b border-white/[0.06] flex shrink-0 cursor-text overflow-hidden relative select-none"
      onPointerDown={handlePointerDown}
      ref={rulerRef}
    >
      <div className="w-48 shrink-0 bg-surface-soft border-r border-white/[0.06] z-20 sticky left-0 flex items-center px-3">
        <span className="text-[10px] uppercase tracking-widest text-zinc-600 font-semibold">Timecode</span>
      </div>

      <div className="relative flex-1">
        {beatMarkers.slice(0, 240).map((sec, i) => (
          <div
            key={`beat-${i}`}
            className="absolute top-0 h-3 w-px bg-accent-400/70 pointer-events-none"
            style={{ left: `${sec * UNITS_PER_SECOND * zoom}px` }}
            title={`Beat ${sec.toFixed(2)}s`}
          />
        ))}
        {ticks.map((tick) => (
          <div
            key={tick}
            className="absolute top-0 bottom-0 border-l border-white/[0.08] flex flex-col justify-end pointer-events-none"
            style={{ left: `${tick * zoom}px` }}
          >
            <span className="text-[10px] text-zinc-600 ml-1 mb-0.5 tabular-nums font-medium">
              00:00:{(tick / 100).toString().padStart(2, '0')}
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}
