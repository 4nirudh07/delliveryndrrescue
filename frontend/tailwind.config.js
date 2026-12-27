export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"IBM Plex Sans"', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
        mono: ['"IBM Plex Mono"', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      colors: {
        canvas: '#f4f3ef',
        paper: '#ffffff',
        ink: '#1c1917',
        muted: '#6b675f',
        line: '#e3e0d8',
        signal: {
          DEFAULT: '#b45309',
          dark: '#92400e',
          rust: '#c2410c',
          soft: '#fff4ed',
          border: '#f5d0b5',
        },
        pine: {
          DEFAULT: '#166534',
          soft: '#effaf3',
          border: '#bbf7d0',
        },
        brick: {
          DEFAULT: '#9f1239',
          soft: '#fff1f2',
          border: '#fecdd3',
        },
      },
    },
  },
  plugins: [],
}
