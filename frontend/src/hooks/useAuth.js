import { useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuthStore } from '@store/authStore'
import authService from '@services/authService'

/**
 * useAuth — convenience hook for authentication actions.
 * Reads from Zustand and wraps API calls with store updates.
 */
export function useAuth() {
  const {
    user,
    accessToken,
    isLoading,
    error,
    setTokens,
    setUser,
    setLoading,
    setError,
    clearError,
    logout: storeLogout,
  } = useAuthStore()

  const navigate = useNavigate()

  const login = useCallback(
    async (email, password) => {
      clearError()
      setLoading(true)
      try {
        const tokens = await authService.login(email, password)
        setTokens(tokens.access_token, tokens.refresh_token)
        // Fetch user profile after login
        const me = await authService.getMe()
        setUser(me)
        navigate('/dashboard')
      } catch (err) {
        setError(err.response?.data?.detail || 'Login failed')
      } finally {
        setLoading(false)
      }
    },
    [clearError, setLoading, setTokens, setUser, setError, navigate]
  )

  const register = useCallback(
    async (email, username, password, fullName) => {
      clearError()
      setLoading(true)
      try {
        await authService.register(email, username, password, fullName)
        // Auto-login after register
        await login(email, password)
      } catch (err) {
        setError(err.response?.data?.detail || 'Registration failed')
      } finally {
        setLoading(false)
      }
    },
    [clearError, setLoading, setError, login]
  )

  const logout = useCallback(async () => {
    await authService.logout()
    storeLogout()
    navigate('/dashboard')
  }, [storeLogout, navigate])

  return {
    user,
    isAuthenticated: Boolean(accessToken),
    isLoading,
    error,
    login,
    register,
    logout,
    clearError,
  }
}
