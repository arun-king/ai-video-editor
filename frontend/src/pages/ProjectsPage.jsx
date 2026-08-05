import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Plus,
  Search,
  FolderOpen,
  MoreVertical,
  Upload,
  Copy,
  Trash2,
  Check,
} from 'lucide-react'
import { useProjects, useCreateProject, useDeleteProject } from '@hooks/useProjects'
import { useUploadStore } from '@store/uploadStore'
import Button from '@components/ui/Button'
import Spinner from '@components/ui/Spinner'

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
    <div className="space-y-6 animate-fade-in">
      {/* ── Header ─────────────────────────────────────────── */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-2xl font-bold text-white">Projects</h1>
          <p className="text-gray-500 text-sm mt-1">
            {data?.total ?? 0} project{data?.total !== 1 ? 's' : ''}
          </p>
        </div>
        <Button
          id="projects-create-btn"
          variant="brand"
          onClick={() => setShowCreate(true)}
        >
          <Plus className="w-4 h-4" />
          New Project
        </Button>
      </div>

      {/* ── Create Modal ─────────────────────────────────────── */}
      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm animate-fade-in">
          <div className="glass-card w-full max-w-md p-6 mx-4">
            <h2 className="font-display text-lg font-bold text-white mb-4">New Project</h2>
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
                <p className="text-sm text-red-400">
                  {createProject.error?.response?.data?.detail ||
                    createProject.error?.message ||
                    'Could not create project. Is the API running?'}
                </p>
              )}
              <div className="flex gap-3 justify-end">
                <Button type="button" variant="ghost" onClick={() => setShowCreate(false)}>Cancel</Button>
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
          </div>
        </div>
      )}

      {/* ── Delete confirm ───────────────────────────────────── */}
      {confirmDelete && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm animate-fade-in">
          <div className="glass-card w-full max-w-md p-6 mx-4 space-y-4">
            <h2 className="font-display text-lg font-bold text-white">Delete project?</h2>
            <p className="text-sm text-gray-400">
              <span className="text-white font-medium">{confirmDelete.title}</span> and its
              uploads will be removed. This cannot be undone.
            </p>
            {deleteProject.isError && (
              <p className="text-sm text-red-400">
                {deleteProject.error?.response?.data?.detail ||
                  deleteProject.error?.message ||
                  'Delete failed'}
              </p>
            )}
            <div className="flex gap-3 justify-end">
              <Button type="button" variant="ghost" onClick={() => setConfirmDelete(null)}>
                Cancel
              </Button>
              <Button
                type="button"
                variant="danger"
                isLoading={deleteProject.isPending}
                onClick={handleDelete}
              >
                <Trash2 className="w-4 h-4" />
                Delete
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* ── Search ───────────────────────────────────────────── */}
      <div className="relative max-w-md">
        <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-500 pointer-events-none" />
        <input
          id="projects-search"
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search projects…"
          className="input-field pl-10"
        />
      </div>

      {/* ── Content ──────────────────────────────────────────── */}
      {isLoading ? (
        <div className="flex justify-center py-20">
          <Spinner size="lg" />
        </div>
      ) : error ? (
        <div className="glass-card p-8 text-center text-red-400">
          Failed to load projects. Please try again.
        </div>
      ) : filtered.length === 0 ? (
        <div className="glass-card p-16 text-center">
          <FolderOpen className="w-12 h-12 text-gray-600 mx-auto mb-4" />
          <h3 className="font-display text-lg font-semibold text-white mb-2">
            {search ? 'No matches found' : 'No projects yet'}
          </h3>
          <p className="text-gray-500 text-sm">
            {search ? 'Try a different search term.' : 'Click "New Project" to get started.'}
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {filtered.map((project) => (
            <div
              key={project.id}
              className="glass-card p-5 hover:border-brand-500/30 transition-all duration-200 group relative"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex-1 min-w-0">
                  <h3 className="font-medium text-white truncate group-hover:text-brand-300 transition-colors">
                    {project.title}
                  </h3>
                  <p className="text-xs text-gray-500 mt-1">
                    {new Date(project.created_at).toLocaleDateString()}
                  </p>
                </div>
                <div className="flex items-center gap-2 flex-shrink-0">
                  <span className={`badge ${
                    project.status === 'completed' ? 'badge-success' :
                    project.status === 'processing' ? 'badge-info' :
                    project.status === 'failed'     ? 'badge-error' : 'badge-warning'
                  }`}>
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
          ))}
        </div>
      )}
    </div>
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
        onClick={(e) => {
          e.stopPropagation()
          onToggle()
        }}
        className="text-gray-600 hover:text-gray-300 transition-colors p-1 rounded-lg hover:bg-white/5"
      >
        <MoreVertical className="w-4 h-4" />
      </button>

      {open && (
        <div className="absolute right-0 top-full mt-1 z-40 w-48 rounded-xl border border-surface-border bg-surface-card shadow-card py-1 animate-fade-in">
          <MenuItem icon={Upload} label="Upload files" onClick={onUpload} />
          <MenuItem
            icon={copied ? Check : Copy}
            label={copied ? 'Copied!' : 'Copy project ID'}
            onClick={onCopyId}
          />
          <div className="my-1 border-t border-surface-border" />
          <MenuItem icon={Trash2} label="Delete" danger onClick={onDelete} />
        </div>
      )}
    </div>
  )
}

function MenuItem({ icon: Icon, label, onClick, danger = false }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`w-full flex items-center gap-2.5 px-3 py-2 text-sm text-left transition-colors ${
        danger
          ? 'text-red-400 hover:bg-red-500/10'
          : 'text-gray-300 hover:bg-white/5 hover:text-white'
      }`}
    >
      <Icon className="w-4 h-4 flex-shrink-0" />
      {label}
    </button>
  )
}
