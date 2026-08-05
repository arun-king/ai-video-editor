import { motion } from 'framer-motion'
import { Music2, Upload, AudioWaveform, Clock, Sparkles, ArrowRight } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import Button from '@components/ui/Button'

const fadeUp = {
  hidden: { opacity: 0, y: 14 },
  show:   { opacity: 1, y: 0, transition: { duration: 0.32, ease: [0.4, 0, 0.2, 1] } },
}

const FEATURES = [
  {
    icon: AudioWaveform,
    title: 'Beat Detection',
    desc: 'Automatically maps cuts to musical beats after upload.',
  },
  {
    icon: Clock,
    title: 'Timeline Sync',
    desc: 'Audio drives clip placement and pacing on the timeline.',
  },
  {
    icon: Sparkles,
    title: 'AI Auto Edit',
    desc: 'Run Event steps to generate a synced highlight reel.',
  },
]

export default function MusicPage() {
  const navigate = useNavigate()

  return (
    <motion.div
      className="space-y-8 max-w-3xl"
      initial="hidden"
      animate="show"
      variants={{ show: { transition: { staggerChildren: 0.07 } } }}
    >
      {/* ── Header ─────────────────────────────────────────── */}
      <motion.div variants={fadeUp}>
        <p className="text-xs font-semibold uppercase tracking-widest text-accent-400 mb-2">
          Soundtrack
        </p>
        <div className="flex items-start gap-4">
          <div className="w-12 h-12 rounded-2xl bg-accent-500/10 border border-accent-500/20 flex items-center justify-center flex-shrink-0">
            <Music2 className="w-6 h-6 text-accent-400" aria-hidden="true" />
          </div>
          <div>
            <h1 className="text-2xl lg:text-3xl font-bold text-white tracking-tight">Music</h1>
            <p className="text-zinc-500 text-sm mt-1.5 leading-relaxed">
              Upload wedding tracks for beat detection and timeline sync.
            </p>
          </div>
        </div>
      </motion.div>

      {/* ── Feature cards ──────────────────────────────────── */}
      <motion.div variants={fadeUp} className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        {FEATURES.map(({ icon: Icon, title, desc }) => (
          <div
            key={title}
            className="glass-card p-4 hover:border-accent-500/15 transition-colors duration-200"
          >
            <div className="w-9 h-9 rounded-xl bg-surface-elevated border border-white/[0.08] flex items-center justify-center mb-3">
              <Icon className="w-4 h-4 text-accent-400" aria-hidden="true" />
            </div>
            <h3 className="text-sm font-semibold text-zinc-200">{title}</h3>
            <p className="text-xs text-zinc-600 mt-1 leading-relaxed">{desc}</p>
          </div>
        ))}
      </motion.div>

      {/* ── CTA card ───────────────────────────────────────── */}
      <motion.div
        variants={fadeUp}
        className="glass-card p-8 lg:p-10 text-center relative overflow-hidden"
      >
        <div
          className="pointer-events-none absolute inset-0 bg-gradient-to-br from-accent-500/8 via-transparent to-primary-500/5"
          aria-hidden="true"
        />

        <motion.div
          animate={{ y: [0, -4, 0] }}
          transition={{ duration: 3, repeat: Infinity, ease: 'easeInOut' }}
          className="relative mx-auto w-16 h-16 rounded-2xl bg-gradient-primary flex items-center justify-center shadow-glow-accent mb-5"
        >
          <Music2 className="w-8 h-8 text-white" aria-hidden="true" />
        </motion.div>

        <h2 className="relative text-xl font-semibold text-white tracking-tight">
          Add music to a project
        </h2>
        <p className="relative text-zinc-500 text-sm max-w-md mx-auto mt-2 leading-relaxed">
          Use the Uploads page to attach audio to a project. Beat detection runs
          automatically after the upload completes.
        </p>

        <div className="relative flex flex-col sm:flex-row items-center justify-center gap-3 mt-6">
          <Button size="lg" onClick={() => navigate('/uploads')}>
            <Upload className="w-4 h-4" aria-hidden="true" />
            Go to Uploads
          </Button>
          <button
            type="button"
            onClick={() => navigate('/event')}
            className="inline-flex items-center gap-1.5 text-sm text-zinc-500 hover:text-accent-400 transition-colors"
          >
            Run AI Auto Edit
            <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
          </button>
        </div>

        <p className="relative text-[11px] text-zinc-700 mt-5 font-medium tracking-wide">
          Supported: MP3 · WAV · FLAC · OGG · AAC — one track per project
        </p>
      </motion.div>
    </motion.div>
  )
}
