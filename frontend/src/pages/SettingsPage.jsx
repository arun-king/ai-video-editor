import { Settings as SettingsIcon } from 'lucide-react'

export default function SettingsPage() {
  return (
    <div className="space-y-6 animate-fade-in max-w-2xl">
      <div>
        <h1 className="font-display text-3xl font-bold text-white">Settings</h1>
        <p className="text-gray-500 mt-1">
          App preferences and account options.
        </p>
      </div>

      <div className="glass-card p-8 text-center space-y-3">
        <div className="mx-auto w-14 h-14 rounded-2xl bg-surface-elevated flex items-center justify-center border border-surface-border">
          <SettingsIcon className="w-7 h-7 text-gray-400" />
        </div>
        <h2 className="font-display text-xl font-semibold text-white">Coming soon</h2>
        <p className="text-gray-500 text-sm">
          Profile, notifications, and render defaults will live here.
        </p>
      </div>
    </div>
  )
}
