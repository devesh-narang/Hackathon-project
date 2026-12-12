// Each step ends with what it produces for the masthead's ticket, so the flow reads as one
// piece of paper passing through four hands.
const Slip = ({ label, index }) => (
  <span className="slip">
    {label}
    <span className="slip-index">{index}</span>
  </span>
)

const STEPS = [
  {
    title: 'Rules and checksums',
    body: 'Patterns for Indian IDs, then the checksum. A 12-digit number passes Verhoeff and sits next to the word aadhaar, so it is covered. A 12-digit number next to the word order is left alone.',
    result: (
      <>
        <span className="num">2341 2341 2346</span> passes Verhoeff: Aadhaar
      </>
    ),
  },
  {
    title: 'The model reads context',
    body: 'Qwen3.5-2B with a LoRA adapter trained on Adaption’s AutoScientist finds what patterns cannot: names, addresses, dates of birth, unclear numbers. It answers with a short list and never rewrites the text.',
    result: <code className="text-[14px]">{'[{"type":"NAME","text":"Rahul Sharma"}]'}</code>,
  },
  {
    title: 'An exact-match check',
    body: 'Every item the model lists must appear in the text exactly, and IDs must pass their checksum (Verhoeff, Luhn, the PAN pattern), or it is dropped. If the model is slow or asleep, the rules’ copy goes out alone.',
    result: <>&ldquo;Rahul Sharma&rdquo; is in the text: kept</>,
  },
  {
    title: 'Placeholders and a vault',
    body: 'Each value becomes a placeholder. The pairs wait in memory for 30 minutes so the answer can be filled back in. Nothing is written to disk or logged.',
    result: (
      <>
        <Slip label="NAME" index="_1" /> stands for Rahul Sharma
      </>
    ),
  },
]

export function HowItDecides() {
  return (
    <section id="how" aria-labelledby="how-title" className="scroll-mt-6 border-t border-rule py-20 sm:py-24">
      <div className="frame">
        <h2 id="how-title" className="max-w-[22ch] text-[clamp(2rem,3.6vw,3rem)]">
          How it decides what to cover.
        </h2>
        <ol className="m-0 mt-10 grid list-none gap-x-8 p-0 lg:grid-cols-4">
          {STEPS.map((step, i) => (
            <li key={step.title} className="relative flex flex-col border-t-2 border-ink pb-8 pt-5">
              {i < STEPS.length - 1 && (
                <span
                  aria-hidden="true"
                  className="absolute -right-[22px] -top-[14px] hidden bg-paper px-1 text-[18px] leading-none text-ink lg:block"
                >
                  →
                </span>
              )}
              <h3 className="text-[20px]">{step.title}</h3>
              <p className="mt-2 flex-1 text-[16px] text-ink-2">{step.body}</p>
              <p className="mt-4 border-t border-rule pt-3 text-[15px] text-ink">{step.result}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}
