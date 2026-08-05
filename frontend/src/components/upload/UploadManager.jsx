import { useCallback } from 'react'
import { Film, Music2, Trash2, ArrowUpCircle, CheckCircle2 } from 'lucide-react'
import { clsx } from 'clsx'
import DropZone from './DropZone'
import UploadItem from './UploadItem'
import { useUploadStore, createUploadItem } from '@store/uploadStore'
import { generateVideoThumbnail } from '@utils/upload'

/**
 * UploadManager — the complete upload UI module.
 *
 * Contains two DropZones (multi-video + single-audio) and
 * renders the upload queue divided into Video / Audio sections.
 *
 * Can be placed anywhere in the app. Reads/writes from useUploadStore.
 */
export default function UploadManager() {
  const uploads      = useUploadStore((s) => s.uploads)
  const addUpload    = useUploadStore((s) => s.addUpload)
  const updateUpload = useUploadStore((s) => s.updateUpload)
  const clearFinished = useUploadStore((s) => s.clearFinished)

  const videos = uploads.filter((u) => u.mediaType === 'video')
  const audios = uploads.filter((u) => u.mediaType === 'audio')

  const totalActive = uploads.filter(
    (u) => u.status === 'uploading' || u.status === 'paused',
  ).length
  const totalDone = uploads.filter(
    (u) => u.status === 'completed' || u.status === 'cancelled',
  ).length

  // ── Add files ─────────────────────────────────────────────
  const addFiles = useCallback(
    async (files, mediaType) => {
      for (const file of files) {
        const item = createUploadItem(file, mediaType)
        addUpload(item)

        // Generate thumbnail asynchronously (video only)
        if (mediaType === 'video') {
          generateVideoThumbnail(file).then((thumb) => {
            if (thumb) updateUpload(item.id, { thumbnail: thumb })
          })
        }
      }
    },
    [addUpload, updateUpload],
  )

  const onVideoFiles = useCallback(
    (files) => addFiles(files, 'video'),
    [addFiles],
  )

  const onAudioFiles = useCallback(
    (files) => addFiles([files[0]], 'audio'),
    [addFiles],
  )

  return (
    <div className="space-y-6">
      {/* ── Drop Zones ────────────────────────────────────── */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <DropZone
          mediaType="video"
          multiple={true}
          onFiles={onVideoFiles}
        />
        <DropZone
          mediaType="audio"
          multiple={false}
          onFiles={onAudioFiles}
          disabled={audios.length >= 1}
        />
      </div>

      {/* ── Upload Queue ──────────────────────────────────── */}
      {uploads.length > 0 && (
        <section className="space-y-5 animate-fade-in">
          {/* Queue header */}
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-semibold text-white flex items-center gap-2.5">
              <ArrowUpCircle className="w-5 h-5 text-brand-400" />
              Upload Queue
              <span className="text-sm font-normal text-gray-500">
                ({uploads.length}{' '}
                {uploads.length === 1 ? 'file' : 'files'}
                {totalActive > 0 && ` · ${totalActive} active`})
              </span>
            </h2>

            {totalDone > 0 && (
              <button
                onClick={clearFinished}
                className="inline-flex items-center gap-1.5 text-xs text-gray-500 hover:text-gray-300 transition-colors"
              >
                <Trash2 className="w-3.5 h-3.5" />
                Clear finished
              </button>
            )}
          </div>

          {/* Summary bar (progress overview) */}
          {uploads.length > 0 && (
            <UploadSummaryBar uploads={uploads} />
          )}

          {/* Videos section */}
          {videos.length > 0 && (
            <div className="space-y-3">
              <SectionHeader
                icon={<Film className="w-3.5 h-3.5" />}
                label="Videos"
                count={videos.length}
                doneCount={videos.filter((v) => v.status === 'completed').length}
              />
              {videos.map((v) => (
                <UploadItem key={v.id} itemId={v.id} />
              ))}
            </div>
          )}

          {/* Audio section */}
          {audios.length > 0 && (
            <div className="space-y-3">
              <SectionHeader
                icon={<Music2 className="w-3.5 h-3.5" />}
                label="Audio"
                count={audios.length}
                doneCount={audios.filter((a) => a.status === 'completed').length}
              />
              {audios.map((a) => (
                <UploadItem key={a.id} itemId={a.id} />
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  )
}

// ── Sub-components ─────────────────────────────────────────────

function SectionHeader({ icon, label, count, doneCount }) {
  const allDone = doneCount === count && count > 0
  return (
    <div className="flex items-center gap-2">
      <span className="flex items-center gap-1.5 text-xs uppercase tracking-widest text-gray-600 font-semibold">
        {icon}
        {label}
      </span>
      <span className="text-xs text-gray-700">
        ({doneCount}/{count})
      </span>
      {allDone && <CheckCircle2 className="w-3.5 h-3.5 text-green-400" />}
    </div>
  )
}

function UploadSummaryBar({ uploads }) {
  const total     = uploads.length
  const completed = uploads.filter((u) => u.status === 'completed').length
  const failed    = uploads.filter((u) => u.status === 'failed').length
  const pct       = total > 0 ? (completed / total) * 100 : 0

  return (
    <div className="glass-card px-4 py-3">
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs text-gray-400">
          Overall progress — {completed}/{total} files complete
          {failed > 0 && (
            <span className="text-red-400 ml-2">· {failed} failed</span>
          )}
        </span>
        <span className="text-xs font-medium text-white">{pct.toFixed(0)}%</span>
      </div>
      <div className="h-1.5 bg-surface-soft rounded-full overflow-hidden">
        <div
          className={clsx(
            'h-full rounded-full transition-all duration-500',
            pct >= 100 ? 'bg-green-500' : 'bg-gradient-to-r from-brand-600 to-pink-500',
          )}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  )
}
