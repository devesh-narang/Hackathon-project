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
        'rounded-[4px] border border-[#1c2a2d] bg-[#0a1012] text-[#e6f2ef] whitespace-pre-wrap break-words',
        compact ? 'p-2.5 text-xs leading-6' : 'min-h-[172px] p-4 text-[13.5px] leading-7',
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
              'mx-0.5 inline-flex items-center gap-1.5 rounded-[2px] border border-[#2af5c8] bg-[#2af5c8]/10 px-2.5 py-0.5 align-baseline font-mono text-[11.5px] font-semibold tracking-tight text-[#2af5c8]',
            )}
          >
            <span className="size-1.5 shrink-0 rounded-full bg-[#2af5c8]" aria-hidden="true" />
            <span>
              {label}
              {suffix && <span className="font-medium text-[#7a948f]">{suffix}</span>}
            </span>
          </span>
        )
      })}
    </div>
  )
}
