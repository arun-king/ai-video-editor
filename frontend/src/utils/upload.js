/**
 * Generate a JPEG thumbnail from a video File.
 * Seeks to 25 % of duration for a meaningful frame.
 * Returns a data URL string, or null on failure.
 *
 * @param {File}   file
 * @param {number} maxWidth  — thumbnail width in px (default 320)
 * @returns {Promise<string|null>}
 */
export function generateVideoThumbnail(file, maxWidth = 320) {
  return new Promise((resolve) => {
    const url = URL.createObjectURL(file)
    const video = document.createElement('video')
    video.muted       = true
    video.preload     = 'metadata'
    video.playsInline = true

    const cleanup = () => URL.revokeObjectURL(url)

    video.addEventListener(
      'loadedmetadata',
      () => {
        // Seek to 25 % of duration (avoid black intro frames)
        video.currentTime = Math.max(0.1, video.duration * 0.25)
      },
      { once: true }
    )

    video.addEventListener(
      'seeked',
      () => {
        try {
          const scale  = maxWidth / video.videoWidth
          const canvas = document.createElement('canvas')
          canvas.width  = maxWidth
          canvas.height = Math.round(video.videoHeight * scale)
          canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height)
          cleanup()
          resolve(canvas.toDataURL('image/jpeg', 0.75))
        } catch {
          cleanup()
          resolve(null)
        }
      },
      { once: true }
    )

    video.addEventListener('error', () => { cleanup(); resolve(null) }, { once: true })

    video.src = url
  })
}

// ── Formatters ─────────────────────────────────────────────────

/**
 * Convert bytes to a human-readable string: "4.7 MB", "128 KB", etc.
 */
export function formatBytes(bytes, decimals = 1) {
  if (!bytes || bytes === 0) return '0 B'
  const k     = 1024
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
  const i     = Math.floor(Math.log(bytes) / Math.log(k))
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(decimals))} ${sizes[i]}`
}

/**
 * Format seconds → "MM:SS" or "H:MM:SS"
 */
export function formatDuration(seconds) {
  if (!seconds || isNaN(seconds)) return '—'
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = Math.floor(seconds % 60)
  if (h > 0)
    return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
  return `${m}:${String(s).padStart(2, '0')}`
}

/**
 * Estimate upload speed in bytes/sec given two samples.
 */
export function calcSpeed(prevBytes, currBytes, elapsedMs) {
  if (elapsedMs <= 0) return 0
  return ((currBytes - prevBytes) / elapsedMs) * 1000
}
