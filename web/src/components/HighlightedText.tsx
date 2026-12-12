import type { Span, SpanAction } from '@/api'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'

interface HighlightedTextProps {
  text: string
  spans: Span[]
}

interface TextSegment {
  key: string
  content: string
  span?: Span
}

// How each decision is marked on the original: underlined in pen = covered; highlighter =
// covered to be safe, worth a second look ("ask"); dotted = left alone (a decoy such as an order
// number).
const ACTION_CLASS: Record<SpanAction, string> = {
  masked: 'mark-masked',
  ask: 'mark-ask',
  kept: 'mark-kept',
}

const ACTION_LABEL: Record<SpanAction, string> = {
  masked: 'Covered',
  ask: 'Covered to be safe; worth a second look',
  kept: 'Left alone: not personal data here',
}

/**
 * Splits original text into plain and highlighted segments using Python character offsets
 * (code points, hence Array.from rather than string indexes).
 */
function buildSegments(text: string, spans: Span[]): TextSegment[] {
  const chars = Array.from(text)
  const total = chars.length

  const sorted = [...spans]
    .filter((s) => Number.isFinite(s.start) && Number.isFinite(s.end) && s.end > s.start)
    .sort((a, b) => a.start - b.start || b.end - b.start - (a.end - a.start))

  const segments: TextSegment[] = []
  let cursor = 0

  for (const span of sorted) {
    const start = Math.max(0, Math.min(span.start, total))
    const end = Math.max(0, Math.min(span.end, total))
    if (end <= start || start < cursor) continue
    if (start > cursor) {
      segments.push({ key: `plain-${cursor}-${start}`, content: chars.slice(cursor, start).join('') })
    }
    segments.push({
      key: `span-${start}-${end}-${span.label}`,
      content: chars.slice(start, end).join(''),
      span,
    })
    cursor = end
  }

  if (cursor < total) {
    segments.push({ key: `plain-${cursor}-${total}`, content: chars.slice(cursor).join('') })
  }
  return segments
}

export function HighlightedText({ text, spans }: HighlightedTextProps) {
  const segments = buildSegments(text, spans)
  const used = new Set(spans.map((s) => s.action))

  return (
    <div>
      <p className="whitespace-pre-wrap break-words text-[17px] leading-[1.8]">
        {segments.map((segment) => {
          if (!segment.span) return <span key={segment.key}>{segment.content}</span>
          const { span } = segment
          return (
            <Tooltip key={segment.key}>
              <TooltipTrigger asChild>
                <mark tabIndex={0} className={`${ACTION_CLASS[span.action]} cursor-help px-0.5`}>
                  {segment.content}
                </mark>
              </TooltipTrigger>
              <TooltipContent side="top" className="max-w-[260px]">
                <p className="font-semibold">
                  {span.label} · {ACTION_LABEL[span.action]}
                </p>
                <p className="text-[13px]">
                  Found by the {span.source === 'model' ? 'AI model' : 'rules'} ·{' '}
                  {Math.round(span.confidence * 100)}% sure
                </p>
              </TooltipContent>
            </Tooltip>
          )
        })}
      </p>

      <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-[14px] text-ink-2">
        {used.has('masked') && (
          <li>
            <span className="mark-masked px-1">underlined</span> covered
          </li>
        )}
        {used.has('ask') && (
          <li>
            <span className="mark-ask px-1">highlighted</span> covered to be safe, check it
          </li>
        )}
        {used.has('kept') && (
          <li>
            <span className="mark-kept px-1">dotted</span> left alone, not personal data here
          </li>
        )}
      </ul>
    </div>
  )
}
