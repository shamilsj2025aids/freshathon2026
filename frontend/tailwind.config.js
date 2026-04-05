/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src-market/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['JetBrains Mono', 'monospace'],
        display: ['Bebas Neue', 'sans-serif'],
      },
      colors: {
        ink: '#030303',
        obsidian: '#070707',
        graphite: '#111315',
        pearl: '#f7f7f4',
        emeraldGlow: '#36ff8f',
      },
      boxShadow: {
        glow: '0 0 80px rgba(54, 255, 143, 0.18)',
      },
      backgroundImage: {
        gloss:
          'linear-gradient(180deg, rgba(255,255,255,0.18) 0%, rgba(255,255,255,0.02) 18%, rgba(255,255,255,0.01) 100%)',
      },
    },
  },
  plugins: [],
};
