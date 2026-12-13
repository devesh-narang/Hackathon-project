// Colours and faces come from src/index.css (see the design notes at the top of that file).
// The spacing scale is Tailwind's default on purpose: an earlier custom scale made `leading-6`
// a 64 px line height and doubled most gaps.
export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        field: 'var(--field)',
        'on-field': 'var(--on-field)',
        'on-field-2': 'var(--on-field-2)',
        paper: 'var(--paper)',
        ink: 'var(--ink)',
        'ink-2': 'var(--ink-2)',
        rule: 'var(--rule)',
        tint: 'var(--tint)',
        accent: 'var(--accent)',
        'accent-light': 'var(--accent-light)',
        steel: 'var(--steel)',
        alert: 'var(--alert)',
      },
      fontFamily: {
        display: ['"Anek Latin"', '"Anek Devanagari"', 'sans-serif'],
        body: ['"Anek Latin"', '"Anek Devanagari"', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
