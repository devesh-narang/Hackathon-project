export function UseCasesSection() {
  return (
    <section id="use-cases" className="pt-24 sm:py-28">
      <div className="wrap">
        <h2 className="font-display text-3xl sm:text-5xl font-bold leading-tight tracking-tight text-text">
          A WORLD OF
        </h2>
        <div className="mt-6 prose prose-sm text-muted">
          <p>OBSCURA integrates into everyday workflows where Indian PII appears:</p>
          <ul className="list-decimal list-inside space-y-3">
            <li>
              <span className="font-mono text-sm uppercase tracking-wider text-muted">AI prompt gateway</span>
              <span className="font-medium">Mask text before sending to an LLM. Runs locally; tokens can be reversed if needed.</span>
            </li>
            <li>
              <span className="font-mono text-sm uppercase tracking-wider text-muted">BPO ticket masking</span>
              <span className="font-medium">Scrub support tickets and chat logs before they reach analytics or storage.</span>
            </li>
            <li>
              <span className="font-mono text-sm uppercase tracking-wider text-muted">Log scrubbing</span>
              <span className="font-medium">Prevent PII from appearing in application logs and debugging output.</span>
            </li>
            <li>
              <span className="font-mono text-sm uppercase tracking-wider text-muted">Vendor export minimiser</span>
              <span className="font-medium">Strip names, Aadhaar and account numbers before sharing data with third parties.</span>
            </li>
            <li>
              <span className="font-mono text-sm uppercase tracking-wider text-muted">Redacted test datasets</span>
              <span className="font-medium">Generate synthetic test data that preserves structure without exposing real values.</span>
            </li>
          </ul>
        </div>
      </div>
    </section>
  )
}