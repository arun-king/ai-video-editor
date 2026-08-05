import { useEffect, useRef, useState } from 'react'
import { ChevronDown, Check } from 'lucide-react'
import { clsx } from 'clsx'

/**
 * Custom select that avoids native <option> white-on-white on Windows dark UIs.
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
  const rootRef = useRef(null)

  const selected = options.find((o) => String(o.value) === String(value))

  useEffect(() => {
    if (!open) return
    const onDoc = (e) => {
      if (!rootRef.current?.contains(e.target)) setOpen(false)
    }
    const onKey = (e) => {
      if (e.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', onDoc)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDoc)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  return (
    <div ref={rootRef} className={clsx('relative min-w-[220px] flex-1', className)}>
      <button
        type="button"
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className={clsx(
          'w-full flex items-center justify-between gap-2 rounded-lg border border-surface-border',
          'bg-surface-elevated px-3 py-2.5 text-sm text-left',
          'hover:border-brand-500/40 focus:outline-none focus:ring-2 focus:ring-brand-500/40',
          'disabled:opacity-50 disabled:cursor-not-allowed',
        )}
      >
        <span className={selected ? 'text-white truncate' : 'text-gray-500 truncate'}>
          {selected?.label || placeholder}
        </span>
        <ChevronDown className={clsx('w-4 h-4 text-gray-400 shrink-0 transition-transform', open && 'rotate-180')} />
      </button>

      {open && (
        <ul
          role="listbox"
          className="absolute z-50 mt-1 w-full max-h-64 overflow-auto rounded-lg border border-surface-border bg-[#151820] shadow-xl py-1"
        >
          <li>
            <button
              type="button"
              role="option"
              aria-selected={!value}
              className="w-full text-left px-3 py-2 text-sm text-gray-400 hover:bg-white/5 hover:text-white"
              onClick={() => {
                onChange?.('')
                setOpen(false)
              }}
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
                    'w-full text-left px-3 py-2 text-sm flex items-center justify-between gap-2',
                    active
                      ? 'bg-brand-500/20 text-white'
                      : 'text-gray-200 hover:bg-white/5 hover:text-white',
                  )}
                  onClick={() => {
                    onChange?.(opt.value)
                    setOpen(false)
                  }}
                >
                  <span className="truncate">{opt.label}</span>
                  {active && <Check className="w-3.5 h-3.5 text-brand-400 shrink-0" />}
                </button>
              </li>
            )
          })}
          {!options.length && (
            <li className="px-3 py-2 text-sm text-gray-500">No projects yet</li>
          )}
        </ul>
      )}
    </div>
  )
}
