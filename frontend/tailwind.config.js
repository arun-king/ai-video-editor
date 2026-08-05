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
        surface: {
          DEFAULT: '#09090B',
          soft:    '#111113',
          card:    '#18181B',
          border:  'rgba(255,255,255,0.08)',
          elevated:'#1F1F23',
          hover:   '#27272A',
        },
        primary: {
          DEFAULT: '#2563EB',
          50:  '#EFF6FF',
          100: '#DBEAFE',
          200: '#BFDBFE',
          300: '#93C5FD',
          400: '#60A5FA',
          500: '#2563EB',
          600: '#1D4ED8',
          700: '#1E40AF',
          800: '#1E3A8A',
          900: '#1E3A8A',
        },
        accent: {
          DEFAULT: '#7C3AED',
          400: '#A78BFA',
          500: '#7C3AED',
          600: '#6D28D9',
        },
        success: { DEFAULT: '#22C55E', muted: '#22C55E20' },
        warning: { DEFAULT: '#F59E0B', muted: '#F59E0B20' },
        danger:  { DEFAULT: '#EF4444', muted: '#EF444420' },
        // Backward-compatible aliases (existing components keep working)
        brand: {
          400: '#60A5FA',
          500: '#2563EB',
          600: '#1D4ED8',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        display: ['Inter', 'system-ui', 'sans-serif'],
      },
      borderRadius: {
        '2xl': '16px',
        '3xl': '20px',
      },
      borderColor: {
        DEFAULT: 'rgba(255,255,255,0.08)',
      },
      boxShadow: {
        'soft':    '0 1px 3px rgba(0,0,0,0.4), 0 4px 16px rgba(0,0,0,0.3)',
        'card':    '0 4px 24px rgba(0,0,0,0.5)',
        'elevated':'0 8px 32px rgba(0,0,0,0.6)',
        'glow-primary': '0 0 24px rgba(37,99,235,0.35)',
        'glow-accent':  '0 0 24px rgba(124,58,237,0.35)',
        // Legacy alias
        'glow-brand': '0 0 24px rgba(37,99,235,0.35)',
      },
      backgroundImage: {
        'gradient-primary': 'linear-gradient(135deg, #2563EB 0%, #7C3AED 100%)',
        'gradient-subtle':  'linear-gradient(180deg, #111113 0%, #09090B 100%)',
        'gradient-radial':  'radial-gradient(ellipse at top, rgba(37,99,235,0.08) 0%, transparent 60%)',
        // Legacy alias
        'gradient-brand': 'linear-gradient(135deg, #2563EB 0%, #7C3AED 100%)',
      },
      backdropBlur: {
        xs: '4px',
        glass: '12px',
      },
      animation: {
        'fade-in':        'fadeIn 0.35s ease-out',
        'fade-up':        'fadeUp 0.4s ease-out',
        'slide-in-left':  'slideInLeft 0.3s ease-out',
        'slide-in-right': 'slideInRight 0.3s ease-out',
        'scale-in':       'scaleIn 0.25s ease-out',
        'shimmer':        'shimmer 2s linear infinite',
        'pulse-soft':     'pulseSoft 2s ease-in-out infinite',
        'float':          'float 3s ease-in-out infinite',
      },
      keyframes: {
        fadeIn: {
          '0%':   { opacity: '0' },
          '100%': { opacity: '1' },
        },
        fadeUp: {
          '0%':   { opacity: '0', transform: 'translateY(12px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        slideInLeft: {
          '0%':   { opacity: '0', transform: 'translateX(-16px)' },
          '100%': { opacity: '1', transform: 'translateX(0)' },
        },
        slideInRight: {
          '0%':   { opacity: '0', transform: 'translateX(16px)' },
          '100%': { opacity: '1', transform: 'translateX(0)' },
        },
        scaleIn: {
          '0%':   { opacity: '0', transform: 'scale(0.95)' },
          '100%': { opacity: '1', transform: 'scale(1)' },
        },
        shimmer: {
          '0%':   { backgroundPosition: '-200% 0' },
          '100%': { backgroundPosition: '200% 0' },
        },
        pulseSoft: {
          '0%, 100%': { opacity: '1' },
          '50%':       { opacity: '0.6' },
        },
        float: {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%':       { transform: 'translateY(-4px)' },
        },
      },
      transitionTimingFunction: {
        'smooth': 'cubic-bezier(0.4, 0, 0.2, 1)',
        'spring': 'cubic-bezier(0.34, 1.56, 0.64, 1)',
      },
    },
  },
  plugins: [],
}
