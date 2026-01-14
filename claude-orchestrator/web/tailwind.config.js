/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Claude Code dark theme
        'cc-bg': '#1a1a1a',
        'cc-surface': '#242424',
        'cc-surface-hover': '#2a2a2a',
        'cc-border': '#333333',
        'cc-text': '#e5e5e5',
        'cc-text-muted': '#888888',
        'cc-accent': '#d97706', // Orange accent
        'cc-accent-hover': '#f59e0b',
        'cc-success': '#22c55e',
        'cc-error': '#ef4444',
        'cc-warning': '#eab308',
        'cc-info': '#3b82f6',
      },
      fontFamily: {
        'mono': ['JetBrains Mono', 'Menlo', 'Monaco', 'Consolas', 'monospace'],
        'sans': ['Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
