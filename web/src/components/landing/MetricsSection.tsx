export function MetricsSection() {
  return (
    <section className="pt-24 sm:py-28">
      <div className="wrap">
        <h2 className="font-display text-3xl sm:text-5xl font-bold leading-tight tracking-tight text-text">
          YOUR LOGS SHOULDN'T KNOW ANYONE'S AADHAAR
        </h2>
        <p className="mt-4 text-lg text-muted leading-relaxed">
          OBSCURA masks Aadhaar, PAN and UPI IDs in English, Hinglish and Devanagari before text
          reaches a log file or an LLM. It runs locally and the tokens can be reversed.
        </p>
      </div>
    </section>
  )
}