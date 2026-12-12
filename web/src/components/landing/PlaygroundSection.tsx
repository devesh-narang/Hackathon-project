import { PrivacyPlayground } from '@/components/PrivacyPlayground'

export function PlaygroundSection() {
  return (
    <section id="playground" className="scroll-mt-24 py-20 sm:py-28">
      <div className="wrap">
        <h2 className="font-display text-4xl font-bold leading-tight text-text sm:text-5xl">
          Try it on your own text.
        </h2>
        <div className="mt-8">
          <PrivacyPlayground />
        </div>
      </div>
    </section>
  )
}