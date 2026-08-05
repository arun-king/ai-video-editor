import { useState } from 'react'
import { Sparkles, Download, Loader2, CheckCircle2, X } from 'lucide-react'
import { generateHighlightReel } from '../../services/pipelineService'
import { useTimelineStore, UNITS_PER_SECOND } from '../../store/useTimelineStore'

const STYLES = [
  { id: 'luxury_wedding', label: 'Luxury Wedding' },
  { id: 'romantic', label: 'Romantic (soft glow · slow dissolves)' },
  { id: 'traditional', label: 'Traditional' },
  { id: 'cinematic', label: 'Cinematic (film grain · punch-ins)' },
  { id: 'instagram_reel', label: 'Instagram Reel' },
]

/**
 * Apply server timeline.json clips onto the visual editor tracks.
 */
function applyServerTimeline(timelinePayload) {
  const root = timelinePayload?.timeline || timelinePayload || {}
  const clipsPayload = root.clips || []
  if (!Array.isArray(clipsPayload) || !clipsPayload.length) return

  const existing = useTimelineStore.getState().clips
  const urlByMedia = {}
  existing.forEach((c) => {
    if (c.mediaId && c.url) urlByMedia[c.mediaId] = c.url
  })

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
    volume: 1,
    opacity: 1,
    speed: 1,
  }))

  const meta = root.metadata || timelinePayload?.metadata || {}
  const beatMarkers = meta.beatTimestamps || meta.beat_timestamps || []

  useTimelineStore.setState({
    clips: [
      ...videoClips,
      ...existing.filter((c) => c.mediaType === 'audio'),
    ],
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
      const out = await generateHighlightReel(projectId, {
        styleId,
        resolution,
        onProgress: setStatus,
      })
      setResult(out)
      applyServerTimeline(out.timeline)
    } catch (err) {
      const raw = err.message || 'Pipeline failed'
      // Don't dump full FFmpeg probe logs into the UI
      const cleaned = raw
        .replace(/Input #\d+[\s\S]*?(?=Error |FFmpeg failed|$)/g, '')
        .replace(/\s+/g, ' ')
        .trim()
      setError(
        cleaned.length > 280
          ? `${cleaned.slice(0, 280)}…`
          : cleaned || 'Render failed — try again with CPU encoding'
      )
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
        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium
                   bg-gradient-to-r from-brand-600 to-pink-600 text-white
                   hover:brightness-110 disabled:opacity-40 disabled:cursor-not-allowed shadow-glow-brand"
      >
        <Sparkles className="w-3.5 h-3.5" />
        Generate highlight reel
      </button>

      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
          <div className="w-full max-w-md rounded-2xl border border-gray-700 bg-gray-900 shadow-2xl p-5 space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="font-display text-lg font-bold text-white flex items-center gap-2">
                  <Sparkles className="w-5 h-5 text-brand-400" />
                  Generate highlight reel
                </h2>
                <p className="text-xs text-gray-500 mt-1">
                  Analyzes beats + scenes, builds a timeline, then renders the final video.
                </p>
              </div>
              <button
                type="button"
                onClick={() => !running && setOpen(false)}
                className="text-gray-500 hover:text-white p-1"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="space-y-3">
              <label className="block text-xs text-gray-400">
                Style
                <select
                  value={styleId}
                  disabled={running}
                  onChange={(e) => setStyleId(e.target.value)}
                  className="mt-1 w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-white"
                >
                  {STYLES.map((s) => (
                    <option key={s.id} value={s.id}>{s.label}</option>
                  ))}
                </select>
              </label>

              <label className="block text-xs text-gray-400">
                Resolution
                <select
                  value={resolution}
                  disabled={running}
                  onChange={(e) => setResolution(e.target.value)}
                  className="mt-1 w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-white"
                >
                  <option value="1080p">1080p</option>
                  <option value="4k">4K</option>
                </select>
              </label>
            </div>

            {(running || status) && (
              <div className="rounded-xl bg-gray-800/80 border border-gray-700 p-3 space-y-2">
                <div className="flex items-center gap-2 text-sm text-gray-200">
                  {running ? (
                    <Loader2 className="w-4 h-4 animate-spin text-brand-400" />
                  ) : result ? (
                    <CheckCircle2 className="w-4 h-4 text-green-400" />
                  ) : null}
                  <span>{status?.message || '…'}</span>
                </div>
                <div className="h-1.5 rounded-full bg-gray-700 overflow-hidden">
                  <div
                    className="h-full bg-gradient-to-r from-brand-500 to-pink-500 transition-all duration-500"
                    style={{ width: `${status?.progress || 0}%` }}
                  />
                </div>
              </div>
            )}

            {error && (
              <p className="text-sm text-red-400 whitespace-pre-wrap">{error}</p>
            )}

            {result && (
              <a
                href={result.downloadUrl}
                className="inline-flex items-center gap-2 w-full justify-center px-4 py-2.5 rounded-xl
                           bg-green-600 hover:bg-green-500 text-white text-sm font-medium"
              >
                <Download className="w-4 h-4" />
                Download highlight reel
              </a>
            )}

            <div className="flex gap-2 justify-end pt-1">
              <button
                type="button"
                disabled={running}
                onClick={() => setOpen(false)}
                className="px-3 py-2 text-sm rounded-lg text-gray-400 hover:text-white hover:bg-white/5"
              >
                {result ? 'Close' : 'Cancel'}
              </button>
              {!result && (
                <button
                  type="button"
                  disabled={running || !projectId}
                  onClick={start}
                  className="px-4 py-2 text-sm rounded-lg bg-brand-600 hover:bg-brand-500 text-white
                             disabled:opacity-50 inline-flex items-center gap-2"
                >
                  {running ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
                  {running ? 'Working…' : 'Start'}
                </button>
              )}
            </div>

            <p className="text-[11px] text-gray-600">
              Needs API on :8001 and a Celery worker for scenes + render.
            </p>
          </div>
        </div>
      )}
    </>
  )
}
