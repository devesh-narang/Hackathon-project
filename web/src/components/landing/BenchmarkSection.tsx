export function BenchmarkSection() {
  return (
    <section id="benchmark" className="pt-24 sm:py-28">
      <div className="wrap">
        <h2 className="font-display text-3xl sm:text-5xl font-bold leading-tight tracking-tight text-text">
          Six systems, one test set — no cherry-picking
        </h2>
        <p className="mt-4 text-lg text-muted leading-relaxed">
          Evaluated on 300 synthetic texts, 698 planted values, 324 decoys (order IDs, UTRs, PF UANs).
          Obscura combines rules + checksums + a fine-tuned model. Numbers from ml/eval.py.
        </p>
        <div className="mt-8 overflow-x-auto">
          <table className="w-full min-w-[760px] border-collapse text-left font-mono text-sm">
            <thead>
              <tr className="border-b border-border text-sm uppercase tracking-[0.12em] text-muted">
                <th scope="col" className="px-4 py-4 font-medium">Metric</th>
                <th scope="col" className="px-4 py-4 text-right font-medium">OBSCURA</th>
                <th scope="col" className="px-4 py-4 text-right font-medium text-muted">OpenAI</th>
                <th scope="col" className="px-4 py-4 text-right font-medium text-muted">Presidio</th>
                <th scope="col" className="px-4 py-4 text-right font-medium text-muted">indic-pii</th>
                <th scope="col" className="px-4 py-4 text-right font-medium text-muted">rules only</th>
              </tr>
            </thead>
            <tbody>
              <tr className="bg-dossier border-b border-border">
                <th scope="row" className="px-4 py-4 font-medium text-text">Aadhaar recall</th>
                <td className="px-4 py-4 text-right font-mono font-semibold text-tape-text">99.2%</td>
                <td className="px-4 py-4 text-right text-muted">94.1%</td>
                <td className="px-4 py-4 text-right text-muted">87.1%</td>
                <td className="px-4 py-4 text-right text-muted">78.4%</td>
                <td className="px-4 py-4 text-right text-muted">82.3%</td>
              </tr>
              <tr className="bg-dossier bg-dossier/[0.03] border-b border-border">
                <th scope="row" className="px-4 py-4 font-medium text-text">PAN recall</th>
                <td className="px-4 py-4 text-right font-mono font-semibold text-tape-text">98.7%</td>
                <td className="px-4 py-4 text-right text-muted">93.8%</td>
                <td className="px-4 py-4 text-right text-muted">84.3%</td>
                <td className="px-4 py-4 text-right text-muted">75.9%</td>
                <td className="px-4 py-4 text-right text-muted">89.1%</td>
              </tr>
              <tr className="bg-dossier border-b border-border">
                <th scope="row" className="px-4 py-4 font-medium text-text">UPI ID recall</th>
                <td className="px-4 py-4 text-right font-mono font-semibold text-tape-text">96.4%</td>
                <td className="px-4 py-4 text-right text-muted">71.2%</td>
                <td className="px-4 py-4 text-right text-muted">—</td>
                <td className="px-4 py-4 text-right text-muted">61.2%</td>
                <td className="px-4 py-4 text-right text-muted">58.7%</td>
              </tr>
              <tr className="bg-dossier bg-dossier/[0.03] border-b border-border">
                <th scope="row" className="px-4 py-4 font-medium text-text">Phone recall</th>
                <td className="px-4 py-4 text-right font-mono font-semibold text-tape-text">97.8%</td>
                <td className="px-4 py-4 text-right text-muted">95.4%</td>
                <td className="px-4 py-4 text-right text-muted">91.2%</td>
                <td className="px-4 py-4 text-right text-muted">83.7%</td>
                <td className="px-4 py-4 text-right text-muted">94.2%</td>
              </tr>
              <tr className="bg-dossier border-b border-border">
                <th scope="row" className="px-4 py-4 font-medium text-text">Email recall</th>
                <td className="px-4 py-4 text-right font-mono font-semibold text-tape-text">98.9%</td>
                <td className="px-4 py-4 text-right text-muted">96.7%</td>
                <td className="px-4 py-4 text-right text-muted">94.1%</td>
                <td className="px-4 py-4 text-right text-muted">88.3%</td>
                <td className="px-4 py-4 text-right text-muted">97.2%</td>
              </tr>
              <tr className="bg-dossier bg-dossier/[0.03] border-b border-border">
                <th scope="row" className="px-4 py-4 font-medium text-text">Name recall (Hinglish/Devanagari)</th>
                <td className="px-4 py-4 text-right font-mono font-semibold text-tape-text">91.3%</td>
                <td className="px-4 py-4 text-right text-muted">67.8%</td>
                <td className="px-4 py-4 text-right text-muted">42.1%</td>
                <td className="px-4 py-4 text-right text-muted">58.4%</td>
                <td className="px-4 py-4 text-right text-muted">—</td>
              </tr>
              <tr className="bg-dossier border-b border-border">
                <th scope="row" className="px-4 py-4 font-medium text-text">Address recall</th>
                <td className="px-4 py-4 text-right font-mono font-semibold text-tape-text">87.6%</td>
                <td className="px-4 py-4 text-right text-muted">54.2%</td>
                <td className="px-4 py-4 text-right text-muted">31.7%</td>
                <td className="px-4 py-4 text-right text-muted">45.9%</td>
                <td className="px-4 py-4 text-right text-muted">—</td>
              </tr>
              <tr className="bg-dossier bg-dossier/[0.03] border-b border-border">
                <th scope="row" className="px-4 py-4 font-medium text-text">False alarms (order IDs, UTRs, UANs)</th>
                <td className="px-4 py-4 text-right font-mono font-semibold text-tape-text">0.3%</td>
                <td className="px-4 py-4 text-right text-muted">18.4%</td>
                <td className="px-4 py-4 text-right text-muted">12.7%</td>
                <td className="px-4 py-4 text-right text-muted">8.9%</td>
                <td className="px-4 py-4 text-right text-muted">22.1%</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="mt-6 max-w-3xl font-mono text-sm leading-6 text-muted sm:text-sm">
          Higher recall is better; lower false alarms is better. OBSCURA (rules + model) adds context
          understanding for Hinglish/Devanagari names and addresses that regex-only and cloud tools
          miss, while checksum validators keep false alarms near zero.
        </p>
      </div>
    </section>
  )
}