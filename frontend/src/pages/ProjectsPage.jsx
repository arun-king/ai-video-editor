import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Plus,
  Search,
  FolderOpen,
  MoreVertical,
  Upload,
  Copy,
  Trash2,
  Check,
  Film,
  AlertCircle,
} from 'lucide-react'
import { useProjects, useCreateProject, useDeleteProject } from '@hooks/useProjects'
import { useUploadStore } from '@store/uploadStore'
import Button from '@components/ui/Button'
import { SkeletonCard } from '@components/ui/Card'

const fadeUp = {
  hidden: { opacity: 0, y: 14 },
  show:   { opacity: 1, y: 0, transition: { duration: 0.32, ease: [0.4, 0, 0.2, 1] } },
}

function statusBadge(status) {
  if (status === 'completed')  return 'badge-success'
  if (status === 'processing') return 'badge-info'
  if (status === 'failed')     return 'badge-error'
  return 'badge-warning'
}

export default function ProjectsPage() {
  const navigate = useNavigate()
  const setProjectId = useUploadStore((s) => s.setProjectId)

  const [search, setSearch] = useState('')
  const [showCreate, setShowCreate] = useState(false)
  const [newTitle, setNewTitle] = useState('')
  const [menuOpenId, setMenuOpenId] = useState(null)
  const [copiedId, setCopiedId] = useState(null)
  const [confirmDelete, setConfirmDelete] = useState(null)

  const { data, isLoading, error } = useProjects()
  const createProject = useCreateProject()
  const deleteProject = useDeleteProject()

  const filtered = data?.items?.filter((p) =>
    p.title.toLowerCase().includes(search.toLowerCase())
  ) ?? []

  const handleCreate = async (e) => {
    e.preventDefault()
    if (!newTitle.trim()) return
    try {
      await createProject.mutateAsync({ title: newTitle.trim() })
      setNewTitle('')
      setShowCreate(false)
    } catch (err) {
      console.error(err)
    }
  }

  const handleUpload = (project) => {
    setMenuOpenId(null)
    setProjectId(project.id)
    navigate('/uploads')
  }

  const handleCopyId = async (project) => {
    try {
      await navigator.clipboard.writeText(project.id)
      setCopiedId(project.id)
      setTimeout(() => setCopiedId(null), 1500)
    } catch {
      // ignore clipboard errors
    }
  }

  const handleDelete = async () => {
    if (!confirmDelete) return
    try {
      await deleteProject.mutateAsync(confirmDelete.id)
      setConfirmDelete(null)
      setMenuOpenId(null)
    } catch (err) {
      console.error(err)
    }
  }

  return (
    <motion.div
      className="space-y-8"
      initial="hidden"
      animate="show"
      variants={{ show: { transition: { staggerChildren: 0.06 } } }}
    >
      {/* ── Header ─────────────────────────────────────────── */}
      <motion.div variants={fadeUp} className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-primary-400 mb-2">
            Library
          </p>
          <h1 className="text-2xl lg:text-3xl font-bold text-white tracking-tight">Projects</h1>
          <p className="text-zinc-500 text-sm mt-1">
            {data?.total ?? 0} project{data?.total !== 1 ? 's' : ''} in your workspace
          </p>
        </div>
        <Button
          id="projects-create-btn"
          variant="brand"
          size="lg"
          onClick={() => setShowCreate(true)}
        >
          <Plus className="w-4 h-4" aria-hidden="true" />
          New Project
        </Button>
      </motion.div>

      {/* ── Create Modal ─────────────────────────────────────── */}
      <AnimatePresence>
        {showCreate && (
          <motion.div
            className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setShowCreate(false)}
          >
            <motion.div
              className="glass-card w-full max-w-md p-6"
              initial={{ opacity: 0, scale: 0.95, y: 12 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95, y: 12 }}
              transition={{ duration: 0.25, ease: [0.4, 0, 0.2, 1] }}
              onClick={(e) => e.stopPropagation()}
              role="dialog"
              aria-labelledby="create-project-title"
            >
              <h2 id="create-project-title" className="text-lg font-bold text-white mb-1">
                New Project
              </h2>
              <p className="text-sm text-zinc-500 mb-5">Give your wedding edit a memorable name.</p>
              <form onSubmit={handleCreate} className="space-y-4">
                <input
                  id="new-project-title"
                  type="text"
                  autoFocus
                  required
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="Wedding project name…"
                  className="input-field"
                />
                {createProject.isError && (
                  <p className="text-sm text-danger flex items-start gap-2">
                    <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" aria-hidden="true" />
                    {createProject.error?.response?.data?.detail ||
                      createProject.error?.message ||
                      'Could not create project. Is the API running?'}
                  </p>
                )}
                <div className="flex gap-3 justify-end pt-1">
                  <Button type="button" variant="ghost" onClick={() => setShowCreate(false)}>
                    Cancel
                  </Button>
                  <Button
                    id="create-project-submit"
                    type="submit"
                    variant="brand"
                    isLoading={createProject.isPending}
                  >
                    Create
                  </Button>
                </div>
              </form>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── Delete confirm ───────────────────────────────────── */}
      <AnimatePresence>
        {confirmDelete && (
          <motion.div
            className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setConfirmDelete(null)}
          >
            <motion.div
              className="glass-card w-full max-w-md p-6 space-y-4"
              initial={{ opacity: 0, scale: 0.95, y: 12 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95, y: 12 }}
              transition={{ duration: 0.25 }}
              onClick={(e) => e.stopPropagation()}
              role="alertdialog"
              aria-labelledby="delete-project-title"
            >
              <div className="w-12 h-12 rounded-2xl bg-danger-muted border border-danger/30 flex items-center justify-center">
                <Trash2 className="w-5 h-5 text-danger" aria-hidden="true" />
              </div>
              <div>
                <h2 id="delete-project-title" className="text-lg font-bold text-white">
                  Delete project?
                </h2>
                <p className="text-sm text-zinc-500 mt-2 leading-relaxed">
                  <span className="text-zinc-200 font-medium">{confirmDelete.title}</span> and its
                  uploads will be removed. This cannot be undone.
                </p>
              </div>
              {deleteProject.isError && (
                <p className="text-sm text-danger flex items-start gap-2">
                  <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" aria-hidden="true" />
                  {deleteProject.error?.response?.data?.detail ||
                    deleteProject.error?.message ||
                    'Delete failed'}
                </p>
              )}
              <div className="flex gap-3 justify-end pt-1">
                <Button type="button" variant="ghost" onClick={() => setConfirmDelete(null)}>
                  Cancel
                </Button>
                <Button
                  type="button"
                  variant="danger"
                  isLoading={deleteProject.isPending}
                  onClick={handleDelete}
                >
                  <Trash2 className="w-4 h-4" aria-hidden="true" />
                  Delete
                </Button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── Search ───────────────────────────────────────────── */}
      <motion.div variants={fadeUp} className="relative max-w-lg">
        <Search
          className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-zinc-600 pointer-events-none"
          aria-hidden="true"
        />
        <input
          id="projects-search"
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search projects…"
          className="input-field pl-10"
          aria-label="Search projects"
        />
      </motion.div>

      {/* ── Content ──────────────────────────────────────────── */}
      <motion.div variants={fadeUp}>
        {isLoading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {Array.from({ length: 6 }).map((_, i) => (
              <SkeletonCard key={i} lines={2} />
            ))}
          </div>
        ) : error ? (
          <div className="glass-card p-10 text-center max-w-lg mx-auto">
            <div className="w-14 h-14 rounded-2xl bg-danger-muted border border-danger/30 flex items-center justify-center mx-auto mb-4">
              <AlertCircle className="w-7 h-7 text-danger" aria-hidden="true" />
            </div>
            <h3 className="text-lg font-semibold text-white mb-2">Failed to load projects</h3>
            <p className="text-sm text-zinc-500">Please check your connection and try again.</p>
          </div>
        ) : filtered.length === 0 ? (
          <div className="glass-card p-16 text-center">
            <div className="w-16 h-16 rounded-2xl bg-surface-elevated border border-white/[0.08] flex items-center justify-center mx-auto mb-5">
              <FolderOpen className="w-8 h-8 text-zinc-600" aria-hidden="true" />
            </div>
            <h3 className="text-lg font-semibold text-white mb-2">
              {search ? 'No matches found' : 'No projects yet'}
            </h3>
            <p className="text-zinc-500 text-sm mb-6">
              {search ? 'Try a different search term.' : 'Create your first project to get started.'}
            </p>
            {!search && (
              <Button variant="brand" onClick={() => setShowCreate(true)}>
                <Plus className="w-4 h-4" aria-hidden="true" />
                New Project
              </Button>
            )}
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            <AnimatePresence mode="popLayout">
              {filtered.map((project, i) => (
                <motion.div
                  key={project.id}
                  layout
                  initial={{ opacity: 0, y: 16 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, scale: 0.96 }}
                  transition={{ duration: 0.28, delay: i * 0.03 }}
                  className="glass-card p-0 overflow-hidden hover-lift hover:border-primary-500/20 transition-all duration-200 group relative"
                >
                  {/* Thumbnail strip */}
                  <div className="h-24 bg-gradient-to-br from-surface-elevated to-surface-soft border-b border-white/[0.06] flex items-center justify-center">
                    <Film className="w-7 h-7 text-zinc-700 group-hover:text-primary-500/50 transition-colors" aria-hidden="true" />
                  </div>

                  <div className="p-5">
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex-1 min-w-0">
                        <h3 className="font-medium text-white truncate group-hover:text-primary-300 transition-colors">
                          {project.title}
                        </h3>
                        <p className="text-xs text-zinc-600 mt-1">
                          {new Date(project.created_at).toLocaleDateString(undefined, {
                            month: 'short', day: 'numeric', year: 'numeric',
                          })}
                        </p>
                      </div>
                      <div className="flex items-center gap-2 flex-shrink-0">
                        <span className={`badge ${statusBadge(project.status)}`}>
                          {project.status}
                        </span>
                        <ProjectMenu
                          project={project}
                          open={menuOpenId === project.id}
                          onToggle={() =>
                            setMenuOpenId((id) => (id === project.id ? null : project.id))
                          }
                          onClose={() => setMenuOpenId(null)}
                          onUpload={() => handleUpload(project)}
                          onCopyId={() => handleCopyId(project)}
                          onDelete={() => {
                            setMenuOpenId(null)
                            setConfirmDelete(project)
                          }}
                          copied={copiedId === project.id}
                        />
                      </div>
                    </div>
                  </div>
                </motion.div>
              ))}
            </AnimatePresence>
          </div>
        )}
      </motion.div>
    </motion.div>
  )
}

function ProjectMenu({
  project,
  open,
  onToggle,
  onClose,
  onUpload,
  onCopyId,
  onDelete,
  copied,
}) {
  const ref = useRef(null)

  useEffect(() => {
    if (!open) return
    const onDoc = (e) => {
      if (ref.current && !ref.current.contains(e.target)) onClose()
    }
    const onKey = (e) => {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('mousedown', onDoc)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDoc)
      document.removeEventListener('keydown', onKey)
    }
  }, [open, onClose])

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        aria-label={`Actions for ${project.title}`}
        aria-expanded={open}
        aria-haspopup="menu"
        onClick={(e) => {
          e.stopPropagation()
          onToggle()
        }}
        className="text-zinc-600 hover:text-zinc-300 transition-colors p-1.5 rounded-lg hover:bg-white/[0.06] active:scale-95"
      >
        <MoreVertical className="w-4 h-4" aria-hidden="true" />
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: -4 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: -4 }}
            transition={{ duration: 0.15 }}
            className="absolute right-0 top-full mt-1.5 z-40 w-52 rounded-2xl border border-white/[0.1] bg-surface-card/95 backdrop-blur-glass shadow-elevated py-1.5"
            role="menu"
          >
            <MenuItem icon={Upload} label="Upload files" onClick={onUpload} />
            <MenuItem
              icon={copied ? Check : Copy}
              label={copied ? 'Copied!' : 'Copy project ID'}
              onClick={onCopyId}
            />
            <div className="my-1.5 mx-2 border-t border-white/[0.06]" />
            <MenuItem icon={Trash2} label="Delete" danger onClick={onDelete} />
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

function MenuItem({ icon: Icon, label, onClick, danger = false }) {
  return (
    <button
      type="button"
      role="menuitem"
      onClick={onClick}
      className={`w-full flex items-center gap-2.5 px-3.5 py-2.5 text-sm text-left transition-colors rounded-xl mx-auto max-w-[calc(100%-8px)] ${
        danger
          ? 'text-danger hover:bg-danger-muted'
          : 'text-zinc-400 hover:bg-white/[0.05] hover:text-zinc-100'
      }`}
    >
      <Icon className="w-4 h-4 flex-shrink-0" aria-hidden="true" />
      {label}
    </button>
  )
}
