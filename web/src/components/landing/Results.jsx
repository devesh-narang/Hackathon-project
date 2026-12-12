import { SYSTEM_NAMES } from '../../api'
import { pct, time, useNumbers } from './numbers'

// The tools in the table, ours first. Base Qwen is left out here (it is a model on its own, not
// a tool you would deploy) and appears in the fine-tune note below instead.
const ROWS = ['finetuned', 'regex', 'privacy_filter', 'presidio', 'indic_pii']

/** A bar on a 0-100% scale with its value written next to it (lower is better for both). */
function Bar({ value, ours }) {
  const width = Math.max(0, Math.min(1, value ?? 0)) * 100
  return (
    <div className="flex items-center gap-3">
      <div className="h-3 flex-1 bg-desk" aria-hidden="true">
        <div className={ours ? 'h-full bg-pen' : 'h-full bg-[#9aa3b8]'} style={{ width: `${width}%` }} />
      </div>
      <span className={`num w-[3.6rem] text-right ${ours ? 'font-semibold text-pen' : ''}`}>{pct(value)}</span>
    </div>
  )
}

export function Results() {
  const n = useNumbers()
  const ours = n.systems.finetuned
  // The other tool that leaves the least visible, for the one-sentence finding.
  const [bestKey, best] = ROWS.slice(2)
    .map((key) => [key, n.systems[key]])
    .sort((a, b) => a[1].leak - b[1].leak)[0]

  return (
    <section id="results" aria-labelledby="results-title" className="scroll-mt-6 border-t border-rule py-20 sm:py-24">
      <div className="frame">
        <h2 id="results-title" className="max-w-[22ch] text-[clamp(2rem,3.6vw,3rem)]">
          Measured on {n.rows} texts it never saw during training.
        </h2>
        <p className="mt-5 max-w-[46ch] font-display text-[clamp(1.35rem,2.2vw,1.75rem)] font-semibold leading-[1.35]">
          Obscura left <span className="text-pen">{pct(ours.leak)}</span> of {n.entities} planted values
          visible. The next best tool, {SYSTEM_NAMES[bestKey]}, left {pct(best.leak)} and covered{' '}
          {pct(best.over)} of the look-alike numbers by mistake.
        </p>

        <div className="mt-10" role="table" aria-label="Results per tool">
          <div
            role="row"
            className="hidden border-b border-ink pb-2 text-[14px] font-semibold text-ink-2 md:grid md:grid-cols-[minmax(0,13rem)_minmax(0,1fr)_minmax(0,1fr)_6rem_6rem] md:gap-6"
          >
            <span role="columnheader">Tool</span>
            <span role="columnheader">Personal data left visible</span>
            <span role="columnheader">Look-alike numbers covered by mistake</span>
            <span role="columnheader" className="text-right">Text intact</span>
            <span role="columnheader" className="text-right">Time per text</span>
          </div>
          {ROWS.map((key) => {
            const s = n.systems[key]
            const mine = key === 'finetuned'
            return (
              <div
                role="row"
                key={key}
                className="grid grid-cols-1 gap-x-6 gap-y-2 border-b border-rule py-4 md:grid-cols-[minmax(0,13rem)_minmax(0,1fr)_minmax(0,1fr)_6rem_6rem] md:items-center"
              >
                <span role="rowheader" className={mine ? 'font-semibold text-pen' : 'font-semibold'}>
                  {SYSTEM_NAMES[key]}
                </span>
                <span role="cell">
                  <span className="text-[14px] text-ink-2 md:hidden">Left visible</span>
                  <Bar value={s.leak} ours={mine} />
                </span>
                <span role="cell">
                  <span className="text-[14px] text-ink-2 md:hidden">Look-alikes covered by mistake</span>
                  <Bar value={s.over} ours={mine} />
                </span>
                <span role="cell" className="num md:text-right">
                  <span className="text-[14px] text-ink-2 md:hidden">Text intact: </span>
                  {pct(s.fid)}
                </span>
                <span role="cell" className="num md:text-right">
                  <span className="text-[14px] text-ink-2 md:hidden">Time per text: </span>
                  {time(s.p50)}
                </span>
              </div>
            )
          })}
        </div>

        <div className="mt-10 grid gap-x-12 gap-y-6 lg:grid-cols-2">
          <div>
            <h3 className="text-[22px]">What the fine-tune changed</h3>
            <p className="mt-2 text-ink-2">
              The same Qwen3.5-2B model, asked the same way. Before fine-tuning it covered nothing:{' '}
              {pct(n.systems.base_qwen.leak)} left visible. After fine-tuning with Adaption&apos;s
              AutoScientist it leaves {pct(n.modelOnly.leak)} visible on its own, before the rules
              add their checksums.
            </p>
          </div>
          <div>
            <h3 className="text-[22px]">How this was measured</h3>
            <p className="mt-2 text-ink-2">
              {n.rows} synthetic texts in English, Hinglish and Devanagari that we generated and
              kept out of training, with {n.entities} planted values and {n.decoys} look-alike
              numbers such as order IDs, UTRs and PF UANs. Time is the median per text, including the
              network call to the model. Every number on this page is read from{' '}
              <a className="link-pen" href="https://github.com/devesh-narang/Hackathon-project/blob/main/data/results.json">
                data/results.json
              </a>
              , which ml/eval.py writes.
            </p>
          </div>
        </div>
      </div>
    </section>
  )
}
