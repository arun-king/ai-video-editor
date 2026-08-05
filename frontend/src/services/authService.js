import api from './api'

/**
 * Auth API calls — thin wrappers around the Axios instance.
 * Business logic lives in useAuth hook and authStore.
 */
const authService = {
  async login(email, password) {
    const { data } = await api.post('/auth/login', { email, password })
    return data // { access_token, refresh_token, token_type }
  },

  async register(email, username, password, fullName) {
    const { data } = await api.post('/auth/register', {
      email,
      username,
      password,
      full_name: fullName,
    })
    return data
  },

  async getMe() {
    const { data } = await api.get('/auth/me')
    return data
  },

  async logout() {
    try {
      await api.post('/auth/logout')
    } catch {
      // Ignore — we'll clear local state regardless
    }
  },

  async refreshTokens(refreshToken) {
    const { data } = await api.post('/auth/refresh', {
      refresh_token: refreshToken,
    })
    return data
  },
}

export default authService
