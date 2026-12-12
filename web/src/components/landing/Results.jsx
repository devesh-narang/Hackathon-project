const systems = [
  ['OBSCURA (rules + model)', '2.4%', '9.9%', '98.5%', '3.63 s', true],
  ['OBSCURA rules only', '42.5%', '8.3%', '98.7%', '0.1 ms', false],
  ['OpenAI privacy filter', '12.0%', '88.3%', '80.9%', '231 ms', false],
  ['Microsoft Presidio', '33.8%', '54.9%', '80.2%', '8.6 ms', false],
  ['indic-pii', '38.7%', '48.1%', '78.6%', '5.2 ms', false],
]

export function Results() {
  return (
    <section id="results" className="scroll-mt-24 py-5 md:py-8">
      <div className="mx-auto w-[min(100%-32px,1100px)]">
        <h2 className="font-display text-3xl font-bold leading-tight tracking-tight text-text sm:text-5xl">
          How much still gets through
        </h2>
        <p className="mt-4 text-base text-muted">
          300 synthetic texts, 698 planted values, 324 decoys (order IDs, UTRs, PF UANs). Our own test set.
        </p>
        <div className="mt-8 overflow-x-auto rounded-[4px] border border-border bg-dossier">
          <table className="w-full min-w-[760px] border-collapse text-left font-body text-[15px]">
            <thead>
              <tr className="border-b border-border text-sm text-muted">
                <th scope="col" className="px-4 py-4 font-medium">System</th>
                <th scope="col" className="px-4 py-4 text-right font-medium">Left visible</th>
                <th scope="col" className="px-4 py-4 text-right font-medium">Decoys hidden by mistake</th>
                <th scope="col" className="px-4 py-4 text-right font-medium">Text intact</th>
                <th scope="col" className="px-4 py-4 text-right font-medium">Time per text</th>
              </tr>
            </thead>
            <tbody>
              {systems.map(([name, visible, decoys, intact, time, highlighted]) => (
                <tr key={name} className={`border-b border-border last:border-b-0 ${
                  highlighted ? 'bg-raised text-text' : 'text-muted'
                }`}>
                  <th scope="row" className="px-4 py-4 text-left font-medium">{name}</th>
                  <td className="px-4 py-4 text-right">{visible}</td>
                  <td className="px-4 py-4 text-right">{decoys}</td>
                  <td className="px-4 py-4 text-right">{intact}</td>
                  <td className="px-4 py-4 text-right">{time}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-6 max-w-3xl font-body text-sm leading-6 text-muted">
          Note: Our decoy false-hide rate (9.9%) is higher than rules-only (8.3%). We are working on it.
        </p>
      </div>
    </section>
  )
}