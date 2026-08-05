import { useState } from 'react'
import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Sparkles, Eye, EyeOff } from 'lucide-react'
import { useAuth } from '@hooks/useAuth'
import Button from '@components/ui/Button'

export default function RegisterPage() {
  const { register, isLoading, error, clearError } = useAuth()
  const [form, setForm] = useState({
    fullName: '', username: '', email: '', password: '', confirmPassword: '',
  })
  const [showPass, setShowPass] = useState(false)
  const [validationError, setValidationError] = useState('')

  const update = (field) => (e) => {
    clearError()
    setValidationError('')
    setForm((f) => ({ ...f, [field]: e.target.value }))
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (form.password !== form.confirmPassword) { setValidationError('Passwords do not match'); return }
    if (form.password.length < 8) { setValidationError('Password must be at least 8 characters'); return }
    await register(form.email, form.username, form.password, form.fullName)
  }

  const displayError = validationError || error

  return (
    <div className="min-h-screen flex items-center justify-center bg-surface p-4 relative overflow-hidden">
      <div className="absolute inset-0 pointer-events-none" aria-hidden="true">
        <div className="absolute -top-40 -right-40 w-96 h-96 bg-accent-500/10 rounded-full blur-3xl" />
        <div className="absolute -bottom-40 -left-40 w-96 h-96 bg-primary-500/8 rounded-full blur-3xl" />
      </div>

      <motion.div
        className="relative w-full max-w-md"
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35 }}
      >
        <div className="glass-card p-8 lg:p-10">
          <div className="flex flex-col items-center mb-7">
            <div className="w-14 h-14 rounded-2xl bg-gradient-primary flex items-center justify-center shadow-glow-primary mb-4">
              <Sparkles className="w-7 h-7 text-white" aria-hidden="true" />
            </div>
            <h1 className="text-2xl font-bold text-white tracking-tight">Create your account</h1>
            <p className="text-zinc-600 text-sm mt-1">Start editing beautiful wedding videos</p>
          </div>

          {displayError && (
            <div className="mb-4 px-4 py-3 rounded-xl bg-danger-muted border border-danger/30 text-danger text-sm">
              {displayError}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="reg-fullname" className="block text-sm font-medium text-zinc-500 mb-1.5">Full name</label>
                <input id="reg-fullname" type="text" value={form.fullName} onChange={update('fullName')} placeholder="Jane Doe" className="input-field" />
              </div>
              <div>
                <label htmlFor="reg-username" className="block text-sm font-medium text-zinc-500 mb-1.5">
                  Username <span className="text-danger">*</span>
                </label>
                <input id="reg-username" type="text" required value={form.username} onChange={update('username')} placeholder="janedoe" className="input-field" />
              </div>
            </div>

            <div>
              <label htmlFor="reg-email" className="block text-sm font-medium text-zinc-500 mb-1.5">
                Email address <span className="text-danger">*</span>
              </label>
              <input id="reg-email" type="email" autoComplete="email" required value={form.email} onChange={update('email')} placeholder="you@example.com" className="input-field" />
            </div>

            <div>
              <label htmlFor="reg-password" className="block text-sm font-medium text-zinc-500 mb-1.5">
                Password <span className="text-danger">*</span>
              </label>
              <div className="relative">
                <input id="reg-password" type={showPass ? 'text' : 'password'} required value={form.password} onChange={update('password')} placeholder="Min. 8 characters" className="input-field pr-12" />
                <button type="button" onClick={() => setShowPass((s) => !s)} className="absolute right-3 top-1/2 -translate-y-1/2 text-zinc-600 hover:text-zinc-300 transition-colors">
                  {showPass ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <div>
              <label htmlFor="reg-confirm" className="block text-sm font-medium text-zinc-500 mb-1.5">
                Confirm password <span className="text-danger">*</span>
              </label>
              <input id="reg-confirm" type={showPass ? 'text' : 'password'} required value={form.confirmPassword} onChange={update('confirmPassword')} placeholder="Repeat password" className="input-field" />
            </div>

            <Button id="register-submit" type="submit" variant="brand" size="lg" isLoading={isLoading} className="w-full mt-2">
              Create account
            </Button>
          </form>

          <p className="mt-6 text-center text-sm text-zinc-600">
            Already have an account?{' '}
            <Link to="/login" className="text-primary-400 hover:text-primary-300 font-medium transition-colors">
              Sign in
            </Link>
          </p>
        </div>
      </motion.div>
    </div>
  )
}
