import { lazy, Suspense, useState } from 'react'
import { motion, useReducedMotion } from 'motion/react'
import { HINGLISH_SAMPLE_PARTS } from './sampleText'

const DecryptedText = lazy(() => import('@/components/DecryptedText'))

export function Hero() {
  const [shielded, setShielded] = useState(true)
  const [hoveredToken, setHoveredToken] = useState(null)
  const [pinnedToken, setPinnedToken] = useState(null)
  const shouldReduceMotion = useReducedMotion()

  return (
    <section className="hero-background relative py-12">
      <div className="mx-auto grid w-[min(100%-32px,1100px)] items-center gap-8 min-[960px]:grid-cols-[1.1fr_1fr] min-[960px]:gap-12">
        <div>
          <h1 className="max-w-[20ch] font-display text-[clamp(2.5rem,4.5vw,4rem)] leading-[1.08] tracking-tight text-text">
            Your logs shouldn&apos;t know anyone&apos;s Aadhaar.
          </h1>
          <p className="mt-3 max-w-xl text-lg leading-7 text-text sm:text-xl sm:leading-8">
            OBSCURA masks Aadhaar, PAN and UPI IDs in English, Hinglish and Devanagari before text reaches a log file or an LLM. It runs locally and the tokens can be reversed.
          </p>
          <a
            href="#playground"
            className="mt-3 inline-flex min-h-11 items-center justify-center rounded-[4px] bg-tape px-5 py-2 font-body text-base font-bold text-paper transition-[transform,opacity] duration-200 hover:bg-tape/90"
          >
            Try it live
          </a>
        </div>

        <div>
          <div className="rounded-[4px] border border-border bg-paper p-5 text-ink sm:p-7">
          <div className="flex flex-wrap gap-2" role="group" aria-label="Example display mode">
            <button
              type="button"
              aria-pressed={!shielded}
              onClick={() => {
                setShielded(false)
                setHoveredToken(null)
                setPinnedToken(null)
              }}
              className={`min-h-11 rounded-[4px] border px-4 py-2 text-base font-semibold transition-[transform,opacity] duration-200 ${shielded ? 'border-border bg-dossier text-text hover:bg-raised' : 'border-border bg-raised text-text'}`}
            >
              Raw
            </button>
            <button
              type="button"
              aria-pressed={shielded}
              onClick={() => {
                setShielded(true)
                setHoveredToken(null)
                setPinnedToken(null)
              }}
              className={`min-h-11 rounded-[4px] border px-4 py-2 text-base font-semibold transition-[transform,opacity] duration-200 ${shielded ? 'border-border bg-raised text-text' : 'border-border bg-dossier text-text hover:bg-raised'}`}
            >
              Shielded
            </button>
          </div>

          <p className="mt-3 text-lg leading-relaxed sm:text-xl">
            {HINGLISH_SAMPLE_PARTS.map((part, index) => {
              if (!part.token) {
                return <span key={index}>{part.text}</span>
              }

              const stampIndex = HINGLISH_SAMPLE_PARTS
                .slice(0, index + 1)
                .filter((samplePart) => samplePart.token).length - 1
              const isRevealed =
                hoveredToken === part.token || pinnedToken === part.token

              return (
                <span
                  key={part.token}
                  className="relative inline-block"
                  onMouseEnter={() => setHoveredToken(part.token)}
                  onMouseLeave={() => setHoveredToken(null)}
                >
                  {shielded ? (
                    <motion.button
                      type="button"
                      aria-label={
                        isRevealed
                          ? `${part.label} token ${part.token}`
                          : `${part.label} hidden. Token ${part.token}`
                      }
                      aria-pressed={isRevealed}
                      onFocus={() => setHoveredToken(part.token)}
                      onBlur={() => setHoveredToken(null)}
                      onClick={() =>
                        setPinnedToken(pinnedToken === part.token ? null : part.token)
                      }
                      initial={shouldReduceMotion ? false : { opacity: 0, scaleX: 0 }}
                      animate={{ opacity: 1, scaleX: 1 }}
                      transition={{
                        duration: 0.2,
                        delay: shouldReduceMotion ? 0 : stampIndex * 0.2,
                      }}
                      style={{ transformOrigin: 'left center' }}
                      className={`inline-block cursor-help whitespace-nowrap rounded-[2px] px-1.5 py-0.5 font-semibold leading-tight ${
                        isRevealed
                          ? 'border border-tape bg-paper text-tape-text'
                          : 'redaction-bar'
                      }`}
                    >
                      {isRevealed ? (
                        <Suspense fallback={part.token}>
                          <DecryptedText
                            text={part.token}
                            speed={25}
                            maxIterations={8}
                            effect="fade"
                            className="text-tape-text"
                          />
                        </Suspense>
                      ) : (
                        <span aria-hidden="true">{part.text}</span>
                      )}
                    </motion.button>
                  ) : (
                    <span>{part.text}</span>
                  )}
                </span>
              )
            })}
          </p>
          <p className="mt-2 text-base font-semibold">
            Order{' '}
            <span className="underline decoration-ink-muted underline-offset-4">482913746582</span>{' '}
            <span className="text-ink-muted">left alone</span>
          </p>
          </div>
          <p className="mt-3 text-sm text-text/80">Hover a bar to see its token.</p>
        </div>
      </div>
    </section>
  )
}