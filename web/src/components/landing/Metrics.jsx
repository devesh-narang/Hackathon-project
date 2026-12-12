export function Metrics() {
  return (
    <section className="relative overflow-hidden py-20 sm:py-28">
      <span aria-hidden="true" className="pointer-events-none absolute right-0 top-1/2 -translate-y-1/2 font-display text-[clamp(8rem,24vw,22rem)] leading-none text-ghost">
        NEED
      </span>
      <div className="relative mx-auto grid w-[min(100%-32px,1100px)] gap-12 md:grid-cols-[0.8fr_1.2fr] md:items-center">
        <p className="max-w-md font-display text-lg leading-relaxed sm:text-2xl">
          DRIVEN BY REAL-WORLD DATA AND MEASURED RESULTS, WE BUILT A PRIVACY LAYER THAT HOLDS UP.
        </p>
        <div className="grid gap-8 border-l border-line-soft pl-6 sm:grid-cols-2 sm:pl-10">
          <div>
            <p className="font-mono text-5xl sm:text-6xl">2.4%</p>
            <p className="mt-3 font-mono text-xs uppercase tracking-widest text-muted">LEFT VISIBLE</p>
          </div>
          <div>
            <p className="font-mono text-5xl sm:text-6xl">98.5%</p>
            <p className="mt-3 font-mono text-xs uppercase tracking-widest text-muted">TEXT LEFT INTACT</p>
          </div>
        </div>
      </div>
    </section>
  )
}
