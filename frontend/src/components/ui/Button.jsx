import { memo } from 'react'
import { clsx } from 'clsx'

/**
 * Button — reusable button component with variant + size support.
 *
 * @param {'brand'|'ghost'|'danger'|'outline'} variant
 * @param {'sm'|'md'|'lg'} size
 */
function Button({
  children,
  variant = 'brand',
  size = 'md',
  className = '',
  isLoading = false,
  disabled = false,
  type = 'button',
  ...props
}) {
  const isDisabled = disabled || isLoading

  const base = clsx(
    'relative inline-flex items-center justify-center gap-2 font-medium rounded-2xl',
    'transition-all duration-200 ease-smooth',
    'focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-offset-surface',
    'disabled:opacity-50 disabled:cursor-not-allowed disabled:pointer-events-none',
    'active:enabled:scale-[0.98]',
    !isDisabled && 'hover:enabled:-translate-y-px',
  )

  const variants = {
    brand: clsx(
      'btn-brand focus:ring-primary-500/60',
      !isDisabled && 'hover:enabled:shadow-glow-primary',
    ),
    ghost: clsx(
      'btn-ghost focus:ring-primary-500/40',
      !isDisabled && 'hover:enabled:bg-white/[0.06]',
    ),
    danger: clsx(
      'bg-danger-muted text-danger border border-danger/30',
      'hover:enabled:bg-danger/20 hover:enabled:text-red-300 hover:enabled:border-danger/40',
      'focus:ring-danger/50',
    ),
    outline: clsx(
      'border border-white/[0.1] text-zinc-300 bg-transparent',
      'hover:enabled:bg-white/[0.04] hover:enabled:text-white hover:enabled:border-white/[0.16]',
      'focus:ring-primary-500/40',
    ),
  }

  const sizes = {
    sm: 'px-3 py-1.5 text-xs rounded-xl',
    md: 'px-4 py-2.5 text-sm',
    lg: 'px-6 py-3 text-base',
  }

  return (
    <button
      type={type}
      disabled={isDisabled}
      aria-busy={isLoading || undefined}
      className={clsx(base, variants[variant], sizes[size], className)}
      {...props}
    >
      {isLoading && (
        <svg
          className="animate-spin w-4 h-4 flex-shrink-0 text-current"
          xmlns="http://www.w3.org/2000/svg"
          fill="none"
          viewBox="0 0 24 24"
          aria-hidden="true"
        >
          <circle
            className="opacity-20"
            cx="12"
            cy="12"
            r="10"
            stroke="currentColor"
            strokeWidth="3"
          />
          <path
            className="opacity-90"
            fill="currentColor"
            d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
          />
        </svg>
      )}
      <span className={clsx('inline-flex items-center justify-center gap-2', isLoading && 'opacity-80')}>
        {children}
      </span>
    </button>
  )
}

export default memo(Button)
