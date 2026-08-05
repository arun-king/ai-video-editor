import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'

import AppLayout from '@components/layout/AppLayout'
import DashboardPage from '@pages/DashboardPage'
import ProjectsPage from '@pages/ProjectsPage'
import UploadsPage from '@pages/UploadsPage'
import MusicPage from '@pages/MusicPage'
import SettingsPage from '@pages/SettingsPage'
import EventWizardPage from '@pages/EventWizardPage'
import NotFoundPage from '@pages/NotFoundPage'
import TimelineEditor from '../components/Timeline/TimelineEditor'

export default function AppRouter() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<AppLayout />}>
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="dashboard" element={<DashboardPage />} />
          <Route path="projects" element={<ProjectsPage />} />
          <Route path="event" element={<EventWizardPage />} />
          <Route path="uploads" element={<UploadsPage />} />
          <Route path="music" element={<MusicPage />} />
          <Route path="settings" element={<SettingsPage />} />
        </Route>

        {/* Sidebar "Timeline" and legacy /editor both open the editor */}
        <Route path="/timeline" element={<TimelineEditor />} />
        <Route path="/editor" element={<TimelineEditor />} />

        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </BrowserRouter>
  )
}
