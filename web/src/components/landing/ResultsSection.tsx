const SYSTEMS = [
  { name: 'OBSCURA (rules + model)', leftVisible: '2.4%', decoys: '9.9%', intact: '98.5%', time: '3.63 s', highlighted: true },
  { name: 'OBSCURA rules only', leftVisible: '42.5%', decoys: '8.3%', intact: '98.7%', time: '0.1 ms', highlighted: false },
  { name: 'OpenAI privacy filter', leftVisible: '12.0%', decoys: '88.3%', intact: '80.9%', time: '231 ms', highlighted: false },
  { name: 'Microsoft Presidio', leftVisible: '33.8%', decoys: '54.9%', intact: '80.2%', time: '8.6 ms', highlighted: false },
  { name: 'indic-pii', leftVisible: '38.7%', decoys: '48.1%', intact: '78.6%', time: '5.2 ms', highlighted: false },
]

export function ResultsSection() {
  return (
    <section id="results" className="pt-24 sm:py-28">
      <div className="wrap">
        <h2 className="font-display text-3xl sm:text-5xl font-bold leading-tight tracking-tight text-text">
          HOW MUCH STILL GETS THROUGH
        </h2>
        <p className="mt-4 text-lg text-muted sm:text-sm">
          300 synthetic texts, 698 planted values, 324 decoys (order IDs, UTRs, PF UANs). Our own test set.
        </p>
        <div className="mt-8 overflow-x-auto">
          <table className="w-full min-w-[760px] border-collapse text-left font-mono text-sm">
            <thead>
              <tr className="border-b border-border text-sm uppercase tracking-[0.12em] text-muted">
                <th scope="col" className="px-4 py-4 font-medium">System</th>
                <th scope="col" className="px-4 py-4 text-right font-medium">Left visible</th>
                <th scope="col" className="px-4 py-4 text-right font-medium">Decoys hidden by mistake</th>
                <th scope="col" className="px-4 py-4 text-right font-medium">Text intact</th>
                <th scope="col" className="px-4 py-4 text-right font-medium">Time per text</th>
              </tr>
            </thead>
            <tbody>
              {SYSTEMS.map((system) => (
                <tr
                  key={system.name}
                  className={`border-b border-border last:border-b-0 ${
                    system.highlighted ? 'bg-raised text-text' : 'text-muted'
                  }`}
                >
                  <th scope="row" className="px-4 py-4 text-left font-medium">{system.name}</th>
                  <td className="px-4 py-4 text-right">{system.leftVisible}</td>
                  <td className="px-4 py-4 text-right">{system.decoys}</td>
                  <td className="px-4 py-4 text-right">{system.intact}</td>
                  <td className="px-4 py-4 text-right">{system.time}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-6 max-w-3xl font-mono text-sm leading-6 text-muted sm:text-sm">
          Note: Our decoy false-hide rate (9.9%) is higher than rules-only (8.3%). We are working on it.
        </p>
      </div>
    </section>
  )
}