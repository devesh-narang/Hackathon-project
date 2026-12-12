export function HeroSection() {
  const bars = [
    { label: 'OBSCURA', value: 2.4 },
    { label: 'OPENAI FILTER', value: 12 },
    { label: 'PRESIDIO', value: 33.8 },
    { label: 'INDIC-PII', value: 38.7 },
  ]

  const coverage = [
    { label: 'NAME', value: 6.3 }, { label: 'ADDRESS', value: 1.9 }, { label: 'DOB', value: 0 },
    { label: 'AADHAAR', value: 0 }, { label: 'PAN', value: 0 }, { label: 'PHONE', value: 2.6 },
    { label: 'UPI', value: 0 }, { label: 'ACCOUNT', value: 0 }, { label: 'CARD', value: 0 },
  ]

  return (
    <section className="hero-background relative min-h-[760px] overflow-hidden pb-12 pt-32 sm:min-h-screen">
      <div className="hero-grid absolute inset-0 opacity-80" aria-hidden="true" />
      <div className="pointer-events-none absolute right-[5%] top-24 grid w-[40%] max-w-[500px] grid-cols-7 gap-x-8 gap-y-7 opacity-30" aria-hidden="true">
        {Array.from({ length: 42 }, (_, i) => <span key={i} className="font-mono text-sm text-muted">+</span>)}
      </div>
      <div className="relative mx-auto flex min-h-[620px] w-[min(100%-32px,1100px)] flex-col justify-between gap-14">
        <h1 className="font-display text-[clamp(2rem,8vw,6.5rem)] leading-[1.08]">
          <span className="block whitespace-nowrap text-text">YOUR LOGS</span>
          <span className="block whitespace-nowrap text-muted">SHOULDN'T KNOW ANYONE'S AADHAAR</span>
        </h1>

        <div className="grid gap-4 lg:grid-cols-2">
          <article className="hud-panel p-5 sm:p-7">
            <div className="flex items-start justify-between">
              <div>
                <p className="font-mono text-sm uppercase tracking-widest text-muted">LEFT VISIBLE</p>
                <p className="mt-3 font-mono text-5xl">{'2.4'}<span className="text-tape-text">%</span></p>
              </div>
              <span className="font-mono text-sm uppercase text-muted">TEST SET</span>
            </div>
            <div className="mt-7 space-y-4">
              {bars.map(({ label, value }, i) => (
                <div key={label} className="grid grid-cols-[116px_1fr_48px] items-center gap-3">
                  <span className="font-mono text-sm uppercase text-muted">{label}</span>
                  <div className="h-1.5 bg-border">
                    <div className={`h-full ${i === 0 ? 'bg-raised' : 'bg-border'}`} style={{ width: `${value / 40 * 100}%` }} />
                  </div>
                  <span className={`text-right font-mono text-sm ${i === 0 ? 'text-tape-text' : 'text-text'}`}>{Number(value).toFixed(1)}%</span>
                </div>
              ))}
            </div>
          </article>

          <article className="hud-panel p-5 sm:p-7">
            <p className="font-mono text-sm uppercase tracking-widest text-muted">COVERAGE BY TYPE</p>
            <div className="mt-6 grid grid-cols-3 gap-px border border-border bg-dossier">
              {coverage.map(({ label, value }) => (
                <div key={label} className="bg-dossier p-3">
                  <div className="flex justify-between gap-1">
                    <span className="font-mono text-sm uppercase text-muted">{label}</span>
                    <span className="font-mono text-sm text-text">{Number(value).toFixed(1)}%</span>
                  </div>
                  <div className="mt-3 h-1 bg-border">
                    <div className="h-full bg-raised" style={{ width: `${value}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </article>
        </div>
      </div>
    </section>
  )
}