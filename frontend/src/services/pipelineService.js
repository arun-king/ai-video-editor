import api from './api'
import mediaService from './mediaService'

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

async function poll(checkFn, { intervalMs = 2000, timeoutMs = 180000, label = 'Job' } = {}) {
  const start = Date.now()
  while (Date.now() - start < timeoutMs) {
    const result = await checkFn()
    if (result.done) return result
    await sleep(intervalMs)
  }
  throw new Error(`${label} timed out — is the Celery worker running?`)
}

function errDetail(err) {
  const d = err.response?.data?.detail
  if (typeof d === 'string') return d
  if (Array.isArray(d)) return d.map((x) => x.msg || JSON.stringify(x)).join('; ')
  return err.message || 'Request failed'
}

/**
 * Run the full auto highlight pipeline for a project.
 * onProgress({ step, message, progress }) — progress 0–100
 */
export async function generateHighlightReel(projectId, {
  styleId = 'luxury_wedding',
  resolution = '1080p',
  onProgress = () => {},
} = {}) {
  const report = (step, message, progress) => onProgress({ step, message, progress })

  report('media', 'Loading project media…', 5)
  const media = await mediaService.getProjectMedia(projectId)
  const videos = media.videos || []
  const tracks = media.music || []
  if (!videos.length) throw new Error('No videos in this project — upload a video first')
  if (!tracks.length) throw new Error('No music in this project — upload a track first')

  // Deduplicate by filename (keep first)
  const seenV = new Set()
  const uniqueVideos = videos.filter((v) => {
    const k = v.original_filename || v.filename
    if (seenV.has(k)) return false
    seenV.add(k)
    return true
  })
  const seenM = new Set()
  const uniqueMusic = tracks.filter((m) => {
    const k = m.original_filename || m.filename
    if (seenM.has(k)) return false
    seenM.add(k)
    return true
  })

  const music = uniqueMusic[0]

  // ── 1. Beats ──────────────────────────────────────────────
  report('beats', 'Detecting music beats…', 15)
  try {
    await api.post('/beats/detect', {
      file_path: music.file_path.replace(/\\/g, '/'),
      music_id: music.id,
    })
  } catch (err) {
    throw new Error(`Beat detection failed: ${errDetail(err)}`)
  }

  // ── 2. Scenes (per video) ─────────────────────────────────
  report('scenes', 'Detecting video scenes…', 30)
  const sceneTasks = []
  for (const video of uniqueVideos) {
    try {
      const { data } = await api.post(`/analysis/scenes/${video.id}`, {})
      sceneTasks.push({ videoId: video.id, taskId: data.task_id })
    } catch (err) {
      throw new Error(
        `Scene detection failed to start: ${errDetail(err)}. ` +
          'Start Celery: celery -A app.workers.celery_app.celery_app worker -l info -P solo'
      )
    }
  }

  for (let i = 0; i < sceneTasks.length; i++) {
    const { taskId } = sceneTasks[i]
    report('scenes', `Waiting for scene analysis (${i + 1}/${sceneTasks.length})…`, 35 + (i / sceneTasks.length) * 20)
    await poll(
      async () => {
        const { data } = await api.get(`/analysis/scenes/task/${taskId}`)
        if (data.status === 'success') return { done: true, data }
        if (data.status === 'failure' || data.status === 'revoked') {
          throw new Error(data.error || 'Scene detection failed')
        }
        return { done: false }
      },
      { label: 'Scene detection', timeoutMs: 300000 }
    )
  }

  // ── 3. Timeline ───────────────────────────────────────────
  report('timeline', 'Building beat-aligned timeline…', 65)
  let timelineResult
  try {
    const { data } = await api.post(`/timeline/${projectId}/generate`, {
      style_id: styleId,
      name: 'Auto Highlight Reel',
    })
    timelineResult = data
  } catch (err) {
    throw new Error(`Timeline generation failed: ${errDetail(err)}`)
  }

  // ── 4. Render ─────────────────────────────────────────────
  report('render', 'Rendering final video…', 75)
  let job
  try {
    const { data } = await api.post(`/render/${projectId}/start`, {
      resolution,
      style_id: styleId,
      include_music: true,
      prefer_gpu: false,
    })
    job = data
  } catch (err) {
    throw new Error(
      `Render failed to start: ${errDetail(err)}. ` +
        'Make sure Celery worker is running.'
    )
  }

  const finished = await poll(
    async () => {
      const { data } = await api.get(`/render/jobs/${job.job_id}`)
      const status = (data.status || '').toLowerCase()
      if (status === 'completed' || status === 'success') return { done: true, data }
      if (status === 'failed' || status === 'cancelled') {
        throw new Error(data.error_message || 'Render failed')
      }
      report(
        'render',
        `Rendering… ${Math.round(data.progress || 0)}%`,
        75 + Math.min(20, (data.progress || 0) * 0.2)
      )
      return { done: false }
    },
    { label: 'Render', intervalMs: 2500, timeoutMs: 600000 }
  )

  report('done', 'Highlight reel ready!', 100)

  return {
    timeline: timelineResult,
    render: finished.data,
    downloadUrl: `/api/v1/render/${projectId}/download`,
    styleId,
  }
}

export default { generateHighlightReel }
