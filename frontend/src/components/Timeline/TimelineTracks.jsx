import React from 'react'
import TimelineTrack from './TimelineTrack'
import { useTimelineStore } from '../../store/useTimelineStore'

export default function TimelineTracks() {
  const { tracks, clips, playheadPosition, zoom } = useTimelineStore()

  return (
    <div className="relative flex-1 overflow-auto bg-surface-soft/30">
      {/* Playhead */}
      <div
        className="absolute top-0 bottom-0 w-px bg-primary-500 z-30 pointer-events-none shadow-[0_0_8px_rgba(37,99,235,0.6)]"
        style={{ left: `calc(12rem + ${playheadPosition * zoom}px)` }}
      >
        <div className="absolute top-0 -left-[7px] w-0 h-0 border-l-[7px] border-l-transparent border-r-[7px] border-r-transparent border-t-[9px] border-t-primary-500" />
      </div>

      <div className="min-w-max">
        {tracks.map((track) => (
          <TimelineTrack
            key={track.id}
            track={track}
            clips={clips.filter((c) => c.trackId === track.id)}
          />
        ))}
      </div>
    </div>
  )
}
