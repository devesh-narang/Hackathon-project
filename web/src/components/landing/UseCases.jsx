const cases = [
  ['AI prompt gateway', 'Mask personal data before prompts reach an LLM.'],
  ['BPO ticket masking', 'Replace customer identifiers before sharing support tickets.'],
  ['Log scrubbing', 'Remove personal data before writing application logs.'],
  ['Vendor export minimiser', 'Mask personal data before exporting records to vendors.'],
  ['Redacted test datasets', 'Use realistic text in tests without exposing personal data.'],
]

export function UseCases() {
  return (
    <section id="use-cases" className="scroll-mt-24 py-5 md:py-8">
      <div className="mx-auto w-[min(100%-32px,1100px)]">
        <h2 className="font-display text-4xl font-bold leading-tight text-text sm:text-5xl">Use cases</h2>
        <ul className="mt-4 border-t border-border">
          {cases.map(([title, description]) => (
            <li key={title} className="border-b border-border py-3">
              <h3 className="text-xl font-bold text-text">{title}</h3>
              <p className="mt-2 text-base leading-7 text-muted">{description}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}
