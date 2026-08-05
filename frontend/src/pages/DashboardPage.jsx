import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  FolderOpen,
  Upload,
  Film,
  Cpu,
  Clock,
  Sparkles,
  Plus,
  HardDrive,
  Zap,
  Coins,
  ListOrdered,
  Download,
  ArrowRight,
  Clapperboard,
} from 'lucide-react'
import { StatCard, SkeletonCard } from '@components/ui/Card'
import Button from '@components/ui/Button'
import { useProjects } from '@hooks/useProjects'

const stagger = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.07 },
  },
}

const fadeUp = {
  hidden: { opacity: 0, y: 16 },
  show:   { opacity: 1, y: 0, transition: { duration: 0.35, ease: [0.4, 0, 0.2, 1] } },
}

const QUICK_ACTIONS = [
  {
    to:      '/projects',
    icon:    Plus,
    label:   'New Project',
    desc:    'Start a wedding edit',
    accent:  'from-primary-500/20 to-primary-500/5',
    iconCls: 'text-primary-400',
  },
  {
    to:      '/uploads',
    icon:    Upload,
    label:   'Import Media',
    desc:    'Upload clips & music',
    accent:  'from-accent-500/20 to-accent-500/5',
    iconCls: 'text-accent-400',
  },
  {
    to:      '/event',
    icon:    Sparkles,
    label:   'AI Auto Edit',
    desc:    'Run the AI pipeline',
    accent:  'from-primary-500/15 to-accent-500/10',
    iconCls: 'text-primary-300',
  },
  {
    to:      '/timeline',
    icon:    Clapperboard,
    label:   'Continue Project',
    desc:    'Open the timeline',
    accent:  'from-success/20 to-success/5',
    iconCls: 'text-success',
  },
]

const SYSTEM_WIDGETS = [
  { label: 'Storage Used',  value: '68%',  sub: '12.4 GB of 18 GB', icon: HardDrive,  pct: 68,  color: 'bg-primary-500'   },
  { label: 'GPU Usage',     value: '42%',  sub: 'Render ready',      icon: Zap,        pct: 42,  color: 'bg-accent-500'    },
  { label: 'Credits Left',  value: '850',  sub: 'Renews monthly',    icon: Coins,      pct: 85,  color: 'bg-success'       },
  { label: 'Processing',    value: '0',    sub: 'Jobs in queue',     icon: ListOrdered,pct: 0,   color: 'bg-zinc-600'      },
]

function greeting() {
  const h = new Date().getHours()
  if (h < 12) return 'Good morning'
  if (h < 17) return 'Good afternoon'
  return 'Good evening'
}

function statusBadge(status) {
  if (status === 'completed')  return 'badge-success'
  if (status === 'processing') return 'badge-info'
  if (status === 'failed')     return 'badge-error'
  return 'badge-warning'
}

export default function DashboardPage() {
  const { data: projectsData, isLoading } = useProjects()
  const recent = projectsData?.items?.slice(0, 6) ?? []

  return (
    <motion.div
      className="space-y-10"
      variants={stagger}
      initial="hidden"
      animate="show"
    >
      {/* ── Hero ───────────────────────────────────────────── */}
      <motion.section variants={fadeUp} className="relative overflow-hidden rounded-2xl glass-card p-8 lg:p-10">
        <div
          className="pointer-events-none absolute inset-0 bg-gradient-to-br from-primary-500/8 via-transparent to-accent-500/8"
          aria-hidden="true"
        />
        <div className="relative flex flex-col lg:flex-row lg:items-end lg:justify-between gap-6">
          <div className="max-w-xl">
            <p className="text-xs font-semibold uppercase tracking-widest text-primary-400 mb-3">
              AI Wedding Studio
            </p>
            <h1 className="text-3xl lg:text-4xl font-bold text-white tracking-tight text-balance">
              {greeting()},{' '}
              <span className="gradient-text">Creator</span>
            </h1>
            <p className="text-zinc-500 mt-3 text-base leading-relaxed">
              Your command center for wedding video projects — upload footage, run AI edits,
              and export cinematic reels.
            </p>
          </div>
          <div className="flex flex-wrap gap-3 flex-shrink-0">
            <Link to="/projects">
              <Button variant="brand" size="lg">
                <Plus className="w-4 h-4" aria-hidden="true" />
                New Project
              </Button>
            </Link>
            <Link to="/uploads">
              <Button variant="outline" size="lg">
                <Upload className="w-4 h-4" aria-hidden="true" />
                Import Media
              </Button>
            </Link>
          </div>
        </div>
      </motion.section>

      {/* ── Quick Actions ──────────────────────────────────── */}
      <motion.section variants={fadeUp}>
        <h2 className="text-sm font-semibold text-zinc-400 uppercase tracking-widest mb-4">
          Quick Actions
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          {QUICK_ACTIONS.map(({ to, icon: Icon, label, desc, accent, iconCls }) => (
            <Link key={to} to={to} className="group block">
              <div className={`
                glass-card p-5 h-full hover-lift
                hover:border-primary-500/20 transition-all duration-200
                bg-gradient-to-br ${accent}
              `}>
                <div className={`
                  w-10 h-10 rounded-xl bg-surface-elevated border border-white/[0.08]
                  flex items-center justify-center mb-4
                  group-hover:scale-105 transition-transform duration-200
                `}>
                  <Icon className={`w-5 h-5 ${iconCls}`} aria-hidden="true" />
                </div>
                <h3 className="font-semibold text-white group-hover:text-primary-300 transition-colors">
                  {label}
                </h3>
                <p className="text-sm text-zinc-500 mt-1">{desc}</p>
                <ArrowRight
                  className="w-4 h-4 text-zinc-600 mt-3 group-hover:text-primary-400 group-hover:translate-x-0.5 transition-all"
                  aria-hidden="true"
                />
              </div>
            </Link>
          ))}
        </div>
      </motion.section>

      {/* ── Stats ──────────────────────────────────────────── */}
      <motion.section variants={fadeUp}>
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          {isLoading ? (
            Array.from({ length: 4 }).map((_, i) => <SkeletonCard key={i} lines={1} />)
          ) : (
            <>
              <StatCard icon={FolderOpen} label="Total Projects"  value={projectsData?.total ?? '—'} color="brand"  />
              <StatCard icon={Upload}     label="Videos Uploaded" value="—"                          color="rose"   />
              <StatCard icon={Film}       label="Videos Rendered" value="—"                          color="green"  />
              <StatCard icon={Cpu}        label="AI Jobs Run"     value="—"                          color="orange" />
            </>
          )}
        </div>
      </motion.section>

      {/* ── Recent Projects + System ───────────────────────── */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        {/* Recent Projects */}
        <motion.section variants={fadeUp} className="xl:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-white flex items-center gap-2">
              <Clock className="w-5 h-5 text-primary-400" aria-hidden="true" />
              Recent Projects
            </h2>
            <Link
              to="/projects"
              className="text-sm text-zinc-500 hover:text-primary-400 transition-colors flex items-center gap-1"
            >
              View all
              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </Link>
          </div>

          {isLoading ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {Array.from({ length: 4 }).map((_, i) => <SkeletonCard key={i} />)}
            </div>
          ) : recent.length ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {recent.map((project, i) => (
                <motion.div
                  key={project.id}
                  initial={{ opacity: 0, y: 12 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.05, duration: 0.3 }}
                >
                  <Link to="/projects" className="block group">
                    <div className="glass-card p-0 overflow-hidden hover-lift hover:border-primary-500/20 transition-all duration-200">
                      {/* Thumbnail placeholder */}
                      <div className="h-28 bg-gradient-to-br from-surface-elevated to-surface-soft border-b border-white/[0.06] flex items-center justify-center">
                        <Film className="w-8 h-8 text-zinc-700 group-hover:text-primary-500/60 transition-colors" aria-hidden="true" />
                      </div>
                      <div className="p-4 flex items-start justify-between gap-3">
                        <div className="min-w-0 flex-1">
                          <h3 className="font-medium text-white truncate group-hover:text-primary-300 transition-colors">
                            {project.title}
                          </h3>
                          <p className="text-xs text-zinc-600 mt-1">
                            {new Date(project.created_at).toLocaleDateString(undefined, {
                              month: 'short', day: 'numeric', year: 'numeric',
                            })}
                          </p>
                        </div>
                        <span className={`badge flex-shrink-0 ${statusBadge(project.status)}`}>
                          {project.status}
                        </span>
                      </div>
                    </div>
                  </Link>
                </motion.div>
              ))}
            </div>
          ) : (
            <div className="glass-card p-12 text-center">
              <div className="w-16 h-16 rounded-2xl bg-primary-500/10 border border-primary-500/20 flex items-center justify-center mx-auto mb-5">
                <FolderOpen className="w-8 h-8 text-primary-400" aria-hidden="true" />
              </div>
              <h3 className="text-lg font-semibold text-white mb-2">No projects yet</h3>
              <p className="text-zinc-500 text-sm max-w-sm mx-auto mb-6">
                Create your first wedding video project to unlock AI editing, uploads, and timeline tools.
              </p>
              <Link to="/projects">
                <Button variant="brand">
                  <Plus className="w-4 h-4" aria-hidden="true" />
                  Create Project
                </Button>
              </Link>
            </div>
          )}
        </motion.section>

        {/* System widgets */}
        <motion.section variants={fadeUp} className="space-y-4">
          <h2 className="text-lg font-semibold text-white">System</h2>
          <div className="glass-card p-5 space-y-5">
            {SYSTEM_WIDGETS.map(({ label, value, sub, icon: Icon, pct, color }) => (
              <div key={label}>
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2.5">
                    <div className="w-8 h-8 rounded-lg bg-surface-elevated border border-white/[0.06] flex items-center justify-center">
                      <Icon className="w-4 h-4 text-zinc-400" aria-hidden="true" />
                    </div>
                    <div>
                      <p className="text-sm font-medium text-zinc-300">{label}</p>
                      <p className="text-[11px] text-zinc-600">{sub}</p>
                    </div>
                  </div>
                  <span className="text-sm font-semibold text-white tabular-nums">{value}</span>
                </div>
                <div className="h-1.5 rounded-full bg-surface-elevated overflow-hidden">
                  <motion.div
                    className={`h-full rounded-full ${color}`}
                    initial={{ width: 0 }}
                    animate={{ width: `${pct}%` }}
                    transition={{ duration: 0.8, ease: [0.4, 0, 0.2, 1], delay: 0.2 }}
                  />
                </div>
              </div>
            ))}
          </div>

          {/* Recent exports placeholder */}
          <div className="glass-card p-5">
            <div className="flex items-center gap-2 mb-4">
              <Download className="w-4 h-4 text-zinc-500" aria-hidden="true" />
              <h3 className="text-sm font-semibold text-zinc-300">Recent Exports</h3>
            </div>
            <div className="text-center py-6">
              <p className="text-sm text-zinc-600">No exports yet</p>
              <p className="text-xs text-zinc-700 mt-1">Completed renders appear here</p>
            </div>
          </div>
        </motion.section>
      </div>
    </motion.div>
  )
}
