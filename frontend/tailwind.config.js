/** @type {import('tailwindcss').Config} */
export default {
  content: [
    './index.html',
    './src/**/*.{js,ts,jsx,tsx}',
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        // Brand palette — deep violet + rose gold wedding aesthetic
        brand: {
          50:  '#fdf4ff',
          100: '#fae8ff',
          200: '#f5d0fe',
          300: '#f0abfc',
          400: '#e879f9',
          500: '#d946ef',
          600: '#c026d3',
          700: '#a21caf',
          800: '#86198f',
          900: '#701a75',
          950: '#4a044e',
        },
        rose: {
          gold: '#b76e79',
          light: '#e8b4b8',
        },
        surface: {
          DEFAULT: '#0f0f1a',
          soft:    '#1a1a2e',
          card:    '#16213e',
          border:  '#2a2a4a',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        display: ['Outfit', 'Inter', 'sans-serif'],
      },
      backgroundImage: {
        'gradient-brand': 'linear-gradient(135deg, #d946ef 0%, #b76e79 100%)',
        'gradient-dark':  'linear-gradient(180deg, #0f0f1a 0%, #1a1a2e 100%)',
      },
      boxShadow: {
        'glow-brand': '0 0 20px rgba(217, 70, 239, 0.3)',
        'glow-rose':  '0 0 20px rgba(183, 110, 121, 0.3)',
        'card':       '0 4px 24px rgba(0, 0, 0, 0.4)',
      },
      animation: {
        'fade-in':      'fadeIn 0.3s ease-in-out',
        'slide-in-left': 'slideInLeft 0.3s ease-out',
        'pulse-glow':   'pulseGlow 2s ease-in-out infinite',
      },
      keyframes: {
        fadeIn: {
          '0%':   { opacity: '0', transform: 'translateY(8px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        slideInLeft: {
          '0%':   { opacity: '0', transform: 'translateX(-16px)' },
          '100%': { opacity: '1', transform: 'translateX(0)' },
        },
        pulseGlow: {
          '0%, 100%': { boxShadow: '0 0 10px rgba(217, 70, 239, 0.2)' },
          '50%':      { boxShadow: '0 0 30px rgba(217, 70, 239, 0.5)' },
        },
      },
    },
  },
  plugins: [],
}
