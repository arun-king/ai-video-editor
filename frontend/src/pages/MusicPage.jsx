import { Music2, Upload } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import Button from '@components/ui/Button'

export default function MusicPage() {
  const navigate = useNavigate()

  return (
    <div className="space-y-6 animate-fade-in max-w-2xl">
      <div>
        <h1 className="font-display text-3xl font-bold text-white">Music</h1>
        <p className="text-gray-500 mt-1">
          Upload wedding tracks for beat detection and timeline sync.
        </p>
      </div>

      <div className="glass-card p-8 text-center space-y-4">
        <div className="mx-auto w-14 h-14 rounded-2xl bg-gradient-brand/20 flex items-center justify-center">
          <Music2 className="w-7 h-7 text-brand-400" />
        </div>
        <h2 className="font-display text-xl font-semibold text-white">Add music to a project</h2>
        <p className="text-gray-500 text-sm max-w-md mx-auto">
          Use the Uploads page to attach audio to a project. Beat detection runs
          automatically after the upload completes.
        </p>
        <Button className="mt-2" onClick={() => navigate('/uploads')}>
          <Upload className="w-4 h-4" />
          Go to Uploads
        </Button>
      </div>
    </div>
  )
}
