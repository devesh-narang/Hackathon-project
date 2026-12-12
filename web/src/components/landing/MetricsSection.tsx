export function MetricsSection() {
  return (
    <section className="relative overflow-hidden py-20 sm:py-28">
      <span
        aria-hidden="true"
        className="pointer-events-none absolute -right-5 top-1/2 -translate-y-1/2 font-heading text-[clamp(8rem,24vw,22rem)] leading-none text-white/[0.025]"
      >
        NEED
      </span>
      <div className="wrap relative grid gap-12 md:grid-cols-[0.8fr_1.2fr] md:items-center">
        <p className="max-w-md font-heading text-xl leading-relaxed text-[#e6f2ef] sm:text-2xl">
          DRIVEN BY REAL-WORLD DATA AND MEASURED RESULTS, WE BUILT A PRIVACY LAYER THAT HOLDS UP.
        </p>
        <div className="grid gap-8 border-l border-white/15 pl-6 sm:grid-cols-2 sm:gap-10 sm:pl-10">
          <div>
            <p className="font-mono text-5xl tracking-tight text-[#e6f2ef] sm:text-6xl">2.4%</p>
            <p className="mt-3 font-mono text-xs uppercase tracking-[0.14em] text-[#7a948f]">LEFT VISIBLE</p>
          </div>
          <div>
            <p className="font-mono text-5xl tracking-tight text-[#e6f2ef] sm:text-6xl">98.5%</p>
            <p className="mt-3 font-mono text-xs uppercase tracking-[0.14em] text-[#7a948f]">TEXT LEFT INTACT</p>
          </div>
        </div>
      </div>
    </section>
  )
}
