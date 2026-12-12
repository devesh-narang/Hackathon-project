import { BrainCircuit, Fingerprint, Replace } from 'lucide-react'

import { SectionShell } from '@/components/landing/SectionShell'

const STEPS = [
  {
    title: 'Rules + checksum',
    copy: 'Detect structured IDs and distinguish a valid Aadhaar from an order number using Verhoeff and Luhn checksums.',
    icon: Fingerprint,
  },
  {
    title: 'Small model for names and addresses',
    copy: 'Use local language context for names and addresses in English, Hinglish and Devanagari.',
    icon: BrainCircuit,
  },
  {
    title: 'Reversible tokens',
    copy: 'Swap matches for placeholders and restore values when needed — vault lives 30 minutes in memory.',
    icon: Replace,
  },
]

export function HowItWorksSection() {
  return (
    <section id="how-it-works" className="bg-white" style={{ height: '100vh' }}>
      <SectionShell className="wrap h-full flex flex-col justify-center">
        <div className="flex flex-col h-full">
          <div className="max-w-2xl">
            <p className="text-sm font-semibold text-teal-700">How Obscura works</p>
            <h2 className="mt-3 text-3xl font-semibold tracking-[-0.035em] text-slate-950 sm:text-4xl">
              Detect. Mask. Restore.
            </h2>
          </div>

          <div className="mt-10 grid gap-6 md:grid-cols-3 flex-1">
            {STEPS.map((step) => {
              const Icon = step.icon
              return (
                <article key={step.title} className="landing-card h-full p-6 sm:p-8 flex flex-col">
                  <div className="inline-flex size-10 items-center justify-center rounded-lg bg-teal-50 text-teal-700">
                    <Icon className="size-5" aria-hidden="true" />
                  </div>
                  <h3 className="mt-5 text-lg font-semibold leading-6 text-slate-900">{step.title}</h3>
                  <p className="mt-3 text-sm leading-6 text-slate-600 flex-1">{step.copy}</p>
                </article>
              )
            })}
          </div>

          <div className="mt-12 flex-1 min-h-[200px]">
            <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm h-full">
              <div className="grid md:grid-cols-2 h-full">
                <div className="border-r border-slate-200 p-5 sm:p-6 h-full flex flex-col justify-center">
                  <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-500">Before</p>
                  <p className="font-mono text-sm leading-7 text-slate-700">
                    mera Aadhaar{' '}
                    <mark className="rounded bg-teal-50 px-1 text-slate-900 border border-teal-200">
                      2341 2341 2346
                    </mark>{' '}
                    hai, PAN{' '}
                    <mark className="rounded bg-teal-50 px-1 text-slate-900 border border-teal-200">
                      ABCDE1234F
                    </mark>, refund{' '}
                    <mark className="rounded bg-teal-50 px-1 text-slate-900 border border-teal-200">
                      demo.user@okaxis
                    </mark>{' '}
                    pe bhejo
                  </p>
                </div>
                <div className="p-5 sm:p-6 h-full flex flex-col justify-center">
                  <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-teal-700">After (ai_prompt preset)</p>
                  <p className="font-mono text-sm leading-7 text-slate-700">
                    mera Aadhaar{' '}
                    <TokenChip>AADHAAR_1</TokenChip> hai, PAN <TokenChip>PAN_1</TokenChip>, refund{' '}
                    <TokenChip>UPI_1</TokenChip> pe bhejo
                  </p>
                </div>
              </div>
            </div>
          </div>
          <p className="mt-4 text-xs text-slate-500 text-left pb-8">
            Example identifiers are synthetic; the Aadhaar shown passes the Verhoeff checksum.
          </p>
        </div>
      </SectionShell>
    </section>
  )
}

function TokenChip({ children }: { children: string }) {
  return (
    <span className="inline-flex rounded-md border border-teal-200 bg-teal-50 px-2 py-0.5 font-mono text-xs font-semibold text-teal-800">
      [{children}]
    </span>
  )
}