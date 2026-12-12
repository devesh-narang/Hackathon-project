const API_URL = 'https://obscura-india.onrender.com'

const CURL = `curl -X POST ${API_URL}/api/redact \\
  -H "Content-Type: application/json" \\
  -d '{"text": "PAN ABCPE1234F hai",
       "mode": "regex", "preset": "ai_prompt"}'`

const PYTHON = `from shield.engine import redact, restore

copy = redact("PAN ABCPE1234F hai", mode="regex", preset="ai_prompt")
copy.masked_text                    # 'PAN [PAN_1] hai'
restore("Noted [PAN_1].", copy.vault_id).restored_text
                                    # 'Noted ABCPE1234F.'`

const GATEWAY = `from openai import OpenAI

# The only change: point the client at the gateway.
client = OpenAI(
    base_url="${API_URL}/v1",
    api_key="unused",  # the gateway holds the real key
)`

function Key({ children }) {
  return (
    <kbd className="inline-block min-w-[2.2em] rounded-[2px] border border-rule border-b-2 bg-paper px-1.5 text-center font-body text-[15px] font-semibold text-ink">
      {children}
    </kbd>
  )
}

function Row({ title, children, detail }) {
  return (
    <div className="grid gap-x-12 gap-y-4 border-b border-rule py-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <div>
        <h3 className="text-[22px]">{title}</h3>
        <div className="mt-2 text-ink-2">{children}</div>
      </div>
      <div className="min-w-0">{detail}</div>
    </div>
  )
}

/** The three places Obscura sits: in code, in front of an AI client, and on a laptop. */
export function UseIt() {
  return (
    <section id="use" aria-labelledby="use-title" className="scroll-mt-6 border-t border-rule py-20 sm:py-24">
      <div className="frame">
        <h2 id="use-title" className="max-w-[22ch] text-[clamp(2rem,3.6vw,3rem)]">
          Put it where the text already goes.
        </h2>

        <div className="mt-6 border-t border-ink">
          <Row
            title="In your own code"
            detail={
              <div className="space-y-3">
                <pre className="code">{PYTHON}</pre>
                <pre className="code">{CURL}</pre>
              </div>
            }
          >
            <p className="m-0">
              The engine is a plain Python package with no web dependencies. Call it before you
              write a log line or build a prompt, or call the same thing over HTTP.
            </p>
          </Row>

          <Row title="In front of any OpenAI client" detail={<pre className="code">{GATEWAY}</pre>}>
            <p className="m-0">
              The gateway speaks the OpenAI chat API. It covers the prompt, forwards only the copy
              to the model you choose, and fills the real values back into the answer. It covers
              IDs, phone numbers, emails, UPI IDs and accounts with the rules; names and addresses
              are not covered there yet. The public demo answers with a canned reply; a deployment
              of your own reaches a real model once <code>UPSTREAM_BASE_URL</code> and{' '}
              <code>UPSTREAM_API_KEY</code> are set.
            </p>
          </Row>

          <Row
            title="On a Windows laptop"
            detail={
              <div className="space-y-4">
                <ul className="m-0 list-none space-y-3 p-0">
                  <li className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <span className="inline-flex gap-1">
                      <Key>Ctrl</Key>
                      <Key>Alt</Key>
                      <Key>M</Key>
                    </span>
                    <span>covers the text you selected, in any app</span>
                  </li>
                  <li className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <span className="inline-flex gap-1">
                      <Key>Ctrl</Key>
                      <Key>Alt</Key>
                      <Key>R</Key>
                    </span>
                    <span>puts the real values back into a selected reply</span>
                  </li>
                </ul>
                <pre className="code">python -m desktop.app</pre>
              </div>
            }
          >
            <p className="m-0">
              A tray app for the moment you are about to paste a ticket into a chat window. A
              clipboard guard also tells you when you have copied an ID. It runs offline with
              the rules and never writes your text to disk.{' '}
              <a
                className="link-pen"
                href="https://github.com/devesh-narang/Hackathon-project/tree/main/desktop"
              >
                Set-up steps
              </a>
            </p>
          </Row>
        </div>
      </div>
    </section>
  )
}
