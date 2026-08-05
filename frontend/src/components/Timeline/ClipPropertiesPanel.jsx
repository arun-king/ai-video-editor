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
      <div className="px-4 py-3 border-t border-white/[0.06] bg-surface/80 text-xs text-zinc-600 shrink-0 text-center">
        Select a clip to edit volume, opacity, and speed
      </div>
    )
  }

  const setNum = (key, value) => updateClipMeta(clip.id, { [key]: value })

  const Slider = ({ icon: Icon, label, min, max, step, value, onChange, display }) => (
    <label className="flex items-center gap-2 text-xs text-zinc-400">
      <Icon className="w-3.5 h-3.5 text-zinc-600 flex-shrink-0" aria-hidden="true" />
      <span className="w-14 flex-shrink-0">{label}</span>
      <input type="range" min={min} max={max} step={step} value={value} onChange={onChange}
        className="w-28 accent-primary-500" aria-label={label} />
      <span className="font-mono text-zinc-600 w-10 text-right tabular-nums">{display ?? value}</span>
    </label>
  )

  return (
    <div className="px-4 py-3 border-t border-white/[0.06] bg-surface/90 backdrop-blur-sm flex flex-wrap items-center gap-x-6 gap-y-2 shrink-0">
      <div className="text-xs text-zinc-400 max-w-[12rem] truncate font-medium" title={clip.title}>
        {clip.title}
      </div>

      <Slider icon={Volume2} label="Volume" min="0" max="1" step="0.05"
        value={clip.volume ?? 1} display={Math.round((clip.volume ?? 1) * 100)}
        onChange={(e) => setNum('volume', parseFloat(e.target.value))} />

      {clip.mediaType === 'video' && (
        <Slider icon={Blend} label="Opacity" min="0" max="1" step="0.05"
          value={clip.opacity ?? 1} display={Math.round((clip.opacity ?? 1) * 100)}
          onChange={(e) => setNum('opacity', parseFloat(e.target.value))} />
      )}

      <Slider icon={Gauge} label="Speed" min="0.25" max="2" step="0.05"
        value={clip.speed ?? 1} display={`${(clip.speed ?? 1).toFixed(2)}x`}
        onChange={(e) => setNum('speed', parseFloat(e.target.value))} />
    </div>
  )
}
