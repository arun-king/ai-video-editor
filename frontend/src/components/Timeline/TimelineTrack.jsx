import React from 'react'
import { Volume2, VolumeX } from 'lucide-react'
import TimelineClip from './TimelineClip'
import { useTimelineStore } from '../../store/useTimelineStore'

export default function TimelineTrack({ track, clips }) {
  const toggleTrackMute = useTimelineStore((s) => s.toggleTrackMute)

  return (
    <div className="flex h-24 bg-gray-800 border-b border-gray-700 w-full shrink-0 group">
      <div className="w-48 bg-gray-900 border-r border-gray-700 flex items-center justify-between gap-2 px-3 shrink-0 z-10 sticky left-0 group-hover:bg-gray-800 transition-colors">
        <div className="min-w-0">
          <span className="text-gray-300 font-medium text-sm truncate block">{track.name}</span>
          <span className="text-gray-500 text-xs uppercase">{track.type}</span>
        </div>
        <button
          type="button"
          onClick={() => toggleTrackMute(track.id)}
          className={`p-1.5 rounded hover:bg-white/5 ${track.muted ? 'text-red-400' : 'text-gray-400'}`}
          title={track.muted ? 'Unmute track' : 'Mute track'}
        >
          {track.muted ? <VolumeX size={14} /> : <Volume2 size={14} />}
        </button>
      </div>

      <div className={`relative flex-1 bg-gray-800/50 ${track.muted ? 'opacity-50' : ''}`}>
        {clips.map((clip) => (
          <TimelineClip key={clip.id} clip={clip} />
        ))}
      </div>
    </div>
  )
}
