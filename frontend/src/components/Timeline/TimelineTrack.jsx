import React from 'react'
import { Volume2, VolumeX, Film, Music2 } from 'lucide-react'
import { clsx } from 'clsx'
import TimelineClip from './TimelineClip'
import { useTimelineStore } from '../../store/useTimelineStore'

export default function TimelineTrack({ track, clips }) {
  const toggleTrackMute = useTimelineStore((s) => s.toggleTrackMute)
  const isVideo = track.type === 'video'

  return (
    <div className="flex h-24 bg-surface-card/40 border-b border-white/[0.06] w-full shrink-0 group">
      <div className={clsx(
        'w-48 bg-surface-soft border-r border-white/[0.06]',
        'flex items-center justify-between gap-2 px-3 shrink-0 z-10 sticky left-0',
        'group-hover:bg-surface-elevated/80 transition-colors duration-150',
      )}>
        <div className="min-w-0 flex items-center gap-2.5">
          <div className={clsx(
            'w-7 h-7 rounded-lg flex items-center justify-center flex-shrink-0 border',
            isVideo
              ? 'bg-primary-500/10 border-primary-500/20 text-primary-400'
              : 'bg-accent-500/10 border-accent-500/20 text-accent-400',
          )}>
            {isVideo ? <Film size={13} /> : <Music2 size={13} />}
          </div>
          <div className="min-w-0">
            <span className="text-zinc-300 font-medium text-sm truncate block">{track.name}</span>
            <span className="text-zinc-600 text-[10px] uppercase tracking-wide">{track.type}</span>
          </div>
        </div>
        <button
          type="button"
          onClick={() => toggleTrackMute(track.id)}
          className={clsx(
            'p-1.5 rounded-lg hover:bg-white/[0.06] transition-colors',
            track.muted ? 'text-danger' : 'text-zinc-500 hover:text-zinc-300',
          )}
          title={track.muted ? 'Unmute track' : 'Mute track'}
        >
          {track.muted ? <VolumeX size={14} /> : <Volume2 size={14} />}
        </button>
      </div>

      <div className={clsx('relative flex-1 bg-surface-soft/20', track.muted && 'opacity-45')}>
        {clips.map((clip) => (
          <TimelineClip key={clip.id} clip={clip} />
        ))}
      </div>
    </div>
  )
}
