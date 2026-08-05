import { clsx } from 'clsx'

/**
 * Card — glassmorphism card container.
 */
export default function Card({ children, className = '', ...props }) {
  return (
    <div className={clsx('glass-card p-6', className)} {...props}>
      {children}
    </div>
  )
}

/**
 * StatCard — dashboard metric card with icon, label, and value.
 */
export function StatCard({ icon: Icon, label, value, change, color = 'brand' }) {
  const colors = {
    brand:  { bg: 'bg-brand-500/10',  text: 'text-brand-400',  border: 'border-brand-500/20'  },
    rose:   { bg: 'bg-pink-500/10',   text: 'text-pink-400',   border: 'border-pink-500/20'   },
    green:  { bg: 'bg-green-500/10',  text: 'text-green-400',  border: 'border-green-500/20'  },
    orange: { bg: 'bg-orange-500/10', text: 'text-orange-400', border: 'border-orange-500/20' },
  }
  const c = colors[color] || colors.brand

  return (
    <div className="glass-card p-5 flex items-start gap-4 hover:scale-[1.01] transition-transform duration-200">
      <div className={clsx('w-11 h-11 rounded-xl flex items-center justify-center flex-shrink-0 border', c.bg, c.border)}>
        {Icon && <Icon className={clsx('w-5 h-5', c.text)} />}
      </div>
      <div>
        <p className="text-sm text-gray-500 font-medium">{label}</p>
        <p className="text-2xl font-display font-bold text-white mt-0.5">{value}</p>
        {change !== undefined && (
          <p className={clsx('text-xs mt-1', change >= 0 ? 'text-green-400' : 'text-red-400')}>
            {change >= 0 ? '↑' : '↓'} {Math.abs(change)}% vs last month
          </p>
        )}
      </div>
    </div>
  )
}
