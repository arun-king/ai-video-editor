import { useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Film, Music2, Trash2, ArrowUpCircle, CheckCircle2, Layers } from 'lucide-react'
import { clsx } from 'clsx'
import DropZone from './DropZone'
import UploadItem from './UploadItem'
import { useUploadStore, createUploadItem } from '@store/uploadStore'
import { generateVideoThumbnail } from '@utils/upload'

const listVariants = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.06 },
  },
}

/**
 * UploadManager — the complete upload UI module.
 *
 * Contains two DropZones (multi-video + single-audio) and
 * renders the upload queue divided into Video / Audio sections.
 *
 * Can be placed anywhere in the app. Reads/writes from useUploadStore.
 */
export default function UploadManager() {
  const uploads       = useUploadStore((s) => s.uploads)
  const addUpload     = useUploadStore((s) => s.addUpload)
  const updateUpload  = useUploadStore((s) => s.updateUpload)
  const clearFinished = useUploadStore((s) => s.clearFinished)

  const videos = uploads.filter((u) => u.mediaType === 'video')
  const audios = uploads.filter((u) => u.mediaType === 'audio')

  const totalActive = uploads.filter(
    (u) => u.status === 'uploading' || u.status === 'paused',
  ).length
  const totalDone = uploads.filter(
    (u) => u.status === 'completed' || u.status === 'cancelled',
  ).length

  const addFiles = useCallback(
    async (files, mediaType) => {
      for (const file of files) {
        const item = createUploadItem(file, mediaType)
        addUpload(item)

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
    <div className="space-y-8">
      {/* ── Drop Zones ────────────────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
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
      <AnimatePresence>
        {uploads.length > 0 && (
          <motion.section
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.35, ease: [0.4, 0, 0.2, 1] }}
            className="space-y-6"
          >
            {/* Queue header */}
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-xl bg-primary-500/10 border border-primary-500/20 flex items-center justify-center">
                  <ArrowUpCircle className="w-4 h-4 text-primary-400" aria-hidden="true" />
                </div>
                <div>
                  <h2 className="text-lg font-semibold text-white tracking-tight">
                    Upload Queue
                  </h2>
                  <p className="text-xs text-zinc-600 mt-0.5">
                    {uploads.length} {uploads.length === 1 ? 'file' : 'files'}
                    {totalActive > 0 && (
                      <span className="text-primary-400 ml-1.5">· {totalActive} active</span>
                    )}
                  </p>
                </div>
              </div>

              {totalDone > 0 && (
                <button
                  type="button"
                  onClick={clearFinished}
                  className={clsx(
                    'inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium',
                    'text-zinc-500 border border-white/[0.08] bg-surface-soft/50',
                    'hover:text-zinc-300 hover:bg-white/[0.04] hover:border-white/[0.12]',
                    'transition-all duration-150 active:scale-95',
                  )}
                >
                  <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                  Clear finished
                </button>
              )}
            </div>

            {/* Summary bar */}
            <UploadSummaryBar uploads={uploads} />

            {/* Videos section */}
            {videos.length > 0 && (
              <div className="space-y-3">
                <SectionHeader
                  icon={<Film className="w-3.5 h-3.5" />}
                  label="Videos"
                  count={videos.length}
                  doneCount={videos.filter((v) => v.status === 'completed').length}
                  accent="primary"
                />
                <motion.div
                  className="space-y-3"
                  variants={listVariants}
                  initial="hidden"
                  animate="show"
                >
                  <AnimatePresence mode="popLayout">
                    {videos.map((v) => (
                      <UploadItem key={v.id} itemId={v.id} />
                    ))}
                  </AnimatePresence>
                </motion.div>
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
                  accent="accent"
                />
                <motion.div
                  className="space-y-3"
                  variants={listVariants}
                  initial="hidden"
                  animate="show"
                >
                  <AnimatePresence mode="popLayout">
                    {audios.map((a) => (
                      <UploadItem key={a.id} itemId={a.id} />
                    ))}
                  </AnimatePresence>
                </motion.div>
              </div>
            )}
          </motion.section>
        )}
      </AnimatePresence>

      {/* Empty queue hint when no uploads yet */}
      {uploads.length === 0 && (
        <div className="glass-card p-8 text-center border-dashed border-white/[0.06]">
          <Layers className="w-8 h-8 text-zinc-700 mx-auto mb-3" aria-hidden="true" />
          <p className="text-sm text-zinc-600">Your recent uploads will appear here</p>
        </div>
      )}
    </div>
  )
}

function SectionHeader({ icon, label, count, doneCount, accent = 'primary' }) {
  const allDone = doneCount === count && count > 0
  const accentCls = accent === 'accent'
    ? 'text-accent-400 bg-accent-500/10 border-accent-500/20'
    : 'text-primary-400 bg-primary-500/10 border-primary-500/20'

  return (
    <div className="flex items-center gap-2.5 px-1">
      <span
        className={clsx(
          'flex items-center gap-1.5 text-[10px] uppercase tracking-widest font-semibold',
          'px-2.5 py-1 rounded-lg border',
          accentCls,
        )}
      >
        {icon}
        {label}
      </span>
      <span className="text-xs text-zinc-600 tabular-nums">
        {doneCount}/{count} complete
      </span>
      {allDone && (
        <CheckCircle2 className="w-3.5 h-3.5 text-success" aria-hidden="true" />
      )}
    </div>
  )
}

function UploadSummaryBar({ uploads }) {
  const total     = uploads.length
  const completed = uploads.filter((u) => u.status === 'completed').length
  const failed    = uploads.filter((u) => u.status === 'failed').length
  const active    = uploads.filter(
    (u) => u.status === 'uploading' || u.status === 'paused',
  ).length
  const pct       = total > 0 ? (completed / total) * 100 : 0

  return (
    <div className="glass-card px-5 py-4">
      <div className="flex items-center justify-between mb-3 gap-4">
        <div>
          <p className="text-xs font-medium text-zinc-400">Overall progress</p>
          <p className="text-[11px] text-zinc-600 mt-0.5">
            {completed}/{total} files complete
            {active > 0 && <span className="text-primary-400 ml-1.5">· {active} in progress</span>}
            {failed > 0 && <span className="text-danger ml-1.5">· {failed} failed</span>}
          </p>
        </div>
        <span className="text-sm font-semibold text-white tabular-nums">{pct.toFixed(0)}%</span>
      </div>
      <div className="h-2 bg-surface-elevated rounded-full overflow-hidden">
        <motion.div
          className={clsx(
            'h-full rounded-full',
            pct >= 100 ? 'bg-success' : 'bg-gradient-to-r from-primary-600 to-accent-500',
          )}
          initial={false}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.5, ease: [0.4, 0, 0.2, 1] }}
        />
      </div>
    </div>
  )
}
