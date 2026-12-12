import { useEffect, useState } from 'react'

import { formatLatency, getMetrics } from '@/api'

interface Row {
  key: string
  name: string
  leftVisible: string
  decoys: string
  intact: string
  time: string
  highlighted: boolean
}

// Shown until GET /api/metrics answers (and if it can't): the same values as data/results.json
// on 12 Dec (rules + v1 re-run that night). The live response replaces them.
const FALLBACK: Row[] = [
  { key: 'finetuned', name: 'OBSCURA (rules + model)', leftVisible: '2.9%', decoys: '6.5%', intact: '99.0%', time: '3.0 s', highlighted: true },
  { key: 'regex', name: 'OBSCURA rules only', leftVisible: '42.5%', decoys: '4.9%', intact: '99.2%', time: '<1 ms', highlighted: false },
  { key: 'privacy_filter', name: 'OpenAI privacy filter', leftVisible: '12.0%', decoys: '88.3%', intact: '80.9%', time: '231 ms', highlighted: false },
  { key: 'presidio', name: 'Microsoft Presidio', leftVisible: '33.8%', decoys: '54.9%', intact: '80.2%', time: '9 ms', highlighted: false },
  { key: 'indic_pii', name: 'indic-pii', leftVisible: '38.7%', decoys: '48.1%', intact: '78.6%', time: '5 ms', highlighted: false },
]

const pct = (v: number | null | undefined) =>
  v === null || v === undefined ? '—' : `${(v * 100).toFixed(1)}%`

export function ResultsSection() {
  const [rows, setRows] = useState<Row[]>(FALLBACK)

  useEffect(() => {
    let active = true
    getMetrics()
      .then((m) => {
        if (!active || m.is_placeholder) return
        setRows(
          FALLBACK.map((row) => {
            const o = m.systems[row.key]?.overall
            if (!o) return row
            return {
              ...row,
              leftVisible: pct(o.leak_rate_all_labels),
              decoys: pct(o.over_redaction),
              intact: pct(o.fidelity),
              time: o.latency_p50_ms === null ? '—' : formatLatency(o.latency_p50_ms),
            }
          }),
        )
      })
      .catch(() => undefined)
    return () => {
      active = false
    }
  }, [])

  const decoyRate = rows[0].decoys

  return (
    <section id="results" className="scroll-mt-24 py-20 sm:py-28">
      <div className="wrap">
        <h2 className="font-heading text-3xl leading-tight sm:text-5xl">MEASURED, NOT CLAIMED</h2>
        <div className="mt-8 overflow-x-auto border-y border-white/15">
          <table className="w-full min-w-[760px] border-collapse text-left font-mono text-xs">
            <thead>
              <tr className="border-b border-white/15 text-[10px] uppercase tracking-[0.12em] text-[#7a948f]">
                <th scope="col" className="px-4 py-4 font-medium">System</th>
                <th scope="col" className="px-4 py-4 text-right font-medium">Left visible</th>
                <th scope="col" className="px-4 py-4 text-right font-medium">Decoys hidden by mistake</th>
                <th scope="col" className="px-4 py-4 text-right font-medium">Text intact</th>
                <th scope="col" className="px-4 py-4 text-right font-medium">Time per text</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((system) => (
                <tr
                  key={system.name}
                  className={`border-b border-white/10 last:border-b-0 ${
                    system.highlighted ? 'bg-[#2af5c8]/[0.08] text-[#2af5c8]' : 'text-[#b0c1bd]'
                  }`}
                >
                  <th scope="row" className="px-4 py-4 text-left font-medium">{system.name}</th>
                  <td className="px-4 py-4 text-right">{system.leftVisible}</td>
                  <td className="px-4 py-4 text-right">{system.decoys}</td>
                  <td className="px-4 py-4 text-right">{system.intact}</td>
                  <td className="px-4 py-4 text-right">{system.time}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-6 max-w-3xl font-mono text-xs leading-6 text-[#7a948f] sm:text-sm">
          300 synthetic texts, 698 planted values, 324 decoys. Our own test set. Our decoy false-hide rate ({decoyRate}) is an open trade-off. Source: data/results.json.
        </p>
      </div>
    </section>
  )
}
