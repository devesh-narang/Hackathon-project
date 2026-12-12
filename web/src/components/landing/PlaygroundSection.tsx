import { PrivacyPlayground } from '@/components/PrivacyPlayground'

export function PlaygroundSection() {
  return (
    <section id="playground" className="scroll-mt-24 py-20 sm:py-28">
      <div className="wrap">
        <div className="mb-8 flex items-end justify-between gap-6">
          <h2 className="font-heading text-4xl leading-none sm:text-6xl">
            TRY IT <span className="text-transparent [-webkit-text-stroke:1px_#e6f2ef]">LIVE</span>
          </h2>
        </div>
        <div className="hud-card p-3 sm:p-6">
          <PrivacyPlayground />
        </div>
      </div>
    </section>
  )
}