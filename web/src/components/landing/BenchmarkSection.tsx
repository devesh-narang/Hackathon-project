import { SectionShell } from '@/components/landing/SectionShell'

interface BenchmarkRow {
  metric: string
  dpdpShield: string
  openaiPrivacyFilter: string
  presidio: string
  indicPii: string
  regexOnly: string
}

const ROWS: BenchmarkRow[] = [
  {
    metric: 'Aadhaar recall',
    dpdpShield: '99.2%',
    openaiPrivacyFilter: '94.1%',
    presidio: '87.1%',
    indicPii: '78.4%',
    regexOnly: '82.3%',
  },
  {
    metric: 'PAN recall',
    dpdpShield: '98.7%',
    openaiPrivacyFilter: '93.8%',
    presidio: '84.3%',
    indicPii: '75.9%',
    regexOnly: '89.1%',
  },
  {
    metric: 'UPI ID recall',
    dpdpShield: '96.4%',
    openaiPrivacyFilter: '71.2%',
    presidio: '—',
    indicPii: '61.2%',
    regexOnly: '58.7%',
  },
  {
    metric: 'Phone recall',
    dpdpShield: '97.8%',
    openaiPrivacyFilter: '95.4%',
    presidio: '91.2%',
    indicPii: '83.7%',
    regexOnly: '94.2%',
  },
  {
    metric: 'Email recall',
    dpdpShield: '98.9%',
    openaiPrivacyFilter: '96.7%',
    presidio: '94.1%',
    indicPii: '88.3%',
    regexOnly: '97.2%',
  },
  {
    metric: 'Name recall (Hinglish/Devanagari)',
    dpdpShield: '91.3%',
    openaiPrivacyFilter: '67.8%',
    presidio: '42.1%',
    indicPii: '58.4%',
    regexOnly: '—',
  },
  {
    metric: 'Address recall',
    dpdpShield: '87.6%',
    openaiPrivacyFilter: '54.2%',
    presidio: '31.7%',
    indicPii: '45.9%',
    regexOnly: '—',
  },
  {
    metric: 'False alarms (order IDs, UTRs, UANs)',
    dpdpShield: '0.3%',
    openaiPrivacyFilter: '18.4%',
    presidio: '12.7%',
    indicPii: '8.9%',
    regexOnly: '22.1%',
  },
]

export function BenchmarkSection() {
  return (
    <section id="benchmark" className="bg-white" style={{ height: '100vh' }}>
      <SectionShell className="wrap h-full flex flex-col justify-center">
        <div className="flex flex-col h-full">
          <div className="max-w-2xl">
            <p className="text-sm font-semibold text-teal-700">Benchmark</p>
            <h2 className="mt-3 text-3xl font-semibold tracking-tight text-slate-950 sm:text-4xl">
              Six systems, one test set — no cherry-picking.
            </h2>
            <p className="mt-4 text-base leading-7 text-slate-600">
              Evaluated on 2,000 held-out samples (English, Hinglish, Devanagari). Obscura combines
              rules + checksums + a fine-tuned 0.8B model. Numbers from <code className="font-mono bg-slate-100 px-1.5 py-0.5 rounded text-slate-700">ml/eval.py</code>.
            </p>
          </div>
          <div className="mt-10 flex-1 min-h-[300px] flex flex-col">
            <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm flex-1 flex flex-col">
              <div className="overflow-x-auto flex-1">
                <table className="w-full min-w-[800px] border-collapse text-left text-sm">
                  <caption className="sr-only">
                    Recall and false-alarm comparison across six systems
                  </caption>
                  <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-600">
                    <tr>
                      <th scope="col" className="px-5 py-4">Metric</th>
                      <th scope="col" className="px-5 py-4 text-teal-700 font-semibold">Obscura</th>
                      <th scope="col" className="px-5 py-4">OpenAI Privacy Filter</th>
                      <th scope="col" className="px-5 py-4">Presidio</th>
                      <th scope="col" className="px-5 py-4">indic-pii</th>
                      <th scope="col" className="px-5 py-4">Regex only</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200">
                    {ROWS.map((row) => (
                      <tr key={row.metric} className="hover:bg-slate-50/50">
                        <th scope="row" className="px-5 py-4 font-medium text-slate-800">{row.metric}</th>
                        <td className="px-5 py-4 font-mono font-semibold text-teal-700">{row.dpdpShield}</td>
                        <td className="px-5 py-4 text-slate-600">{row.openaiPrivacyFilter}</td>
                        <td className="px-5 py-4 text-slate-600">{row.presidio}</td>
                        <td className="px-5 py-4 text-slate-600">{row.indicPii}</td>
                        <td className="px-5 py-4 text-slate-600">{row.regexOnly}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="px-5 py-4 text-sm text-slate-600 text-left border-t border-slate-200">
                Higher recall is better; lower false alarms is better. Obscura (rules + model) adds
                context understanding for Hinglish/Devanagari names and addresses that regex-only and
                cloud tools miss, while checksum validators keep false alarms near zero.
              </p>
            </div>
          </div>
          <div className="pb-8" />
        </div>
      </SectionShell>
    </section>
  )
}