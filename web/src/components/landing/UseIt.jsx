import { API_URL, REPO_URL } from './links'

const GATEWAY = `from openai import OpenAI

# The only change: point the client at the gateway.
client = OpenAI(
    base_url="${API_URL}/v1",
    api_key="unused",
)

# The model behind it sees "PAN [PAN_1] hai",
# and the reply comes back with the real PAN filled in.`

/** Where obscura-india sits: in front of an OpenAI client, and on a Windows laptop. */
export function UseIt() {
  return (
    <section id="use" aria-labelledby="use-title" className="scroll-mt-6 border-t border-rule py-16 sm:py-24">
      <div className="frame grid items-start gap-x-16 gap-y-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <div>
          <h2 id="use-title" className="text-[clamp(2.1rem,4vw,3.4rem)]">
            Use it where the text goes.
          </h2>
          <p className="mt-5 text-[18px] text-ink-2">
            Change one URL in any OpenAI client, or press <kbd>Ctrl</kbd> <kbd>Alt</kbd> <kbd>M</kbd> on a
            Windows laptop to cover the text you selected.{' '}
            <a className="link text-ink" href={`${REPO_URL}/tree/main/desktop`}>
              Set up the tray app
            </a>
          </p>
        </div>
        <pre className="code">{GATEWAY}</pre>
      </div>
    </section>
  )
}
