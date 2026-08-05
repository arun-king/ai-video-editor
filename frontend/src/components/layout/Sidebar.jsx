import { NavLink } from 'react-router-dom'
import { clsx } from 'clsx'
import {
  LayoutDashboard,
  FolderOpen,
  Upload,
  Film,
  Music,
  Settings,
  ChevronLeft,
  ChevronRight,
  Sparkles,
} from 'lucide-react'
import { useUIStore } from '@store/uiStore'

const NAV_ITEMS = [
  { to: '/dashboard',  icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/projects',   icon: FolderOpen,      label: 'Projects'  },
  { to: '/event',      icon: Sparkles,        label: 'Event steps' },
  { to: '/uploads',    icon: Upload,           label: 'Uploads'   },
]

const NAV_ITEMS_BOTTOM = [
  { to: '/settings',   icon: Settings,         label: 'Settings'  },
]

export default function Sidebar() {
  const collapsed    = useUIStore((s) => s.sidebarCollapsed)
  const toggleSidebar = useUIStore((s) => s.toggleSidebar)

  return (
    <aside
      className={clsx(
        'flex flex-col h-screen bg-surface-card border-r border-surface-border',
        'transition-all duration-300 ease-in-out relative z-20',
        collapsed ? 'w-[72px]' : 'w-[240px]'
      )}
    >
      {/* ── Logo ─────────────────────────────────────────── */}
      <div className="flex items-center gap-3 px-4 h-16 border-b border-surface-border flex-shrink-0">
        <div className="flex-shrink-0 w-8 h-8 rounded-lg bg-gradient-brand flex items-center justify-center shadow-glow-brand">
          <Sparkles className="w-4 h-4 text-white" />
        </div>
        {!collapsed && (
          <div className="animate-fade-in overflow-hidden">
            <p className="font-display font-bold text-sm gradient-text leading-tight">
              Wedding<br />Editor AI
            </p>
          </div>
        )}
      </div>

      {/* ── Main Nav ─────────────────────────────────────── */}
      <nav className="flex-1 px-2 py-4 space-y-1 overflow-y-auto">
        {!collapsed && (
          <p className="px-3 mb-2 text-[10px] uppercase tracking-widest text-gray-600 font-semibold">
            Main
          </p>
        )}
        {NAV_ITEMS.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              clsx('nav-link', isActive && 'active', collapsed && 'justify-center px-0')
            }
            title={collapsed ? label : undefined}
          >
            <Icon className="w-5 h-5 flex-shrink-0" />
            {!collapsed && (
              <span className="animate-fade-in truncate text-sm">{label}</span>
            )}
          </NavLink>
        ))}

        {/* Divider */}
        <div className="my-3 border-t border-surface-border" />

        {!collapsed && (
          <p className="px-3 mb-2 text-[10px] uppercase tracking-widest text-gray-600 font-semibold">
            Tools
          </p>
        )}
        <NavLink
          to="/timeline"
          className={({ isActive }) =>
            clsx('nav-link', isActive && 'active', collapsed && 'justify-center px-0')
          }
          title={collapsed ? 'Timeline' : undefined}
        >
          <Film className="w-5 h-5 flex-shrink-0" />
          {!collapsed && <span className="animate-fade-in truncate text-sm">Timeline</span>}
        </NavLink>
        <NavLink
          to="/music"
          className={({ isActive }) =>
            clsx('nav-link', isActive && 'active', collapsed && 'justify-center px-0')
          }
          title={collapsed ? 'Music' : undefined}
        >
          <Music className="w-5 h-5 flex-shrink-0" />
          {!collapsed && <span className="animate-fade-in truncate text-sm">Music</span>}
        </NavLink>
      </nav>

      {/* ── Bottom Nav ───────────────────────────────────── */}
      <div className="px-2 py-3 border-t border-surface-border space-y-1">
        {NAV_ITEMS_BOTTOM.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              clsx('nav-link', isActive && 'active', collapsed && 'justify-center px-0')
            }
            title={collapsed ? label : undefined}
          >
            <Icon className="w-5 h-5 flex-shrink-0" />
            {!collapsed && <span className="animate-fade-in truncate text-sm">{label}</span>}
          </NavLink>
        ))}
      </div>

      {/* ── Collapse Toggle ───────────────────────────────── */}
      <button
        onClick={toggleSidebar}
        className={clsx(
          'absolute -right-3 top-[72px] z-30',
          'w-6 h-6 rounded-full bg-surface-card border border-surface-border',
          'flex items-center justify-center text-gray-400',
          'hover:text-brand-400 hover:border-brand-500/50 hover:shadow-glow-brand',
          'transition-all duration-200'
        )}
        aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
      >
        {collapsed ? (
          <ChevronRight className="w-3 h-3" />
        ) : (
          <ChevronLeft className="w-3 h-3" />
        )}
      </button>
    </aside>
  )
}
