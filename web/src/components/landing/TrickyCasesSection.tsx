import { SectionShell } from '@/components/landing/SectionShell'

export function TrickyCasesSection() {
  return (
    <section id="tricky-cases" className="pt-24 sm:py-28">
      <SectionShell className="wrap">
        <div className="max-w-3xl">
          <h2 className="font-display text-3xl sm:text-5xl font-bold leading-tight tracking-tight text-text">
            Context + checksums
          </h2>
          <p className="mt-3 text-lg text-muted leading-relaxed">
            OBSCURA distinguishes valid Indian IDs from lookalikes using checksums and surrounding context.
          </p>
          <div className="mt-8 grid gap-4 md:grid-cols-2">
            {/* Order ID left alone */}
            <article className="p-4 sm:p-6 rounded border border-border bg-dossier text-text">
              <div className="flex items-center gap-3 mb-3">
                <span className="size-4 text-tape-text" aria-hidden="true" />
                <span className="font-mono text-sm uppercase tracking-wider text-tape-text">Order ID safe</span>
              </div>
              <p className="font-mono text-sm leading-relaxed">
                "Hi, my order no <span className="font-stamp text-tape-text font-semibold">482913746582</span> has not arrived yet."
              </p>
              <p className="mt-2 text-sm text-muted">
                12-digit order IDs like 482913746582 are left untouched — they fail checksum validation
                and pass through without masking.
              </p>
            </article>

            {/* Valid Aadhaar masked */}
            <article className="p-4 sm:p-6 rounded border border-border bg-dossier text-text">
              <div className="flex items-center gap-3 mb-3">
                <span className="size-4 text-tape-text" aria-hidden="true" />
                <span className="font-mono text-sm uppercase tracking-wider text-tape-text">Valid Aadhaar</span>
              </div>
              <p className="font-mono text-sm leading-relaxed">
                "For KYC my Aadhaar is <span className="font-stamp text-tape-text font-semibold">[AADHAAR_1]</span>."
              </p>
              <p className="mt-2 text-sm text-muted">
                Verified with Verhoeff checksum + surrounding context before swapping for a reversible token.
              </p>
            </article>
          </div>

          {/* Hinglish / Devanagari example */}
          <div className="mt-8 p-4 sm:p-6 rounded border border-border bg-dossier text-text">
            <p className="font-mono text-sm uppercase tracking-wider text-muted mb-2">Hinglish &amp; Devanagari</p>
            <p className="font-mono text-base leading-relaxed font-medium">
              मेरा नाम <span className="font-semibold">रमेश कुमार</span> है। मेरा आधार नंबर <span className="font-stamp text-tape-text font-semibold">[AADHAAR_1]</span> है।</p>
            <p className="mt-3 text-sm text-muted">
              Exact-match guard prevents hallucinations — every model output is verified against the
              original text by string search before a vault entry is created.
            </p>
          </div>
        </div>
      </SectionShell>
    </section>
  )
}