import { useEffect, useState } from 'react'

import { formatLatency, getMetrics } from '../../api'

// Shown until GET /api/metrics answers (and if it can't): the values in data/results.json on
// 12 Dec (rules + v1 re-run that night). The live response replaces them, so the page always
// matches the file ml/eval.py wrote.
const FALLBACK = [
  ['finetuned', 'OBSCURA (rules + model)', '2.9%', '6.5%', '99.0%', '3.0 s', true],
  ['regex', 'OBSCURA rules only', '42.5%', '4.9%', '99.2%', '<1 ms', false],
  ['privacy_filter', 'OpenAI privacy filter', '12.0%', '88.3%', '80.9%', '231 ms', false],
  ['presidio', 'Microsoft Presidio', '33.8%', '54.9%', '80.2%', '9 ms', false],
  ['indic_pii', 'indic-pii', '38.7%', '48.1%', '78.6%', '5 ms', false],
]

const pct = (v) => (v === null || v === undefined ? '—' : `${(v * 100).toFixed(1)}%`)

export function Results() {
  const [systems, setSystems] = useState(FALLBACK)

  useEffect(() => {
    let active = true
    getMetrics()
      .then((m) => {
        if (!active || m.is_placeholder) return
        setSystems(
          FALLBACK.map((row) => {
            const o = m.systems[row[0]]?.overall
            if (!o) return row
            const time = o.latency_p50_ms === null ? '—' : formatLatency(o.latency_p50_ms)
            return [row[0], row[1], pct(o.leak_rate_all_labels), pct(o.over_redaction), pct(o.fidelity), time, row[6]]
          }),
        )
      })
      .catch(() => undefined)
    return () => {
      active = false
    }
  }, [])

  return (
    <section id="results" className="scroll-mt-24 py-20 sm:py-28">
      <div className="mx-auto w-[min(100%-32px,1100px)]">
        <h2 className="font-display text-3xl sm:text-5xl">MEASURED, NOT CLAIMED</h2>
        <div className="mt-8 overflow-x-auto border-y border-line-soft">
          <table className="w-full min-w-[760px] border-collapse text-left font-mono text-xs">
            <thead>
              <tr className="border-b border-line-soft text-[10px] uppercase tracking-wider text-muted">
                <th scope="col" className="px-4 py-4 font-normal">System</th>
                <th scope="col" className="px-4 py-4 text-right font-normal">Left visible</th>
                <th scope="col" className="px-4 py-4 text-right font-normal">Decoys hidden by mistake</th>
                <th scope="col" className="px-4 py-4 text-right font-normal">Text intact</th>
                <th scope="col" className="px-4 py-4 text-right font-normal">Time per text</th>
              </tr>
            </thead>
            <tbody>
              {systems.map(([, name, visible, decoys, intact, time, highlighted]) => (
                <tr key={name} className={`border-b border-line-soft last:border-b-0 ${highlighted ? 'bg-mint/[0.08] text-mint' : 'text-ink-muted'}`}>
                  <th scope="row" className="px-4 py-4 text-left font-medium">{name}</th>
                  <td className="px-4 py-4 text-right">{visible}</td>
                  <td className="px-4 py-4 text-right">{decoys}</td>
                  <td className="px-4 py-4 text-right">{intact}</td>
                  <td className="px-4 py-4 text-right">{time}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-6 max-w-3xl font-mono text-xs leading-6 text-muted sm:text-sm">
          300 synthetic texts, 698 planted values, 324 decoys. Our own test set. Our decoy false-hide rate ({systems[0][3]}) is an open trade-off. Source: data/results.json.
        </p>
      </div>
    </section>
  )
}
