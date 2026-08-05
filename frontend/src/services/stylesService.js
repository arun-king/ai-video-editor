import api from './api'

const FALLBACK_STYLES = [
  {
    id: 'cinematic',
    name: 'Cinematic',
    description: 'Film look with teal-orange grade, grain, and punch-ins.',
    tags: ['film', 'dramatic'],
  },
  {
    id: 'romantic',
    name: 'Romantic',
    description: 'Soft glows, warm blooms, and gentle dissolves.',
    tags: ['soft', 'warm'],
  },
  {
    id: 'luxury_wedding',
    name: 'Luxury wedding',
    description: 'Elegant slow zooms and warm premium grading.',
    tags: ['wedding', 'elegant'],
  },
  {
    id: 'traditional',
    name: 'Traditional',
    description: 'Clean ceremonial cuts with warm classic tones.',
    tags: ['classic'],
  },
  {
    id: 'instagram_reel',
    name: 'Instagram reel',
    description: 'Snappy vertical cuts locked tightly to the beat.',
    tags: ['social', 'fast'],
  },
]

const stylesService = {
  async list() {
    try {
      const { data } = await api.get('/styles')
      const styles = data.styles || data.items || []
      return styles.length ? styles : FALLBACK_STYLES
    } catch {
      return FALLBACK_STYLES
    }
  },
}

export default stylesService
export { FALLBACK_STYLES }
