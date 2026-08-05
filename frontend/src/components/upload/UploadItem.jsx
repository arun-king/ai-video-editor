import { useEffect, useRef, useState } from 'react'
import { clsx } from 'clsx'
import {
  Play,
  Pause,
  X,
  RotateCcw,
  CheckCircle2,
  AlertCircle,
  Music2,
  XCircle,
  Loader2,
} from 'lucide-react'
import { useUploadItem } from '@hooks/useUploadItem'
import { useUploadStore } from '@store/uploadStore'
import { formatBytes } from '@utils/upload'

// ── Status visual config ───────────────────────────────────────
const STATUS = {
  idle:      { label: 'Ready',     bar: 'bg-gray-500',                badge: 'bg-gray-500/20 text-gray-400 border-gray-500/30' },
  uploading: { label: 'Uploading', bar: 'bg-gradient-to-r from-brand-600 to-pink-500', badge: 'bg-brand-500/20 text-brand-400 border-brand-500/30' },
  paused:    { label: 'Paused',    bar: 'bg-yellow-500',              badge: 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30' },
  completed: { label: 'Done',      bar: 'bg-green-500',               badge: 'bg-green-500/20  text-green-400  border-green-500/30'  },
  failed:    { label: 'Failed',    bar: 'bg-red-500',                 badge: 'bg-red-500/20    text-red-400    border-red-500/30'    },
  cancelled: { label: 'Cancelled', bar: 'bg-gray-600',                badge: 'bg-gray-600/20   text-gray-500   border-gray-600/30'   },
}

// ── Speed tracker ─────────────────────────────────────────────
function useSpeed(uploadedBytes) {
  const prev = useRef({ bytes: 0, time: Date.now() })
  const [speed, setSpeed] = useState(0)

  useEffect(() => {
    const now   = Date.now()
    const dt    = now - prev.current.time
    const delta = uploadedBytes - prev.current.bytes
    if (dt > 500) {
      setSpeed(delta > 0 ? (delta / dt) * 1000 : 0)
      prev.current = { bytes: uploadedBytes, time: now }
    }
  }, [uploadedBytes])

  return speed
}

/**
 * UploadItem — displays one file's upload state with full controls.
 *
 * @param {string} itemId — item id from the upload store
 */
export default function UploadItem({ itemId }) {
  const item        = useUploadStore((s) => s.uploads.find((u) => u.id === itemId))
  const removeUpload = useUploadStore((s) => s.removeUpload)
  const { start, pause, resume, cancel, retry } = useUploadItem(itemId)
  const speed = useSpeed(item?.uploadedBytes ?? 0)

  // Auto-start on mount
  useEffect(() => {
    if (item?.status === 'idle') start()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  if (!item) return null

  const {
    status, progress, name, size, thumbnail,
    error, mediaType, uploadedBytes, currentChunk, totalChunks,
  } = item

  const cfg = STATUS[status] ?? STATUS.idle
  const isVideo = mediaType === 'video'

  return (
    <div
      className={clsx(
        'glass-card p-4 flex items-start gap-4 transition-all duration-300',
        'border',
        status === 'uploading' && 'border-brand-500/30',
        status === 'completed' && 'border-green-500/25',
        status === 'failed'    && 'border-red-500/25',
        status === 'paused'    && 'border-yellow-500/25',
        (status === 'cancelled' || status === 'idle') && 'border-surface-border',
      )}
    >
      {/* ── Thumbnail / Icon ──────────────────────────────────── */}
      <div
        className={clsx(
          'flex-shrink-0 w-[84px] h-[56px] rounded-lg overflow-hidden',
          'bg-surface-soft border border-surface-border',
          'flex items-center justify-center relative',
        )}
      >
        {isVideo && thumbnail ? (
          <img
            src={thumbnail}
            alt={name}
            className="w-full h-full object-cover"
          />
        ) : (
          <Music2
            className={clsx(
              'w-7 h-7',
              isVideo ? 'text-brand-400/50' : 'text-pink-400',
            )}
          />
        )}

        {/* Overlay spinner while generating thumbnail */}
        {isVideo && !thumbnail && status === 'uploading' && (
          <div className="absolute inset-0 flex items-center justify-center bg-black/30">
            <Loader2 className="w-4 h-4 text-white animate-spin" />
          </div>
        )}
      </div>

      {/* ── Right panel ───────────────────────────────────────── */}
      <div className="flex-1 min-w-0 space-y-2">

        {/* Row 1: name + badge */}
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <p
              className="text-sm font-medium text-white truncate"
              title={name}
              style={{ maxWidth: 'min(320px, 55vw)' }}
            >
              {name}
            </p>
            <p className="text-xs text-gray-500 mt-0.5">
              {formatBytes(size)}
              {status === 'uploading' && uploadedBytes > 0 && (
                <span className="ml-1 text-gray-600">
                  · {formatBytes(uploadedBytes)} uploaded
                  {speed > 0 && ` · ${formatBytes(speed)}/s`}
                </span>
              )}
            </p>
          </div>

          {/* Status badge */}
          <span
            className={clsx(
              'flex-shrink-0 inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium border',
              cfg.badge,
            )}
          >
            {status === 'uploading' && (
              <span className="w-1.5 h-1.5 rounded-full bg-brand-400 animate-ping" />
            )}
            {status === 'completed' && <CheckCircle2 className="w-3 h-3" />}
            {status === 'failed'    && <AlertCircle  className="w-3 h-3" />}
            {cfg.label}
          </span>
        </div>

        {/* Row 2: progress bar */}
        {status !== 'idle' && status !== 'cancelled' && (
          <div>
            <div className="h-1.5 bg-surface-soft rounded-full overflow-hidden">
              <div
                className={clsx('h-full rounded-full transition-all duration-300', cfg.bar)}
                style={{ width: `${Math.max(progress, status === 'completed' ? 100 : 0)}%` }}
              />
            </div>
            <div className="flex items-center justify-between mt-1">
              <p className="text-[11px] text-gray-500">
                {progress.toFixed(0)}%
                {totalChunks > 0 && status === 'uploading' && (
                  <span className="ml-1 text-gray-600">
                    chunk {currentChunk}/{totalChunks}
                  </span>
                )}
              </p>
              {status === 'completed' && (
                <p className="text-[11px] text-green-400 font-medium">Upload complete ✓</p>
              )}
            </div>
          </div>
        )}

        {/* Row 3: error */}
        {error && (
          <p className="text-xs text-red-400 flex items-start gap-1.5">
            <AlertCircle className="w-3.5 h-3.5 mt-0.5 flex-shrink-0" />
            {error}
          </p>
        )}

        {/* Row 4: controls */}
        <div className="flex items-center flex-wrap gap-2 pt-0.5">

          {/* Pause — while uploading */}
          {status === 'uploading' && (
            <ControlBtn
              onClick={pause}
              icon={<Pause className="w-3 h-3" />}
              label="Pause"
              color="yellow"
            />
          )}

          {/* Resume — while paused */}
          {status === 'paused' && (
            <ControlBtn
              onClick={resume}
              icon={<Play className="w-3 h-3" />}
              label="Resume"
              color="brand"
            />
          )}

          {/* Cancel — uploading or paused */}
          {(status === 'uploading' || status === 'paused') && (
            <ControlBtn
              onClick={cancel}
              icon={<XCircle className="w-3 h-3" />}
              label="Cancel"
              color="red"
            />
          )}

          {/* Retry — failed only */}
          {status === 'failed' && (
            <ControlBtn
              onClick={retry}
              icon={<RotateCcw className="w-3 h-3" />}
              label="Retry"
              color="orange"
            />
          )}

          {/* Remove — finished or cancelled */}
          {(status === 'completed' || status === 'cancelled' || status === 'failed') && (
            <ControlBtn
              onClick={() => removeUpload(itemId)}
              icon={<X className="w-3 h-3" />}
              label="Remove"
              color="gray"
            />
          )}
        </div>
      </div>
    </div>
  )
}

// ── Tiny reusable control button ───────────────────────────────
const COLOR = {
  yellow: 'text-yellow-400 bg-yellow-500/10 hover:bg-yellow-500/20 border-yellow-500/25',
  brand:  'text-brand-400  bg-brand-500/10  hover:bg-brand-500/20  border-brand-500/25',
  red:    'text-red-400    bg-red-500/10    hover:bg-red-500/20    border-red-500/25',
  orange: 'text-orange-400 bg-orange-500/10 hover:bg-orange-500/20 border-orange-500/25',
  gray:   'text-gray-500   bg-gray-500/10   hover:bg-gray-500/20   border-gray-500/25',
}

function ControlBtn({ onClick, icon, label, color = 'gray' }) {
  return (
    <button
      onClick={onClick}
      className={clsx(
        'inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium border',
        'transition-colors duration-150',
        COLOR[color],
      )}
    >
      {icon}
      {label}
    </button>
  )
}
