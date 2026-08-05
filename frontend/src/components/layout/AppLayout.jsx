import { Outlet, useLocation } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import Sidebar from './Sidebar'
import Topbar from './Topbar'

const pageTransition = {
  initial:    { opacity: 0, y: 14 },
  animate:    { opacity: 1, y: 0 },
  exit:       { opacity: 0, y: -8 },
  transition: { duration: 0.32, ease: [0.4, 0, 0.2, 1] },
}

/**
 * AppLayout — the main shell for all authenticated pages.
 * Renders Sidebar + Topbar + page content via <Outlet />.
 */
export default function AppLayout() {
  const location = useLocation()

  return (
    <div className="flex h-screen overflow-hidden bg-surface bg-gradient-subtle">
      {/* Ambient background glow */}
      <div
        className="pointer-events-none fixed inset-0 bg-gradient-radial opacity-60"
        aria-hidden="true"
      />

      {/* ── Sidebar ───────────────────────────────────────── */}
      <Sidebar />

      {/* ── Main Area ─────────────────────────────────────── */}
      <div className="relative flex flex-col flex-1 min-w-0 overflow-hidden z-10">
        <Topbar />

        {/* Page content */}
        <main className="flex-1 overflow-y-auto overflow-x-hidden">
          <div className="mx-auto w-full max-w-[1600px] px-6 py-8 lg:px-8 lg:py-10">
            <AnimatePresence mode="wait">
              <motion.div
                key={location.pathname}
                initial={pageTransition.initial}
                animate={pageTransition.animate}
                exit={pageTransition.exit}
                transition={pageTransition.transition}
              >
                <Outlet />
              </motion.div>
            </AnimatePresence>
          </div>
        </main>
      </div>
    </div>
  )
}
