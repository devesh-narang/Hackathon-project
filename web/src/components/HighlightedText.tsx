import type { Span, SpanAction } from '@/api'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { cn } from '@/lib/utils'

interface HighlightedTextProps {
  text: string
  spans: Span[]
}

interface TextSegment {
  key: string
  content: string
  span?: Span
}

const ACTION_STYLES: Record<SpanAction, string> = {
  masked:
    'bg-tape/10 text-tape-text ring-1 ring-inset ring-tape/50 border-b-2 border-tape hover:bg-tape/15',
  ask: 'bg-raised text-text ring-1 ring-inset ring-border border-b-2 border-muted hover:bg-border',
  kept: 'border border-dashed border-border bg-field text-muted hover:bg-raised',
}

const ACTION_DOT: Record<SpanAction, string> = {
  masked: 'bg-tape',
  ask: 'bg-raised',
  kept: 'bg-raised',
}

const ACTION_LABEL: Record<SpanAction, string> = {
  masked: 'Masked',
  ask: 'Ask · fail-safe masked',
  kept: 'Kept decoy',
}

/**
 * Splits original text into plain and highlighted segments using Python character offsets.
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

    if (end <= start || start < cursor) {
      continue
    }

    if (start > cursor) {
      segments.push({
        key: `plain-${cursor}-${start}`,
        content: chars.slice(cursor, start).join(''),
      })
    }

    segments.push({
      key: `span-${start}-${end}-${span.label}`,
      content: chars.slice(start, end).join(''),
      span,
    })

    cursor = end
  }

  if (cursor < total) {
    segments.push({
      key: `plain-${cursor}-${total}`,
      content: chars.slice(cursor).join(''),
    })
  }

  return segments
}

export function HighlightedText({ text, spans }: HighlightedTextProps) {
  const segments = buildSegments(text, spans)

  return (
    <div className="space-y-3">
      <div className="min-h-[172px] rounded-[4px] border border-border bg-field p-4 font-body text-base leading-7 text-text whitespace-pre-wrap break-words">
        {segments.map((segment) => {
          if (!segment.span) {
            return <span key={segment.key}>{segment.content}</span>
          }

          const { span } = segment
          const confidencePct = Math.round(span.confidence * 100)

          return (
            <Tooltip key={segment.key}>
              <TooltipTrigger asChild>
                <mark
                  tabIndex={0}
                  className={cn(
                    'mx-0.5 inline cursor-help rounded-[2px] px-1.5 py-0.5 font-medium transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-border/60',
                    ACTION_STYLES[span.action],
                  )}
                >
                  {segment.content}
                </mark>
              </TooltipTrigger>
              <TooltipContent side="top" className="min-w-[175px]">
                <div className="flex w-full flex-col gap-1.5">
                  <div className="flex items-center justify-between gap-3">
                    <span className="inline-flex items-center gap-1.5 font-body text-sm font-semibold">
                      <span className={cn('size-1.5 rounded-full', ACTION_DOT[span.action])} />
                      {span.label}
                    </span>
                    <span className="rounded-[2px] bg-raised px-1.5 py-0.5 text-sm font-medium text-muted">
                      {ACTION_LABEL[span.action]}
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-3 border-t border-border pt-1 text-sm text-muted">
                    <span>
                      Source <span className="font-body text-text">{span.source}</span>
                    </span>
                    <span className="font-body tabular-nums text-text">{confidencePct}%</span>
                  </div>
                </div>
              </TooltipContent>
            </Tooltip>
          )
        })}
      </div>

      <div className="flex flex-wrap items-center gap-4 text-sm text-muted">
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-2.5 rounded-sm bg-tape/10 ring-1 ring-tape/50" />
          Masked
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-2.5 rounded-sm bg-raised ring-1 ring-border/50" />
          Ask (review)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-2.5 rounded-sm border border-dashed border-border bg-field" />
          Kept decoy
        </span>
      </div>
    </div>
  )
}
