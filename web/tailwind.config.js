// Colours and faces come from src/index.css (see the design notes at the top of that file).
// The spacing scale is Tailwind's default on purpose: an earlier custom scale made `leading-6`
// a 64 px line height and doubled most gaps.
export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        paper: 'var(--paper)',
        ink: 'var(--ink)',
        'ink-2': 'var(--ink-2)',
        rule: 'var(--rule)',
        desk: 'var(--desk)',
        pen: 'var(--pen)',
        'pen-deep': 'var(--pen-deep)',
        'on-pen': 'var(--on-pen)',
        'on-pen-2': 'var(--on-pen-2)',
        toner: 'var(--toner)',
        marker: 'var(--marker)',
        alert: 'var(--alert)',
        // Names the shadcn/ui primitives in src/components/ui still use.
        page: 'var(--paper)',
        panel: 'var(--paper)',
        muted: 'var(--ink-2)',
        border: 'var(--rule)',
        dim: 'var(--desk)',
        'ink-blue': 'var(--pen)',
        'ink-on-blue': 'var(--on-pen)',
        stamp: 'var(--pen)',
        destructive: 'var(--alert)',
      },
      fontFamily: {
        display: ['Eczar', 'serif'],
        body: ['Hind', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
