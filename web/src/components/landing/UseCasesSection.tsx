import { Bot, ClipboardList, Database, FileOutput, ScrollText } from 'lucide-react'

const USE_CASES = [
  { title: 'AI prompt gateway', icon: Bot },
  { title: 'BPO ticket masking', icon: ClipboardList },
  { title: 'Log scrubbing', icon: ScrollText },
  { title: 'Vendor export minimiser', icon: FileOutput },
  { title: 'Redacted test datasets', icon: Database },
]

export function UseCasesSection() {
  return (
    <section id="use-cases" className="relative scroll-mt-24 overflow-hidden py-20 sm:py-28">
      <div className="dot-grid pointer-events-none absolute inset-0 opacity-60" aria-hidden="true" />
      <div className="wrap relative">
        <h2 className="font-heading text-4xl leading-tight sm:text-6xl">
          A WORLD OF{' '}
          <span className="word-cycle relative inline-block min-w-[5.5ch] align-baseline text-[#60746f]" aria-label="LOGS, TICKETS, PROMPTS, EXPORTS">
            <span aria-hidden="true">LOGS</span>
            <span aria-hidden="true">TICKETS</span>
            <span aria-hidden="true">PROMPTS</span>
            <span aria-hidden="true">EXPORTS</span>
          </span>
        </h2>
        <div className="mt-10 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
          {USE_CASES.map((item) => {
            const Icon = item.icon
            return (
              <article key={item.title} className="hud-card flex min-h-32 flex-col justify-between p-4">
                <Icon size={20} strokeWidth={1.5} className="text-[#e6f2ef]" aria-hidden="true" />
                <h3 className="mt-6 text-sm font-semibold leading-5 text-[#e6f2ef]">{item.title}</h3>
              </article>
            )
          })}
        </div>
      </div>
    </section>
  )
}
