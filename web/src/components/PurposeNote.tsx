import type { RedactPreset } from '@/api'

// What gets written across a copy, like "for KYC only" across a self-attested ID photocopy.
const PURPOSE_NOTE: Record<RedactPreset, string> = {
  ai_prompt: 'Copy for an AI prompt only',
  support_screen: 'Copy for the support screen only',
  log_file: 'Copy for the log file only',
}

/** The purpose, written across the copy in ballpoint with a quick underline. */
export function PurposeNote({ preset }: { preset: RedactPreset }) {
  return (
    <span className="purpose-note">
      {PURPOSE_NOTE[preset]}
      <svg width="100%" height="10" viewBox="0 0 220 10" preserveAspectRatio="none" aria-hidden="true">
        <path
          d="M2 6.5 C 38 2.5, 74 8.5, 112 5 S 186 2.5, 218 6"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
      </svg>
    </span>
  )
}
