import { BENCHMARK_URL, HF_MODEL_URL, REPO_URL } from './links'
import { pct, useNumbers } from './numbers'

const LINKS = [
  ['GitHub', REPO_URL],
  ['API docs', '/docs'],
  ['Model', HF_MODEL_URL],
  ['Test set', BENCHMARK_URL],
]

export function Footer() {
  const n = useNumbers()
  return (
    <footer className="band">
      <div className="locker-wall" aria-hidden="true" />
      <div className="frame grid gap-x-16 gap-y-8 pt-10 pb-14 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <div>
          <p className="wordmark text-[28px]">obscura-india</p>
          <p className="mt-3 max-w-[60ch] text-[15px] text-on-field-2">
            Still wrong: {pct(n.perLabel.NAME)} of names and {pct(n.perLabel.ADDRESS)} of addresses were
            left visible in the test. Text only. Every ID on this page is made up.
          </p>
        </div>
        <ul className="m-0 flex list-none flex-wrap content-start gap-x-8 gap-y-3 p-0">
          {LINKS.map(([label, href]) => (
            <li key={href}>
              <a href={href} className="link">
                {label}
              </a>
            </li>
          ))}
        </ul>
      </div>
    </footer>
  )
}
