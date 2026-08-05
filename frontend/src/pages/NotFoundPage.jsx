import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Home, Sparkles, ArrowLeft } from 'lucide-react'
import Button from '@components/ui/Button'

export default function NotFoundPage() {
  return (
    <div className="relative min-h-screen flex flex-col items-center justify-center bg-surface p-8 text-center overflow-hidden">
      <div className="absolute inset-0 pointer-events-none" aria-hidden="true">
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-primary-500/8 rounded-full blur-3xl" />
        <div className="absolute top-1/4 right-1/4 w-[300px] h-[300px] bg-accent-500/6 rounded-full blur-3xl" />
      </div>

      <motion.div
        className="relative z-10 max-w-md"
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, ease: [0.4, 0, 0.2, 1] }}
      >
        <div className="w-20 h-20 rounded-2xl bg-gradient-primary flex items-center justify-center mx-auto mb-6 shadow-glow-primary">
          <Sparkles className="w-10 h-10 text-white" aria-hidden="true" />
        </div>

        <h1 className="text-8xl font-black gradient-text mb-4 tracking-tighter">404</h1>
        <h2 className="text-2xl font-bold text-white mb-3">Page not found</h2>
        <p className="text-zinc-600 max-w-sm mx-auto mb-8 leading-relaxed">
          The page you're looking for doesn't exist or has been moved.
        </p>

        <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
          <Link to="/dashboard" replace>
            <Button variant="brand" size="lg">
              <Home className="w-4 h-4" aria-hidden="true" />
              Back to Dashboard
            </Button>
          </Link>
          <button
            type="button"
            onClick={() => window.history.back()}
            className="inline-flex items-center gap-1.5 text-sm text-zinc-500 hover:text-zinc-300 transition-colors px-4 py-2"
          >
            <ArrowLeft className="w-4 h-4" aria-hidden="true" />
            Go back
          </button>
        </div>
      </motion.div>
    </div>
  )
}
