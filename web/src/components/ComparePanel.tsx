import { useState } from 'react'
import { Loader2, Scale } from 'lucide-react'

import {
  COMPARE_SYSTEMS,
  compareSample,
  formatLatency,
  type CompareResponse,
  type CompareSystem,
  type SampleItem,
  SYSTEM_NAMES,
} from '@/api'
import { MaskedTextOutput } from '@/components/MaskedTextOutput'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { cn } from '@/lib/utils'

/** The same sample through all six systems, side by side (POST /api/compare). */
export function ComparePanel({ samples }: { samples: SampleItem[] }) {
  const [selected, setSelected] = useState<string | null>(null)
  const [data, setData] = useState<CompareResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function run(sampleId: string) {
    setSelected(sampleId)
    setLoading(true)
    setError(null)
    try {
      setData(await compareSample(sampleId))
    } catch {
      setData(null)
      setError('Could not load the comparison right now. Please try again in a minute.')
    } finally {
      setLoading(false)
    }
  }

  const sample = samples.find((s) => s.id === selected)

  return (
    <Card>
      <CardHeader className="pb-4">
        <CardTitle className="flex items-center gap-2 text-base sm:text-lg">
          <Scale className="size-4" />
          Compare with other tools
        </CardTitle>
        <CardDescription>
          The same example through six systems. Ours and the rules run live; the others were run
          offline with the same input (data/compare_precomputed.json).
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-wrap gap-2">
          {samples.map((s) => (
            <Button
              key={s.id}
              type="button"
              size="sm"
              variant={selected === s.id ? 'default' : 'outline'}
              onClick={() => void run(s.id)}
              disabled={loading}
              className="h-auto py-1.5 text-xs"
            >
              {s.title}
            </Button>
          ))}
        </div>

        {loading && (
          <p className="flex items-center gap-2 text-xs text-muted-foreground">
            <Loader2 className="size-3.5 animate-spin" /> Running every system…
          </p>
        )}
        {error && (
          <p role="alert" className="text-xs font-medium text-destructive">
            {error}
          </p>
        )}

        {data && sample && !loading && (
          <div className="space-y-3">
            <div className="rounded-lg border bg-muted/30 p-3 text-xs leading-relaxed whitespace-pre-wrap break-words">
              <span className="font-semibold">Input: </span>
              {sample.text}
            </div>
            <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
              {COMPARE_SYSTEMS.map((name: CompareSystem) => {
                const result = data.results[name]
                return (
                  <div
                    key={name}
                    className={cn(
                      'space-y-1.5 rounded-lg border p-3',
                      name === 'finetuned' && 'border-primary/60 ring-1 ring-primary/30',
                    )}
                  >
                    <div className="flex items-center justify-between gap-2 text-xs font-medium">
                      <span>{SYSTEM_NAMES[name]}</span>
                      {result && (
                        <span className="font-mono text-muted-foreground">
                          {formatLatency(result.latency_ms)}
                        </span>
                      )}
                    </div>
                    {result ? (
                      <MaskedTextOutput maskedText={result.masked_text} compact />
                    ) : (
                      <p className="text-xs text-muted-foreground">Not run for this input.</p>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
