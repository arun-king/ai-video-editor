import { useEffect, useRef, useState } from 'react'
import { clsx } from 'clsx'
import { motion } from 'framer-motion'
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
  Film,
} from 'lucide-react'
import { useUploadItem } from '@hooks/useUploadItem'
import { useUploadStore } from '@store/uploadStore'
import { formatBytes } from '@utils/upload'

const STATUS = {
  idle: {
    label: 'Ready',
    bar: 'bg-zinc-600',
    badge: 'bg-zinc-500/15 text-zinc-400 border-zinc-500/25',
    border: 'border-white/[0.08]',
  },
  uploading: {
    label: 'Uploading',
    bar: 'bg-gradient-to-r from-primary-600 to-accent-500',
    badge: 'bg-primary-500/15 text-primary-400 border-primary-500/25',
    border: 'border-primary-500/25',
  },
  paused: {
    label: 'Paused',
    bar: 'bg-warning',
    badge: 'bg-warning-muted text-warning border-warning/30',
    border: 'border-warning/25',
  },
  completed: {
    label: 'Done',
    bar: 'bg-success',
    badge: 'bg-success-muted text-success border-success/30',
    border: 'border-success/25',
  },
  failed: {
    label: 'Failed',
    bar: 'bg-danger',
    badge: 'bg-danger-muted text-danger border-danger/30',
    border: 'border-danger/25',
  },
  cancelled: {
    label: 'Cancelled',
    bar: 'bg-zinc-600',
    badge: 'bg-zinc-500/15 text-zinc-500 border-zinc-500/25',
    border: 'border-white/[0.06]',
  },
}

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
  const item         = useUploadStore((s) => s.uploads.find((u) => u.id === itemId))
  const removeUpload = useUploadStore((s) => s.removeUpload)
  const { start, pause, resume, cancel, retry } = useUploadItem(itemId)
  const speed = useSpeed(item?.uploadedBytes ?? 0)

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
  const barWidth = Math.max(progress, status === 'completed' ? 100 : 0)

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, scale: 0.98 }}
      transition={{ duration: 0.25, ease: [0.4, 0, 0.2, 1] }}
      className={clsx(
        'glass-card p-4 flex items-start gap-4 transition-colors duration-300 border',
        cfg.border,
        status === 'uploading' && 'shadow-glow-primary/20',
      )}
    >
      {/* ── Thumbnail / Icon ──────────────────────────────────── */}
      <div
        className={clsx(
          'flex-shrink-0 w-[88px] h-[58px] rounded-xl overflow-hidden relative',
          'bg-surface-elevated border border-white/[0.08]',
          'flex items-center justify-center group',
        )}
      >
        {isVideo && thumbnail ? (
          <img src={thumbnail} alt={name} className="w-full h-full object-cover" />
        ) : isVideo ? (
          <Film className="w-6 h-6 text-primary-400/40" aria-hidden="true" />
        ) : (
          <Music2 className="w-6 h-6 text-accent-400" aria-hidden="true" />
        )}

        {isVideo && !thumbnail && status === 'uploading' && (
          <div className="absolute inset-0 flex items-center justify-center bg-black/40 backdrop-blur-[2px]">
            <Loader2 className="w-4 h-4 text-white animate-spin" aria-hidden="true" />
          </div>
        )}

        {/* Media type badge */}
        <span
          className={clsx(
            'absolute bottom-1 right-1 px-1.5 py-0.5 rounded-md text-[9px] font-semibold uppercase tracking-wide',
            'bg-black/60 backdrop-blur-sm border border-white/10',
            isVideo ? 'text-primary-300' : 'text-accent-300',
          )}
        >
          {isVideo ? 'VID' : 'AUD'}
        </span>
      </div>

      {/* ── Right panel ───────────────────────────────────────── */}
      <div className="flex-1 min-w-0 space-y-2.5">
        {/* Row 1: name + badge */}
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0 flex-1">
            <p
              className="text-sm font-medium text-white truncate max-w-[min(320px,55vw)]"
              title={name}
            >
              {name}
            </p>
            <p className="text-xs text-zinc-600 mt-0.5 tabular-nums">
              {formatBytes(size)}
              {status === 'uploading' && uploadedBytes > 0 && (
                <span className="ml-1 text-zinc-500">
                  · {formatBytes(uploadedBytes)} uploaded
                  {speed > 0 && ` · ${formatBytes(speed)}/s`}
                </span>
              )}
            </p>
          </div>

          <span
            className={clsx(
              'flex-shrink-0 inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium border',
              cfg.badge,
            )}
          >
            {status === 'uploading' && (
              <span className="relative flex h-1.5 w-1.5">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-primary-400 opacity-60" />
                <span className="relative inline-flex rounded-full h-1.5 w-1.5 bg-primary-400" />
              </span>
            )}
            {status === 'completed' && <CheckCircle2 className="w-3 h-3" aria-hidden="true" />}
            {status === 'failed'    && <AlertCircle  className="w-3 h-3" aria-hidden="true" />}
            {cfg.label}
          </span>
        </div>

        {/* Row 2: progress bar */}
        {status !== 'idle' && status !== 'cancelled' && (
          <div>
            <div className="h-2 bg-surface-elevated rounded-full overflow-hidden relative">
              <motion.div
                className={clsx('h-full rounded-full relative overflow-hidden', cfg.bar)}
                initial={false}
                animate={{ width: `${barWidth}%` }}
                transition={{ duration: 0.35, ease: [0.4, 0, 0.2, 1] }}
              >
                {status === 'uploading' && (
                  <div
                    className="absolute inset-0 skeleton opacity-40"
                    aria-hidden="true"
                  />
                )}
              </motion.div>
            </div>
            <div className="flex items-center justify-between mt-1.5">
              <p className="text-[11px] text-zinc-600 tabular-nums">
                {progress.toFixed(0)}%
                {totalChunks > 0 && status === 'uploading' && (
                  <span className="ml-1.5 text-zinc-700">
                    chunk {currentChunk}/{totalChunks}
                  </span>
                )}
              </p>
              {status === 'completed' && (
                <p className="text-[11px] text-success font-medium flex items-center gap-1">
                  <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
                  Upload complete
                </p>
              )}
            </div>
          </div>
        )}

        {/* Row 3: error */}
        {error && (
          <p className="text-xs text-danger flex items-start gap-1.5 px-2.5 py-2 rounded-xl bg-danger-muted border border-danger/20">
            <AlertCircle className="w-3.5 h-3.5 mt-0.5 flex-shrink-0" aria-hidden="true" />
            {error}
          </p>
        )}

        {/* Row 4: controls */}
        <div className="flex items-center flex-wrap gap-2 pt-0.5">
          {status === 'uploading' && (
            <ControlBtn
              onClick={pause}
              icon={<Pause className="w-3 h-3" />}
              label="Pause"
              color="warning"
            />
          )}

          {status === 'paused' && (
            <ControlBtn
              onClick={resume}
              icon={<Play className="w-3 h-3" />}
              label="Resume"
              color="primary"
            />
          )}

          {(status === 'uploading' || status === 'paused') && (
            <ControlBtn
              onClick={cancel}
              icon={<XCircle className="w-3 h-3" />}
              label="Cancel"
              color="danger"
            />
          )}

          {status === 'failed' && (
            <ControlBtn
              onClick={retry}
              icon={<RotateCcw className="w-3 h-3" />}
              label="Retry"
              color="warning"
            />
          )}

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
    </motion.div>
  )
}

const COLOR = {
  primary: 'text-primary-400 bg-primary-500/10 hover:bg-primary-500/18 border-primary-500/25 hover:border-primary-500/40',
  warning: 'text-warning bg-warning-muted hover:bg-warning/20 border-warning/25 hover:border-warning/40',
  danger:  'text-danger bg-danger-muted hover:bg-danger/20 border-danger/25 hover:border-danger/40',
  gray:    'text-zinc-500 bg-zinc-500/10 hover:bg-zinc-500/18 border-zinc-500/20 hover:border-zinc-500/35',
}

function ControlBtn({ onClick, icon, label, color = 'gray' }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={clsx(
        'inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium border',
        'transition-all duration-150 active:scale-95 hover:-translate-y-px',
        COLOR[color],
      )}
    >
      {icon}
      {label}
    </button>
  )
}
