import { useCallback, useRef, useState } from 'react'
import { clsx } from 'clsx'
import { motion, AnimatePresence } from 'framer-motion'
import { Upload, Film, Music, AlertCircle } from 'lucide-react'

const VIDEO_EXTS = /\.(mp4|mov|avi|mkv|webm)$/i
const AUDIO_EXTS = /\.(mp3|wav|flac|ogg|aac|m4a|wma)$/i

const VIDEO_MIMES = [
  'video/mp4', 'video/quicktime', 'video/x-msvideo',
  'video/x-matroska', 'video/webm', 'video/mpeg',
]
const AUDIO_MIMES = [
  'audio/mpeg', 'audio/wav', 'audio/x-wav', 'audio/flac',
  'audio/ogg', 'audio/aac', 'audio/x-m4a', 'audio/mp4',
]

function isValidFile(file, mediaType) {
  const mimes = mediaType === 'video' ? VIDEO_MIMES : AUDIO_MIMES
  const exts  = mediaType === 'video' ? VIDEO_EXTS  : AUDIO_EXTS
  return mimes.includes(file.type) || exts.test(file.name)
}

/**
 * DropZone — Reusable drag-and-drop file input zone.
 *
 * Props:
 *   mediaType  'video' | 'audio'
 *   multiple   Allow multiple files (default true)
 *   onFiles    Callback with accepted File[]
 *   disabled   Greys out and ignores drops
 */
export default function DropZone({
  mediaType = 'video',
  multiple  = true,
  onFiles,
  disabled  = false,
}) {
  const [isDragging, setIsDragging] = useState(false)
  const [hasError, setHasError]     = useState(false)
  const inputRef = useRef(null)

  const accept =
    mediaType === 'video'
      ? '.mp4,.mov,.avi,.mkv,.webm'
      : '.mp3,.wav,.flac,.ogg,.aac,.m4a'

  const processFiles = useCallback(
    (rawFiles) => {
      const valid = Array.from(rawFiles).filter((f) => isValidFile(f, mediaType))
      if (valid.length === 0) {
        setHasError(true)
        setTimeout(() => setHasError(false), 2500)
        return
      }
      onFiles?.(multiple ? valid : [valid[0]])
    },
    [mediaType, multiple, onFiles]
  )

  const onDragOver = useCallback(
    (e) => {
      e.preventDefault()
      if (!disabled) setIsDragging(true)
    },
    [disabled]
  )

  const onDragLeave = useCallback((e) => {
    if (!e.currentTarget.contains(e.relatedTarget)) {
      setIsDragging(false)
    }
  }, [])

  const onDrop = useCallback(
    (e) => {
      e.preventDefault()
      setIsDragging(false)
      if (disabled) return
      processFiles(e.dataTransfer.files)
    },
    [disabled, processFiles]
  )

  const onInputChange = useCallback(
    (e) => {
      processFiles(e.target.files)
      e.target.value = ''
    },
    [processFiles]
  )

  const isVideo = mediaType === 'video'
  const Icon    = isVideo ? Film : Music

  const accent = isVideo
    ? {
        dragBorder:  'border-primary-400',
        dragBg:      'bg-primary-500/8',
        dragGlow:    'shadow-glow-primary',
        hoverBorder: 'hover:border-primary-500/40',
        iconBg:      'bg-primary-500/10 border-primary-500/25 text-primary-400',
        highlight:   'text-primary-400',
        ring:        'ring-primary-500/20',
        gradient:    'from-primary-500/10 via-transparent to-accent-500/5',
      }
    : {
        dragBorder:  'border-accent-400',
        dragBg:      'bg-accent-500/8',
        dragGlow:    'shadow-glow-accent',
        hoverBorder: 'hover:border-accent-500/40',
        iconBg:      'bg-accent-500/10 border-accent-500/25 text-accent-400',
        highlight:   'text-accent-400',
        ring:        'ring-accent-500/20',
        gradient:    'from-accent-500/10 via-transparent to-primary-500/5',
      }

  const borderCls = hasError
    ? 'border-danger bg-danger-muted ring-2 ring-danger/20'
    : isDragging
    ? clsx(accent.dragBorder, accent.dragBg, accent.dragGlow, 'ring-2', accent.ring)
    : clsx('border-white/[0.1]', accent.hoverBorder)

  const heading = hasError
    ? 'Wrong file type'
    : isDragging
    ? 'Drop to upload'
    : disabled
    ? 'Audio slot taken'
    : isVideo ? 'Upload Videos' : 'Upload Audio'

  const subText = hasError
    ? `Only ${isVideo ? 'video' : 'audio'} files are accepted`
    : disabled
    ? 'Remove the existing track to replace it'
    : null

  return (
    <motion.div
      role="button"
      tabIndex={disabled ? -1 : 0}
      aria-label={`Upload ${mediaType} files`}
      aria-disabled={disabled}
      onClick={() => !disabled && inputRef.current?.click()}
      onKeyDown={(e) => e.key === 'Enter' && !disabled && inputRef.current?.click()}
      onDragOver={onDragOver}
      onDragLeave={onDragLeave}
      onDrop={onDrop}
      animate={{
        scale: isDragging && !disabled ? 1.01 : 1,
      }}
      transition={{ duration: 0.2, ease: [0.4, 0, 0.2, 1] }}
      className={clsx(
        'relative flex flex-col items-center justify-center text-center overflow-hidden',
        'min-h-[240px] p-8 lg:p-10 select-none',
        'border-2 border-dashed rounded-2xl transition-colors duration-200',
        'bg-surface-card/60 backdrop-blur-sm',
        borderCls,
        disabled ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer',
      )}
    >
      {/* Ambient gradient */}
      <div
        className={clsx(
          'pointer-events-none absolute inset-0 bg-gradient-to-br opacity-60',
          accent.gradient,
          isDragging && 'opacity-100',
        )}
        aria-hidden="true"
      />

      <input
        ref={inputRef}
        type="file"
        accept={accept}
        multiple={multiple}
        className="sr-only"
        onChange={onInputChange}
        disabled={disabled}
        aria-hidden="true"
      />

      {/* Icon */}
      <motion.div
        animate={{
          scale: isDragging && !disabled ? 1.12 : 1,
          y:     isDragging && !disabled ? -4 : 0,
        }}
        transition={{ type: 'spring', stiffness: 380, damping: 22 }}
        className={clsx(
          'relative w-16 h-16 rounded-2xl flex items-center justify-center mb-5 border',
          accent.iconBg,
        )}
      >
        <AnimatePresence mode="wait">
          {isDragging && !hasError ? (
            <motion.div
              key="upload"
              initial={{ opacity: 0, scale: 0.8 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.8 }}
              transition={{ duration: 0.15 }}
            >
              <Upload className="w-7 h-7" aria-hidden="true" />
            </motion.div>
          ) : hasError ? (
            <motion.div
              key="error"
              initial={{ opacity: 0, scale: 0.8 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.8 }}
            >
              <AlertCircle className="w-7 h-7 text-danger" aria-hidden="true" />
            </motion.div>
          ) : (
            <motion.div
              key="media"
              initial={{ opacity: 0, scale: 0.8 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.8 }}
            >
              <Icon className="w-7 h-7" aria-hidden="true" />
            </motion.div>
          )}
        </AnimatePresence>
      </motion.div>

      {/* Heading */}
      <h3 className="relative text-lg font-semibold text-white mb-1.5 tracking-tight">
        {heading}
      </h3>

      {/* Sub-text */}
      <p className="relative text-zinc-500 text-sm mb-4 max-w-xs leading-relaxed">
        {subText ?? (
          <>
            Drag & drop {multiple ? 'files' : 'a file'} or{' '}
            <span className={clsx('font-semibold underline-offset-2 hover:underline', accent.highlight)}>
              browse
            </span>
          </>
        )}
      </p>

      {/* Format hint */}
      <p className="relative text-xs text-zinc-600 font-medium tracking-wide">
        {isVideo
          ? 'MP4 · MOV · AVI · MKV · WebM — up to 2 GB per file'
          : 'MP3 · WAV · FLAC · OGG · AAC — up to 500 MB'}
      </p>

      {/* Single-file badge */}
      {!multiple && !disabled && (
        <span className="relative mt-4 badge bg-accent-500/10 text-accent-400 border border-accent-500/25">
          Single track
        </span>
      )}

      {/* Drag overlay pulse */}
      {isDragging && !disabled && !hasError && (
        <motion.div
          className="pointer-events-none absolute inset-0 rounded-2xl border-2 border-primary-400/30"
          initial={{ opacity: 0 }}
          animate={{ opacity: [0.4, 0.8, 0.4] }}
          transition={{ duration: 1.2, repeat: Infinity, ease: 'easeInOut' }}
          aria-hidden="true"
        />
      )}
    </motion.div>
  )
}
