import { PrivacyPlayground } from '../PrivacyPlayground'

export function Playground() {
  return (
    <section id="playground" className="scroll-mt-24 py-5 md:py-8">
      <div className="mx-auto w-[min(100%-32px,1100px)]">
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
