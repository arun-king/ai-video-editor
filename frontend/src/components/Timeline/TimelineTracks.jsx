import React from 'react';
import TimelineTrack from './TimelineTrack';
import { useTimelineStore } from '../../store/useTimelineStore';

export default function TimelineTracks() {
  const { tracks, clips, playheadPosition, zoom } = useTimelineStore();

  return (
    <div className="relative flex-1 overflow-auto bg-gray-900 custom-scrollbar">
      {/* Playhead Line */}
      <div 
        className="absolute top-0 bottom-0 w-px bg-red-500 z-30 pointer-events-none"
        style={{ left: `calc(12rem + ${playheadPosition * zoom}px)` }} // 12rem is the width of track header (w-48)
      >
        {/* Playhead Triangle */}
        <div className="absolute top-0 -left-2 w-0 h-0 border-l-[8px] border-l-transparent border-r-[8px] border-r-transparent border-t-[10px] border-t-red-500" />
      </div>

      <div className="min-w-max">
        {tracks.map(track => (
          <TimelineTrack 
            key={track.id} 
            track={track} 
            clips={clips.filter(c => c.trackId === track.id)} 
          />
        ))}
      </div>
    </div>
  );
}
