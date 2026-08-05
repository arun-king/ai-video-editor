import { clsx } from 'clsx'

/**
 * Spinner — animated loading indicator.
 */
export default function Spinner({ size = 'md', className = '' }) {
  const sizes = {
    sm:  'w-4 h-4 border-2',
    md:  'w-8 h-8 border-2',
    lg:  'w-12 h-12 border-[3px]',
    xl:  'w-16 h-16 border-[3px]',
  }

  return (
    <div
      role="status"
      aria-label="Loading"
      className={clsx(
        'rounded-full border-surface-border border-t-brand-500 animate-spin',
        sizes[size],
        className
      )}
    />
  )
}

/**
 * FullPageSpinner — centered spinner for page-level loading states.
 */
export function FullPageSpinner() {
  return (
    <div className="min-h-screen flex flex-col items-center justify-center gap-4">
      <Spinner size="lg" />
      <p className="text-gray-500 text-sm animate-pulse">Loading…</p>
    </div>
  )
}
