import { cn } from '@/lib/utils'

interface MaskedTextOutputProps {
  maskedText: string
}

const TOKEN_PATTERN = /(\[[A-Z][A-Z0-9_]*(?:_\d+|:[a-zA-Z0-9_-]+)?\])/g
const EXACT_TOKEN_PATTERN = /^\[([A-Z][A-Z0-9_]*?)((?:_\d+|:[a-zA-Z0-9_-]+)?)\]$/

export function MaskedTextOutput({ maskedText }: MaskedTextOutputProps) {
  const parts = maskedText.split(TOKEN_PATTERN)

  return (
    <div className="min-h-[172px] rounded-[4px] border border-border bg-dossier p-4 font-body text-base leading-7 text-text whitespace-pre-wrap break-words">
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
              'mx-0.5 inline-flex items-center gap-1.5 rounded-[2px] border border-tape bg-tape/10 px-2.5 py-0.5 align-baseline font-body text-sm font-semibold text-tape-text',
            )}
          >
            <span className="size-1.5 shrink-0 rounded-full bg-tape" aria-hidden="true" />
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
