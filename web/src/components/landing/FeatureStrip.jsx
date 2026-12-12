import { BrainCircuit, Fingerprint, Repeat2, ShieldCheck } from 'lucide-react'

const features = [
  [Fingerprint, '01 RULES AND CHECKSUMS', 'Validate structured IDs before masking.'],
  [BrainCircuit, '02 FINE-TUNED MODEL', 'Find names and addresses in local text.'],
  [Repeat2, '03 REVERSIBLE TOKENS', 'Restore original values when needed.'],
  [ShieldCheck, '04 ORDER ID SAFE', 'Leave lookalike 12-digit order IDs intact.'],
]

export function FeatureStrip() {
  return (
    <section id="how-it-works" className="scroll-mt-24 py-12 sm:py-16">
      <div className="mx-auto w-[min(100%-32px,1100px)]">
        <h2 className="mb-6 font-mono text-xs uppercase tracking-widest text-muted">HOW IT WORKS</h2>
        <div className="grid border-y border-line-soft sm:grid-cols-2 lg:grid-cols-4">
          {features.map(([Icon, title, copy], i) => (
            <article key={title} className={`group relative min-h-48 border-b border-line-soft p-5 transition-colors hover:bg-mint/[0.07] sm:border-r sm:p-6 ${i === 0 ? 'bg-mint/[0.07]' : ''} ${i >= 2 ? 'sm:border-b-0' : ''} ${i === 3 ? 'lg:border-r-0' : ''}`}>
              <span aria-hidden="true" className="absolute right-5 top-5 font-mono text-lg text-muted">↘</span>
              <Icon size={20} strokeWidth={1.5} aria-hidden="true" />
              <p className="mt-6 font-mono text-[10px] uppercase tracking-wider">{title}</p>
              <p className="mt-2 max-w-[24ch] text-sm leading-6 text-muted">{copy}</p>
            </article>
          ))}
        </div>
      </div>
    </section>
  )
}
