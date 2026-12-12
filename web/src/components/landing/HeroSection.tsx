import { useEffect, useState } from 'react'

const LEFT_VISIBLE = [
  { label: 'OBSCURA', value: 2.4, highlight: true },
  { label: 'OPENAI FILTER', value: 12, highlight: false },
  { label: 'PRESIDIO', value: 33.8, highlight: false },
  { label: 'INDIC-PII', value: 38.7, highlight: false },
]

const COVERAGE = [
  { label: 'NAME', value: 6.3 },
  { label: 'ADDRESS', value: 1.9 },
  { label: 'DOB', value: 0 },
  { label: 'AADHAAR', value: 0 },
  { label: 'PAN', value: 0 },
  { label: 'PHONE', value: 2.6 },
  { label: 'UPI', value: 0 },
  { label: 'ACCOUNT', value: 0 },
  { label: 'CARD', value: 0 },
]

export function HeroSection() {
  const [visibleValue, setVisibleValue] = useState(0)

  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      setVisibleValue(2.4)
      return
    }

    const duration = 800
    const startedAt = performance.now()
    let frameId = 0

    const animateCount = (now: number) => {
      const progress = Math.min((now - startedAt) / duration, 1)
      setVisibleValue(Number((2.4 * progress).toFixed(1)))
      if (progress < 1) frameId = window.requestAnimationFrame(animateCount)
    }

    frameId = window.requestAnimationFrame(animateCount)
    return () => window.cancelAnimationFrame(frameId)
  }, [])

  return (
    <section className="relative min-h-[760px] overflow-hidden bg-[linear-gradient(135deg,#05090a,#0b1214)] pt-32 pb-12 sm:min-h-screen">
      <div className="hero-grid pointer-events-none absolute inset-0" aria-hidden="true" />
      <div className="pointer-events-none absolute right-[4%] top-24 grid w-[44%] max-w-[560px] grid-cols-7 gap-x-8 gap-y-7 opacity-30" aria-hidden="true">
        {Array.from({ length: 42 }, (_, index) => (
          <span key={index} className="font-mono text-[14px] leading-none text-[#2af5c8]">+</span>
        ))}
      </div>

      <div className="wrap relative z-10 flex min-h-[620px] flex-col justify-between gap-14">
        <div className="max-w-5xl">
          <h1 className="font-heading text-[clamp(2.25rem,8vw,6.5rem)] leading-[0.94]">
            <span className="block whitespace-nowrap text-[#e6f2ef]">PRIVACY LAYER</span>
            <span className="mt-2 block whitespace-nowrap text-[#60746f]">FOR INDIAN DATA</span>
          </h1>
        </div>

        <div className="grid gap-4 lg:grid-cols-[1.15fr_0.85fr]">
          <article className="hud-card p-5 sm:p-7">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="font-mono text-xs uppercase tracking-[0.14em] text-[#7a948f]">LEFT VISIBLE</p>
                <p className="mt-3 font-mono text-5xl tracking-tight text-[#e6f2ef] sm:text-6xl">
                  {visibleValue.toFixed(1)}<span className="text-[#2af5c8]">%</span>
                </p>
              </div>
              <span className="font-mono text-xs uppercase text-[#7a948f]">TEST SET</span>
            </div>
            <div className="mt-7 space-y-4">
              {LEFT_VISIBLE.map((item) => (
                <div key={item.label} className="grid grid-cols-[116px_1fr_48px] items-center gap-3">
                  <span className="font-mono text-[11px] uppercase tracking-wide text-[#7a948f]">{item.label}</span>
                  <div className="h-1.5 bg-[#243234]">
                    <div
                      className={`h-full ${item.highlight ? 'bg-[#2af5c8]' : 'bg-[#71827e]'}`}
                      style={{ width: `${(item.value / 40) * 100}%` }}
                    />
                  </div>
                  <span className={`text-right font-mono text-xs ${item.highlight ? 'text-[#2af5c8]' : 'text-[#e6f2ef]'}`}>
                    {item.value.toFixed(1)}%
                  </span>
                </div>
              ))}
            </div>
          </article>

          <article className="hud-card p-5 sm:p-7">
            <p className="font-mono text-xs uppercase tracking-[0.14em] text-[#7a948f]">COVERAGE BY TYPE</p>
            <div className="mt-6 grid grid-cols-3 gap-px border border-white/10 bg-white/10">
              {COVERAGE.map((item) => (
                <div key={item.label} className="bg-[#0b1214] p-3 sm:p-4">
                  <div className="flex items-center justify-between gap-1">
                    <span className="font-mono text-[10px] uppercase tracking-wide text-[#7a948f]">{item.label}</span>
                    <span className="font-mono text-[11px] text-[#e6f2ef]">{item.value.toFixed(1)}%</span>
                  </div>
                  <div className="mt-3 h-1 bg-[#243234]">
                    <div className="h-full bg-[#2af5c8]" style={{ width: `${item.value}%` }} />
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
