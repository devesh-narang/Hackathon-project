import { cn } from '@/lib/utils'

interface MaskedTextOutputProps {
  maskedText: string
  /** Smaller text and no minimum height, for the comparison grid. */
  compact?: boolean
}

const TOKEN_PATTERN = /(\[[A-Z][A-Z0-9_]*(?:_\d+|:[a-zA-Z0-9_-]+)?\])/g
const EXACT_TOKEN_PATTERN = /^\[([A-Z][A-Z0-9_]*?)((?:_\d+|:[a-zA-Z0-9_-]+)?)\]$/

export function MaskedTextOutput({ maskedText, compact = false }: MaskedTextOutputProps) {
  const parts = maskedText.split(TOKEN_PATTERN)

  return (
    <div
      className={cn(
        'rounded-[4px] border border-border bg-page font-body text-ink whitespace-pre-wrap break-words',
        compact ? 'p-2.5 text-sm leading-6' : 'min-h-[172px] p-4 text-base leading-7',
      )}
    >
      {parts.map((part, idx) => {
        const match = EXACT_TOKEN_PATTERN.exec(part)
        if (!match) {
          return <span key={`text-${idx}`}>{part}</span>
        }

        const [, label, suffix] = match
        return (
          <span
            key={`chip-${idx}-${part}`}
            className={cn(
              'mx-0.5 inline-flex items-center gap-1.5 rounded-[2px] border border-stamp bg-stamp/10 px-2.5 py-0.5 align-baseline font-body text-sm font-semibold text-stamp',
            )}
          >
            <span className="size-1.5 shrink-0 rounded-full bg-stamp" aria-hidden="true" />
            <span>
              {label}
              {suffix && <span className="font-medium text-muted">{suffix}</span>}
            </span>
          </span>
        )
      })}
    </div>
  )
}
