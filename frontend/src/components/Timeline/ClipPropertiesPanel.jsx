import React from 'react'
import { Volume2, Gauge, Blend } from 'lucide-react'
import { useTimelineStore } from '../../store/useTimelineStore'

export default function ClipPropertiesPanel() {
  const selectedClipId = useTimelineStore((s) => s.selectedClipId)
  const clips = useTimelineStore((s) => s.clips)
  const updateClipMeta = useTimelineStore((s) => s.updateClipMeta)
  const clip = clips.find((c) => c.id === selectedClipId)

  if (!clip) {
    return (
      <div className="px-4 py-2 border-t border-gray-800 bg-gray-950/80 text-xs text-gray-500 shrink-0">
        Select a clip to edit volume, opacity, and speed
      </div>
    )
  }

  const setNum = (key, value) => {
    updateClipMeta(clip.id, { [key]: value })
  }

  return (
    <div className="px-4 py-2.5 border-t border-gray-800 bg-gray-950/90 flex flex-wrap items-center gap-x-6 gap-y-2 shrink-0">
      <div className="text-xs text-gray-400 max-w-[12rem] truncate" title={clip.title}>
        {clip.title}
      </div>

      <label className="flex items-center gap-2 text-xs text-gray-300">
        <Volume2 className="w-3.5 h-3.5 text-gray-500" />
        Volume
        <input
          type="range"
          min="0"
          max="1"
          step="0.05"
          value={clip.volume ?? 1}
          onChange={(e) => setNum('volume', parseFloat(e.target.value))}
          className="w-24 accent-blue-500"
        />
        <span className="font-mono text-gray-500 w-8">{Math.round((clip.volume ?? 1) * 100)}</span>
      </label>

      {clip.mediaType === 'video' && (
        <label className="flex items-center gap-2 text-xs text-gray-300">
          <Blend className="w-3.5 h-3.5 text-gray-500" />
          Opacity
          <input
            type="range"
            min="0"
            max="1"
            step="0.05"
            value={clip.opacity ?? 1}
            onChange={(e) => setNum('opacity', parseFloat(e.target.value))}
            className="w-24 accent-blue-500"
          />
          <span className="font-mono text-gray-500 w-8">{Math.round((clip.opacity ?? 1) * 100)}</span>
        </label>
      )}

      <label className="flex items-center gap-2 text-xs text-gray-300">
        <Gauge className="w-3.5 h-3.5 text-gray-500" />
        Speed
        <input
          type="range"
          min="0.25"
          max="2"
          step="0.05"
          value={clip.speed ?? 1}
          onChange={(e) => setNum('speed', parseFloat(e.target.value))}
          className="w-24 accent-blue-500"
        />
        <span className="font-mono text-gray-500 w-10">{(clip.speed ?? 1).toFixed(2)}x</span>
      </label>
    </div>
  )
}
