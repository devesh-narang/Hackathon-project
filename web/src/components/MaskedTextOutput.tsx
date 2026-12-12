import { cn } from '@/lib/utils'

interface MaskedTextOutputProps {
  maskedText: string
}

const TOKEN_PATTERN = /(\[[A-Z][A-Z0-9_]*(?:_\d+|:[a-zA-Z0-9_-]+)?\])/g
const EXACT_TOKEN_PATTERN = /^\[([A-Z][A-Z0-9_]*?)((?:_\d+|:[a-zA-Z0-9_-]+)?)\]$/

export function MaskedTextOutput({ maskedText }: MaskedTextOutputProps) {
  const parts = maskedText.split(TOKEN_PATTERN)

  return (
    <div className="min-h-[172px] rounded-xl border border-slate-200 bg-slate-50 p-4 text-[13.5px] leading-7 whitespace-pre-wrap break-words">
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
              'mx-0.5 inline-flex items-center gap-1.5 rounded-md border border-teal-200 bg-teal-50 px-2.5 py-0.5 align-baseline font-mono text-[11.5px] font-semibold tracking-tight text-teal-800 transition-transform duration-200 hover:-translate-y-0.5',
            )}
          >
            <span className="size-1.5 shrink-0 rounded-full bg-teal-600" aria-hidden="true" />
            <span>
              {label}
              {suffix && <span className="font-medium text-teal-700/80">{suffix}</span>}
            </span>
          </span>
        )
      })}
    </div>
  )
}
