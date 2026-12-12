import { PrivacyPlayground } from '../PrivacyPlayground'

export function Playground() {
  return (
    <section id="playground" className="scroll-mt-24 py-20 sm:py-28">
      <div className="mx-auto w-[min(100%-32px,1100px)]">
        <h2 className="font-display text-4xl sm:text-6xl">
          TRY IT <span className="text-transparent [-webkit-text-stroke:1px_var(--ink)]">LIVE</span>
        </h2>
        <div className="hud-panel mt-8 p-3 sm:p-6">
          <PrivacyPlayground />
        </div>
      </div>
    </section>
  )
}
