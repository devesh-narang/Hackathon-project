import { useEffect, useState } from 'react'

import { formatLatency, getMetrics } from '../../api'

// Shown until GET /api/metrics answers (and if it can't): data/results.json as ml/eval.py wrote
// it on 12 Dec (rules + v1 re-run that night). The live response replaces every value, so the
// page always matches the file. Never type a number in here by hand.
const FALLBACK = {
  rows: 300,
  entities: 698,
  decoys: 324,
  systems: {
    finetuned: { leak: 0.0287, over: 0.0648, fid: 0.99, p50: 2982.82 },
    regex: { leak: 0.4255, over: 0.0494, fid: 0.992, p50: 0.08 },
    privacy_filter: { leak: 0.1203, over: 0.8827, fid: 0.809, p50: 231.28 },
    presidio: { leak: 0.3381, over: 0.5494, fid: 0.8018, p50: 8.59 },
    indic_pii: { leak: 0.3868, over: 0.4815, fid: 0.7862, p50: 5.19 },
    base_qwen: { leak: 1.0, over: 0.0, fid: 1.0, p50: 6107.57 },
  },
  perLabel: { NAME: 0.0684, ADDRESS: 0.0385 },
}

function pick(overall) {
  if (!overall) return null
  return {
    leak: overall.leak_rate_all_labels,
    over: overall.over_redaction,
    fid: overall.fidelity,
    p50: overall.latency_p50_ms,
  }
}

function fromMetrics(m) {
  const systems = { ...FALLBACK.systems }
  for (const key of Object.keys(systems)) {
    const live = pick(m.systems?.[key]?.overall)
    if (live && live.leak !== null && live.leak !== undefined) systems[key] = live
  }
  const labels = m.systems?.finetuned?.per_label ?? {}
  const rate = (label) => {
    const v = labels[label]
    const n = typeof v === 'number' ? v : v?.leak_rate
    return typeof n === 'number' ? n : FALLBACK.perLabel[label]
  }
  return {
    rows: m.rows ?? FALLBACK.rows,
    entities: m.entities ?? FALLBACK.entities,
    decoys: m.decoys ?? FALLBACK.decoys,
    systems,
    perLabel: { NAME: rate('NAME'), ADDRESS: rate('ADDRESS') },
  }
}

let request = null // one /api/metrics call per page, shared by every section that shows numbers

/** The measured numbers: the stored fallback first, then the live values from /api/metrics. */
export function useNumbers() {
  const [numbers, setNumbers] = useState(FALLBACK)
  useEffect(() => {
    let active = true
    request ??= getMetrics().catch(() => null)
    request.then((m) => {
      if (active && m && !m.is_placeholder) setNumbers(fromMetrics(m))
    })
    return () => {
      active = false
    }
  }, [])
  return numbers
}

export const pct = (v) => (v === null || v === undefined ? '—' : `${(v * 100).toFixed(1)}%`)
export const time = (ms) => (ms === null || ms === undefined ? '—' : formatLatency(ms))
