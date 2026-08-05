import { memo } from 'react'
import { clsx } from 'clsx'

/**
 * Card — glassmorphism card container.
 *
 * @param {boolean} [hoverable] — subtle lift + border glow on hover (visual only)
 */
function Card({ children, className = '', hoverable = false, ...props }) {
  return (
    <div
      className={clsx(
        'glass-card p-6',
        hoverable && 'hover-lift cursor-default hover:border-primary-500/20 hover:shadow-soft',
        className,
      )}
      {...props}
    >
      {children}
    </div>
  )
}

/**
 * StatCard — dashboard metric card with icon, label, and value.
 *
 * @param {'brand'|'rose'|'green'|'orange'} color
 */
export function StatCard({ icon: Icon, label, value, change, color = 'brand' }) {
  const colors = {
    brand: {
      bg:     'bg-primary-500/10',
      text:   'text-primary-400',
      border: 'border-primary-500/20',
      glow:   'group-hover:shadow-[0_0_20px_rgba(37,99,235,0.12)]',
    },
    rose: {
      bg:     'bg-accent-500/10',
      text:   'text-accent-400',
      border: 'border-accent-500/20',
      glow:   'group-hover:shadow-[0_0_20px_rgba(124,58,237,0.12)]',
    },
    green: {
      bg:     'bg-success-muted',
      text:   'text-success',
      border: 'border-success/25',
      glow:   'group-hover:shadow-[0_0_20px_rgba(34,197,94,0.1)]',
    },
    orange: {
      bg:     'bg-warning-muted',
      text:   'text-warning',
      border: 'border-warning/25',
      glow:   'group-hover:shadow-[0_0_20px_rgba(245,158,11,0.1)]',
    },
  }

  const c = colors[color] || colors.brand

  return (
    <div
      className={clsx(
        'group glass-card p-5 flex items-start gap-4',
        'transition-all duration-200 ease-smooth',
        'hover:-translate-y-0.5 hover:border-white/[0.12]',
        c.glow,
      )}
    >
      <div
        className={clsx(
          'w-11 h-11 rounded-2xl flex items-center justify-center flex-shrink-0 border',
          'transition-transform duration-200 group-hover:scale-105',
          c.bg,
          c.border,
        )}
      >
        {Icon && <Icon className={clsx('w-5 h-5', c.text)} aria-hidden="true" />}
      </div>

      <div className="min-w-0 flex-1">
        <p className="text-sm text-zinc-500 font-medium tracking-wide">{label}</p>
        <p className="text-2xl font-semibold text-white mt-0.5 tabular-nums tracking-tight">
          {value}
        </p>
        {change !== undefined && (
          <p
            className={clsx(
              'text-xs mt-1.5 font-medium inline-flex items-center gap-0.5',
              change >= 0 ? 'text-success' : 'text-danger',
            )}
          >
            <span aria-hidden="true">{change >= 0 ? '↑' : '↓'}</span>
            {Math.abs(change)}% vs last month
          </p>
        )}
      </div>
    </div>
  )
}

/**
 * SkeletonCard — animated placeholder for loading states.
 */
export function SkeletonCard({ className = '', lines = 2 }) {
  const widths = ['w-[85%]', 'w-[70%]', 'w-[55%]', 'w-[40%]']

  return (
    <div className={clsx('glass-card p-6 space-y-3', className)} aria-hidden="true">
      <div className="skeleton h-4 w-1/3 rounded-lg" />
      {Array.from({ length: lines }).map((_, i) => (
        <div
          key={i}
          className={clsx('skeleton h-3 rounded-lg', widths[i] ?? 'w-1/2')}
        />
      ))}
    </div>
  )
}

export default memo(Card)
