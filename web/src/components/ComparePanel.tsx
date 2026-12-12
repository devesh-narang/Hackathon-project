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
import { CopyText } from '@/components/MaskedTextOutput'

// Listed first because it shows the hardest call: a 12-digit order number next to an Aadhaar.
const FIRST_SAMPLE = 'order-vs-aadhaar'

/** The same sample through all six systems, as rows of one comparison sheet (POST /api/compare). */
export function CompareSection() {
  const [samples, setSamples] = useState<SampleItem[]>([])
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

  // Runs only on a click: a comparison asks the AI model, and the model is billed while awake,
  // so the page never starts it on its own beyond the playground's one example.
  useEffect(() => {
    let active = true
    getSamples()
      .then((res) => {
        if (!active || res.isMock) return
        const first = res.data.filter((s) => s.id === FIRST_SAMPLE)
        setSamples([...first, ...res.data.filter((s) => s.id !== FIRST_SAMPLE)])
      })
      .catch(() => undefined)
    return () => {
      active = false
    }
  }, [])

  // The comparison needs the live API; without it the section has nothing true to show.
  if (samples.length === 0) return null
  const sample = samples.find((s) => s.id === selected)

  return (
    <section id="compare" aria-labelledby="compare-title" className="scroll-mt-6 border-t border-rule py-20 sm:py-24">
      <div className="frame">
        <h2 id="compare-title" className="max-w-[20ch] text-[clamp(2rem,3.6vw,3rem)]">
          It can tell an Aadhaar from an order number.
        </h2>
        <p className="mt-4 max-w-[64ch] text-ink-2">
          Run one example through six tools. In the first, a 12-digit order number sits next to a
          real-looking Aadhaar: Obscura leaves the order number alone and covers only the Aadhaar.
          Presidio and indic-pii cover both as Aadhaar numbers; OpenAI&apos;s privacy filter calls
          the order number an account and the Aadhaar a phone number. Obscura runs live; the other
          tools were run beforehand on the same text.
        </p>

        {!sample && (
          <div className="mt-7 flex flex-wrap items-center gap-x-5 gap-y-3">
            <button type="button" className="btn-pen" onClick={() => void run(samples[0].id)}>
              Run &ldquo;{samples[0].title}&rdquo; through all six
            </button>
            <span className="text-[15px] text-ink-2">or pick another example:</span>
          </div>
        )}

        <div className="mt-4 flex flex-wrap gap-2" role="group" aria-label="Example text">
          {samples.map((s) => (
            <button
              key={s.id}
              type="button"
              className="btn-plain"
              onClick={() => void run(s.id)}
              disabled={loading}
              aria-pressed={selected === s.id}
            >
              {s.title}
            </button>
          ))}
        </div>

        {error && (
          <p role="alert" className="mt-5 font-medium text-alert">
            {error}
          </p>
        )}

        {sample && (
          <div className="sheet mt-6">
            <div className="sheet-label">
              <span>The text</span>
              {loading && (
                <span className="inline-flex items-center gap-2 font-normal">
                  <Loader2 className="size-4 animate-spin" aria-hidden="true" /> running every tool
                </span>
              )}
            </div>
            <p className="whitespace-pre-wrap break-words px-[18px] py-4 text-[17px] leading-[1.8]">
              {sample.text}
            </p>

            {data && !loading && (
              <dl className="border-t border-rule">
                {COMPARE_SYSTEMS.map((name: CompareSystem) => {
                  const result = data.results[name]
                  const ours = name === 'finetuned'
                  return (
                    <div
                      key={name}
                      className="grid gap-x-6 gap-y-1 border-b border-rule px-[18px] py-4 last:border-b-0 md:grid-cols-[220px_minmax(0,1fr)]"
                    >
                      <dt className={ours ? 'font-semibold text-pen' : 'font-semibold text-ink'}>
                        {SYSTEM_NAMES[name]}
                        {result && (
                          <span className="num block text-[14px] font-normal text-ink-2">
                            {formatLatency(result.latency_ms)}
                          </span>
                        )}
                      </dt>
                      <dd className="m-0">
                        {result ? (
                          <CopyText text={result.masked_text} className="text-[16px] leading-[1.8]" />
                        ) : (
                          <span className="text-ink-2">Not run for this text.</span>
                        )}
                      </dd>
                    </div>
                  )
                })}
              </dl>
            )}
          </div>
        )}
      </div>
    </section>
  )
}
