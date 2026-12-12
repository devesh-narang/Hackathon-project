import { useEffect, useState } from 'react'
import { BarChart3, Loader2 } from 'lucide-react'

import { formatLatency, getMetrics, SYSTEM_NAMES, type MetricsResponse } from '@/api'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { cn } from '@/lib/utils'

// The main table, in the README's order. Extra systems (model alone, v2) stay in the JSON.
const ORDER = ['finetuned', 'regex', 'privacy_filter', 'presidio', 'indic_pii', 'base_qwen']

function pct(value: number | null | undefined): string {
  return value === null || value === undefined ? '—' : `${(value * 100).toFixed(1)}%`
}

/** The measured results from GET /api/metrics (data/results.json, written by ml/eval.py). */
export function ResultsPanel() {
  const [data, setData] = useState<MetricsResponse | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let active = true
    getMetrics()
      .then((d) => active && setData(d))
      .catch(() => active && setFailed(true))
    return () => {
      active = false
    }
  }, [])

  return (
    <Card>
      <CardHeader className="pb-4">
        <CardTitle className="flex items-center gap-2 text-base sm:text-lg">
          <BarChart3 className="size-4" />
          Measured results
        </CardTitle>
        <CardDescription>
          {data
            ? `Frozen test set: ${data.rows} synthetic texts (English, Hinglish, Devanagari), ${data.entities} planted values, ${data.decoys} decoys. Never used for training.`
            : 'Frozen test set of synthetic texts, never used for training.'}
        </CardDescription>
      </CardHeader>
      <CardContent>
        {!data && !failed && (
          <p className="flex items-center gap-2 text-xs text-muted-foreground">
            <Loader2 className="size-3.5 animate-spin" /> Loading results…
          </p>
        )}
        {failed && (
          <p className="text-xs text-muted-foreground">Results are not reachable right now.</p>
        )}
        {data && (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] text-left text-xs sm:text-sm">
              <thead className="border-b text-muted-foreground">
                <tr>
                  <th className="py-2 pr-3 font-medium">System</th>
                  <th className="py-2 pr-3 font-medium">Personal data left visible ↓</th>
                  <th className="py-2 pr-3 font-medium">Decoys wrongly hidden ↓</th>
                  <th className="py-2 pr-3 font-medium">Other text intact ↑</th>
                  <th className="py-2 font-medium">Median time</th>
                </tr>
              </thead>
              <tbody>
                {ORDER.filter((name) => data.systems[name]?.overall).map((name) => {
                  const o = data.systems[name].overall!
                  return (
                    <tr
                      key={name}
                      className={cn('border-b last:border-0', name === 'finetuned' && 'font-semibold')}
                    >
                      <td className="py-2 pr-3">{SYSTEM_NAMES[name] ?? name}</td>
                      <td className="py-2 pr-3 font-mono">{pct(o.leak_rate_all_labels)}</td>
                      <td className="py-2 pr-3 font-mono">{pct(o.over_redaction)}</td>
                      <td className="py-2 pr-3 font-mono">{pct(o.fidelity)}</td>
                      <td className="py-2 font-mono">
                        {o.latency_p50_ms === null ? '—' : formatLatency(o.latency_p50_ms)}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
            <p className="mt-3 text-xs text-muted-foreground">
              "Left visible" counts every planted value, including types a tool has no detector
              for. Model times include the call to the GPU server. Source: data/results.json.
            </p>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
