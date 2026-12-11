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
    'bg-red-100 text-red-950 ring-1 ring-red-300 hover:bg-red-200/80 dark:bg-red-950/60 dark:text-red-100 dark:ring-red-800',
  ask: 'bg-amber-100 text-amber-950 ring-1 ring-amber-300 hover:bg-amber-200/80 dark:bg-amber-950/60 dark:text-amber-100 dark:ring-amber-800',
  kept: 'border border-dashed border-zinc-400 bg-zinc-100/70 text-zinc-700 hover:bg-zinc-200/60 dark:border-zinc-500 dark:bg-zinc-800/50 dark:text-zinc-200',
}

const ACTION_LABEL: Record<SpanAction, string> = {
  masked: 'masked',
  ask: 'ask (masked fail-safe)',
  kept: 'kept decoy',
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
      <div className="min-h-[140px] rounded-lg border bg-muted/20 p-4 text-sm leading-relaxed whitespace-pre-wrap break-words">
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
                    'inline cursor-help rounded px-1 py-0.5 font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-ring',
                    ACTION_STYLES[span.action],
                  )}
                >
                  {segment.content}
                </mark>
              </TooltipTrigger>
              <TooltipContent side="top" className="max-w-xs text-xs">
                <div className="flex flex-col gap-0.5">
                  <div className="flex items-center gap-2 font-semibold">
                    <span>{span.label}</span>
                    <span className="opacity-75">• {ACTION_LABEL[span.action]}</span>
                  </div>
                  <div className="opacity-90">
                    Source: <span className="font-mono">{span.source}</span> · Confidence:{' '}
                    <span className="font-mono">{confidencePct}%</span>
                  </div>
                </div>
              </TooltipContent>
            </Tooltip>
          )
        })}
      </div>

      <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-2.5 rounded-sm bg-red-200 ring-1 ring-red-400" />
          Masked
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-2.5 rounded-sm bg-amber-200 ring-1 ring-amber-400" />
          Ask
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-2.5 rounded-sm border border-dashed border-zinc-400 bg-zinc-100" />
          Kept decoy
        </span>
      </div>
    </div>
  )
}
