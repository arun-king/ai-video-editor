import { Link } from 'react-router-dom'
import { Home, Sparkles } from 'lucide-react'

export default function NotFoundPage() {
  return (
    <div className="relative min-h-screen flex flex-col items-center justify-center bg-surface p-8 text-center">
      <div className="absolute inset-0 overflow-hidden pointer-events-none" aria-hidden="true">
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-brand-600/10 rounded-full blur-3xl" />
      </div>

      <div className="relative z-10 animate-fade-in">
        <div className="w-20 h-20 rounded-3xl bg-gradient-brand flex items-center justify-center mx-auto mb-6 shadow-glow-brand">
          <Sparkles className="w-10 h-10 text-white" />
        </div>

        <h1 className="font-display text-8xl font-black gradient-text mb-4">404</h1>
        <h2 className="font-display text-2xl font-bold text-white mb-3">Page not found</h2>
        <p className="text-gray-500 max-w-sm mx-auto mb-8">
          The page you're looking for doesn't exist or has been moved.
        </p>

        {/* Plain Link (renders <a>) — avoids nested button issues and always navigates */}
        <Link
          to="/dashboard"
          replace
          className="btn-brand px-6 py-3 text-base inline-flex items-center justify-center gap-2"
        >
          <Home className="w-4 h-4" />
          Back to Dashboard
        </Link>
      </div>
    </div>
  )
}
