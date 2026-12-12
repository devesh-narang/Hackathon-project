import { GITHUB_URL } from '@/components/landing/SectionShell'

const FOOTER_LINKS = [
  { label: 'HOW IT WORKS', href: '#how-it-works' },
  { label: 'RESULTS', href: '#results' },
  { label: 'USE CASES', href: '#use-cases' },
]

export function FooterSection() {
  return (
    <footer id="faq" className="relative overflow-hidden border-t border-border bg-field pt-12 sm:pt-16">
      <div className="wrap relative z-10">
        <div className="grid gap-10 md:grid-cols-[1fr_auto] md:items-end">
          <div className="max-w-2xl">
            <p className="font-display text-xl leading-relaxed text-text sm:text-2xl">
              STREAMLINE PRIVACY WITH RULES, A SMALL MODEL AND REVERSIBLE TOKENS.
            </p>
            <a
              href="#playground"
              className="mt-6 inline-flex min-h-11 items-center justify-center rounded-[4px] bg-tape px-6 font-body text-sm font-bold text-paper"
            >
              TRY IT
            </a>
          </div>
          <nav aria-label="Footer navigation" className="flex flex-wrap gap-x-5 gap-y-3">
            {FOOTER_LINKS.map((link) => (
              <a key={link.href} href={link.href} className="font-body text-sm text-muted hover:text-text">
                {link.label}
              </a>
            ))}
            <a href={GITHUB_URL} target="_blank" rel="noreferrer" className="font-body text-sm text-muted hover:text-text">
              GITHUB
            </a>
          </nav>
        </div>
      </div>
      <div aria-hidden="true" className="pointer-events-none mt-12 h-[18vw] min-h-28 max-h-56 overflow-hidden text-center">
        <span className="block translate-y-[18%] whitespace-nowrap font-display text-[clamp(4rem,16vw,14rem)] leading-[0.8] text-border">
          OBSCURA
        </span>
      </div>
    </footer>
  )
}
