import { BrainCircuit, Fingerprint, Repeat2, ShieldCheck } from 'lucide-react'

const FEATURES = [
  {
    number: '01',
    title: 'RULES AND CHECKSUMS',
    copy: 'Validate structured IDs before masking.',
    icon: Fingerprint,
  },
  {
    number: '02',
    title: 'FINE-TUNED MODEL',
    copy: 'Find names and addresses in local text.',
    icon: BrainCircuit,
  },
  {
    number: '03',
    title: 'REVERSIBLE TOKENS',
    copy: 'Restore original values when needed.',
    icon: Repeat2,
  },
  {
    number: '04',
    title: 'ORDER ID SAFE',
    copy: 'Leave lookalike 12-digit order IDs intact.',
    icon: ShieldCheck,
  },
]

export function FeatureStripSection() {
  return (
    <section id="how-it-works" className="scroll-mt-24 py-12 sm:py-16">
      <div className="wrap">
        <h2 className="mb-6 font-mono text-xs uppercase tracking-[0.14em] text-[#7a948f]">HOW IT WORKS</h2>
        <div className="grid border-y border-white/15 sm:grid-cols-2 lg:grid-cols-4">
          {FEATURES.map((feature, index) => {
            const Icon = feature.icon
            return (
              <article
                key={feature.number}
                className={`feature-cell group relative min-h-48 border-b border-white/15 p-5 focus-within:bg-[#2af5c8]/[0.07] hover:bg-[#2af5c8]/[0.07] sm:min-h-52 sm:border-r sm:p-6 ${
                  index === 0 ? 'bg-[#2af5c8]/[0.07]' : ''
                } ${index >= 2 ? 'sm:border-b-0' : ''} ${index === 3 ? 'lg:border-r-0' : ''}`}
              >
                <span className="absolute right-5 top-5 font-mono text-lg text-[#7a948f]" aria-hidden="true">↘</span>
                <Icon size={20} strokeWidth={1.5} className="text-[#e6f2ef]" aria-hidden="true" />
                <p className="mt-6 font-mono text-[11px] uppercase tracking-[0.12em] text-[#e6f2ef]">
                  {feature.number} {feature.title}
                </p>
                <p className="mt-2 max-w-[24ch] text-sm leading-6 text-[#7a948f]">{feature.copy}</p>
              </article>
            )
          })}
        </div>
      </div>
    </section>
  )
}
