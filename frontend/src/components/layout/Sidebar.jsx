import { NavLink } from 'react-router-dom'
import { clsx } from 'clsx'
import { AnimatePresence, motion } from 'framer-motion'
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
  { to: '/dashboard', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/projects',  icon: FolderOpen,      label: 'Projects'  },
  { to: '/event',     icon: Sparkles,        label: 'Event steps' },
  { to: '/uploads',   icon: Upload,          label: 'Uploads'   },
]

const TOOL_ITEMS = [
  { to: '/timeline', icon: Film,  label: 'Timeline' },
  { to: '/music',    icon: Music, label: 'Music'    },
]

const NAV_ITEMS_BOTTOM = [
  { to: '/settings', icon: Settings, label: 'Settings' },
]

const SIDEBAR_EXPANDED = 260
const SIDEBAR_COLLAPSED = 72

function SidebarNavItem({ to, icon: Icon, label, collapsed }) {
  return (
    <NavLink
      to={to}
      title={collapsed ? label : undefined}
      className={({ isActive }) =>
        clsx(
          'nav-link relative group',
          collapsed ? 'justify-center px-0 py-2.5' : 'px-3',
          isActive && [
            'active',
            'before:absolute before:left-0 before:top-1/2 before:-translate-y-1/2',
            'before:h-5 before:w-[3px] before:rounded-full before:bg-primary-500',
            collapsed && 'before:hidden',
          ],
        )
      }
    >
      <Icon
        className={clsx(
          'w-[18px] h-[18px] flex-shrink-0 transition-colors duration-150',
          'group-hover:text-primary-400',
        )}
        aria-hidden="true"
      />
      <AnimatePresence initial={false}>
        {!collapsed && (
          <motion.span
            initial={{ opacity: 0, width: 0 }}
            animate={{ opacity: 1, width: 'auto' }}
            exit={{ opacity: 0, width: 0 }}
            transition={{ duration: 0.2 }}
            className="truncate text-sm overflow-hidden whitespace-nowrap"
          >
            {label}
          </motion.span>
        )}
      </AnimatePresence>

      {/* Collapsed tooltip */}
      {collapsed && (
        <span
          className={clsx(
            'pointer-events-none absolute left-full ml-3 px-2.5 py-1.5 rounded-xl',
            'bg-surface-elevated border border-white/[0.1] text-xs font-medium text-zinc-200',
            'opacity-0 scale-95 group-hover:opacity-100 group-hover:scale-100',
            'transition-all duration-150 whitespace-nowrap z-50 shadow-elevated',
          )}
          role="tooltip"
        >
          {label}
        </span>
      )}
    </NavLink>
  )
}

export default function Sidebar() {
  const collapsed     = useUIStore((s) => s.sidebarCollapsed)
  const toggleSidebar = useUIStore((s) => s.toggleSidebar)

  return (
    <div className="flex-shrink-0 p-3 relative z-20">
      <motion.aside
        initial={false}
        animate={{ width: collapsed ? SIDEBAR_COLLAPSED : SIDEBAR_EXPANDED }}
        transition={{ duration: 0.28, ease: [0.4, 0, 0.2, 1] }}
        className="glass-panel rounded-2xl flex flex-col h-[calc(100vh-1.5rem)] overflow-hidden relative"
        aria-label="Main navigation"
      >
        {/* ── Logo ─────────────────────────────────────────── */}
        <div className="flex items-center gap-3 px-4 h-[60px] border-b border-white/[0.06] flex-shrink-0">
          <div className="flex-shrink-0 w-9 h-9 rounded-xl bg-gradient-primary flex items-center justify-center shadow-glow-primary">
            <Sparkles className="w-4 h-4 text-white" aria-hidden="true" />
          </div>
          <AnimatePresence initial={false}>
            {!collapsed && (
              <motion.div
                initial={{ opacity: 0, x: -8 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -8 }}
                transition={{ duration: 0.2 }}
                className="overflow-hidden min-w-0"
              >
                <p className="font-semibold text-sm gradient-text leading-tight tracking-tight">
                  Wedding Editor
                </p>
                <p className="text-[10px] text-zinc-600 font-medium tracking-wide uppercase mt-0.5">
                  AI Studio
                </p>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* ── Main Nav ─────────────────────────────────────── */}
        <nav className="flex-1 px-2 py-4 space-y-0.5 overflow-y-auto overflow-x-hidden">
          {!collapsed && <p className="section-label">Main</p>}
          {NAV_ITEMS.map((item) => (
            <SidebarNavItem key={item.to} {...item} collapsed={collapsed} />
          ))}

          <div className="my-3 mx-2 border-t border-white/[0.06]" />

          {!collapsed && <p className="section-label">Tools</p>}
          {TOOL_ITEMS.map((item) => (
            <SidebarNavItem key={item.to} {...item} collapsed={collapsed} />
          ))}
        </nav>

        {/* ── Bottom Nav ───────────────────────────────────── */}
        <div className="px-2 py-3 border-t border-white/[0.06] space-y-0.5">
          {NAV_ITEMS_BOTTOM.map((item) => (
            <SidebarNavItem key={item.to} {...item} collapsed={collapsed} />
          ))}
        </div>

        {/* ── Collapse Toggle ───────────────────────────────── */}
        <button
          type="button"
          onClick={toggleSidebar}
          className={clsx(
            'absolute -right-3 top-[68px] z-30',
            'w-6 h-6 rounded-full glass-panel',
            'flex items-center justify-center text-zinc-500',
            'hover:text-primary-400 hover:border-primary-500/30 hover:shadow-glow-primary',
            'transition-all duration-200 active:scale-95',
          )}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          aria-expanded={!collapsed}
        >
          {collapsed ? (
            <ChevronRight className="w-3 h-3" aria-hidden="true" />
          ) : (
            <ChevronLeft className="w-3 h-3" aria-hidden="true" />
          )}
        </button>
      </motion.aside>
    </div>
  )
}
