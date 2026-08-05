import api from './api'

/** Default chunk size: 5 MB */
export const CHUNK_SIZE = 5 * 1024 * 1024

const uploadService = {
  CHUNK_SIZE,

  // ── Session management ─────────────────────────────────────

  /** Initialize a new upload session, returns { upload_id, total_chunks, chunk_size } */
  async initUpload(mediaType, projectId, file) {
    const endpoint =
      mediaType === 'video'
        ? `/uploads/video/${projectId}/init`
        : `/uploads/music/${projectId}/init`

    const { data } = await api.post(endpoint, {
      filename:   file.name,
      file_size:  file.size,
      mime_type:  file.type || 'application/octet-stream',
      chunk_size: CHUNK_SIZE,
    })
    return data // { upload_id, total_chunks, chunk_size }
  },

  /**
   * Upload one chunk via XHR so we get granular progress events.
   * Returns a Promise that resolves with the server response.
   *
   * @param {string}       mediaType  'video' | 'audio'
   * @param {string}       projectId
   * @param {string}       uploadId
   * @param {number}       chunkIndex
   * @param {Blob}         blob       — the chunk slice
   * @param {Function}     onProgress — called with (loadedBytes)
   * @param {AbortSignal}  signal     — from AbortController
   */
  uploadChunk(mediaType, projectId, uploadId, chunkIndex, blob, onProgress, signal) {
    const url =
      mediaType === 'video'
        ? `/api/v1/uploads/video/${projectId}/chunk`
        : `/api/v1/uploads/music/${projectId}/chunk`

    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest()

      // Wire abort signal
      if (signal) {
        signal.addEventListener('abort', () => xhr.abort(), { once: true })
      }

      // Upload progress
      xhr.upload.addEventListener('progress', (e) => {
        if (e.lengthComputable) onProgress(e.loaded)
      })

      // Completion
      xhr.addEventListener('load', () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            resolve(JSON.parse(xhr.responseText))
          } catch {
            resolve({})
          }
        } else {
          reject(new Error(`Server error: ${xhr.status} ${xhr.statusText}`))
        }
      })

      xhr.addEventListener('error',  () => reject(new Error('Network error')))
      xhr.addEventListener('abort',  () => reject(new Error('ABORTED')))
      xhr.addEventListener('timeout', () => reject(new Error('Timeout')))

      // Build multipart form
      const form = new FormData()
      form.append('upload_id',    uploadId)
      form.append('chunk_index',  String(chunkIndex))
      form.append('chunk',        blob, 'chunk')

      xhr.open('POST', url)
      xhr.timeout = 120_000 // 2 min per chunk
      xhr.send(form)
    })
  },

  /** Notify the server to assemble all chunks. */
  async completeUpload(mediaType, projectId, uploadId) {
    const endpoint =
      mediaType === 'video'
        ? `/uploads/video/${projectId}/complete`
        : `/uploads/music/${projectId}/complete`

    const { data } = await api.post(endpoint, { upload_id: uploadId })
    return data
  },

  /** Delete all temp files for a cancelled upload (best-effort). */
  async cancelUpload(uploadId) {
    try {
      await api.delete(`/uploads/${uploadId}`)
    } catch {
      // ignore — temp files will be GC'd by server eventually
    }
  },
}

export default uploadService
