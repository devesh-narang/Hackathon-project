import { useEffect, useState } from 'react'
import { Bot, ClipboardList, Database, FileOutput, ScrollText } from 'lucide-react'

const words = ['LOGS', 'TICKETS', 'PROMPTS', 'EXPORTS']
const cases = [
  [Bot, 'AI prompt gateway'],
  [ClipboardList, 'BPO ticket masking'],
  [ScrollText, 'Log scrubbing'],
  [FileOutput, 'Vendor export minimiser'],
  [Database, 'Redacted test datasets'],
]

export function UseCases() {
  const [wordIndex, setWordIndex] = useState(0)

  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return undefined
    const timer = window.setInterval(() => setWordIndex((index) => (index + 1) % words.length), 2000)
    return () => window.clearInterval(timer)
  }, [])

  return (
    <section id="use-cases" className="relative scroll-mt-24 overflow-hidden py-20 sm:py-28">
      <div aria-hidden="true" className="dot-grid absolute inset-0 opacity-60" />
      <div className="relative mx-auto w-[min(100%-32px,1100px)]">
        <h2 className="font-display text-4xl sm:text-6xl">
          A WORLD OF <span className="text-dim">{words[wordIndex]}</span>
        </h2>
        <div className="mt-10 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
          {cases.map(([Icon, title]) => (
            <article key={title} className="hud-panel flex min-h-32 flex-col justify-between p-4">
              <Icon size={20} strokeWidth={1.5} aria-hidden="true" />
              <h3 className="mt-6 text-sm font-semibold leading-5">{title}</h3>
            </article>
          ))}
        </div>
      </div>
    </section>
  )
}
