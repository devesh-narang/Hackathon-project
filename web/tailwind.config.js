export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        field: 'var(--field)',
        dossier: 'var(--dossier)',
        raised: 'var(--raised)',
        paper: 'var(--paper)',
        text: 'var(--text)',
        ink: 'var(--ink)',
        muted: 'var(--muted)',
        border: 'var(--border)',
        tape: 'var(--tape)',
        'tape-text': 'var(--tape-text)',
        'ink-muted': 'var(--ink-muted)',
        ok: 'var(--ok)',
      },
      fontFamily: {
        display: ['Eczar', 'serif'],
        body: ['Hind', 'sans-serif'],
        mono: ['Hind', 'sans-serif'],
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
