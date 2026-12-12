const links = [
  ['How it works', '#how-it-works'],
  ['Results', '#results'],
  ['Use cases', '#use-cases'],
]

export function Footer() {
  return (
    <footer id="footer" className="border-t border-border bg-page py-8 sm:py-10">
      <div className="mx-auto w-[min(100%-32px,1100px)] flex flex-col md:flex-row justify-between items-center gap-6">
        <div className="flex items-center gap-2">
          <span className="font-display text-base font-semibold text-ink">OBSCURA</span>
        </div>
        <nav aria-label="Footer navigation" className="flex flex-wrap gap-x-5 gap-y-3">
          {links.map(([label, href]) => (
            <a key={href} href={href} className="font-body text-sm text-muted hover:text-ink-blue">
              {label}
            </a>
          ))}
          <a href="https://github.com/devesh-narang/Hackathon-project" target="_blank" rel="noreferrer" className="font-body text-sm text-muted hover:text-ink-blue">
            GitHub
          </a>
        </nav>
      </div>
    </footer>
  )
}