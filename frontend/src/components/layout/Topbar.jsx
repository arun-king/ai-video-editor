import { useLocation } from 'react-router-dom'
import { Bell, Search, User, Command } from 'lucide-react'
import { clsx } from 'clsx'

const ROUTE_LABELS = {
  '/dashboard': 'Dashboard',
  '/projects':  'Projects',
  '/event':     'Event steps',
  '/uploads':   'Uploads',
  '/music':     'Music',
  '/settings':  'Settings',
}

function usePageLabel() {
  const { pathname } = useLocation()
  return ROUTE_LABELS[pathname] ?? 'Workspace'
}

export default function Topbar() {
  const pageLabel = usePageLabel()

  return (
    <header className="flex-shrink-0 px-6 pt-3 pb-0">
      <div
        className={clsx(
          'glass-panel rounded-2xl h-14',
          'flex items-center justify-between gap-4 px-4',
        )}
      >
        {/* ── Workspace / breadcrumb ──────────────────────── */}
        <div className="flex items-center gap-3 min-w-0">
          <div className="hidden md:flex items-center gap-2 text-sm min-w-0">
            <span className="text-zinc-600 font-medium">Workspace</span>
            <span className="text-zinc-700" aria-hidden="true">/</span>
            <span className="text-zinc-200 font-medium truncate">{pageLabel}</span>
          </div>
          <span className="md:hidden text-sm font-medium text-zinc-200 truncate">
            {pageLabel}
          </span>
        </div>

        {/* ── Search (visual only) ─────────────────────────── */}
        <div className="hidden lg:flex flex-1 max-w-md mx-4">
          <label htmlFor="topbar-search" className="sr-only">
            Search projects and media
          </label>
          <div className="relative w-full group">
            <Search
              className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-zinc-600 group-focus-within:text-primary-400 transition-colors"
              aria-hidden="true"
            />
            <input
              id="topbar-search"
              type="search"
              placeholder="Search projects, media…"
              tabIndex={0}
              className={clsx(
                'w-full pl-10 pr-16 py-2 rounded-xl text-sm',
                'bg-surface-soft/60 border border-white/[0.06]',
                'text-zinc-300 placeholder-zinc-600',
                'focus:outline-none focus:ring-2 focus:ring-primary-500/30 focus:border-primary-500/20',
                'transition-all duration-200',
              )}
              aria-label="Search projects and media"
            />
            <kbd
              className={clsx(
                'absolute right-2.5 top-1/2 -translate-y-1/2',
                'hidden sm:inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded-md',
                'bg-surface-elevated border border-white/[0.08] text-[10px] text-zinc-600 font-medium',
              )}
            >
              <Command className="w-2.5 h-2.5" aria-hidden="true" />
              K
            </kbd>
          </div>
        </div>

        {/* ── Right controls ──────────────────────────────── */}
        <div className="flex items-center gap-2 flex-shrink-0">
          {/* Mobile search icon */}
          <button
            type="button"
            className={clsx(
              'lg:hidden w-9 h-9 rounded-xl flex items-center justify-center',
              'text-zinc-500 hover:text-zinc-200 hover:bg-white/[0.04]',
              'transition-all duration-150',
            )}
            aria-label="Search"
          >
            <Search className="w-[18px] h-[18px]" aria-hidden="true" />
          </button>

          {/* Notifications */}
          <button
            type="button"
            id="topbar-notifications"
            className={clsx(
              'relative w-9 h-9 rounded-xl flex items-center justify-center',
              'text-zinc-500 hover:text-zinc-200 hover:bg-white/[0.04]',
              'transition-all duration-150 active:scale-95',
            )}
            aria-label="Notifications"
          >
            <Bell className="w-[18px] h-[18px]" aria-hidden="true" />
            <span className="absolute top-2 right-2 flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-primary-500 opacity-40" />
              <span className="relative inline-flex rounded-full h-2 w-2 bg-primary-500" />
            </span>
          </button>

          {/* Divider */}
          <div className="hidden sm:block w-px h-6 bg-white/[0.08] mx-1" aria-hidden="true" />

          {/* Profile chip */}
          <button
            type="button"
            className={clsx(
              'flex items-center gap-2.5 pl-1.5 pr-3 py-1.5 rounded-xl',
              'hover:bg-white/[0.04] transition-all duration-150',
            )}
            aria-label="User profile"
          >
            <div className="w-8 h-8 rounded-xl bg-gradient-primary flex items-center justify-center shadow-glow-primary flex-shrink-0">
              <User className="w-4 h-4 text-white" aria-hidden="true" />
            </div>
            <span className="text-sm font-medium text-zinc-300 hidden sm:block">User</span>
          </button>
        </div>
      </div>
    </header>
  )
}
