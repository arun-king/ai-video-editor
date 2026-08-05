import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Sparkles, Download, Loader2, CheckCircle2, X, Monitor } from 'lucide-react'
import { clsx } from 'clsx'
import { generateHighlightReel } from '../../services/pipelineService'
import { useTimelineStore, UNITS_PER_SECOND } from '../../store/useTimelineStore'

const STYLES = [
  { id: 'luxury_wedding', label: 'Luxury Wedding' },
  { id: 'romantic', label: 'Romantic (soft glow · slow dissolves)' },
  { id: 'traditional', label: 'Traditional' },
  { id: 'cinematic', label: 'Cinematic (film grain · punch-ins)' },
  { id: 'instagram_reel', label: 'Instagram Reel' },
]

const RESOLUTIONS = [
  { id: '1080p', label: '1080p Full HD', desc: 'Recommended · ~500 MB' },
  { id: '4k',    label: '4K Ultra HD',  desc: 'Maximum quality' },
]

function applyServerTimeline(timelinePayload) {
  const root = timelinePayload?.timeline || timelinePayload || {}
  const clipsPayload = root.clips || []
  if (!Array.isArray(clipsPayload) || !clipsPayload.length) return

  const existing = useTimelineStore.getState().clips
  const urlByMedia = {}
  existing.forEach((c) => { if (c.mediaId && c.url) urlByMedia[c.mediaId] = c.url })

  const videoClips = clipsPayload.map((c, i) => ({
    id: `auto-v-${c.sceneId || i}-${Date.now()}`,
    mediaId: c.videoId,
    trackId: 'track-video',
    start: (c.start || 0) * UNITS_PER_SECOND,
    duration: Math.max(20, (c.duration || 1) * UNITS_PER_SECOND),
    color: 'bg-blue-600',
    title: (c.labels && c.labels[0]) || c.motionEffect || `Clip ${i + 1}`,
    url: urlByMedia[c.videoId] || null,
    mediaType: 'video',
    sourceIn: c.sourceStart || 0,
    volume: 1, opacity: 1, speed: 1,
  }))

  const meta = root.metadata || timelinePayload?.metadata || {}
  const beatMarkers = meta.beatTimestamps || meta.beat_timestamps || []

  useTimelineStore.setState({
    clips: [...videoClips, ...existing.filter((c) => c.mediaType === 'audio')],
    playheadPosition: 0,
    selectedClipId: null,
    past: [],
    future: [],
    beatMarkers: Array.isArray(beatMarkers) ? beatMarkers.map(Number).filter((n) => n >= 0) : [],
  })
}

export default function GenerateReelButton({ projectId, disabled }) {
  const [open, setOpen] = useState(false)
  const [styleId, setStyleId] = useState('luxury_wedding')
  const [resolution, setResolution] = useState('1080p')
  const [running, setRunning] = useState(false)
  const [status, setStatus] = useState(null)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)

  const start = async () => {
    if (!projectId || running) return
    setRunning(true)
    setError(null)
    setResult(null)
    setStatus({ step: 'start', message: 'Starting…', progress: 0 })

    try {
      const out = await generateHighlightReel(projectId, { styleId, resolution, onProgress: setStatus })
      setResult(out)
      applyServerTimeline(out.timeline)
    } catch (err) {
      const raw = err.message || 'Pipeline failed'
      const cleaned = raw.replace(/Input #\d+[\s\S]*?(?=Error |FFmpeg failed|$)/g, '').replace(/\s+/g, ' ').trim()
      setError(cleaned.length > 280 ? `${cleaned.slice(0, 280)}…` : cleaned || 'Render failed — try again with CPU encoding')
    } finally {
      setRunning(false)
    }
  }

  return (
    <>
      <button
        type="button"
        disabled={disabled || !projectId}
        onClick={() => setOpen(true)}
        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium bg-gradient-primary text-white hover:shadow-glow-primary disabled:opacity-40 disabled:cursor-not-allowed transition-all active:scale-95"
      >
        <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
        Generate highlight reel
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4"
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            onClick={() => !running && setOpen(false)}
          >
            <motion.div
              className="glass-card w-full max-w-lg p-6 space-y-5"
              initial={{ opacity: 0, scale: 0.95, y: 12 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95, y: 12 }}
              onClick={(e) => e.stopPropagation()}
              role="dialog"
              aria-labelledby="export-dialog-title"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 id="export-dialog-title" className="text-lg font-bold text-white flex items-center gap-2">
                    <Sparkles className="w-5 h-5 text-primary-400" aria-hidden="true" />
                    Export highlight reel
                  </h2>
                  <p className="text-xs text-zinc-600 mt-1">
                    Analyzes beats + scenes, builds a timeline, then renders the final video.
                  </p>
                </div>
                <button type="button" onClick={() => !running && setOpen(false)} className="text-zinc-600 hover:text-zinc-300 p-1 rounded-lg hover:bg-white/[0.04]">
                  <X className="w-4 h-4" />
                </button>
              </div>

              <div>
                <label className="block text-xs text-zinc-500 mb-2 font-medium">Editing style</label>
                <select value={styleId} disabled={running} onChange={(e) => setStyleId(e.target.value)} className="input-field py-2 text-sm">
                  {STYLES.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
                </select>
              </div>

              <div>
                <label className="block text-xs text-zinc-500 mb-2 font-medium">Resolution</label>
                <div className="grid grid-cols-2 gap-3">
                  {RESOLUTIONS.map((r) => (
                    <button
                      key={r.id}
                      type="button"
                      disabled={running}
                      onClick={() => setResolution(r.id)}
                      className={clsx(
                        'p-4 rounded-xl border text-left transition-all hover-lift',
                        resolution === r.id
                          ? 'border-primary-500/40 bg-primary-500/10 shadow-glow-primary/20'
                          : 'border-white/[0.08] bg-surface-soft hover:border-white/[0.14]',
                      )}
                    >
                      <Monitor className="w-4 h-4 text-primary-400 mb-2" aria-hidden="true" />
                      <p className="text-sm font-semibold text-zinc-200">{r.label}</p>
                      <p className="text-[11px] text-zinc-600 mt-0.5">{r.desc}</p>
                    </button>
                  ))}
                </div>
              </div>

              {(running || status) && (
                <div className="rounded-xl bg-surface-elevated border border-white/[0.08] p-4 space-y-2">
                  <div className="flex items-center gap-2 text-sm text-zinc-200">
                    {running ? <Loader2 className="w-4 h-4 animate-spin text-primary-400" /> : result ? <CheckCircle2 className="w-4 h-4 text-success" /> : null}
                    <span>{status?.message || '…'}</span>
                  </div>
                  <div className="h-2 rounded-full bg-surface-soft overflow-hidden">
                    <motion.div
                      className="h-full bg-gradient-to-r from-primary-600 to-accent-500"
                      initial={false}
                      animate={{ width: `${status?.progress || 0}%` }}
                      transition={{ duration: 0.5 }}
                    />
                  </div>
                </div>
              )}

              {error && (
                <p className="text-sm text-danger bg-danger-muted border border-danger/20 rounded-xl px-3 py-2">{error}</p>
              )}

              {result && (
                <a href={result.downloadUrl}
                  className="inline-flex items-center gap-2 w-full justify-center px-4 py-3 rounded-2xl bg-success hover:bg-success/90 text-white text-sm font-medium transition-all hover:shadow-lg">
                  <Download className="w-4 h-4" aria-hidden="true" />
                  Download highlight reel
                </a>
              )}

              <div className="flex gap-2 justify-end pt-1">
                <button type="button" disabled={running} onClick={() => setOpen(false)}
                  className="px-4 py-2 text-sm rounded-xl text-zinc-500 hover:text-zinc-200 hover:bg-white/[0.04]">
                  {result ? 'Close' : 'Cancel'}
                </button>
                {!result && (
                  <button type="button" disabled={running || !projectId} onClick={start}
                    className="px-4 py-2 text-sm rounded-xl bg-gradient-primary text-white disabled:opacity-50 inline-flex items-center gap-2 active:scale-95 transition-all">
                    {running ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
                    {running ? 'Working…' : 'Start export'}
                  </button>
                )}
              </div>

              <p className="text-[11px] text-zinc-700">Needs API on :8001 and a Celery worker for scenes + render.</p>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  )
}
