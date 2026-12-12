export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        page: 'var(--page)',
        panel: 'var(--panel)',
        ink: 'var(--ink)',
        muted: 'var(--muted)',
        dim: 'var(--dim)',
        mint: 'var(--mint)',
        line: 'var(--line)',
        'line-soft': 'var(--line-soft)',
        track: 'var(--track)',
        bar: 'var(--bar)',
        'ink-muted': 'var(--ink-muted)',
        ghost: 'var(--ghost)',
      },
      fontFamily: {
        display: ['Michroma', 'sans-serif'],
        body: ['DM Sans', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      },
      borderRadius: {
        hud: 'var(--radius-hud)',
      },
      spacing: {
        1: 'var(--space-1)',
        2: 'var(--space-2)',
        3: 'var(--space-3)',
        4: 'var(--space-4)',
        5: 'var(--space-5)',
        6: 'var(--space-6)',
        12: 'calc(var(--space-5))',
        16: 'calc(var(--space-6))',
        20: 'calc(var(--space-6) + var(--space-2))',
        28: 'calc(var(--space-6) + var(--space-4))',
      },
    },
  },
  plugins: [],
}
