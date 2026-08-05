import { CloudUpload, Info } from 'lucide-react'
import UploadManager from '@components/upload/UploadManager'
import { useUploadStore } from '@store/uploadStore'
import { useProjects } from '@hooks/useProjects'

export default function UploadsPage() {
  const projectId    = useUploadStore((s) => s.projectId)
  const setProjectId = useUploadStore((s) => s.setProjectId)
  const { data: projectsData } = useProjects()
  const projects = projectsData?.items ?? []

  return (
    <div className="space-y-6 animate-fade-in max-w-5xl">
      <div>
        <h1 className="font-display text-2xl font-bold text-white flex items-center gap-3">
          <CloudUpload className="w-7 h-7 text-brand-400" />
          Upload Files
        </h1>
        <p className="text-gray-500 text-sm mt-1">
          Drop your wedding video clips and a music track. Files upload in 5 MB chunks
          so you can pause, resume, and retry at any time.
        </p>
      </div>

      <div className="glass-card px-5 py-4 flex items-center gap-4">
        <Info className="w-4 h-4 text-brand-400 flex-shrink-0" />
        <div className="flex-1 flex flex-col sm:flex-row sm:items-center gap-3">
          <label htmlFor="upload-project-id" className="text-sm text-gray-400 whitespace-nowrap">
            Project
          </label>
          <select
            id="upload-project-id"
            value={projectId || ''}
            onChange={(e) => setProjectId(e.target.value || null)}
            className="input-field py-2 text-sm flex-1 max-w-md"
          >
            <option value="">Select a project…</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title}
              </option>
            ))}
          </select>
        </div>
        <p className="text-xs text-gray-600 hidden sm:block">
          Files are saved under this project
        </p>
      </div>

      {!projectId && (
        <p className="text-sm text-amber-400/90">
          Select a project before uploading so Timeline can find your files.
        </p>
      )}

      <UploadManager />
    </div>
  )
}
