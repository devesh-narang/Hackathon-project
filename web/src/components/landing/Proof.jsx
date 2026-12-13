import { BENCHMARK_URL, REPO_URL } from './links'
import { pct, useNumbers } from './numbers'

// obscura-india against the tools a team might use instead, in the same order in both charts.
// obscura-india is drawn in teal, the others in grey.
const TOOLS = [
  ['finetuned', 'obscura-india'],
  ['privacy_filter', 'OpenAI privacy filter'],
  ['presidio', 'Microsoft Presidio'],
  ['indic_pii', 'indic-pii'],
]

/**
 * One horizontal bar per tool on a shared 0-100% scale, value at the bar's end. Hovering a row
 * shows the count behind the share, and screen readers get it too.
 */
function Chart({ id, title, sub, rows, total, unit }) {
  return (
    <figure className="m-0 min-w-0" aria-labelledby={`${id}-title`}>
      <h3 id={`${id}-title`} className="text-[22px]">
        {title}
      </h3>
      <p className="mt-1.5 max-w-[46ch] text-[16px] leading-snug text-ink-2">{sub}</p>
      <ul className="bars">
        {rows.map(({ key, name, value }) => {
          const us = key === 'finetuned'
          const detail = `${Math.round(value * total)} of ${total} ${unit}`
          return (
            <li key={key} className="bar-row">
              <span className={us ? 'bar-name is-us' : 'bar-name'}>{name}</span>
              <span className="bar-plot">
                <span
                  className={us ? 'bar-fill is-us' : 'bar-fill'}
                  style={{ width: `calc((100% - 4.5rem) * ${value})` }}
                  aria-hidden="true"
                />
                <span className="bar-value num">{pct(value)}</span>
                <span className="sr-only">, {detail}</span>
              </span>
              <span className="bar-tip num" aria-hidden="true">
                {detail}
              </span>
            </li>
          )
        })}
        <li className="bar-row bar-axis" aria-hidden="true">
          <span />
          <span className="bar-scale num">
            <span>0%</span>
            <span>50%</span>
            <span>100%</span>
          </span>
        </li>
      </ul>
    </figure>
  )
}

/** The measured case: one sentence and two charts, from data/results.json via /api/metrics. */
export function Proof() {
  const n = useNumbers()
  const s = n.systems
  const rowsFor = (metric) => TOOLS.map(([key, name]) => ({ key, name, value: s[key][metric] }))
  const bestOther = Math.min(...TOOLS.slice(1).map(([key]) => s[key].leak))

  return (
    <section id="results" aria-labelledby="results-title" className="scroll-mt-6 py-16 sm:py-24">
      <div className="frame">
        <h2 id="results-title" className="text-[clamp(2.1rem,4vw,3.4rem)]">
          Misses less. Covers less by mistake.
        </h2>
        <p className="mt-5 max-w-[60ch] text-[18px] text-ink-2">
          On {n.rows} Indian support texts, obscura-india left{' '}
          <strong className="font-semibold text-ink">{pct(s.finetuned.leak)}</strong> of the personal
          data visible. The best of the other three left{' '}
          <strong className="font-semibold text-ink">{pct(bestOther)}</strong>.
        </p>

        <div className="mt-12 grid gap-x-16 gap-y-14 lg:grid-cols-2">
          <Chart
            id="leak"
            title="Personal data left visible"
            sub={`${n.entities} IDs, phone numbers, names and addresses. Lower is better.`}
            rows={rowsFor('leak')}
            total={n.entities}
            unit="values left visible"
          />
          <Chart
            id="over"
            title="Look-alike numbers covered by mistake"
            sub={`${n.decoys} order IDs and UTRs that are not personal data. Lower is better.`}
            rows={rowsFor('over')}
            total={n.decoys}
            unit="look-alikes covered"
          />
        </div>

        <p className="mt-12 flex flex-wrap items-baseline gap-x-6 gap-y-2 text-[16px] text-ink-2">
          <span>Every text is made up, and none was used in training.</span>
          <a className="link text-ink" href={`${REPO_URL}#results`}>
            How we measured
          </a>
          <a className="link text-ink" href={BENCHMARK_URL}>
            The test set
          </a>
        </p>
      </div>
    </section>
  )
}
