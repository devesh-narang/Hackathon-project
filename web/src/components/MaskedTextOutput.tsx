import { cn } from '@/lib/utils'

interface MaskedTextOutputProps {
  maskedText: string
  /** Smaller box, for the comparison grid. */
  compact?: boolean
}

const TOKEN_PATTERN = /(\[[A-Z][A-Z0-9_]*(?:_\d+|:[a-zA-Z0-9_-]+)?\])/g
const EXACT_TOKEN_PATTERN = /^\[([A-Z][A-Z0-9_]*?)(?:_\d+|:[a-zA-Z0-9_-]+)?\]$/

const CHIP_STYLES: Record<string, string> = {
  AADHAAR: 'bg-rose-100 text-rose-900 border-rose-300 dark:bg-rose-950/70 dark:text-rose-200 dark:border-rose-800',
  PAN: 'bg-indigo-100 text-indigo-900 border-indigo-300 dark:bg-indigo-950/70 dark:text-indigo-200 dark:border-indigo-800',
  UPI: 'bg-emerald-100 text-emerald-900 border-emerald-300 dark:bg-emerald-950/70 dark:text-emerald-200 dark:border-emerald-800',
  PHONE: 'bg-sky-100 text-sky-900 border-sky-300 dark:bg-sky-950/70 dark:text-sky-200 dark:border-sky-800',
  EMAIL: 'bg-cyan-100 text-cyan-900 border-cyan-300 dark:bg-cyan-950/70 dark:text-cyan-200 dark:border-cyan-800',
  ACCOUNT: 'bg-amber-100 text-amber-900 border-amber-300 dark:bg-amber-950/70 dark:text-amber-200 dark:border-amber-800',
  CARD: 'bg-orange-100 text-orange-900 border-orange-300 dark:bg-orange-950/70 dark:text-orange-200 dark:border-orange-800',
  OTP: 'bg-purple-100 text-purple-900 border-purple-300 dark:bg-purple-950/70 dark:text-purple-200 dark:border-purple-800',
  NAME: 'bg-violet-100 text-violet-900 border-violet-300 dark:bg-violet-950/70 dark:text-violet-200 dark:border-violet-800',
  ADDRESS: 'bg-teal-100 text-teal-900 border-teal-300 dark:bg-teal-950/70 dark:text-teal-200 dark:border-teal-800',
  DOB: 'bg-pink-100 text-pink-900 border-pink-300 dark:bg-pink-950/70 dark:text-pink-200 dark:border-pink-800',
}

const DEFAULT_CHIP_STYLE =
  'bg-slate-100 text-slate-900 border-slate-300 dark:bg-slate-800 dark:text-slate-100 dark:border-slate-700'

export function MaskedTextOutput({ maskedText, compact = false }: MaskedTextOutputProps) {
  const parts = maskedText.split(TOKEN_PATTERN)

  return (
    <div
      className={cn(
        'rounded-lg border bg-muted/20 leading-relaxed whitespace-pre-wrap break-words',
        compact ? 'p-2.5 text-xs' : 'min-h-[140px] p-4 text-sm',
      )}
    >
      {parts.map((part, idx) => {
        const match = EXACT_TOKEN_PATTERN.exec(part)
        if (!match) {
          return <span key={`text-${idx}`}>{part}</span>
        }

        const label = match[1]
        const chipClass = CHIP_STYLES[label] ?? DEFAULT_CHIP_STYLE

        return (
          <span
            key={`chip-${idx}-${part}`}
            className={cn(
              'mx-0.5 inline-flex items-center rounded-md border px-1.5 py-0.5 font-mono text-xs font-semibold align-baseline',
              chipClass,
            )}
          >
            {part}
          </span>
        )
      })}
    </div>
  )
}
