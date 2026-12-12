import { SectionShell } from '@/components/landing/SectionShell'

export function HowItWorksSection() {
  return (
    <section id="how-it-works" className="pt-24 sm:py-28">
      <SectionShell className="wrap">
        <div className="max-w-3xl">
          <h2 className="font-display text-3xl sm:text-5xl font-bold leading-tight tracking-tight text-text">
            How Obscura works
          </h2>
          <p className="mt-3 text-lg text-muted leading-relaxed">
            <span className="font-semibold">1 Rules:</span> checksums and patterns catch Aadhaar, PAN, UPI, phone, account and card numbers. Fixed-format IDs are validated with Verhoeff (Aadhaar) and Luhn (cards).
          </p>
          <p className="mt-4 text-lg text-muted leading-relaxed">
            <span className="font-semibold">2 Model:</span> a fine-tuned Qwen3.5-2B finds names, addresses and dates of birth in English, Hinglish and Devanagari context.
          </p>
          <p className="mt-4 text-lg text-muted leading-relaxed">
            <span className="font-semibold">3 Mask:</span> everything found becomes a token like <span className="font-stamp text-tape-text font-semibold">[PAN_1]</span>. The same real value always gets the same placeholder within one vault.
          </p>
          <p className="mt-4 text-lg text-muted leading-relaxed">
            <span className="font-semibold">4 Restore:</span> keep the token map if you need the originals back. The vault lives 30 minutes in memory only.
          </p>
        </div>
      </SectionShell>
    </section>
  )
}