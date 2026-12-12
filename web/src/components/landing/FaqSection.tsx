import { useState } from 'react'
import { ChevronDown, ShieldCheck } from 'lucide-react'

import { SectionShell } from '@/components/landing/SectionShell'

const FAQ_ITEMS = [
  {
    question: 'Is it free?',
    answer: 'Yes. Obscura is free to use and open source (Apache 2.0).',
  },
  {
    question: 'Does data leave my machine?',
    answer:
      'Local package and desktop use can stay on-device. If you enable the optional gateway, it forwards already-masked text to the upstream service you configure — never raw PII.',
  },
  {
    question: 'Does it support Hinglish and Devanagari?',
    answer:
      'Yes. Rules and a small fine-tuned model are designed to handle Indian identifiers and text in English, Hinglish and Devanagari.',
  },
  {
    question: 'Is this legal advice?',
    answer:
      'No. It supports masking safeguards like DPDP Rule 6, but it does not provide legal advice or make anyone DPDP compliant.',
  },
  {
    question: 'What is the model size and latency?',
    answer:
      'The fine-tuned model is Qwen2.5-0.5B with a LoRA adapter (~200MB). On CPU it runs in ~120ms per 1k chars. The rules engine is ~5ms. The API returns a rules-only fallback if the model exceeds 8s.',
  },
  {
    question: 'Can I self-host?',
    answer:
      'Yes. The shield/ package has no web dependencies — import it directly in Python. The API (FastAPI) and playground (React) can be deployed anywhere. Dockerfile included.',
  },
]

export function FaqSection() {
  const [openIndex, setOpenIndex] = useState<number | null>(null)

  return (
    <section id="faq" className="bg-white" style={{ height: '100vh' }}>
      <SectionShell className="wrap h-full flex flex-col justify-center">
        <div className="flex flex-col h-full">
          <div className="mb-8">
            <p className="text-sm font-semibold text-teal-700">FAQ</p>
            <h2 className="mt-3 text-3xl font-semibold tracking-tight text-slate-950 sm:text-4xl">
              Common questions.
            </h2>
          </div>
          <div className="divide-y divide-slate-200 flex-1 overflow-hidden">
            {FAQ_ITEMS.map((item, index) => {
              const isOpen = openIndex === index
              const answerId = `faq-answer-${index}`
              return (
                <div key={item.question}>
                  <button
                    type="button"
                    aria-expanded={isOpen}
                    aria-controls={answerId}
                    onClick={() => setOpenIndex(isOpen ? null : index)}
                    className="flex w-full items-center justify-between gap-4 py-5 text-left text-base font-semibold text-slate-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700"
                  >
                    {item.question}
                    <ChevronDown
                      className={`size-4 shrink-0 text-slate-500 transition-transform ${isOpen ? 'rotate-180' : ''}`}
                      aria-hidden="true"
                    />
                  </button>
                  {isOpen && (
                    <div id={answerId} className="max-w-3xl pb-5 pr-8 text-sm leading-6 text-slate-600">
                      {item.answer}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
          <div className="mt-8 flex-shrink-0 pb-8">
            <a
              href="#playground"
              className="inline-flex items-center gap-2 rounded-full bg-teal-700 px-6 py-3 text-sm font-semibold text-white transition-transform hover:-translate-y-0.5 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-teal-700"
            >
              <ShieldCheck className="size-4" aria-hidden="true" />
              Try the playground
            </a>
          </div>
        </div>
      </SectionShell>
    </section>
  )
}