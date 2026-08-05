import { useCallback, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { motion, AnimatePresence } from 'framer-motion'
import { ChevronDown, Check } from 'lucide-react'
import { clsx } from 'clsx'

const MENU_GAP = 6

/**
 * Custom select that avoids native <option> white-on-white on Windows dark UIs.
 * Menu renders in a portal so it isn't clipped by glass-card stacking contexts.
 */
export default function DarkSelect({
  value = '',
  onChange,
  options = [],
  placeholder = 'Select…',
  className = '',
  disabled = false,
}) {
  const [open, setOpen] = useState(false)
  const [menuStyle, setMenuStyle] = useState(null)
  const rootRef = useRef(null)
  const buttonRef = useRef(null)

  const selected = options.find((o) => String(o.value) === String(value))

  const updateMenuPosition = useCallback(() => {
    const btn = buttonRef.current
    if (!btn) return

    const rect = btn.getBoundingClientRect()
    const menuMaxHeight = 256
    const spaceBelow = window.innerHeight - rect.bottom - MENU_GAP
    const spaceAbove = rect.top - MENU_GAP
    const openUp = spaceBelow < menuMaxHeight && spaceAbove > spaceBelow

    setMenuStyle({
      position: 'fixed',
      left: rect.left,
      width: rect.width,
      top: openUp ? undefined : rect.bottom + MENU_GAP,
      bottom: openUp ? window.innerHeight - rect.top + MENU_GAP : undefined,
      maxHeight: Math.min(menuMaxHeight, openUp ? spaceAbove : spaceBelow),
      zIndex: 9999,
    })
  }, [])

  useEffect(() => {
    if (!open) return

    updateMenuPosition()

    const onDoc = (e) => {
      if (!rootRef.current?.contains(e.target) && !e.target.closest?.('[data-dark-select-menu]')) {
        setOpen(false)
      }
    }
    const onKey = (e) => { if (e.key === 'Escape') setOpen(false) }
    const onLayout = () => updateMenuPosition()

    document.addEventListener('mousedown', onDoc)
    document.addEventListener('keydown', onKey)
    window.addEventListener('resize', onLayout)
    window.addEventListener('scroll', onLayout, true)

    return () => {
      document.removeEventListener('mousedown', onDoc)
      document.removeEventListener('keydown', onKey)
      window.removeEventListener('resize', onLayout)
      window.removeEventListener('scroll', onLayout, true)
    }
  }, [open, updateMenuPosition])

  const menu = (
    <AnimatePresence>
      {open && menuStyle && (
        <motion.ul
          role="listbox"
          data-dark-select-menu
          initial={{ opacity: 0, y: menuStyle.bottom ? 4 : -4, scale: 0.98 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: menuStyle.bottom ? 4 : -4, scale: 0.98 }}
          transition={{ duration: 0.15 }}
          style={menuStyle}
          className="overflow-auto rounded-xl border border-white/[0.12] bg-surface-card backdrop-blur-xl shadow-elevated py-1.5"
        >
          <li>
            <button
              type="button"
              role="option"
              aria-selected={!value}
              className="w-full text-left px-3.5 py-2 text-sm text-zinc-500 hover:bg-white/[0.05] hover:text-zinc-200 rounded-lg mx-auto max-w-[calc(100%-8px)]"
              onClick={() => { onChange?.(''); setOpen(false) }}
            >
              {placeholder}
            </button>
          </li>
          {options.map((opt) => {
            const active = String(opt.value) === String(value)
            return (
              <li key={opt.value}>
                <button
                  type="button"
                  role="option"
                  aria-selected={active}
                  className={clsx(
                    'w-full text-left px-3.5 py-2 text-sm flex items-center justify-between gap-2 rounded-lg mx-auto max-w-[calc(100%-8px)]',
                    active ? 'bg-primary-500/15 text-white' : 'text-zinc-300 hover:bg-white/[0.05] hover:text-white',
                  )}
                  onClick={() => { onChange?.(opt.value); setOpen(false) }}
                >
                  <span className="truncate">{opt.label}</span>
                  {active && <Check className="w-3.5 h-3.5 text-primary-400 shrink-0" />}
                </button>
              </li>
            )
          })}
          {!options.length && (
            <li className="px-3.5 py-2 text-sm text-zinc-600">No projects yet</li>
          )}
        </motion.ul>
      )}
    </AnimatePresence>
  )

  return (
    <div ref={rootRef} className={clsx('relative min-w-[220px] flex-1', className)}>
      <button
        ref={buttonRef}
        type="button"
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className={clsx(
          'w-full flex items-center justify-between gap-2 rounded-xl border border-white/[0.08]',
          'bg-surface-elevated px-3 py-2.5 text-sm text-left',
          'hover:border-primary-500/30 focus:outline-none focus:ring-2 focus:ring-primary-500/30',
          'disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-150',
          open && 'border-primary-500/40 ring-2 ring-primary-500/20',
        )}
      >
        <span className={selected ? 'text-white truncate' : 'text-zinc-600 truncate'}>
          {selected?.label || placeholder}
        </span>
        <ChevronDown className={clsx('w-4 h-4 text-zinc-600 shrink-0 transition-transform duration-200', open && 'rotate-180')} />
      </button>

      {typeof document !== 'undefined' && createPortal(menu, document.body)}
    </div>
  )
}
