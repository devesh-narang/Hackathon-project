export function FaqSection() {
  return (
    <section id="faq" className="pt-24 sm:py-28">
      <div className="wrap">
        <h2 className="font-display text-3xl sm:text-5xl font-bold leading-tight tracking-tight text-text">
          Common questions
        </h2>
        <div className="mt-6 prose prose-sm text-muted">
          <details className="mt-4">
            <summary className="cursor-pointer flex w-full items-center justify-between py-3">
              <span>Is it free?</span>
              <svg
                className="size-4 shrink-0 text-muted transition-transform"
                viewBox="0 0 24 24"
                fill="currentColor"
                aria-hidden="true"
              >
                <path d="M7 10l5 5 5-5" />
              </svg>
            </summary>
            <p className="mt-3 text-sm leading-relaxed text-muted">
              Yes. OBSCURA is free to use and open source (Apache 2.0).
            </p>
          </details>
          <details className="mt-4">
            <summary className="cursor-pointer flex w-full items-center justify-between py-3">
              <span>Does data leave my machine?</span>
              <svg
                className="size-4 shrink-0 text-muted transition-transform"
                viewBox="0 0 24 24"
                fill="currentColor"
                aria-hidden="true"
              >
                <path d="M7 10l5 5 5-5" />
              </svg>
            </summary>
            <p className="mt-3 text-sm leading-relaxed text-muted">
              Local package and desktop use can stay on-device. If you enable the optional gateway, it forwards already-masked text to the upstream service you configure — never raw PII.
            </p>
          </details>
          <details className="mt-4">
            <summary className="cursor-pointer flex w-full items-center justify-between py-3">
              <span>Does it support Hinglish and Devanagari?</span>
              <svg
                className="size-4 shrink-0 text-muted transition-transform"
                viewBox="0 0 24 24"
                fill="currentColor"
                aria-hidden="true"
              >
                <path d="M7 10l5 5 5-5" />
              </svg>
            </summary>
            <p className="mt-3 text-sm leading-relaxed text-muted">
              Yes. Rules and a small fine-tuned model are designed to handle Indian identifiers and text in English, Hinglish and Devanagari.
            </p>
          </details>
          <details className="mt-4">
            <summary className="cursor-pointer flex w-full items-center justify-between py-3">
              <span>Is this legal advice?</span>
              <svg
                className="size-4 shrink-0 text-muted transition-transform"
                viewBox="0 0 24 24"
                fill="currentColor"
                aria-hidden="true"
              >
                <path d="M7 10l5 5 5-5" />
              </svg>
            </summary>
            <p className="mt-3 text-sm leading-relaxed text-muted">
              No. It supports masking safeguards like DPDP Rule 6, but it does not provide legal advice
              or make anyone DPDP compliant.
            </p>
          </details>
          <details className="mt-4">
            <summary className="cursor-pointer flex w-full items-center justify-between py-3">
              <span>What is the model size and latency?</span>
              <svg
                className="size-4 shrink-0 text-muted transition-transform"
                viewBox="0 0 24 24"
                fill="currentColor"
                aria-hidden="true"
              >
                <path d="M7 10l5 5 5-5" />
              </svg>
            </summary>
            <p className="mt-3 text-sm leading-relaxed text-muted">
              The fine-tuned model is Qwen2.5-0.5B with a LoRA adapter (~200MB). On CPU it runs in
              ~120ms per 1k chars. The rules engine is ~5ms. The API returns a rules-only fallback if
              the model exceeds 8s.
            </p>
          </details>
          <details className="mt-4">
            <summary className="cursor-pointer flex w-full items-center justify-between py-3">
              <span>Can I self-host?</span>
              <svg
                className="size-4 shrink-0 text-muted transition-transform"
                viewBox="0 0 24 24"
                fill="currentColor"
                aria-hidden="true"
              >
                <path d="M7 10l5 5 5-5" />
              </svg>
            </summary>
            <p className="mt-3 text-sm leading-relaxed text-muted">
              Yes. The shield/ package has no web dependencies — import it directly in Python. The
              API (FastAPI) and playground (React) can be deployed anywhere. Dockerfile included.
            </p>
          </details>
        </div>
      </div>
    </section>
  )
}