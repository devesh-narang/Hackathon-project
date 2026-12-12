import { useEffect, useState } from 'react'

const bars = [
  ['OBSCURA', 2.4],
  ['OPENAI FILTER', 12],
  ['PRESIDIO', 33.8],
  ['INDIC-PII', 38.7],
]

const coverage = [
  ['NAME', 6.3], ['ADDRESS', 1.9], ['DOB', 0],
  ['AADHAAR', 0], ['PAN', 0], ['PHONE', 2.6],
  ['UPI', 0], ['ACCOUNT', 0], ['CARD', 0],
]

export function Hero() {
  const [count, setCount] = useState(0)

  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      setCount(2.4)
      return
    }

    const start = performance.now()
    let frame
    const tick = (now) => {
      const progress = Math.min((now - start) / 800, 1)
      setCount(Number((2.4 * progress).toFixed(1)))
      if (progress < 1) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [])

  return (
    <section className="hero-background relative min-h-[760px] overflow-hidden pb-12 pt-32 sm:min-h-screen">
      <div className="hero-grid absolute inset-0 opacity-80" aria-hidden="true" />
      <div className="pointer-events-none absolute right-[5%] top-24 grid w-[40%] max-w-[500px] grid-cols-7 gap-x-8 gap-y-7 opacity-30" aria-hidden="true">
        {Array.from({ length: 42 }, (_, i) => <span key={i} className="font-mono text-sm text-mint">+</span>)}
      </div>
      <div className="relative mx-auto flex min-h-[620px] w-[min(100%-32px,1100px)] flex-col justify-between gap-14">
        <h1 className="font-display text-[clamp(2rem,8vw,6.5rem)] leading-[1.08]">
          <span className="block whitespace-nowrap text-ink">PRIVACY LAYER</span>
          <span className="block whitespace-nowrap text-dim">FOR INDIAN DATA</span>
        </h1>

        <div className="grid gap-4 lg:grid-cols-2">
          <article className="hud-panel p-5 sm:p-7">
            <div className="flex items-start justify-between">
              <div>
                <p className="font-mono text-xs uppercase tracking-widest text-muted">LEFT VISIBLE</p>
                <p className="mt-3 font-mono text-5xl">{count.toFixed(1)}<span className="text-mint">%</span></p>
              </div>
              <span className="font-mono text-[10px] uppercase text-muted">TEST SET</span>
            </div>
            <div className="mt-7 space-y-4">
              {bars.map(([label, value], i) => (
                <div key={label} className="grid grid-cols-[116px_1fr_48px] items-center gap-3">
                  <span className="font-mono text-[10px] uppercase text-muted">{label}</span>
                  <div className="h-1.5 bg-track">
                    <div className={`h-full ${i === 0 ? 'bg-mint' : 'bg-bar'}`} style={{ width: `${value / 40 * 100}%` }} />
                  </div>
                  <span className={`text-right font-mono text-xs ${i === 0 ? 'text-mint' : 'text-ink'}`}>{Number(value).toFixed(1)}%</span>
                </div>
              ))}
            </div>
          </article>

          <article className="hud-panel p-5 sm:p-7">
            <p className="font-mono text-xs uppercase tracking-widest text-muted">COVERAGE BY TYPE</p>
            <div className="mt-6 grid grid-cols-3 gap-px border border-line-soft bg-line-soft">
              {coverage.map(([label, value]) => (
                <div key={label} className="bg-panel p-3">
                  <div className="flex justify-between gap-1">
                    <span className="font-mono text-[10px] uppercase text-muted">{label}</span>
                    <span className="font-mono text-[10px]">{Number(value).toFixed(1)}%</span>
                  </div>
                  <div className="mt-3 h-1 bg-track">
                    <div className="h-full bg-mint" style={{ width: `${value}%` }} />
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
