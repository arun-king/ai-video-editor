import api from './api'
import uploadService, { CHUNK_SIZE } from './uploadService'

async function uploadOneFile(projectId, file, mediaType, onProgress) {
  const init = await uploadService.initUpload(mediaType, projectId, file)
  const total = init.total_chunks
  for (let i = 0; i < total; i++) {
    const start = i * CHUNK_SIZE
    const end = Math.min(start + CHUNK_SIZE, file.size)
    const blob = file.slice(start, end)
    await uploadService.uploadChunk(
      mediaType,
      projectId,
      init.upload_id,
      i,
      blob,
      (loaded) => {
        const bytes = i * CHUNK_SIZE + loaded
        onProgress?.(Math.min(99, (bytes / file.size) * 100))
      },
      undefined,
    )
  }
  const done = await uploadService.completeUpload(mediaType, projectId, init.upload_id)
  onProgress?.(100)
  return done
}

const eventStepsService = {
  async getCatalog() {
    const { data } = await api.get('/event-steps/catalog')
    return data
  },

  async getSession(projectId) {
    const { data } = await api.get(`/event-steps/${projectId}`)
    return data
  },

  async startSession(projectId, eventType, styleId) {
    const { data } = await api.post(`/event-steps/${projectId}/start`, {
      event_type: eventType,
      style_id: styleId || undefined,
    })
    return data
  },

  async bindMedia(projectId, stepId, { videoId, videoIds, musicId, styleId }) {
    const ids = Array.isArray(videoIds) && videoIds.length
      ? videoIds
      : videoId
        ? [videoId]
        : undefined
    const { data } = await api.put(`/event-steps/${projectId}/steps/${stepId}/media`, {
      video_ids: ids,
      video_id: ids?.[0] || undefined,
      music_id: musicId || undefined,
      style_id: styleId || undefined,
    })
    return data
  },

  async generateStep(projectId, stepId, { styleId, resolution = '1080p' } = {}) {
    const { data } = await api.post(
      `/event-steps/${projectId}/steps/${stepId}/generate`,
      { style_id: styleId, resolution },
      { timeout: 600000 },
    )
    return data
  },

  async approveStep(projectId, stepId) {
    const { data } = await api.post(`/event-steps/${projectId}/steps/${stepId}/approve`)
    return data
  },

  async buildFinal(projectId) {
    const { data } = await api.post(
      `/event-steps/${projectId}/final`,
      {},
      { timeout: 600000 },
    )
    return data
  },

  uploadVideo(projectId, file, onProgress) {
    return uploadOneFile(projectId, file, 'video', onProgress)
  },

  uploadMusic(projectId, file, onProgress) {
    return uploadOneFile(projectId, file, 'music', onProgress)
  },
}

export default eventStepsService
