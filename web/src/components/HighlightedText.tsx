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
    'bg-teal-100 text-teal-950 ring-1 ring-inset ring-teal-600/30 border-b-2 border-teal-600/70 hover:bg-teal-200',
  ask: 'bg-slate-100 text-slate-900 ring-1 ring-inset ring-slate-400/50 border-b-2 border-slate-500 hover:bg-slate-200',
  kept: 'border border-dashed border-zinc-400/80 bg-zinc-200/45 text-zinc-700 hover:bg-zinc-200/80 dark:border-zinc-500 dark:bg-zinc-800/50 dark:text-zinc-200',
}

const ACTION_DOT: Record<SpanAction, string> = {
  masked: 'bg-teal-600',
  ask: 'bg-slate-500',
  kept: 'bg-zinc-400',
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
      <div className="min-h-[172px] rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 text-[13.5px] leading-7 whitespace-pre-wrap break-words shadow-[inset_0_1px_2px_rgba(15,23,42,0.03)] dark:border-slate-800/80 dark:bg-zinc-950/40">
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
                    'mx-0.5 inline cursor-help rounded-md px-1.5 py-0.5 font-medium transition-all duration-200 focus:outline-none focus:ring-2 focus:ring-teal-600/40',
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
                    <span className="rounded bg-white/10 px-1.5 py-0.5 text-[10px] font-medium text-zinc-200">
                      {ACTION_LABEL[span.action]}
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-3 border-t border-white/10 pt-1 text-[11px] text-zinc-300">
                    <span>
                      Source <span className="font-mono text-zinc-100">{span.source}</span>
                    </span>
                    <span className="font-mono tabular-nums text-zinc-100">{confidencePct}%</span>
                  </div>
                </div>
              </TooltipContent>
            </Tooltip>
          )
        })}
      </div>

      <div className="flex flex-wrap items-center gap-4 text-[11.5px] text-muted-foreground">
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-2.5 rounded-sm bg-teal-500/20 ring-1 ring-teal-600/50" />
          Masked
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-2.5 rounded-sm bg-slate-300 ring-1 ring-slate-500/50" />
          Ask (review)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-2.5 rounded-sm border border-dashed border-zinc-400 bg-zinc-200/60" />
          Kept decoy
        </span>
      </div>
    </div>
  )
}
