import { Bell, User } from 'lucide-react'

export default function Topbar() {
  return (
    <header className="h-16 border-b border-surface-border bg-surface-card/60 backdrop-blur-sm flex items-center justify-between px-6 flex-shrink-0">
      {/* Left spacer */}
      <div />

      {/* ── Right controls ────────────────────────────────── */}
      <div className="flex items-center gap-3">
        {/* Notification bell */}
        <button
          id="topbar-notifications"
          className="relative w-9 h-9 rounded-xl flex items-center justify-center text-gray-400 hover:text-white hover:bg-white/5 transition-all duration-150"
          aria-label="Notifications"
        >
          <Bell className="w-5 h-5" />
          <span className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-brand-500" />
        </button>

        {/* Static user avatar placeholder */}
        <div className="flex items-center gap-2.5 px-3 py-1.5 rounded-xl">
          <div className="w-8 h-8 rounded-lg bg-gradient-brand flex items-center justify-center text-white shadow-glow-brand">
            <User className="w-4 h-4" />
          </div>
          <span className="text-sm font-medium text-gray-300 hidden sm:block">User</span>
        </div>
      </div>
    </header>
  )
}
