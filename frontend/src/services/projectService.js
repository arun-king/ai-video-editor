import api from './api'

/**
 * Projects API calls.
 */
const projectService = {
  async list(page = 1, pageSize = 20) {
    const { data } = await api.get('/projects', {
      params: { page, page_size: pageSize },
    })
    return data // PaginatedResponse<ProjectListResponse>
  },

  async create(title, description = '') {
    const { data } = await api.post('/projects', { title, description })
    return data
  },

  async get(id) {
    const { data } = await api.get(`/projects/${id}`)
    return data
  },

  async update(id, payload) {
    const { data } = await api.patch(`/projects/${id}`, payload)
    return data
  },

  async remove(id) {
    const { data } = await api.delete(`/projects/${id}`)
    return data
  },
}

export default projectService
