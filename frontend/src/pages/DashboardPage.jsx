import { FolderOpen, Upload, Film, Cpu, TrendingUp, Clock } from 'lucide-react'
import { StatCard } from '@components/ui/Card'
import { useProjects } from '@hooks/useProjects'

const STATS = [
  { label: 'Total Projects',    icon: FolderOpen, key: 'projects',  color: 'brand',  value: '—' },
  { label: 'Videos Uploaded',   icon: Upload,     key: 'videos',    color: 'rose',   value: '—' },
  { label: 'Videos Rendered',   icon: Film,       key: 'renders',   color: 'green',  value: '—' },
  { label: 'AI Jobs Run',       icon: Cpu,        key: 'ai_jobs',   color: 'orange', value: '—' },
]

export default function DashboardPage() {
  const { data: projectsData } = useProjects()

  const greeting = () => {
    const h = new Date().getHours()
    if (h < 12) return 'Good morning'
    if (h < 17) return 'Good afternoon'
    return 'Good evening'
  }

  return (
    <div className="space-y-8 animate-fade-in">
      {/* ── Header ─────────────────────────────────────────── */}
      <div>
        <h1 className="font-display text-3xl font-bold text-white">
          {greeting()},{' '}
          <span className="gradient-text">there</span>{' '}
          👋
        </h1>
        <p className="text-gray-500 mt-1">
          Here's an overview of your wedding video projects.
        </p>
      </div>

      {/* ── Stats Grid ─────────────────────────────────────── */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          icon={FolderOpen}
          label="Total Projects"
          value={projectsData?.total ?? '—'}
          color="brand"
        />
        <StatCard
          icon={Upload}
          label="Videos Uploaded"
          value="—"
          color="rose"
        />
        <StatCard
          icon={Film}
          label="Videos Rendered"
          value="—"
          color="green"
        />
        <StatCard
          icon={Cpu}
          label="AI Jobs Run"
          value="—"
          color="orange"
        />
      </div>

      {/* ── Recent Projects ─────────────────────────────────── */}
      <div>
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-display text-lg font-semibold text-white flex items-center gap-2">
            <Clock className="w-5 h-5 text-brand-400" />
            Recent Projects
          </h2>
        </div>

        {projectsData?.items?.length ? (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {projectsData.items.slice(0, 6).map((project) => (
              <div
                key={project.id}
                className="glass-card p-5 hover:border-brand-500/30 hover:shadow-glow-brand/10 transition-all duration-200 cursor-pointer group"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex-1 min-w-0">
                    <h3 className="font-medium text-white truncate group-hover:text-brand-300 transition-colors">
                      {project.title}
                    </h3>
                    <p className="text-xs text-gray-500 mt-1">
                      {new Date(project.created_at).toLocaleDateString()}
                    </p>
                  </div>
                  <span className={`badge ${
                    project.status === 'completed' ? 'badge-success' :
                    project.status === 'processing' ? 'badge-info' :
                    project.status === 'failed' ? 'badge-error' : 'badge-warning'
                  }`}>
                    {project.status}
                  </span>
                </div>
              </div>
            ))}
          </div>
        ) : (
          /* Empty state */
          <div className="glass-card p-12 text-center">
            <div className="w-16 h-16 rounded-2xl bg-brand-500/10 border border-brand-500/20 flex items-center justify-center mx-auto mb-4">
              <TrendingUp className="w-8 h-8 text-brand-400" />
            </div>
            <h3 className="font-display text-lg font-semibold text-white mb-2">
              No projects yet
            </h3>
            <p className="text-gray-500 text-sm">
              Create your first wedding video project to get started.
            </p>
          </div>
        )}
      </div>
    </div>
  )
}
