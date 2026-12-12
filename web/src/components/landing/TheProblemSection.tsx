export function TheProblemSection() {
  return (
    <section id="the-problem" className="pt-24 sm:py-28">
      <div className="wrap">
        <h2 className="font-display text-3xl sm:text-5xl font-bold leading-tight tracking-tight text-text">
          Extra copies of personal data leave the building every day
        </h2>
        <p className="mt-4 text-lg text-muted leading-relaxed">
          Support desks, log pipelines and AI prompts all create extra copies. Existing tools miss Hinglish
          names, confuse order IDs with Aadhaar, and send data to the cloud.
        </p>
        <div className="mt-8 grid gap-4 md:grid-cols-3">
          <div className="p-4 sm:p-6 rounded border border-border bg-dossier text-text">
            <div className="flex items-center gap-3 mb-3">
              <span className="size-4 text-tape-text" aria-hidden="true" />
              <span className="font-mono text-sm uppercase tracking-wider text-tape-text">Support tickets leak</span>
            </div>
            <p className="font-mono text-sm leading-relaxed">
              Agents paste full customer conversations — Aadhaar, PAN, UPI, phone numbers — into shared channels, CRMs and AI assistants to resolve issues faster.
            </p>
          </div>
          <div className="p-4 sm:p-6 rounded border border-border bg-dossier text-text">
            <div className="flex items-center gap-3 mb-3">
              <span className="size-4 text-tape-text" aria-hidden="true" />
              <span className="font-mono text-sm uppercase tracking-wider text-tape-text">SMS and call logs leak</span>
            </div>
            <p className="font-mono text-sm leading-relaxed">
              Banks and fintechs ingest millions of transactional SMS logs for fraud models. Raw identifiers sit in data lakes and training sets without masking.
            </p>
          </div>
          <div className="p-4 sm:p-6 rounded border border-border bg-dossier text-text">
            <div className="flex items-center gap-3 mb-3">
              <span className="size-4 text-tape-text" aria-hidden="true" />
              <span className="font-mono text-sm uppercase tracking-wider text-tape-text">AI prompts leak</span>
            </div>
            <p className="font-mono text-sm leading-relaxed">
              Developers and analysts send production data to LLMs for coding help, summarisation and classification. India-specific IDs are rarely caught by generic filters.
            </p>
          </div>
        </div>
      </div>
    </section>
  )
}