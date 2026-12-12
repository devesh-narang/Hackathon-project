const LINKS = [
  ['Code on GitHub', 'https://github.com/devesh-narang/Hackathon-project'],
  ['The model on Hugging Face', 'https://huggingface.co/swaggerlatino/dpdp-shield-qwen3.5-2b-lora-v1'],
  ['The test set (Hinglish PII benchmark)', 'https://huggingface.co/datasets/swaggerlatino/hinglish-pii-benchmark'],
  ['The training set', 'https://huggingface.co/datasets/swaggerlatino/dpdp-shield-pii-train'],
  ['API reference', '/docs'],
]

export function Footer() {
  return (
    <footer className="on-pen bg-pen text-on-pen">
      <div className="frame grid gap-x-12 gap-y-8 py-14 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <div>
          <p className="m-0 font-display text-[28px] font-extrabold leading-none">Obscura</p>
          <p className="mt-4 max-w-[44ch] text-on-pen-2">
            The web face of DPDP-Shield, an open-source engine for Indian personal data. Built for
            Rack It Up 2026, Developer Tools &amp; Infra track.
          </p>
          <p className="mt-4 max-w-[44ch] text-[15px] text-on-pen-2">
            Every ID on this site is made up for testing. The Aadhaar numbers pass the Verhoeff
            checksum so that the rules treat them as real.
          </p>
        </div>
        <ul className="m-0 grid list-none gap-x-8 gap-y-3 p-0 sm:grid-cols-2">
          {LINKS.map(([label, href]) => (
            <li key={href}>
              <a href={href} className="text-on-pen underline underline-offset-4 hover:decoration-2">
                {label}
              </a>
            </li>
          ))}
        </ul>
      </div>
    </footer>
  )
}
