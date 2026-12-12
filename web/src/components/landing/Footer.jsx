const links = [
  ['HOW IT WORKS', '#how-it-works'],
  ['RESULTS', '#results'],
  ['USE CASES', '#use-cases'],
]

export function Footer() {
  return (
    <footer id="footer" className="scroll-mt-24 overflow-hidden border-t border-line-soft pt-12 sm:pt-16">
      <div className="mx-auto grid w-[min(100%-32px,1100px)] gap-10 md:grid-cols-[1fr_auto] md:items-end">
        <div className="max-w-2xl">
          <p className="font-display text-lg leading-relaxed sm:text-2xl">
            STREAMLINE PRIVACY WITH RULES, A SMALL MODEL AND REVERSIBLE TOKENS.
          </p>
          <a href="#playground" className="mt-6 inline-flex min-h-11 items-center justify-center rounded-hud bg-mint px-6 font-mono text-xs font-bold uppercase text-page">
            TRY IT
          </a>
        </div>
        <nav aria-label="Footer navigation" className="flex flex-wrap gap-x-5 gap-y-3">
          {links.map(([label, href]) => <a key={href} href={href} className="font-mono text-[10px] uppercase tracking-wider text-muted hover:text-ink">{label}</a>)}
          <a href="https://github.com/devesh-narang/Hackathon-project" target="_blank" rel="noreferrer" className="font-mono text-[10px] uppercase tracking-wider text-muted hover:text-ink">GITHUB</a>
        </nav>
      </div>
      <div aria-hidden="true" className="mt-12 h-[18vw] min-h-28 max-h-56 overflow-hidden text-center">
        <span className="footer-wordmark block translate-y-[18%] whitespace-nowrap font-display text-[clamp(4rem,16vw,14rem)] leading-[0.8]">
          OBSCURA
        </span>
      </div>
    </footer>
  )
}
