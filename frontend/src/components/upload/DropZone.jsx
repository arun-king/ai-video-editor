import { useCallback, useRef, useState } from 'react'
import { clsx } from 'clsx'
import { Upload, Film, Music } from 'lucide-react'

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
  const [isDragging, setIsDragging]   = useState(false)
  const [hasError,   setHasError]     = useState(false)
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

  // ── Drag handlers ──────────────────────────────────────────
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

  // ── Style config ───────────────────────────────────────────
  const isVideo = mediaType === 'video'
  const Icon    = isVideo ? Film : Music

  const borderCls = hasError
    ? 'border-red-500 bg-red-500/5'
    : isDragging
    ? isVideo
      ? 'border-brand-400 bg-brand-500/5 shadow-glow-brand'
      : 'border-pink-400 bg-pink-500/5 shadow-glow-rose'
    : isVideo
    ? 'border-surface-border hover:border-brand-500/50'
    : 'border-surface-border hover:border-pink-500/50'

  const iconCls = isVideo
    ? 'bg-brand-500/10 border-brand-500/20 text-brand-400'
    : 'bg-pink-500/10  border-pink-500/20  text-pink-400'

  const highlightCls = isVideo ? 'text-brand-400' : 'text-pink-400'

  return (
    <div
      role="button"
      tabIndex={disabled ? -1 : 0}
      aria-label={`Upload ${mediaType} files`}
      onClick={() => !disabled && inputRef.current?.click()}
      onKeyDown={(e) => e.key === 'Enter' && !disabled && inputRef.current?.click()}
      onDragOver={onDragOver}
      onDragLeave={onDragLeave}
      onDrop={onDrop}
      className={clsx(
        'glass-card relative flex flex-col items-center justify-center text-center',
        'min-h-[210px] p-8 select-none',
        'border-2 border-dashed rounded-2xl transition-all duration-200',
        borderCls,
        disabled
          ? 'opacity-50 cursor-not-allowed'
          : 'cursor-pointer'
      )}
    >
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
      <div
        className={clsx(
          'w-14 h-14 rounded-2xl flex items-center justify-center mb-4 border',
          'transition-transform duration-200',
          iconCls,
          isDragging && 'scale-110'
        )}
      >
        {isDragging
          ? <Upload className="w-7 h-7 animate-bounce" />
          : <Icon   className="w-7 h-7" />}
      </div>

      {/* Heading */}
      <h3 className="font-display text-lg font-semibold text-white mb-1">
        {hasError
          ? '⚠ Wrong file type'
          : isDragging
          ? 'Drop to upload'
          : disabled
          ? 'Audio slot taken'
          : isVideo ? 'Upload Videos' : 'Upload Audio'}
      </h3>

      {/* Sub-text */}
      <p className="text-gray-500 text-sm mb-3">
        {hasError
          ? `Only ${isVideo ? 'video' : 'audio'} files are accepted`
          : disabled
          ? 'Remove the existing track to replace it'
          : <>
              Drag & drop {multiple ? 'files' : 'a file'} or{' '}
              <span className={clsx('font-medium', highlightCls)}>browse</span>
            </>}
      </p>

      {/* Format hint */}
      <p className="text-xs text-gray-600">
        {isVideo
          ? 'MP4 · MOV · AVI · MKV · WebM — up to 2 GB per file'
          : 'MP3 · WAV · FLAC · OGG · AAC — up to 500 MB'}
      </p>

      {/* Single-file badge */}
      {!multiple && !disabled && (
        <span className="mt-3 badge bg-pink-500/20 text-pink-400 border-pink-500/30 border">
          Single track
        </span>
      )}
    </div>
  )
}
