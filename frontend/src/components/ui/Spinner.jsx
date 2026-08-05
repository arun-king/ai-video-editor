import { memo } from 'react'
import { clsx } from 'clsx'

/**
 * Spinner — animated loading indicator.
 *
 * @param {'sm'|'md'|'lg'|'xl'} size
 */
function Spinner({ size = 'md', className = '' }) {
  const sizes = {
    sm: 'w-4 h-4 border-2',
    md: 'w-8 h-8 border-2',
    lg: 'w-12 h-12 border-[3px]',
    xl: 'w-16 h-16 border-[3px]',
  }

  return (
    <div
      role="status"
      aria-label="Loading"
      className={clsx(
        'rounded-full animate-spin',
        'border-white/[0.08] border-t-primary-500 border-r-primary-500/40',
        sizes[size],
        className,
      )}
    >
      <span className="sr-only">Loading</span>
    </div>
  )
}

/**
 * FullPageSpinner — centered spinner for page-level loading states.
 */
export function FullPageSpinner({ message = 'Loading…' }) {
  return (
    <div
      className={clsx(
        'min-h-screen flex flex-col items-center justify-center gap-5',
        'bg-surface bg-gradient-radial',
      )}
    >
      <div className="relative">
        <div
          className="absolute inset-0 rounded-full bg-primary-500/10 blur-xl scale-150"
          aria-hidden="true"
        />
        <Spinner size="lg" className="relative" />
      </div>
      <p className="text-zinc-500 text-sm font-medium animate-pulse-soft tracking-wide">
        {message}
      </p>
    </div>
  )
}

/**
 * InlineLoader — compact row loader for lists and panels.
 */
export function InlineLoader({ label = 'Loading…', className = '' }) {
  return (
    <div
      className={clsx('flex items-center justify-center gap-3 py-8', className)}
      role="status"
      aria-label={label}
    >
      <Spinner size="sm" />
      <span className="text-sm text-zinc-500 font-medium">{label}</span>
    </div>
  )
}

/**
 * Skeleton — shimmer placeholder block.
 *
 * @param {'line'|'block'|'circle'} variant
 */
export function Skeleton({ variant = 'line', className = '' }) {
  const variants = {
    line:   'h-3 w-full rounded-lg',
    block:  'h-24 w-full rounded-2xl',
    circle: 'h-10 w-10 rounded-full flex-shrink-0',
  }

  return (
    <div
      className={clsx('skeleton', variants[variant], className)}
      aria-hidden="true"
    />
  )
}

export default memo(Spinner)
