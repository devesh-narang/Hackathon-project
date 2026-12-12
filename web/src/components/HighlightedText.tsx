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
    'bg-[#2af5c8]/10 text-[#e6f2ef] ring-1 ring-inset ring-[#2af5c8]/50 border-b-2 border-[#2af5c8]/70 hover:bg-[#2af5c8]/15',
  ask: 'bg-[#0a1012] text-[#e6f2ef] ring-1 ring-inset ring-[#1c2a2d] border-b-2 border-[#7a948f] hover:bg-[#1c2a2d]',
  kept: 'border border-dashed border-[#1c2a2d] bg-[#0a1012] text-[#7a948f] hover:bg-[#1c2a2d]',
}

const ACTION_DOT: Record<SpanAction, string> = {
  masked: 'bg-[#2af5c8]',
  ask: 'bg-[#7a948f]',
  kept: 'bg-[#7a948f]',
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
      <div className="min-h-[172px] rounded-[4px] border border-[#1c2a2d] bg-[#0a1012] p-4 text-[13.5px] leading-7 text-[#e6f2ef] whitespace-pre-wrap break-words">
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
                    'mx-0.5 inline cursor-help rounded-[2px] px-1.5 py-0.5 font-medium transition-all duration-200 focus:outline-none focus:ring-2 focus:ring-[#2af5c8]/40',
                    ACTION_STYLES[span.action],
                  )}
                >
                  {segment.content}
                </mark>
              </TooltipTrigger>
              <TooltipContent side="top" className="min-w-[175px]">
                <div className="flex w-full flex-col gap-1.5">
                  <div className="flex items-center justify-between gap-3">
                    <span className="inline-flex items-center gap-1.5 font-mono text-[11px] font-semibold tracking-wide">
                      <span className={cn('size-1.5 rounded-full', ACTION_DOT[span.action])} />
                      {span.label}
                    </span>
                    <span className="rounded-[2px] bg-[#1c2a2d] px-1.5 py-0.5 text-[10px] font-medium text-[#7a948f]">
                      {ACTION_LABEL[span.action]}
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-3 border-t border-[#1c2a2d] pt-1 text-[11px] text-[#7a948f]">
                    <span>
                      Source <span className="font-mono text-[#e6f2ef]">{span.source}</span>
                    </span>
                    <span className="font-mono tabular-nums text-[#e6f2ef]">{confidencePct}%</span>
                  </div>
                </div>
              </TooltipContent>
            </Tooltip>
          )
        })}
      </div>

      <div className="flex flex-wrap items-center gap-4 text-[11.5px] text-[#7a948f]">
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-2.5 rounded-sm bg-[#2af5c8]/10 ring-1 ring-[#2af5c8]/50" />
          Masked
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-2.5 rounded-sm bg-[#1c2a2d] ring-1 ring-[#7a948f]/50" />
          Ask (review)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-2.5 rounded-sm border border-dashed border-[#1c2a2d] bg-[#0a1012]" />
          Kept decoy
        </span>
      </div>
    </div>
  )
}
