import { useRef } from 'react'
import { ScratchToReveal } from '@/components/magicui/scratch-to-reveal'
import { AnimatedBeam } from '@/components/ui/animated-beam'
import { HINGLISH_SAMPLE_PARTS } from './sampleText'

const SAMPLE_AADHAAR = HINGLISH_SAMPLE_PARTS.find(
  (part) => part.token === '<AADHAAR_1>',
)
const SCRATCH_COLORS = ['#d8432b', '#d8432b', '#d8432b']
const MASKED_SAMPLE = HINGLISH_SAMPLE_PARTS.map(
  (part) => part.token ?? part.text,
).join('')

if (!SAMPLE_AADHAAR) {
  throw new Error('The sample text must include an Aadhaar value for the restore demo.')
}

export function FeatureStrip() {
  const flowRef = useRef(null)
  const rawRef = useRef(null)
  const obscuraRef = useRef(null)
  const destinationRef = useRef(null)

  return (
    <section id="how-it-works" className="scroll-mt-24 py-3 sm:py-4">
      <div className="mx-auto w-[min(100%-32px,1100px)]">
        <h2 className="mb-3 font-display text-4xl font-bold leading-tight text-ink sm:text-5xl">
          How it works
        </h2>
        <ol className="max-w-3xl space-y-3">
          <li>
            <h3 className="flex items-baseline gap-3 text-xl font-bold text-ink">
              <span className="font-display font-bold">1</span>Rules
            </h3>
            <p className="mt-2 text-base leading-7 text-muted">
              Checksums and patterns catch Aadhaar, PAN, UPI, phone, account and card numbers.
            </p>
          </li>
          <li>
            <h3 className="flex items-baseline gap-3 text-xl font-bold text-ink">
              <span className="font-display font-bold">2</span>Model
            </h3>
            <p className="mt-2 text-base leading-7 text-muted">
              A fine-tuned Qwen3.5-2B finds names, addresses and dates of birth.
            </p>
          </li>
          <li>
            <h3 className="flex items-baseline gap-3 text-xl font-bold text-ink">
              <span className="font-display font-bold">3</span>Mask
            </h3>
            <p className="mt-2 text-base leading-7 text-muted">
              Everything found becomes a token like{' '}
              <span className="font-semibold text-stamp">&lt;PAN_1&gt;</span>.
            </p>
          </li>
          <li>
            <h3 className="flex items-baseline gap-3 text-xl font-bold text-ink">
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
              <span className="font-mono text-base font-semibold text-stamp">
                {SAMPLE_AADHAAR.token}
              </span>
              <ScratchToReveal
                width={300}
                height={56}
                minScratchPercentage={25}
                gradientColors={SCRATCH_COLORS}
                className="overflow-hidden rounded-[4px] border border-stamp"
              >
                <span className="flex h-full items-center justify-center bg-page px-4 font-mono text-base font-semibold text-ink">
                  {SAMPLE_AADHAAR.text}
                </span>
              </ScratchToReveal>
            </div>
          </li>
        </ol>

        <div className="mt-8 border-y border-border py-5">
          <div
            ref={flowRef}
            aria-label="Text flow from raw text through OBSCURA to an LLM or log"
            className="relative flex min-h-20 flex-col items-center justify-between gap-5 py-2 sm:flex-row sm:gap-4"
          >
            <div className="relative z-10 bg-page px-2 text-center sm:w-1/3">
              <span ref={rawRef} className="font-semibold text-ink-blue">
                Raw text
              </span>
            </div>
            <div className="relative z-10 bg-page px-2 text-center sm:w-1/3">
              <span ref={obscuraRef} className="font-display text-xl font-bold text-ink-blue">
                OBSCURA
              </span>
            </div>
            <div className="relative z-10 max-w-full bg-page px-2 text-center sm:w-1/3">
              <span ref={destinationRef} className="font-semibold text-ink-blue">
                LLM / log
              </span>
              <span className="mt-2 block break-words text-sm text-muted">
                Masked version:{' '}
                <span className="text-stamp">{MASKED_SAMPLE}</span>
              </span>
            </div>
            <AnimatedBeam
              containerRef={flowRef}
              fromRef={rawRef}
              toRef={obscuraRef}
              duration={0.2}
              repeatDelay={1.2}
              pathColor="#d5dbe8"
              beamColor="#12264a"
            />
            <AnimatedBeam
              containerRef={flowRef}
              fromRef={obscuraRef}
              toRef={destinationRef}
              duration={0.2}
              repeatDelay={1.2}
              pathColor="#d5dbe8"
              beamColor="#12264a"
            />
          </div>
        </div>
      </div>
    </section>
  )
}
