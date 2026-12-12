import { ScratchToReveal } from '@/components/magicui/scratch-to-reveal'
import { HINGLISH_SAMPLE_PARTS } from './sampleText'

const SAMPLE_AADHAAR = HINGLISH_SAMPLE_PARTS.find(
  (part) => part.token === '<AADHAAR_1>',
)
const MASKED_SAMPLE = HINGLISH_SAMPLE_PARTS.map(
  (part) => part.token ?? part.text,
).join('')

if (!SAMPLE_AADHAAR) {
  throw new Error('The sample text must include an Aadhaar value for the restore demo.')
}

export function FeatureStrip() {
  return (
    <section id="how-it-works" className="scroll-mt-24 py-5 md:py-8">
      <div className="mx-auto w-[min(100%-32px,1100px)]">
        <h2 className="mb-3 font-display text-4xl font-bold leading-tight text-text sm:text-5xl">
          How it works
        </h2>
        <ol className="max-w-3xl space-y-3">
          <li>
            <h3 className="flex items-baseline gap-3 text-xl font-bold text-text">
              <span className="font-display font-bold">1</span>Rules
            </h3>
            <p className="mt-2 text-base leading-7 text-muted">
              Checksums and patterns catch Aadhaar, PAN, UPI, phone, account and card numbers.
            </p>
          </li>
          <li>
            <h3 className="flex items-baseline gap-3 text-xl font-bold text-text">
              <span className="font-display font-bold">2</span>Model
            </h3>
            <p className="mt-2 text-base leading-7 text-muted">
              A fine-tuned Qwen3.5-2B finds names, addresses and dates of birth.
            </p>
          </li>
          <li>
            <h3 className="flex items-baseline gap-3 text-xl font-bold text-text">
              <span className="font-display font-bold">3</span>Mask
            </h3>
            <p className="mt-2 text-base leading-7 text-muted">
              Everything found becomes a token like{' '}
              <span className="font-semibold text-tape-text">&lt;PAN_1&gt;</span>.
            </p>
          </li>
          <li>
            <h3 className="flex items-baseline gap-3 text-xl font-bold text-text">
              <span className="font-display font-bold">4</span>Restore
            </h3>
            <p className="mt-2 text-base leading-7 text-muted">
              Keep the token map if you need the originals back.
            </p>
            <p className="mt-3 text-base text-muted">Scratch to restore the sample Aadhaar:</p>
            <div
              role="group"
              aria-label="Scratch the red bar to restore the sample Aadhaar"
              className="mt-2 flex flex-col items-start gap-2 sm:flex-row sm:items-center"
            >
              <span className="font-mono text-base font-semibold text-text">
                {SAMPLE_AADHAAR.token}
              </span>
              <ScratchToReveal
                width={300}
                height={44}
                minScratchPercentage={25}
                className="overflow-hidden rounded-[4px] border border-tape"
              >
                <span className="flex h-full items-center justify-center bg-paper px-4 font-mono text-base font-semibold text-ink">
                  {SAMPLE_AADHAAR.text}
                </span>
              </ScratchToReveal>
            </div>
          </li>
        </ol>

        <div className="mt-8 border-y border-border py-5">
          <div
            aria-label="Text flow from raw text through OBSCURA to an LLM or log"
            className="grid grid-cols-[minmax(0,1fr)_24px_minmax(0,1fr)_24px_minmax(0,1.3fr)] items-start gap-1 py-2 sm:grid-cols-[minmax(0,1fr)_56px_minmax(0,1fr)_56px_minmax(0,1.3fr)] sm:gap-2"
          >
            <div className="text-center">
              <span className="font-semibold text-text">
                Raw text
              </span>
            </div>
            <svg aria-hidden="true" className="mt-2 h-3 w-6 text-border sm:w-14" viewBox="0 0 56 12" fill="none">
              <path d="M1 6h52m0 0-5-5m5 5-5 5" stroke="currentColor" strokeWidth="1" />
            </svg>
            <div className="text-center">
              <span className="font-display text-xl font-bold text-text">
                OBSCURA
              </span>
            </div>
            <svg aria-hidden="true" className="mt-2 h-3 w-6 text-border sm:w-14" viewBox="0 0 56 12" fill="none">
              <path d="M1 6h52m0 0-5-5m5 5-5 5" stroke="currentColor" strokeWidth="1" />
            </svg>
            <div className="min-w-0 text-center">
              <span className="font-semibold text-text">
                LLM / log
              </span>
            </div>
            <span className="col-span-5 mt-2 break-words text-right text-sm text-muted sm:col-start-5 sm:col-span-1">
              Masked version:{' '}
              <span className="text-tape-text">{MASKED_SAMPLE}</span>
            </span>
          </div>
        </div>
      </div>
    </section>
  )
}
