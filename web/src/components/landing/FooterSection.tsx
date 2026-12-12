import { GITHUB_URL } from '@/components/landing/SectionShell'

const FOOTER_LINKS = [
  { label: 'HOW IT WORKS', href: '#how-it-works' },
  { label: 'RESULTS', href: '#results' },
  { label: 'USE CASES', href: '#use-cases' },
]

export function FooterSection() {
  return (
    <footer id="faq" className="relative overflow-hidden border-t border-white/15 pt-12 sm:pt-16">
      <div className="wrap relative z-10">
        <div className="grid gap-10 md:grid-cols-[1fr_auto] md:items-end">
          <div className="max-w-2xl">
            <p className="font-heading text-xl leading-relaxed text-[#e6f2ef] sm:text-2xl">
              STREAMLINE PRIVACY WITH RULES, A SMALL MODEL AND REVERSIBLE TOKENS.
            </p>
            <a
              href="#playground"
              className="mt-6 inline-flex min-h-11 items-center justify-center rounded-[4px] bg-[#2af5c8] px-6 font-mono text-xs font-bold uppercase tracking-wider text-[#05090a]"
            >
              TRY IT
            </a>
          </div>
          <nav aria-label="Footer navigation" className="flex flex-wrap gap-x-5 gap-y-3">
            {FOOTER_LINKS.map((link) => (
              <a key={link.href} href={link.href} className="font-mono text-[10px] uppercase tracking-wider text-[#7a948f] hover:text-[#e6f2ef]">
                {link.label}
              </a>
            ))}
            <a href={GITHUB_URL} target="_blank" rel="noreferrer" className="font-mono text-[10px] uppercase tracking-wider text-[#7a948f] hover:text-[#e6f2ef]">
              GITHUB
            </a>
          </nav>
        </div>
      </div>
      <div aria-hidden="true" className="pointer-events-none mt-12 h-[18vw] min-h-28 max-h-56 overflow-hidden text-center">
        <span className="font-heading block translate-y-[18%] whitespace-nowrap bg-[linear-gradient(180deg,rgba(42,245,200,0.22),rgba(42,245,200,0))] bg-clip-text text-[clamp(4rem,16vw,14rem)] leading-[0.8] text-transparent">
          OBSCURA
        </span>
      </div>
    </footer>
  )
}
