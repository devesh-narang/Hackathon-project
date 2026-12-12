import { useEffect, useState } from 'react'
import { Loader2 } from 'lucide-react'

import {
  COMPARE_SYSTEMS,
  compareSample,
  formatLatency,
  getSamples,
  SYSTEM_NAMES,
  type CompareResponse,
  type CompareSystem,
  type SampleItem,
} from '@/api'
import { MaskedTextOutput } from '@/components/MaskedTextOutput'
import { cn } from '@/lib/utils'

/** The same sample through all six systems, side by side (POST /api/compare). */
export function CompareSection() {
  const [samples, setSamples] = useState<SampleItem[]>([])
  const [selected, setSelected] = useState<string | null>(null)
  const [data, setData] = useState<CompareResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    getSamples()
      .then((res) => active && !res.isMock && setSamples(res.data))
      .catch(() => undefined)
    return () => {
      active = false
    }
  }, [])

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

  // The comparison needs the live API; without it the section has nothing true to show.
  if (samples.length === 0) return null
  const sample = samples.find((s) => s.id === selected)

  return (
    <section id="compare" className="scroll-mt-24 py-20 sm:py-28">
      <div className="mx-auto w-[min(100%-32px,1100px)]">
        <h2 className="font-display text-3xl sm:text-5xl">SAME TEXT, SIX TOOLS</h2>
        <p className="mt-4 max-w-3xl font-mono text-xs leading-6 text-[#7a948f] sm:text-sm">
          Pick an example. Obscura and its rules run live; the other tools were run offline on the
          same input (data/compare_precomputed.json).
        </p>

        <div className="mt-6 flex flex-wrap gap-2">
          {samples.map((s) => (
            <button
              key={s.id}
              type="button"
              onClick={() => void run(s.id)}
              disabled={loading}
              aria-pressed={selected === s.id}
              className={cn(
                'rounded-[4px] border px-3 py-1.5 font-mono text-xs transition-all duration-150',
                selected === s.id
                  ? 'border-[#2af5c8] bg-[#2af5c8] font-bold text-[#05090a]'
                  : 'border-[#2af5c8]/30 bg-[#0a1012] text-[#7a948f] hover:border-[#2af5c8] hover:text-[#2af5c8]',
              )}
            >
              {s.title}
            </button>
          ))}
        </div>

        {loading && (
          <p className="mt-5 flex items-center gap-2 font-mono text-xs text-[#7a948f]">
            <Loader2 className="size-3.5 animate-spin text-[#2af5c8]" /> RUNNING EVERY SYSTEM…
          </p>
        )}
        {error && (
          <p role="alert" className="mt-5 font-mono text-xs text-rose-400">
            {error}
          </p>
        )}

        {data && sample && !loading && (
          <div className="mt-6 space-y-3">
            <div className="rounded-[4px] border border-[#1c2a2d] bg-[#0a1012] p-3 font-mono text-xs leading-relaxed whitespace-pre-wrap break-words text-[#b0c1bd]">
              <span className="font-semibold text-[#7a948f]">INPUT: </span>
              {sample.text}
            </div>
            <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
              {COMPARE_SYSTEMS.map((name: CompareSystem) => {
                const result = data.results[name]
                return (
                  <div
                    key={name}
                    className={cn(
                      'space-y-2 rounded-[4px] border p-3',
                      name === 'finetuned'
                        ? 'border-[#2af5c8]/60 bg-[#2af5c8]/[0.05]'
                        : 'border-[#1c2a2d] bg-[#05090a]',
                    )}
                  >
                    <div className="flex items-center justify-between gap-2 font-mono text-[11px] uppercase tracking-wider">
                      <span className={name === 'finetuned' ? 'text-[#2af5c8]' : 'text-[#b0c1bd]'}>
                        {SYSTEM_NAMES[name]}
                      </span>
                      {result && (
                        <span className="text-[#7a948f]">{formatLatency(result.latency_ms)}</span>
                      )}
                    </div>
                    {result ? (
                      <MaskedTextOutput maskedText={result.masked_text} compact />
                    ) : (
                      <p className="font-mono text-xs text-[#7a948f]">Not run for this input.</p>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        )}
      </div>
    </section>
  )
}
