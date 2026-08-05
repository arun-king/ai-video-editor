import api from './api'

const mediaService = {
  /** List videos + music for a project (timeline source). */
  async getProjectMedia(projectId) {
    const { data } = await api.get(`/projects/${projectId}/media`, { timeout: 60_000 })
    return data
  },
}

export default mediaService
