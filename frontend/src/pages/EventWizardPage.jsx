import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ArrowRight,
  Check,
  Film,
  Loader2,
  Lock,
  Music2,
  Plus,
  RefreshCw,
  Sparkles,
  Upload,
  X,
} from 'lucide-react'
import { useProjects, useCreateProject } from '@hooks/useProjects'
import { useUploadStore } from '@store/uploadStore'
import { useEventWizardStore } from '@store/eventWizardStore'
import eventStepsService from '@services/eventStepsService'
import stylesService, { FALLBACK_STYLES } from '@services/stylesService'
import Button from '@components/ui/Button'
import DarkSelect from '@components/ui/DarkSelect'
import Spinner from '@components/ui/Spinner'

const formatApiError = (err) => {
  const detail = err?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((d) => d.msg || JSON.stringify(d)).join('; ')
  }
  if (detail && typeof detail === 'object') return JSON.stringify(detail)
  if (err?.code === 'ECONNABORTED') return 'Request timed out — try again (stitching can take a few minutes)'
  if (err?.message === 'Network Error') return 'Cannot reach API — is the backend running on port 8001?'
  return err?.message || 'Request failed'
}

const STATUS_LABEL = {
  locked: 'Locked',
  ready: 'Ready',
  generating: 'Generating…',
  preview: 'Preview',
  approved: 'Approved',
}


export default function EventWizardPage() {
  const navigate = useNavigate()
  const { data: projectsData, isLoading: projectsLoading } = useProjects()
  const createProject = useCreateProject()
  const setUploadProjectId = useUploadStore((s) => s.setProjectId)
  const workspaceRef = useRef(null)

  const projectId = useEventWizardStore((s) => s.projectId)
  const session = useEventWizardStore((s) => s.session)
  const styleId = useEventWizardStore((s) => s.styleId)
  const busy = useEventWizardStore((s) => s.busy)
  const message = useEventWizardStore((s) => s.message)
  const error = useEventWizardStore((s) => s.error)
  const uploadProgress = useEventWizardStore((s) => s.uploadProgress)
  const setProjectId = useEventWizardStore((s) => s.setProjectId)
  const setEventType = useEventWizardStore((s) => s.setEventType)
  const setStyleId = useEventWizardStore((s) => s.setStyleId)
  const setSession = useEventWizardStore((s) => s.setSession)
  const setBusy = useEventWizardStore((s) => s.setBusy)
  const setMessage = useEventWizardStore((s) => s.setMessage)
  const setError = useEventWizardStore((s) => s.setError)
  const setUploadProgress = useEventWizardStore((s) => s.setUploadProgress)

  const [catalog, setCatalog] = useState([])
  const [styles, setStyles] = useState(FALLBACK_STYLES)
  /** Clips uploaded one-by-one, waiting to bind with the song */
  const [uploadedClips, setUploadedClips] = useState([]) // [{ id, name }]
  const [clipsEdited, setClipsEdited] = useState(false)
  const [musicFile, setMusicFile] = useState(null)
  const [clipUploading, setClipUploading] = useState(false)
  const [newTitle, setNewTitle] = useState('')
  const videoInputRef = useRef(null)

  const projects = projectsData?.items || []
  const selectedStyle = styles.find((s) => s.id === styleId) || styles[0]

  useEffect(() => {
    eventStepsService.getCatalog().then((d) => setCatalog(d.events || [])).catch(() => {})
    stylesService.list().then(setStyles).catch(() => {})
  }, [])

  useEffect(() => {
    if (!projectId) return
    eventStepsService
      .getSession(projectId)
      .then((s) => {
        setSession(s)
        setEventType(s.event_type)
        if (s.style_id) setStyleId(s.style_id)
      })
      .catch(() => {
        /* no session yet */
      })
  }, [projectId, setSession, setEventType, setStyleId])

  const current = useMemo(() => {
    if (!session?.steps?.length) return null
    const idx = Number(session.current_step_index ?? 0)
    const byIndex = session.steps[idx]
    if (byIndex && byIndex.status !== 'locked' && byIndex.status !== 'approved') {
      return byIndex
    }
    return (
      session.steps.find((s) => ['ready', 'generating', 'preview'].includes(s.status)) ||
      byIndex ||
      null
    )
  }, [session])

  useEffect(() => {
    if (current && workspaceRef.current) {
      workspaceRef.current.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    }
  }, [current?.id, current?.status])

  useEffect(() => {
    // New step → clear local one-by-one upload queue
    setUploadedClips([])
    setClipsEdited(false)
    setMusicFile(null)
    setClipUploading(false)
    if (videoInputRef.current) videoInputRef.current.value = ''
  }, [current?.id])

  const allApproved = Boolean(session?.steps?.length) && session.steps.every((s) => s.status === 'approved')
  const boundVideos = current?.videos?.length
    ? current.videos
    : current?.video_id
      ? [{ id: current.video_id, name: 'Linked clip', path: current.video_path }]
      : []
  const clipQueue = clipsEdited
    ? uploadedClips
    : boundVideos.map((v) => ({ id: v.id, name: v.name || 'Linked clip' }))
  const mediaBound = Boolean(boundVideos.length && current?.music_id)

  const startEvent = async (typeId) => {
    setError('')
    let pid = projectId
    if (!pid) {
      if (!projects.length) {
        setError('Create a project first')
        return
      }
      pid = projects[0].id
      setProjectId(pid)
      setUploadProjectId(pid)
    }
    if (!styleId) {
      setError('Pick an editing style first')
      return
    }
    setBusy(true)
    setMessage('Starting guided steps…')
    try {
      const s = await eventStepsService.startSession(pid, typeId, styleId)
      setEventType(typeId)
      setSession(s)
      if (s.style_id) setStyleId(s.style_id)
      setMessage(
        `Started ${s.event_label} (${selectedStyle?.name || styleId}) — upload clips + song for step 1`,
      )
    } catch (err) {
      setError(formatApiError(err))
    } finally {
      setBusy(false)
    }
  }

  const handleCreateProject = async (e) => {
    e.preventDefault()
    if (!newTitle.trim()) return
    try {
      const p = await createProject.mutateAsync({ title: newTitle.trim() })
      setProjectId(p.id)
      setUploadProjectId(p.id)
      setSession(null)
      setEventType(null)
      setNewTitle('')
      setMessage(`Project “${p.title}” ready — pick an event type`)
    } catch (err) {
      setError(err.response?.data?.detail || err.message)
    }
  }

  const uploadAndBind = async () => {
    if (!projectId || !current) return
    if (!clipQueue.length || !musicFile) {
      setError('Add at least one video clip (one by one), then choose a song')
      return
    }
    if (current.status === 'locked') {
      setError('Approve the previous step before uploading here')
      return
    }
    setBusy(true)
    setError('')
    setUploadProgress({ video: 100, music: 0 })
    try {
      setMessage('Uploading song…')
      const m = await eventStepsService.uploadMusic(projectId, musicFile, (p) =>
        setUploadProgress({ ...useEventWizardStore.getState().uploadProgress, music: p }),
      )
      setMessage('Linking clips + song to this step…')
      const s = await eventStepsService.bindMedia(projectId, current.id, {
        videoIds: clipQueue.map((c) => c.id),
        musicId: m.music_id,
        styleId: styleId || session?.style_id,
      })
      setSession(s)
      setMessage(
        `${clipQueue.length} clip${clipQueue.length === 1 ? '' : 's'} linked — click Generate preview`,
      )
      setUploadedClips([])
      setClipsEdited(false)
      setMusicFile(null)
    } catch (err) {
      setError(formatApiError(err))
    } finally {
      setBusy(false)
    }
  }

  const addClipOneByOne = async (file) => {
    if (!projectId || !current || !file) return
    if (current.status === 'locked') {
      setError('Approve the previous step before uploading here')
      return
    }
    setClipUploading(true)
    setError('')
    setBusy(true)
    try {
      const nextIndex = clipQueue.length + 1
      setMessage(`Uploading clip ${nextIndex}…`)
      setUploadProgress({ ...useEventWizardStore.getState().uploadProgress, video: 0 })
      const v = await eventStepsService.uploadVideo(projectId, file, (p) =>
        setUploadProgress({ ...useEventWizardStore.getState().uploadProgress, video: p }),
      )
      const entry = { id: v.video_id, name: file.name }
      setUploadedClips((prev) => {
        const base = clipsEdited
          ? prev
          : boundVideos.map((b) => ({ id: b.id, name: b.name || 'Linked clip' }))
        if (base.some((c) => c.id === entry.id)) return base
        return [...base, entry]
      })
      setClipsEdited(true)
      setMessage(`Clip “${file.name}” added — add another, or choose a song and bind`)
    } catch (err) {
      setError(formatApiError(err))
    } finally {
      setClipUploading(false)
      setBusy(false)
      if (videoInputRef.current) videoInputRef.current.value = ''
    }
  }

  const removeClip = (id) => {
    setUploadedClips((prev) => {
      const base = clipsEdited
        ? prev
        : boundVideos.map((b) => ({ id: b.id, name: b.name || 'Linked clip' }))
      return base.filter((c) => c.id !== id)
    })
    setClipsEdited(true)
  }

  const generate = async () => {
    if (!projectId || !current) {
      setError('Select a project and unlock a step first')
      return
    }
    setBusy(true)
    setError('')
    setMessage('Generating preview — beats, scenes, and edit (1–5 min)…')
    // Optimistic UI so the button doesn't look dead while the API works
    setSession({
      ...session,
      steps: session.steps.map((s) =>
        s.id === current.id ? { ...s, status: 'generating', error: null } : s,
      ),
    })
    try {
      const result = await eventStepsService.generateStep(projectId, current.id, {
        styleId: styleId || session?.style_id,
      })
      setSession(result.session)
      setMessage(
        result.seed != null
          ? `Preview ready (edit #${result.seed}) — Regenerate for a different cut`
          : 'Preview ready — regenerate or approve to unlock the next step',
      )
    } catch (err) {
      // Backend may have finished after a proxy timeout — refresh session
      try {
        const fresh = await eventStepsService.getSession(projectId)
        setSession(fresh)
        const step = fresh.steps?.find((s) => s.id === current.id)
        if (step?.status === 'preview') {
          setError('')
          setMessage('Preview ready — regenerate or approve to unlock the next step')
          return
        }
      } catch {
        /* ignore refresh failure */
      }
      setError(formatApiError(err))
      setMessage('')
    } finally {
      setBusy(false)
    }
  }

  const approve = async () => {
    if (!projectId || !current) return
    setBusy(true)
    setError('')
    try {
      const s = await eventStepsService.approveStep(projectId, current.id)
      setSession(s)
      setUploadedClips([])
      setClipsEdited(false)
      setMusicFile(null)
      const next = s.steps?.[s.current_step_index]
      if (next && next.status === 'ready') {
        setMessage(`Approved. Next: ${next.title}`)
      } else {
        setMessage('All steps approved — build the final reel')
      }
    } catch (err) {
      setError(formatApiError(err))
    } finally {
      setBusy(false)
    }
  }

  const buildFinal = async () => {
    if (!projectId) {
      setError('Select a project first')
      return
    }
    setBusy(true)
    setError('')
    setMessage('Stitching all steps into one reel…')
    try {
      const result = await eventStepsService.buildFinal(projectId)
      const nextSession =
        result.session || (await eventStepsService.getSession(projectId))
      // Ensure the player URL is present even if session payload is stale
      if (result.output_url && nextSession && !nextSession.final_output_url) {
        nextSession.final_output_url = result.output_url
        nextSession.final_status = result.status || 'ready'
      }
      setSession(nextSession)
      setMessage(result.output_url ? 'Final reel ready — play below' : 'Final reel ready')
    } catch (err) {
      console.error('Build final reel failed', err)
      setError(formatApiError(err))
      setMessage('')
    } finally {
      setBusy(false)
    }
  }

  if (projectsLoading) {
    return (
      <div className="flex justify-center py-20">
        <Spinner />
      </div>
    )
  }

  return (
    <div className="space-y-6 animate-fade-in max-w-5xl pb-16">
      <div>
        <h1 className="font-display text-2xl font-bold text-white">Guided event editor</h1>
        <p className="text-sm text-gray-400 mt-1">
          One video + one song per step. Approve to unlock the next. Build a final reel at the end.
        </p>
      </div>

      <section className="rounded-xl border border-surface-border bg-surface-card p-4 space-y-3">
        <p className="text-xs uppercase tracking-widest text-gray-500 font-semibold">Project</p>
        <div className="flex flex-col sm:flex-row flex-wrap gap-3 items-stretch sm:items-center">
          <DarkSelect
            value={projectId || ''}
            placeholder="Select project…"
            options={projects.map((p) => ({ value: p.id, label: p.title }))}
            onChange={(id) => {
              const next = id || null
              setProjectId(next)
              setUploadProjectId(next)
              setSession(null)
              setEventType(null)
              setMessage('')
              setError('')
            }}
          />
          <form onSubmit={handleCreateProject} className="flex gap-2 flex-1 min-w-[200px]">
            <input
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="New project title"
              className="flex-1 bg-surface-elevated border border-surface-border rounded-lg px-3 py-2.5 text-sm text-white"
            />
            <Button type="submit" variant="outline" size="sm" isLoading={createProject.isPending}>
              Create
            </Button>
          </form>
        </div>
        {projectId && (
          <p className="text-xs text-gray-500">
            Active project: {projects.find((p) => p.id === projectId)?.title || projectId}
          </p>
        )}
      </section>

      {!session && (
        <>
          <section className="space-y-3">
            <p className="text-xs uppercase tracking-widest text-gray-500 font-semibold">Editing style</p>
            <p className="text-sm text-gray-400">
              Choose how cuts, motion, and color grading should feel.
            </p>
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {(styles.length ? styles : []).map((st) => {
                const active = styleId === st.id
                return (
                  <button
                    key={st.id}
                    type="button"
                    disabled={busy || !projectId}
                    onClick={() => setStyleId(st.id)}
                    className={`text-left rounded-xl border p-4 transition-colors disabled:opacity-40 ${
                      active
                        ? 'border-brand-500 bg-brand-500/10'
                        : 'border-surface-border bg-surface-card hover:border-brand-500/40'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <p className="font-display font-semibold text-white">{st.name}</p>
                      {active && <Check className="w-4 h-4 text-brand-400 shrink-0" />}
                    </div>
                    <p className="text-xs text-gray-400 mt-1">{st.description}</p>
                    {!!st.tags?.length && (
                      <p className="text-[11px] text-brand-400/80 mt-3 truncate">
                        {st.tags.slice(0, 3).join(' · ')}
                      </p>
                    )}
                  </button>
                )
              })}
            </div>
            {!projectId && (
              <p className="text-sm text-amber-400">Select or create a project first.</p>
            )}
          </section>

          <section className="space-y-3">
            <p className="text-xs uppercase tracking-widest text-gray-500 font-semibold">Event type</p>
            <div className="grid sm:grid-cols-3 gap-3">
              {catalog.map((ev) => (
                <button
                  key={ev.id}
                  type="button"
                  disabled={busy || !projectId || !styleId}
                  onClick={() => startEvent(ev.id)}
                  className="text-left rounded-xl border border-surface-border bg-surface-card p-4 hover:border-brand-500/50 transition-colors disabled:opacity-40"
                >
                  <p className="font-display font-semibold text-white">{ev.label}</p>
                  <p className="text-xs text-gray-400 mt-1">{ev.description}</p>
                  <p className="text-[11px] text-brand-400 mt-3">{ev.step_count} steps</p>
                </button>
              ))}
            </div>
            {projectId && !catalog.length && (
              <p className="text-sm text-amber-400">Could not load event types — is the API running?</p>
            )}
          </section>
        </>
      )}

      {session && (
        <>
          <div className="flex items-center justify-between gap-3 flex-wrap">
            <div>
              <p className="text-lg font-semibold text-white">{session.event_label}</p>
              <p className="text-xs text-gray-500">
                Step {(session.current_step_index ?? 0) + 1} of {session.steps.length}
                {' · '}
                Style: {styles.find((s) => s.id === (session.style_id || styleId))?.name || session.style_id || styleId}
              </p>
            </div>
            <div className="flex items-center gap-2 flex-wrap">
              <DarkSelect
                className="min-w-[180px] flex-none"
                value={styleId || session.style_id || ''}
                placeholder="Editing style…"
                options={styles.map((s) => ({ value: s.id, label: s.name }))}
                onChange={(id) => {
                  if (id) setStyleId(id)
                }}
              />
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  if (!confirm('Reset and pick another event type? Progress for this project will be cleared.')) return
                  setSession(null)
                  setEventType(null)
                  setUploadedClips([])
                  setClipsEdited(false)
                  setMusicFile(null)
                  setMessage('')
                }}
              >
                Change event
              </Button>
            </div>
          </div>
          <p className="text-xs text-gray-500 -mt-2">
            Style applies on the next Generate / Regenerate for this step.
          </p>

          {/* Workspace first — this is the interactive part */}
          {current && current.status !== 'approved' && (
            <section
              ref={workspaceRef}
              className="rounded-xl border-2 border-brand-500/50 bg-brand-500/5 p-5 space-y-4 shadow-[0_0_0_1px_rgba(139,92,246,0.15)]"
            >
              <div className="flex items-start justify-between gap-3 flex-wrap">
                <div>
                  <p className="text-[11px] uppercase tracking-widest text-brand-400 font-semibold">
                    Work on this step
                  </p>
                  <p className="font-semibold text-white text-lg mt-1 flex items-center gap-2">
                    <Sparkles className="w-4 h-4 text-brand-400" />
                    {current.title}
                  </p>
                  <p className="text-sm text-gray-400 mt-1">{current.hint}</p>
                </div>
                <span className="text-[10px] uppercase tracking-wide px-2 py-1 rounded bg-surface-elevated text-gray-300">
                  {STATUS_LABEL[current.status] || current.status}
                </span>
              </div>

              {current.error && (
                <p className="text-sm text-red-400 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">
                  {current.error}
                </p>
              )}

              {(current.status === 'generating' || (busy && message.toLowerCase().includes('generating'))) && (
                <div className="flex items-center gap-3 rounded-lg border border-brand-500/30 bg-brand-500/10 px-4 py-3 text-sm text-brand-100">
                  <Loader2 className="w-5 h-5 animate-spin shrink-0" />
                  <div>
                    <p className="font-medium text-white">Generating preview…</p>
                    <p className="text-xs text-brand-200/80 mt-0.5">
                      Detecting beats &amp; scenes, then rendering. This can take 1–5 minutes — keep this tab open.
                    </p>
                  </div>
                </div>
              )}

              {current.status === 'preview' && current.output_url && (
                <video
                  key={`${current.output_url}-${current.updated_at || ''}`}
                  src={`${current.output_url}${current.output_url.includes('?') ? '&' : '?'}v=${encodeURIComponent(current.updated_at || '1')}`}
                  controls
                  playsInline
                  preload="metadata"
                  className="w-full max-w-2xl rounded-lg border border-surface-border bg-black"
                />
              )}

              {current.status !== 'preview' && current.status !== 'generating' && (
                <>
                  <p className="text-sm text-gray-300">
                    Add video clips <strong className="text-white">one by one</strong>, then choose{' '}
                    <strong className="text-white">one song</strong>. Generate cuts and syncs them
                    to the song.
                  </p>
                  <div className="grid sm:grid-cols-2 gap-4">
                    <div className="rounded-lg border border-dashed border-brand-500/40 bg-surface-card p-4">
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2 text-sm text-white font-medium">
                          <Film className="w-4 h-4 text-brand-400" /> Video clips
                        </div>
                        <span className="text-[11px] text-gray-400">
                          {clipQueue.length} added
                        </span>
                      </div>
                      <input
                        ref={videoInputRef}
                        type="file"
                        accept="video/*"
                        className="sr-only"
                        disabled={busy || clipUploading}
                        onChange={(e) => {
                          const file = e.target.files?.[0]
                          if (file) addClipOneByOne(file)
                        }}
                      />
                      <Button
                        type="button"
                        variant="outline"
                        className="mt-3 w-full"
                        disabled={busy || clipUploading}
                        onClick={() => videoInputRef.current?.click()}
                      >
                        {clipUploading ? (
                          <Loader2 className="w-4 h-4 animate-spin" />
                        ) : (
                          <Plus className="w-4 h-4" />
                        )}
                        {clipUploading ? 'Uploading clip…' : 'Add next clip'}
                      </Button>
                      {clipQueue.length > 0 && (
                        <ul className="mt-3 space-y-1.5 max-h-36 overflow-y-auto">
                          {clipQueue.map((c, i) => (
                            <li
                              key={c.id}
                              className="flex items-center gap-2 text-xs text-brand-200 bg-surface-elevated/60 rounded-md px-2 py-1.5"
                            >
                              <span className="text-gray-500 shrink-0">{i + 1}.</span>
                              <span className="truncate flex-1" title={c.name}>
                                {c.name}
                              </span>
                              <button
                                type="button"
                                className="text-gray-400 hover:text-red-300 shrink-0 p-0.5"
                                title="Remove clip"
                                disabled={busy || clipUploading}
                                onClick={() => removeClip(c.id)}
                              >
                                <X className="w-3.5 h-3.5" />
                              </button>
                            </li>
                          ))}
                        </ul>
                      )}
                      {uploadProgress.video > 0 && uploadProgress.video < 100 && (
                        <p className="text-[11px] text-gray-400 mt-2">
                          Uploading clip {Math.round(uploadProgress.video)}%
                        </p>
                      )}
                    </div>
                    <label className="block rounded-lg border border-dashed border-brand-500/40 bg-surface-card p-4 cursor-pointer hover:border-brand-400 transition-colors">
                      <div className="flex items-center gap-2 text-sm text-white font-medium">
                        <Music2 className="w-4 h-4 text-brand-400" /> Song file
                      </div>
                      <input
                        type="file"
                        accept="audio/*"
                        className="mt-3 text-xs text-gray-300 w-full file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-brand-500/20 file:text-brand-200"
                        onChange={(e) => setMusicFile(e.target.files?.[0] || null)}
                      />
                      {musicFile && (
                        <p className="text-xs text-brand-300 mt-2 truncate">{musicFile.name}</p>
                      )}
                      {mediaBound && !musicFile && (
                        <p className="text-xs text-emerald-400 mt-2">Song already linked to this step</p>
                      )}
                      {uploadProgress.music > 0 && uploadProgress.music < 100 && (
                        <p className="text-[11px] text-gray-400 mt-1">
                          Uploading {Math.round(uploadProgress.music)}%
                        </p>
                      )}
                    </label>
                  </div>
                </>
              )}

              <div className="flex flex-wrap gap-2 pt-1">
                {current.status !== 'preview' && current.status !== 'generating' && (
                  <Button
                    disabled={busy || clipUploading || !clipQueue.length || !musicFile}
                    onClick={uploadAndBind}
                  >
                    {busy && !clipUploading ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <Upload className="w-4 h-4" />
                    )}
                    Bind clips + song
                  </Button>
                )}
                {(mediaBound || current.status === 'preview') && current.status !== 'generating' && (
                  <Button
                    disabled={busy}
                    onClick={generate}
                    variant={current.status === 'preview' ? 'outline' : 'brand'}
                  >
                    {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
                    {current.status === 'preview' ? 'Regenerate' : 'Generate preview'}
                  </Button>
                )}
                {current.status === 'preview' && (
                  <Button disabled={busy} onClick={approve}>
                    <Check className="w-4 h-4" /> Looks good — next step
                    <ArrowRight className="w-4 h-4" />
                  </Button>
                )}
              </div>

              {(message || error) && (
                <div
                  className={`text-sm rounded-lg px-3 py-2 border ${
                    error
                      ? 'text-red-300 border-red-500/30 bg-red-500/10'
                      : 'text-gray-200 border-surface-border bg-surface-elevated'
                  }`}
                >
                  {error || message}
                </div>
              )}
            </section>
          )}

          {allApproved && (
            <section className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-5 space-y-3">
              <p className="font-semibold text-white">All steps approved</p>
              <p className="text-sm text-gray-400">
                Build one final reel — each step blends into the next.
              </p>
              <Button
                disabled={busy}
                isLoading={busy && message.toLowerCase().includes('stitching')}
                onClick={buildFinal}
              >
                <Sparkles className="w-4 h-4" /> Build final reel
              </Button>
              {busy && message.toLowerCase().includes('stitching') && (
                <div className="flex items-center gap-3 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-100">
                  <Loader2 className="w-5 h-5 animate-spin shrink-0" />
                  <div>
                    <p className="font-medium text-white">Building final reel…</p>
                    <p className="text-xs text-emerald-200/80 mt-0.5">
                      Joining approved steps. This can take a minute — keep this tab open.
                    </p>
                  </div>
                </div>
              )}
              {(message || error) && (
                <div
                  className={`text-sm rounded-lg px-3 py-2 border ${
                    error
                      ? 'text-red-300 border-red-500/30 bg-red-500/10'
                      : 'text-gray-200 border-surface-border bg-surface-elevated'
                  }`}
                >
                  {error || message}
                </div>
              )}
              {session.final_status === 'failed' && !error && (
                <p className="text-sm text-red-300">
                  Last final build failed. Click Build final reel to try again.
                </p>
              )}
              {session.final_output_url && (
                <video
                  key={`${session.final_output_url}-${session.updated_at || session.final_status || ''}`}
                  src={`${session.final_output_url}${session.final_output_url.includes('?') ? '&' : '?'}v=${encodeURIComponent(session.updated_at || Date.now())}`}
                  controls
                  playsInline
                  preload="metadata"
                  className="w-full max-w-2xl rounded-lg border border-surface-border bg-black"
                  onError={() =>
                    setError(
                      'Final reel file could not be played. Click Build final reel again to rebuild it.',
                    )
                  }
                />
              )}
            </section>
          )}

          {/* Compact progress list */}
          <section className="space-y-2">
            <p className="text-xs uppercase tracking-widest text-gray-500 font-semibold">All steps</p>
            <ol className="space-y-1.5">
              {session.steps.map((step, i) => {
                const isCurrent = current?.id === step.id
                return (
                  <li
                    key={step.id}
                    className={`rounded-lg border px-3 py-2.5 flex items-start gap-3 ${
                      isCurrent
                        ? 'border-brand-500/60 bg-brand-500/5'
                        : 'border-surface-border bg-surface-card/60'
                    }`}
                  >
                    <span className="mt-0.5 w-6 h-6 rounded-full flex items-center justify-center text-[11px] font-bold bg-surface-elevated text-gray-300 shrink-0">
                      {step.status === 'approved' ? (
                        <Check className="w-3 h-3 text-emerald-400" />
                      ) : step.status === 'locked' ? (
                        <Lock className="w-3 h-3 text-gray-600" />
                      ) : (
                        i + 1
                      )}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <p className={`text-sm ${isCurrent ? 'text-white font-medium' : 'text-gray-300'}`}>
                          {step.title}
                        </p>
                        <span className="text-[10px] uppercase tracking-wide text-gray-500">
                          {STATUS_LABEL[step.status] || step.status}
                        </span>
                      </div>
                      {!isCurrent && (
                        <p className="text-xs text-gray-600 mt-0.5 truncate">{step.hint}</p>
                      )}
                      {step.status === 'approved' && step.output_url && (
                        <video
                          key={step.output_url}
                          src={step.output_url}
                          controls
                          className="mt-2 w-full max-w-sm rounded border border-surface-border"
                        />
                      )}
                    </div>
                  </li>
                )
              })}
            </ol>
          </section>
        </>
      )}

      {(message || error) && (
        <div
          className={`text-sm rounded-lg px-3 py-2 border ${
            error
              ? 'text-red-300 border-red-500/30 bg-red-500/10'
              : 'text-gray-200 border-surface-border bg-surface-card'
          }`}
        >
          {error || message}
        </div>
      )}

      <button
        type="button"
        className="text-xs text-gray-500 hover:text-gray-300"
        onClick={() => navigate('/timeline')}
      >
        Open classic timeline editor →
      </button>
    </div>
  )
}
