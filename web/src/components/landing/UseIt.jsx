import { REPO_URL } from './links'
import { useState } from 'react'
import { Check, Copy } from 'lucide-react'

const GATEWAY = `from openai import OpenAI

client = OpenAI(base_url="https://obscura-india.onrender.com/v1", api_key="unused")
reply = client.chat.completions.create(
    model="obscura-india-demo",
    messages=[{"role": "user", "content": "Mera PAN ABCPE1234F hai, status batao"}],
)
print(reply.choices[0].message.content)  # the real PAN is back in the reply`

const CLI = `pip install git+https://github.com/devesh-narang/obscura-india
obscura-india scan src/ logs/          # exit 1 if a real-looking Aadhaar, PAN, card, GSTIN,
                                       # account number, CVV or API key is found; prints file:line only
obscura-india mask ticket.txt          # a copy with personal data hidden ([AADHAAR:19d8])
obscura-india mask --preset ai_prompt ticket.txt   # [AADHAAR_1] style placeholders`

const PRE_COMMIT = `repos:
  - repo: https://github.com/devesh-narang/obscura-india
    rev: main        # pin a tag or commit in real use
    hooks:
      - id: obscura-india-scan`

const SNIPPETS = [
  { title: 'Gateway', note: 'Rules only; names and addresses are not covered.', text: GATEWAY },
  { title: 'CLI', note: 'Rules and checksums only; no model runs.', text: CLI },
  { title: 'Pre-commit', note: 'Add this hook to scan files before each commit.', text: PRE_COMMIT },
]

/** Copyable gateway, CLI and pre-commit setup snippets. */
export function UseIt() {
  const [copied, setCopied] = useState(null)
  const [copyError, setCopyError] = useState(null)

  async function copySnippet(title, text) {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(title)
      setCopyError(null)
      window.setTimeout(() => setCopied((current) => current === title ? null : current), 2000)
    } catch {
      setCopied(null)
      setCopyError(`Could not copy the ${title} snippet. Select it and copy it manually.`)
    }
  }

  return (
    <section id="use" aria-labelledby="use-title" className="scroll-mt-6 border-t border-rule py-16 sm:py-24">
      <div className="frame">
        <div>
          <h2 id="use-title" className="text-[clamp(2.1rem,4vw,3.4rem)]">
            Use it in your project.
          </h2>
          <p className="mt-5 text-[18px] text-ink-2">
            The gateway and CLI use rules only: they cover structured IDs, not names and addresses.{' '}
            <a className="link text-ink" href={`${REPO_URL}/tree/main/desktop`}>
              Set up the tray app
            </a>
          </p>
        </div>
        <div className="mt-8 grid gap-6 lg:grid-cols-2">
          {SNIPPETS.map(({ title, note, text }) => (
            <article key={title} className="min-w-0">
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-[20px]">{title}</h3>
                <button
                  type="button"
                  className="btn-quiet"
                  onClick={() => void copySnippet(title, text)}
                  aria-label={`Copy ${title} snippet`}
                >
                  {copied === title ? <Check className="size-4" aria-hidden="true" /> : <Copy className="size-4" aria-hidden="true" />}
                  {copied === title ? 'Copied' : 'Copy'}
                </button>
              </div>
              <p className="mb-3 text-[15px] text-ink-2">{note}</p>
              <pre className="code"><code>{text}</code></pre>
            </article>
          ))}
        </div>
        {copyError && <p role="alert" className="mt-4 text-[15px] font-medium text-alert">{copyError}</p>}
      </div>
    </section>
  )
}
