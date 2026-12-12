import { PrivacyPlayground } from '../PrivacyPlayground'

export function Playground() {
  return (
    <section id="try" aria-labelledby="try-title" className="scroll-mt-6 py-20 sm:py-24">
      <div className="frame">
        <div className="grid gap-x-12 gap-y-3 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:items-end">
          <h2 id="try-title" className="text-[clamp(2rem,3.6vw,3rem)]">
            Paste your own text. See exactly what leaves.
          </h2>
          <p className="m-0 text-ink-2">
            Nothing you paste is logged or written to disk. So that the answer can be filled back
            in, the values wait in this server&apos;s memory for 30 minutes, then they are gone.
          </p>
        </div>
        <div className="mt-8">
          <PrivacyPlayground />
        </div>
      </div>
    </section>
  )
}
