import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { clsx } from 'clsx'
import {
  Settings as SettingsIcon,
  User,
  Sparkles,
  Palette,
  HardDrive,
  Bell,
  Keyboard,
  Moon,
  Sun,
  Film,
  Volume2,
} from 'lucide-react'
import { useUIStore } from '@store/uiStore'

const TABS = [
  { id: 'general',       label: 'General',       icon: User      },
  { id: 'ai',            label: 'AI',            icon: Sparkles  },
  { id: 'appearance',    label: 'Appearance',    icon: Palette   },
  { id: 'storage',       label: 'Storage',       icon: HardDrive },
  { id: 'notifications', label: 'Notifications', icon: Bell      },
  { id: 'shortcuts',     label: 'Shortcuts',     icon: Keyboard  },
]

const SHORTCUTS = [
  { keys: ['⌘', 'K'], action: 'Search' },
  { keys: ['Space'],  action: 'Play / Pause timeline' },
  { keys: ['⌘', 'S'], action: 'Save project' },
  { keys: ['⌘', 'E'], action: 'Export reel' },
  { keys: ['⌘', 'Z'], action: 'Undo' },
  { keys: ['⌘', '⇧', 'Z'], action: 'Redo' },
]

const panelMotion = {
  initial: { opacity: 0, x: 12 },
  animate: { opacity: 1, x: 0 },
  exit:    { opacity: 0, x: -12 },
  transition: { duration: 0.25, ease: [0.4, 0, 0.2, 1] },
}

export default function SettingsPage() {
  const [activeTab, setActiveTab] = useState('general')

  // Local placeholder state — visual only, no backend
  const [autoSave, setAutoSave]           = useState(true)
  const [emailNotifs, setEmailNotifs]     = useState(false)
  const [pushNotifs, setPushNotifs]       = useState(true)
  const [aiHighlights, setAiHighlights]   = useState(true)
  const [aiColorGrade, setAiColorGrade]   = useState(true)
  const [aiSubtitles, setAiSubtitles]     = useState(false)

  const theme            = useUIStore((s) => s.theme)
  const toggleTheme      = useUIStore((s) => s.toggleTheme)
  const sidebarCollapsed = useUIStore((s) => s.sidebarCollapsed)
  const setSidebarCollapsed = useUIStore((s) => s.setSidebarCollapsed)

  return (
    <div className="space-y-8 max-w-5xl">
      {/* ── Header ─────────────────────────────────────────── */}
      <div>
        <p className="text-xs font-semibold uppercase tracking-widest text-zinc-500 mb-2">
          Preferences
        </p>
        <div className="flex items-start gap-4">
          <div className="w-12 h-12 rounded-2xl bg-surface-elevated border border-white/[0.08] flex items-center justify-center flex-shrink-0">
            <SettingsIcon className="w-6 h-6 text-zinc-400" aria-hidden="true" />
          </div>
          <div>
            <h1 className="text-2xl lg:text-3xl font-bold text-white tracking-tight">Settings</h1>
            <p className="text-zinc-500 text-sm mt-1.5">
              App preferences and account options.
            </p>
          </div>
        </div>
      </div>

      <div className="flex flex-col lg:flex-row gap-6">
        {/* ── Tab sidebar ────────────────────────────────────── */}
        <nav
          className="lg:w-52 flex-shrink-0 flex lg:flex-col gap-1 overflow-x-auto pb-1 lg:pb-0"
          aria-label="Settings sections"
        >
          {TABS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setActiveTab(id)}
              aria-current={activeTab === id ? 'page' : undefined}
              className={clsx(
                'flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl text-sm font-medium whitespace-nowrap',
                'transition-all duration-150 text-left flex-shrink-0',
                activeTab === id
                  ? 'bg-primary-500/10 text-primary-400 border border-primary-500/20'
                  : 'text-zinc-500 hover:text-zinc-300 hover:bg-white/[0.04] border border-transparent',
              )}
            >
              <Icon className="w-4 h-4 flex-shrink-0" aria-hidden="true" />
              {label}
            </button>
          ))}
        </nav>

        {/* ── Panel content ──────────────────────────────────── */}
        <div className="flex-1 min-w-0">
          <AnimatePresence mode="wait">
            <motion.div
              key={activeTab}
              {...panelMotion}
              className="glass-card p-6 lg:p-8 space-y-6"
            >
              {activeTab === 'general' && (
                <SettingsSection title="General" desc="Basic workspace preferences.">
                  <SettingRow
                    label="Auto-save projects"
                    desc="Automatically save changes while editing."
                  >
                    <Toggle checked={autoSave} onChange={setAutoSave} label="Auto-save projects" />
                  </SettingRow>
                  <SettingRow label="Default export quality" desc="Preferred resolution for new exports.">
                    <select className="input-field py-2 text-sm w-40" defaultValue="1080p" aria-label="Default export quality">
                      <option value="720p">720p HD</option>
                      <option value="1080p">1080p Full HD</option>
                      <option value="2k">2K</option>
                      <option value="4k">4K Ultra HD</option>
                    </select>
                  </SettingRow>
                  <SettingRow label="Language" desc="Interface display language.">
                    <select className="input-field py-2 text-sm w-40" defaultValue="en" aria-label="Language">
                      <option value="en">English</option>
                      <option value="hi">Hindi</option>
                    </select>
                  </SettingRow>
                </SettingsSection>
              )}

              {activeTab === 'ai' && (
                <SettingsSection title="AI" desc="Configure AI-powered editing features.">
                  <SettingRow label="Auto Highlight" desc="Detect and rank the best wedding moments." icon={Sparkles}>
                    <Toggle checked={aiHighlights} onChange={setAiHighlights} label="Auto Highlight" />
                  </SettingRow>
                  <SettingRow label="Color Grade" desc="Apply cinematic color looks automatically." icon={Palette}>
                    <Toggle checked={aiColorGrade} onChange={setAiColorGrade} label="Color Grade" />
                  </SettingRow>
                  <SettingRow label="Subtitle Generator" desc="Auto-generate captions from speech." icon={Film}>
                    <Toggle checked={aiSubtitles} onChange={setAiSubtitles} label="Subtitle Generator" />
                  </SettingRow>
                  <SettingRow label="Voice Cleanup" desc="Reduce background noise in dialogue." icon={Volume2}>
                    <Toggle checked={false} onChange={() => {}} label="Voice Cleanup" disabled />
                  </SettingRow>
                </SettingsSection>
              )}

              {activeTab === 'appearance' && (
                <SettingsSection title="Appearance" desc="Customize the look and feel of the editor.">
                  <SettingRow label="Theme" desc="Switch between dark and light mode.">
                    <button
                      type="button"
                      onClick={toggleTheme}
                      className={clsx(
                        'inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-sm font-medium border',
                        'transition-all duration-150 active:scale-95',
                        'border-white/[0.1] bg-surface-soft hover:bg-white/[0.04]',
                      )}
                      aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
                    >
                      {theme === 'dark' ? (
                        <>
                          <Moon className="w-4 h-4 text-primary-400" aria-hidden="true" />
                          Dark
                        </>
                      ) : (
                        <>
                          <Sun className="w-4 h-4 text-warning" aria-hidden="true" />
                          Light
                        </>
                      )}
                    </button>
                  </SettingRow>
                  <SettingRow label="Collapsed sidebar" desc="Start with the navigation sidebar minimized.">
                    <Toggle
                      checked={sidebarCollapsed}
                      onChange={setSidebarCollapsed}
                      label="Collapsed sidebar"
                    />
                  </SettingRow>
                </SettingsSection>
              )}

              {activeTab === 'storage' && (
                <SettingsSection title="Storage" desc="Manage local cache and uploaded media.">
                  <div className="space-y-4">
                    <StorageMeter label="Project files" used={12.4} total={18} unit="GB" />
                    <StorageMeter label="Render cache" used={2.1} total={5} unit="GB" />
                    <StorageMeter label="AI model cache" used={1.8} total={4} unit="GB" />
                  </div>
                  <p className="text-xs text-zinc-600 pt-2">
                    Storage figures are estimates. Cloud sync coming soon.
                  </p>
                </SettingsSection>
              )}

              {activeTab === 'notifications' && (
                <SettingsSection title="Notifications" desc="Choose how you receive updates.">
                  <SettingRow label="Email notifications" desc="Receive export and render status by email.">
                    <Toggle checked={emailNotifs} onChange={setEmailNotifs} label="Email notifications" />
                  </SettingRow>
                  <SettingRow label="Push notifications" desc="Browser alerts for completed AI jobs.">
                    <Toggle checked={pushNotifs} onChange={setPushNotifs} label="Push notifications" />
                  </SettingRow>
                  <SettingRow label="Processing alerts" desc="Notify when uploads or renders finish.">
                    <Toggle checked={true} onChange={() => {}} label="Processing alerts" disabled />
                  </SettingRow>
                </SettingsSection>
              )}

              {activeTab === 'shortcuts' && (
                <SettingsSection title="Keyboard Shortcuts" desc="Speed up your editing workflow.">
                  <div className="space-y-1">
                    {SHORTCUTS.map(({ keys, action }) => (
                      <div
                        key={action}
                        className="flex items-center justify-between py-2.5 border-b border-white/[0.04] last:border-0"
                      >
                        <span className="text-sm text-zinc-400">{action}</span>
                        <div className="flex items-center gap-1">
                          {keys.map((key) => (
                            <kbd
                              key={key}
                              className="px-2 py-1 rounded-lg bg-surface-elevated border border-white/[0.08] text-[11px] font-medium text-zinc-500 min-w-[28px] text-center"
                            >
                              {key}
                            </kbd>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </SettingsSection>
              )}
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </div>
  )
}

function SettingsSection({ title, desc, children }) {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-white tracking-tight">{title}</h2>
        <p className="text-sm text-zinc-600 mt-1">{desc}</p>
      </div>
      <div className="space-y-1 divide-y divide-white/[0.04]">{children}</div>
    </div>
  )
}

function SettingRow({ label, desc, icon: Icon, children }) {
  return (
    <div className="flex items-center justify-between gap-4 py-4 first:pt-0">
      <div className="flex items-start gap-3 min-w-0">
        {Icon && (
          <div className="w-8 h-8 rounded-lg bg-surface-elevated border border-white/[0.06] flex items-center justify-center flex-shrink-0 mt-0.5">
            <Icon className="w-4 h-4 text-zinc-500" aria-hidden="true" />
          </div>
        )}
        <div className="min-w-0">
          <p className="text-sm font-medium text-zinc-200">{label}</p>
          <p className="text-xs text-zinc-600 mt-0.5 leading-relaxed">{desc}</p>
        </div>
      </div>
      <div className="flex-shrink-0">{children}</div>
    </div>
  )
}

function Toggle({ checked, onChange, label, disabled = false }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={() => !disabled && onChange(!checked)}
      className={clsx(
        'relative w-11 h-6 rounded-full transition-colors duration-200 flex-shrink-0',
        'focus:outline-none focus:ring-2 focus:ring-primary-500/40 focus:ring-offset-2 focus:ring-offset-surface',
        checked ? 'bg-primary-500' : 'bg-surface-elevated border border-white/[0.1]',
        disabled && 'opacity-40 cursor-not-allowed',
      )}
    >
      <motion.span
        layout
        transition={{ type: 'spring', stiffness: 500, damping: 30 }}
        className={clsx(
          'absolute top-0.5 w-5 h-5 rounded-full bg-white shadow-soft',
          checked ? 'left-[22px]' : 'left-0.5',
        )}
      />
    </button>
  )
}

function StorageMeter({ label, used, total, unit }) {
  const pct = Math.round((used / total) * 100)
  return (
    <div>
      <div className="flex items-center justify-between mb-2">
        <span className="text-sm text-zinc-400 flex items-center gap-2">
          <HardDrive className="w-3.5 h-3.5" aria-hidden="true" />
          {label}
        </span>
        <span className="text-xs text-zinc-600 tabular-nums">
          {used} / {total} {unit}
        </span>
      </div>
      <div className="h-2 bg-surface-elevated rounded-full overflow-hidden">
        <motion.div
          className="h-full rounded-full bg-gradient-to-r from-primary-600 to-accent-500"
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.7, ease: [0.4, 0, 0.2, 1] }}
        />
      </div>
    </div>
  )
}
