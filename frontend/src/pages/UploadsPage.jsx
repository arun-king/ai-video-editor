import { motion } from 'framer-motion'
import { CloudUpload, Info, FolderOpen, AlertTriangle, Film, Music2 } from 'lucide-react'
import { clsx } from 'clsx'
import UploadManager from '@components/upload/UploadManager'
import { useUploadStore } from '@store/uploadStore'
import { useProjects } from '@hooks/useProjects'

const fadeUp = {
  hidden: { opacity: 0, y: 14 },
  show:   { opacity: 1, y: 0, transition: { duration: 0.32, ease: [0.4, 0, 0.2, 1] } },
}

const FORMATS = [
  { icon: Film,   label: 'Video', formats: 'MP4, MOV, AVI, MKV' },
  { icon: Music2, label: 'Audio', formats: 'MP3, WAV, AAC'       },
]

export default function UploadsPage() {
  const projectId    = useUploadStore((s) => s.projectId)
  const setProjectId = useUploadStore((s) => s.setProjectId)
  const { data: projectsData } = useProjects()
  const projects = projectsData?.items ?? []

  const selectedProject = projects.find((p) => p.id === projectId)

  return (
    <motion.div
      className="space-y-8 max-w-5xl"
      initial="hidden"
      animate="show"
      variants={{ show: { transition: { staggerChildren: 0.07 } } }}
    >
      {/* ── Header ─────────────────────────────────────────── */}
      <motion.div variants={fadeUp}>
        <p className="text-xs font-semibold uppercase tracking-widest text-primary-400 mb-2">
          Media Library
        </p>
        <div className="flex items-start gap-4">
          <div className="w-12 h-12 rounded-2xl bg-primary-500/10 border border-primary-500/20 flex items-center justify-center flex-shrink-0">
            <CloudUpload className="w-6 h-6 text-primary-400" aria-hidden="true" />
          </div>
          <div>
            <h1 className="text-2xl lg:text-3xl font-bold text-white tracking-tight">
              Upload Files
            </h1>
            <p className="text-zinc-500 text-sm mt-1.5 leading-relaxed max-w-xl">
              Drop your wedding video clips and a music track. Files upload in 5 MB chunks
              so you can pause, resume, and retry at any time.
            </p>
          </div>
        </div>
      </motion.div>

      {/* ── Supported formats ──────────────────────────────── */}
      <motion.div variants={fadeUp} className="flex flex-wrap gap-3">
        {FORMATS.map(({ icon: Icon, label, formats }) => (
          <div
            key={label}
            className="flex items-center gap-2.5 px-4 py-2.5 rounded-2xl bg-surface-soft border border-white/[0.06]"
          >
            <Icon className="w-4 h-4 text-zinc-500" aria-hidden="true" />
            <span className="text-sm font-medium text-zinc-400">{label}</span>
            <span className="text-xs text-zinc-600">{formats}</span>
          </div>
        ))}
      </motion.div>

      {/* ── Project selector ───────────────────────────────── */}
      <motion.div variants={fadeUp} className="glass-card p-5">
        <div className="flex items-start gap-4">
          <div className="w-9 h-9 rounded-xl bg-surface-elevated border border-white/[0.08] flex items-center justify-center flex-shrink-0 mt-0.5">
            <FolderOpen className="w-4 h-4 text-primary-400" aria-hidden="true" />
          </div>
          <div className="flex-1 min-w-0 space-y-3">
            <div>
              <p className="text-sm font-medium text-zinc-200">Target project</p>
              <p className="text-xs text-zinc-600 mt-0.5">
                Files are saved under this project for Timeline access
              </p>
            </div>
            <div className="flex flex-col sm:flex-row sm:items-center gap-3">
              <label htmlFor="upload-project-id" className="sr-only">
                Select project
              </label>
              <select
                id="upload-project-id"
                value={projectId || ''}
                onChange={(e) => setProjectId(e.target.value || null)}
                className={clsx(
                  'input-field py-2.5 text-sm flex-1 max-w-md',
                  !projectId && 'border-warning/30',
                )}
              >
                <option value="">Select a project…</option>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title}
                  </option>
                ))}
              </select>
              {selectedProject && (
                <span className="badge badge-info flex-shrink-0">
                  {selectedProject.status}
                </span>
              )}
            </div>
          </div>
          <Info className="w-4 h-4 text-zinc-600 flex-shrink-0 hidden lg:block mt-1" aria-hidden="true" />
        </div>
      </motion.div>

      {/* ── Warning banner ─────────────────────────────────── */}
      {!projectId && (
        <motion.div
          variants={fadeUp}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          className={clsx(
            'flex items-start gap-3 px-4 py-3.5 rounded-2xl',
            'bg-warning-muted border border-warning/25',
          )}
          role="status"
        >
          <AlertTriangle className="w-4 h-4 text-warning flex-shrink-0 mt-0.5" aria-hidden="true" />
          <p className="text-sm text-warning/90">
            Select a project before uploading so Timeline can find your files.
          </p>
        </motion.div>
      )}

      {/* ── Upload manager (unchanged logic) ─────────────────── */}
      <motion.div variants={fadeUp}>
        <UploadManager />
      </motion.div>
    </motion.div>
  )
}
