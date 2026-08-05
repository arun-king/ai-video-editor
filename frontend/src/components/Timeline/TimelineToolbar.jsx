import React, { useEffect } from 'react'
import {
  Play,
  Pause,
  Undo,
  Redo,
  ZoomIn,
  ZoomOut,
  Scissors,
  Magnet,
  SkipBack,
  Trash2,
  MousePointer2,
  Copy,
  ClipboardPaste,
  Files,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react'
import { useTimelineStore, UNITS_PER_SECOND } from '../../store/useTimelineStore'
import clsx from 'clsx'

export default function TimelineToolbar() {
  const zoom = useTimelineStore((s) => s.zoom)
  const setZoom = useTimelineStore((s) => s.setZoom)
  const isPlaying = useTimelineStore((s) => s.isPlaying)
  const togglePlaying = useTimelineStore((s) => s.togglePlaying)
  const setPlayheadPosition = useTimelineStore((s) => s.setPlayheadPosition)
  const setPlaying = useTimelineStore((s) => s.setPlaying)
  const undo = useTimelineStore((s) => s.undo)
  const redo = useTimelineStore((s) => s.redo)
  const past = useTimelineStore((s) => s.past)
  const future = useTimelineStore((s) => s.future)
  const activeTool = useTimelineStore((s) => s.activeTool)
  const setActiveTool = useTimelineStore((s) => s.setActiveTool)
  const snapEnabled = useTimelineStore((s) => s.snapEnabled)
  const toggleSnap = useTimelineStore((s) => s.toggleSnap)
  const selectedClipId = useTimelineStore((s) => s.selectedClipId)
  const removeSelectedClip = useTimelineStore((s) => s.removeSelectedClip)
  const splitAtPlayhead = useTimelineStore((s) => s.splitAtPlayhead)
  const duplicateSelectedClip = useTimelineStore((s) => s.duplicateSelectedClip)
  const copySelectedClip = useTimelineStore((s) => s.copySelectedClip)
  const pasteClipboard = useTimelineStore((s) => s.pasteClipboard)
  const clipboard = useTimelineStore((s) => s.clipboard)
  const nudgePlayhead = useTimelineStore((s) => s.nudgePlayhead)

  useEffect(() => {
    const onKey = (e) => {
      const tag = e.target?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return

      if (e.code === 'Space') {
        e.preventDefault()
        togglePlaying()
        return
      }
      if (e.key === 'ArrowLeft') {
        e.preventDefault()
        nudgePlayhead(e.shiftKey ? -UNITS_PER_SECOND : -UNITS_PER_SECOND / 30)
        return
      }
      if (e.key === 'ArrowRight') {
        e.preventDefault()
        nudgePlayhead(e.shiftKey ? UNITS_PER_SECOND : UNITS_PER_SECOND / 30)
        return
      }
      if (e.key === 'v' || e.key === 'V') setActiveTool('select')
      if (e.key === 'c' || e.key === 'C') {
        if (e.ctrlKey || e.metaKey) {
          e.preventDefault()
          copySelectedClip()
          return
        }
        setActiveTool(useTimelineStore.getState().activeTool === 'razor' ? 'select' : 'razor')
      }
      if ((e.ctrlKey || e.metaKey) && (e.key === 'v' || e.key === 'V')) {
        e.preventDefault()
        pasteClipboard()
        return
      }
      if ((e.ctrlKey || e.metaKey) && (e.key === 'd' || e.key === 'D')) {
        e.preventDefault()
        duplicateSelectedClip()
        return
      }
      if (e.key === 'Escape') setActiveTool('select')
      if (e.key === 's' || e.key === 'S') {
        if (!(e.ctrlKey || e.metaKey)) toggleSnap()
      }
      if (e.key === 'Delete' || e.key === 'Backspace') {
        e.preventDefault()
        removeSelectedClip()
      }
      if ((e.ctrlKey || e.metaKey) && e.key === 'z') {
        e.preventDefault()
        undo()
      }
      if ((e.ctrlKey || e.metaKey) && (e.key === 'y' || (e.shiftKey && e.key === 'z'))) {
        e.preventDefault()
        redo()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [
    setActiveTool,
    toggleSnap,
    removeSelectedClip,
    undo,
    redo,
    togglePlaying,
    nudgePlayhead,
    copySelectedClip,
    pasteClipboard,
    duplicateSelectedClip,
  ])

  const toolBtn = (active, onClick, title, children, disabled = false) => (
    <button
      type="button"
      onClick={onClick}
      title={title}
      disabled={disabled}
      className={clsx(
        'p-1.5 rounded transition-colors',
        disabled && 'opacity-40 cursor-not-allowed',
        active
          ? 'bg-blue-600/30 text-blue-400 ring-1 ring-blue-500/50'
          : 'hover:bg-gray-800 text-gray-300'
      )}
    >
      {children}
    </button>
  )

  return (
    <div className="flex items-center justify-between gap-4 px-4 py-2 bg-gray-900 border-b border-gray-700 text-gray-300 shrink-0">
      <div className="flex items-center gap-1.5 min-w-0 flex-wrap">
        <button
          type="button"
          onClick={undo}
          disabled={past.length === 0}
          className={clsx(
            'p-1.5 rounded hover:bg-gray-800 transition-colors',
            past.length === 0 && 'opacity-50 cursor-not-allowed'
          )}
          title="Undo (Ctrl+Z)"
        >
          <Undo size={18} />
        </button>
        <button
          type="button"
          onClick={redo}
          disabled={future.length === 0}
          className={clsx(
            'p-1.5 rounded hover:bg-gray-800 transition-colors',
            future.length === 0 && 'opacity-50 cursor-not-allowed'
          )}
          title="Redo (Ctrl+Y)"
        >
          <Redo size={18} />
        </button>

        <div className="h-4 w-px bg-gray-700 mx-1" />

        {toolBtn(
          activeTool === 'select',
          () => setActiveTool('select'),
          'Selection tool (V)',
          <MousePointer2 size={18} />
        )}
        {toolBtn(
          activeTool === 'razor',
          () => setActiveTool(activeTool === 'razor' ? 'select' : 'razor'),
          'Razor / cut tool (C)',
          <Scissors size={18} />
        )}
        {toolBtn(snapEnabled, toggleSnap, 'Snap (S)', <Magnet size={18} />)}

        <div className="h-4 w-px bg-gray-700 mx-1" />

        <button
          type="button"
          onClick={() => splitAtPlayhead()}
          className="p-1.5 rounded hover:bg-gray-800 text-gray-300"
          title="Split at playhead"
        >
          <Scissors size={16} className="rotate-90" />
        </button>
        {toolBtn(false, copySelectedClip, 'Copy (Ctrl+C)', <Copy size={16} />, !selectedClipId)}
        {toolBtn(false, pasteClipboard, 'Paste at playhead (Ctrl+V)', <ClipboardPaste size={16} />, !clipboard)}
        {toolBtn(false, duplicateSelectedClip, 'Duplicate (Ctrl+D)', <Files size={16} />, !selectedClipId)}
        <button
          type="button"
          onClick={removeSelectedClip}
          disabled={!selectedClipId}
          className={clsx(
            'p-1.5 rounded transition-colors',
            selectedClipId
              ? 'hover:bg-red-500/20 text-red-400'
              : 'opacity-40 cursor-not-allowed text-gray-500'
          )}
          title="Delete selected (Delete)"
        >
          <Trash2 size={18} />
        </button>
      </div>

      <div className="flex items-center gap-1">
        <button
          type="button"
          onClick={() => {
            setPlaying(false)
            setPlayheadPosition(0)
          }}
          className="p-2 rounded-full hover:bg-gray-800 text-gray-300"
          title="Go to start"
        >
          <SkipBack size={18} />
        </button>
        <button
          type="button"
          onClick={() => nudgePlayhead(-UNITS_PER_SECOND / 30)}
          className="p-1.5 rounded hover:bg-gray-800"
          title="Previous frame (←)"
        >
          <ChevronLeft size={16} />
        </button>
        <button
          type="button"
          onClick={togglePlaying}
          className="px-4 py-2 rounded-full bg-blue-600 hover:bg-blue-500 text-white transition-colors flex items-center gap-2 font-medium text-sm"
          title={isPlaying ? 'Pause (Space)' : 'Play (Space)'}
        >
          {isPlaying ? <Pause size={18} /> : <Play size={18} className="ml-0.5" />}
          {isPlaying ? 'Pause' : 'Play'}
        </button>
        <button
          type="button"
          onClick={() => nudgePlayhead(UNITS_PER_SECOND / 30)}
          className="p-1.5 rounded hover:bg-gray-800"
          title="Next frame (→)"
        >
          <ChevronRight size={16} />
        </button>
      </div>

      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={() => setZoom(Math.max(0.1, zoom - 0.2))}
          className="p-1.5 rounded hover:bg-gray-800"
        >
          <ZoomOut size={18} />
        </button>
        <input
          type="range"
          min="0.1"
          max="5"
          step="0.1"
          value={zoom}
          onChange={(e) => setZoom(parseFloat(e.target.value))}
          className="w-24 accent-blue-500"
        />
        <button
          type="button"
          onClick={() => setZoom(Math.min(5, zoom + 0.2))}
          className="p-1.5 rounded hover:bg-gray-800"
        >
          <ZoomIn size={18} />
        </button>
      </div>
    </div>
  )
}
