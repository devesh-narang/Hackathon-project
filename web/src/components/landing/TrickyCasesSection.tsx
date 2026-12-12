import { CheckCircle2, ShieldAlert } from 'lucide-react'

import { DiagonalEdge, SectionShell } from '@/components/landing/SectionShell'

export function TrickyCasesSection() {
  return (
    <section id="tricky-cases" className="bg-[#ffe14d] text-black relative overflow-hidden" style={{ height: '100vh' }}>
      <SectionShell className="wrap h-full flex flex-col justify-center">
        <div className="flex flex-col h-full">
          <div className="max-w-3xl space-y-4">
            <span className="inline-block rounded-full border-2 border-black bg-white px-3.5 py-1 text-xs font-bold tracking-wide text-black uppercase">
              Context + Checksums
            </span>
            <h2 className="font-display text-4xl leading-[0.98] font-extrabold tracking-[-0.035em] text-black sm:text-5xl md:text-6xl">
              Order ID or <span className="font-editorial-italic">Aadhaar</span>?
            </h2>
          </div>

          <div className="mt-10 grid grid-cols-1 gap-6 md:grid-cols-2 flex-1">
            {/* Order ID left alone */}
            <article className="sticker-card h-full bg-white p-6">
              <div className="mb-4 flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-full border-2 border-black bg-[#b8f7d4] px-3 py-1 text-xs font-extrabold">
                  <CheckCircle2 className="size-3.5" />
                  12-digit Order ID · Kept
                </span>
                <span className="font-mono text-xs font-bold text-black/60">Fails Verhoeff</span>
              </div>
              <div className="rounded-xl border-2 border-black/15 bg-[#fdfbf4] p-4 font-mono text-sm leading-relaxed">
                &ldquo;Hi, my order no{' '}
                <span className="rounded border-2 border-dashed border-black/50 bg-zinc-100 px-1.5 py-0.5 font-bold">
                  483917250263
                </span>{' '}
                has not arrived yet.&rdquo;
              </div>
              <p className="mt-3 text-sm font-medium text-black/75">
                Left untouched — order numbers, UTRs, and PF UANs stay readable instead of turning
                into noisy false alarms.
              </p>
            </article>

            {/* Real Aadhaar masked */}
            <article className="sticker-card h-full bg-[#e8dcff] p-6">
              <div className="mb-4 flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-full border-2 border-black bg-[#ff8fcf] px-3 py-1 text-xs font-extrabold">
                  <ShieldAlert className="size-3.5" />
                  Valid Aadhaar · Masked
                </span>
                <span className="font-mono text-xs font-bold text-black/60">Passes Verhoeff</span>
              </div>
              <div className="rounded-xl border-2 border-black/15 bg-white p-4 font-mono text-sm leading-relaxed">
                &ldquo;For KYC my Aadhaar is{' '}
                <span className="rounded-full border-2 border-black bg-[#ff8fcf] px-2.5 py-0.5 text-xs font-extrabold">
                  [AADHAAR_1]
                </span>
                .&rdquo;
              </div>
              <p className="mt-3 text-sm font-medium text-black/75">
                Verified with Verhoeff checksum + surrounding context before swapping for a
                reversible token.
              </p>
            </article>
          </div>

          {/* Hinglish / Devanagari example */}
          <div className="mt-6 flex-1 min-h-[180px]">
            <div className="sticker-card bg-[#ffd9c2] p-6 h-full flex flex-col">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <span className="rounded-full border-2 border-black bg-white px-3 py-1 text-xs font-extrabold uppercase">
                  Hinglish &amp; Devanagari
                </span>
                <span className="font-mono text-xs font-bold text-black/70">
                  Exact-match guard prevents hallucinations
                </span>
              </div>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 flex-1">
                <div className="rounded-xl border-2 border-black/20 bg-white/80 p-4 text-sm leading-relaxed font-medium flex items-center justify-center">
                  मेरा नाम <mark className="rounded bg-[#ffe14d] px-1 font-bold">रमेश कुमार</mark>{' '}
                  है। मेरा आधार नंबर{' '}
                  <mark className="rounded bg-[#ffe14d] px-1 font-bold">2341 2341 2346</mark> है।
                </div>
                <div className="rounded-xl border-2 border-black/20 bg-white p-4 text-sm leading-relaxed font-medium flex items-center justify-center">
                  मेरा नाम{' '}
                  <span className="rounded-full border-2 border-black bg-[#e8dcff] px-2.5 py-0.5 font-mono text-xs font-extrabold">
                    [NAME_1]
                  </span>{' '}
                  है। मेरा आधार नंबर{' '}
                  <span className="rounded-full border-2 border-black bg-[#ff8fcf] px-2.5 py-0.5 font-mono text-xs font-extrabold">
                    [AADHAAR_1]
                  </span>{' '}
                  है।
                </div>
              </div>
            </div>
          </div>
          <div className="pb-8" />
        </div>
      </SectionShell>

      <DiagonalEdge nextColor="#ffffff" direction="left-to-right" />
    </section>
  )
}