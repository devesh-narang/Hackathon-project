import { MessageSquare, Smartphone, Bot, AlertTriangle } from 'lucide-react'

import { SectionShell } from '@/components/landing/SectionShell'

const PROBLEM_CARDS = [
  {
    title: 'Support tickets leak',
    copy:
      'Agents paste full customer conversations — Aadhaar, PAN, UPI, phone numbers — into shared channels, CRMs and AI assistants to resolve issues faster.',
    icon: MessageSquare,
  },
  {
    title: 'SMS and call logs leak',
    copy:
      'Banks and fintechs ingest millions of transactional SMS logs for fraud models. Raw identifiers sit in data lakes and training sets without masking.',
    icon: Smartphone,
  },
  {
    title: 'AI prompts leak',
    copy:
      'Developers and analysts send production data to LLMs for coding help, summarisation and classification. India-specific IDs are rarely caught by generic filters.',
    icon: Bot,
  },
]

export function TheProblemSection() {
  return (
    <section id="the-problem" className="bg-white" style={{ height: '100vh' }}>
      <SectionShell className="wrap h-full flex flex-col justify-center">
        <div className="flex flex-col h-full">
          <div className="max-w-2xl">
            <p className="text-sm font-semibold text-teal-700">The problem</p>
            <h2 className="mt-3 text-3xl font-semibold tracking-[-0.035em] text-slate-950 sm:text-4xl">
              Extra copies of personal data leave the building every day.
            </h2>
            <p className="mt-4 text-base leading-7 text-slate-600">
              Support desks, log pipelines and AI prompts all create extra copies. Existing tools miss Hinglish
              names, confuse order IDs with Aadhaar, and send data to the cloud.
            </p>
          </div>

          <div className="mt-10 grid gap-6 sm:grid-cols-3 flex-1">
            {PROBLEM_CARDS.map((item) => {
              const Icon = item.icon
              return (
                <article
                  key={item.title}
                  className="landing-card h-full p-6 sm:p-8 flex flex-col relative"
                >
                  <div className="absolute top-4 right-4 inline-flex size-10 items-center justify-center rounded-lg bg-teal-50 text-teal-700">
                    <Icon className="size-5" aria-hidden="true" />
                  </div>
                  <div className="flex-1 pt-12">
                    <h3 className="text-base font-semibold text-slate-900">{item.title}</h3>
                    <p className="mt-2 text-sm leading-6 text-slate-600">{item.copy}</p>
                  </div>
                  <div className="mt-4 inline-flex items-center gap-1.5 text-xs font-medium text-teal-700">
                    <AlertTriangle className="size-3.5" aria-hidden="true" />
                    <span>Real risk under DPDP Act</span>
                  </div>
                </article>
              )
            })}
          </div>
          <div className="pb-8" />
        </div>
      </SectionShell>
    </section>
  )
}