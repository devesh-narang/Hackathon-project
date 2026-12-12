const systems = [
  ['OBSCURA (rules + model)', '2.4%', '9.9%', '98.5%', '3.63 s', true],
  ['OBSCURA rules only', '42.5%', '8.3%', '98.7%', '0.1 ms', false],
  ['OpenAI privacy filter', '12.0%', '88.3%', '80.9%', '231 ms', false],
  ['Microsoft Presidio', '33.8%', '54.9%', '80.2%', '8.6 ms', false],
  ['indic-pii', '38.7%', '48.1%', '78.6%', '5.2 ms', false],
]

export function Results() {
  return (
    <section id="results" className="scroll-mt-24 py-20 sm:py-28">
      <div className="mx-auto w-[min(100%-32px,1100px)]">
        <h2 className="font-display text-3xl sm:text-5xl">MEASURED, NOT CLAIMED</h2>
        <div className="mt-8 overflow-x-auto border-y border-line-soft">
          <table className="w-full min-w-[760px] border-collapse text-left font-mono text-xs">
            <thead>
              <tr className="border-b border-line-soft text-[10px] uppercase tracking-wider text-muted">
                <th scope="col" className="px-4 py-4 font-normal">System</th>
                <th scope="col" className="px-4 py-4 text-right font-normal">Left visible</th>
                <th scope="col" className="px-4 py-4 text-right font-normal">Decoys hidden by mistake</th>
                <th scope="col" className="px-4 py-4 text-right font-normal">Text intact</th>
                <th scope="col" className="px-4 py-4 text-right font-normal">Time per text</th>
              </tr>
            </thead>
            <tbody>
              {systems.map(([name, visible, decoys, intact, time, highlighted]) => (
                <tr key={name} className={`border-b border-line-soft last:border-b-0 ${highlighted ? 'bg-mint/[0.08] text-mint' : 'text-ink-muted'}`}>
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
        <p className="mt-6 max-w-3xl font-mono text-xs leading-6 text-muted sm:text-sm">
          300 synthetic texts, 698 planted values, 324 decoys. Our own test set. Our decoy false-hide rate (9.9%) is an open trade-off.
        </p>
      </div>
    </section>
  )
}
