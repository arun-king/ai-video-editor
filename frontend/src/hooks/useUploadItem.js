import { useCallback, useRef } from 'react'
import { useUploadStore } from '@store/uploadStore'
import uploadService, { CHUNK_SIZE } from '@services/uploadService'

/**
 * useUploadItem — manages the full chunked-upload lifecycle for a single item.
 *
 * Uses refs for all mutable upload-control state so the loop
 * survives React re-renders without stale closures.
 *
 * Exposes: { start, pause, resume, cancel, retry }
 */
export function useUploadItem(itemId) {
  const item        = useUploadStore((s) => s.uploads.find((u) => u.id === itemId))
  const projectId   = useUploadStore((s) => s.projectId)
  const updateUpload = useUploadStore((s) => s.updateUpload)

  // ── Internal refs — reset when a new upload starts ─────────
  const isPausedRef    = useRef(false)
  const isCancelledRef = useRef(false)
  const isRunningRef   = useRef(false)
  const abortRef       = useRef(null)        // AbortController for current chunk XHR
  const uploadIdRef    = useRef(null)        // server-assigned session id
  const chunkRef       = useRef(0)           // next chunk to upload
  const totalRef       = useRef(0)           // total chunks in this session

  // ── Core upload loop ───────────────────────────────────────
  const runLoop = useCallback(
    async (file, mediaType, startChunk, existingUploadId) => {
      if (isRunningRef.current) return
      isRunningRef.current = true

      try {
        let uploadId = existingUploadId

        // ── Init (only if starting fresh, not resuming) ──────
        if (!uploadId) {
          updateUpload(itemId, { status: 'uploading', error: null })

          const res = await uploadService.initUpload(mediaType, projectId, file)
          uploadId           = res.upload_id
          uploadIdRef.current = uploadId
          totalRef.current   = res.total_chunks

          updateUpload(itemId, {
            uploadId,
            totalChunks: res.total_chunks,
            currentChunk: 0,
          })
        } else {
          // Resuming — just flip status
          updateUpload(itemId, { status: 'uploading', error: null })
        }

        const total = totalRef.current

        // ── Chunk loop ───────────────────────────────────────
        for (let i = startChunk; i < total; i++) {
          // Check cancel first
          if (isCancelledRef.current) return

          // Check pause before each chunk starts
          if (isPausedRef.current) {
            updateUpload(itemId, { status: 'paused', currentChunk: i })
            return
          }

          const start = i * CHUNK_SIZE
          const end   = Math.min(start + CHUNK_SIZE, file.size)
          const blob  = file.slice(start, end)

          // Fresh AbortController per chunk
          abortRef.current = new AbortController()

          await uploadService.uploadChunk(
            mediaType,
            projectId,
            uploadId,
            i,
            blob,
            (loaded) => {
              // Interpolate overall progress from chunk progress
              const bytes    = i * CHUNK_SIZE + loaded
              const progress = Math.min((bytes / file.size) * 100, 99.9)
              updateUpload(itemId, {
                progress,
                uploadedBytes: bytes,
                currentChunk:  i,
              })
            },
            abortRef.current.signal
          )

          chunkRef.current = i + 1
          updateUpload(itemId, { currentChunk: i + 1 })
        }

        // ── Complete ─────────────────────────────────────────
        if (!isCancelledRef.current) {
          const result = await uploadService.completeUpload(mediaType, projectId, uploadId)
          updateUpload(itemId, {
            status: 'completed',
            progress: 100,
            assetId: result.video_id || result.music_id || null,
          })
        }
      } catch (err) {
        if (err.message === 'ABORTED' || isCancelledRef.current) return
        const detail =
          err.response?.data?.detail ||
          err.message ||
          'Upload failed — check your connection'
        updateUpload(itemId, {
          status: 'failed',
          error: typeof detail === 'string' ? detail : JSON.stringify(detail),
        })
      } finally {
        isRunningRef.current = false
      }
    },
    [itemId, projectId, updateUpload]
  )

  // ── Public actions ─────────────────────────────────────────

  /** Begin a fresh upload from chunk 0. */
  const start = useCallback(() => {
    if (!item || isRunningRef.current) return
    isPausedRef.current    = false
    isCancelledRef.current = false
    chunkRef.current       = 0
    totalRef.current       = 0
    uploadIdRef.current    = null
    runLoop(item.file, item.mediaType, 0, null)
  }, [item, runLoop])

  /** Pause after the current chunk finishes (no mid-chunk pause). */
  const pause = useCallback(() => {
    isPausedRef.current = true
  }, [])

  /** Resume from where we stopped. */
  const resume = useCallback(() => {
    if (!item || isRunningRef.current) return
    isPausedRef.current = false
    runLoop(
      item.file,
      item.mediaType,
      chunkRef.current,
      uploadIdRef.current
    )
  }, [item, runLoop])

  /** Abort the current chunk XHR and cancel the server session. */
  const cancel = useCallback(() => {
    isCancelledRef.current = true
    abortRef.current?.abort()

    const uid = uploadIdRef.current
    if (uid) uploadService.cancelUpload(uid)

    uploadIdRef.current = null
    chunkRef.current    = 0
    totalRef.current    = 0

    updateUpload(itemId, {
      status:       'cancelled',
      progress:     0,
      uploadedBytes: 0,
      currentChunk: 0,
      uploadId:     null,
      error:        null,
    })
  }, [itemId, updateUpload])

  /** Reset state and start over from chunk 0. */
  const retry = useCallback(() => {
    if (!item) return
    isCancelledRef.current = false
    isPausedRef.current    = false
    uploadIdRef.current    = null
    chunkRef.current       = 0
    totalRef.current       = 0

    updateUpload(itemId, {
      status:       'idle',
      progress:     0,
      uploadedBytes: 0,
      currentChunk: 0,
      totalChunks:  0,
      uploadId:     null,
      error:        null,
    })

    // Micro-delay to let React flush before starting
    setTimeout(() => runLoop(item.file, item.mediaType, 0, null), 80)
  }, [item, itemId, updateUpload, runLoop])

  return { start, pause, resume, cancel, retry }
}
