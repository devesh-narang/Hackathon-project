import { cn } from '@/lib/utils'

// What a covered value looks like in masked text, for each preset:
//   ai_prompt       [AADHAAR_1]       (type + number; restorable)
//   log_file        [AADHAAR:19d8]    (type + 4 characters of a keyed hash)
//   support_screen  [PAN], or XXXX XXXX 2346 / XXXXXXXXXX7891 (only the last 4 digits shown)
const COVER_PATTERN = /(\[[A-Z][A-Z0-9_]*(?:_\d+|:[a-zA-Z0-9_-]+)?\]|X{2,}(?:[ -]?X+)*[ -]?\d{4})/g
const TOKEN_PARTS = /^\[([A-Z][A-Z0-9_]*?)((?:_\d+|:[a-zA-Z0-9_-]+)?)\]$/

/** Masked text with every covered value drawn as a slip of paper carrying its placeholder. */
export function CopyText({ text, className }: { text: string; className?: string }) {
  const parts = text.split(COVER_PATTERN)
  return (
    <p className={cn('whitespace-pre-wrap break-words', className)}>
      {parts.map((part, idx) => {
        if (idx % 2 === 0) return part ? <span key={idx}>{part}</span> : null
        const token = TOKEN_PARTS.exec(part)
        if (!token) {
          return (
            <span key={idx} className="slip" title="Covered: only the last 4 digits are shown">
              {part}
            </span>
          )
        }
        const [, label, suffix] = token
        return (
          <span key={idx} className="slip" title={`Covered ${label.toLowerCase()}`}>
            {label}
            {suffix && <span className="slip-index">{suffix}</span>}
          </span>
        )
      })}
    </p>
  )
}

interface MaskedTextOutputProps {
  maskedText: string
  /** Smaller text, for the comparison grid. */
  compact?: boolean
}

export function MaskedTextOutput({ maskedText, compact = false }: MaskedTextOutputProps) {
  return (
    <CopyText
      text={maskedText}
      className={compact ? 'text-[15px] leading-[1.75]' : 'text-[17px] leading-[1.8]'}
    />
  )
}
