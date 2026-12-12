import { useEffect, useState } from 'react'
import { Menu, X } from 'lucide-react'

import { getLive } from '@/api'
import { GITHUB_URL } from '@/components/landing/SectionShell'

const NAV_LINKS = [
  { label: 'HOW IT WORKS', href: '#how-it-works' },
  { label: 'RESULTS', href: '#results' },
  { label: 'USE CASES', href: '#use-cases' },
]

export function NavbarSection() {
  const [engineReady, setEngineReady] = useState(false)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  // Polls /api/live, never /api/health: every /api/health call wakes the GPU model, so a
  // timer on it kept the model (and its bill) running for as long as any tab was open.
  useEffect(() => {
    let active = true
    let retryTimer: number | undefined

    async function checkHealth() {
      try {
        await getLive()
        if (active) setEngineReady(true)
      } catch {
        if (active) setEngineReady(false)
      } finally {
        if (active) retryTimer = window.setTimeout(checkHealth, 30000)
      }
    }

    void checkHealth()
    return () => {
      active = false
      if (retryTimer !== undefined) window.clearTimeout(retryTimer)
    }
  }, [])

  return (
    <header className="fixed inset-x-0 top-0 z-30 border-b border-white/10 bg-[#05090a]/95">
      <div className="wrap flex min-h-16 items-center justify-between gap-5">
        <div className="flex min-w-0 items-center gap-3 sm:gap-5">
          <a href="/" aria-label="Obscura home" className="whitespace-nowrap font-heading text-sm text-[#e6f2ef]">
            OBSCURA
          </a>
          <span
            role="status"
            aria-live="polite"
            aria-label={engineReady ? 'Engine ready' : 'Starting engine'}
            className="hidden items-center gap-2 font-mono text-[10px] uppercase tracking-[0.12em] text-[#7a948f] sm:inline-flex"
          >
            <span className={`size-2 rounded-full ${engineReady ? 'bg-[#2af5c8]' : 'bg-[#7a948f]'}`} aria-hidden="true" />
            ENGINE {engineReady ? 'READY' : 'STARTING'}
          </span>
        </div>

        <button
          type="button"
          aria-expanded={mobileMenuOpen}
          aria-controls="primary-navigation"
          aria-label={mobileMenuOpen ? 'Close navigation' : 'Open navigation'}
          onClick={() => setMobileMenuOpen((open) => !open)}
          className="inline-flex size-10 items-center justify-center text-[#e6f2ef] sm:hidden"
        >
          {mobileMenuOpen ? <X size={20} aria-hidden="true" /> : <Menu size={20} aria-hidden="true" />}
        </button>

        <nav
          id="primary-navigation"
          aria-label="Primary navigation"
          className={`${mobileMenuOpen ? 'flex' : 'hidden'} absolute inset-x-0 top-16 flex-col gap-5 border-b border-white/10 bg-[#05090a] px-5 py-6 sm:static sm:flex sm:flex-row sm:items-center sm:gap-4 sm:border-0 sm:bg-transparent sm:p-0`}
        >
          <span className="font-mono text-xs uppercase tracking-widest text-[#7a948f]">PLATFORM <span aria-hidden="true">→</span></span>
          {NAV_LINKS.map((item) => (
            <a
              key={item.href}
              href={item.href}
              onClick={() => setMobileMenuOpen(false)}
              className="whitespace-nowrap font-mono text-xs uppercase tracking-wider text-[#e6f2ef] hover:text-[#2af5c8]"
            >
              {item.label}
            </a>
          ))}
          <a
            href={GITHUB_URL}
            target="_blank"
            rel="noreferrer"
            className="whitespace-nowrap font-mono text-xs uppercase tracking-wider text-[#e6f2ef] hover:text-[#2af5c8]"
          >
            GitHub
          </a>
          <a
            href="#playground"
            onClick={() => setMobileMenuOpen(false)}
            className="inline-flex min-h-10 items-center justify-center whitespace-nowrap rounded-[4px] bg-[#2af5c8] px-5 font-mono text-xs font-bold uppercase tracking-wider text-[#05090a]"
          >
            TRY IT
          </a>
        </nav>
      </div>
      <div className="wrap pb-3 sm:hidden">
        <span className="inline-flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.12em] text-[#7a948f]">
          <span className={`size-2 rounded-full ${engineReady ? 'bg-[#2af5c8]' : 'bg-[#7a948f]'}`} aria-hidden="true" />
          ENGINE {engineReady ? 'READY' : 'STARTING'}
        </span>
      </div>
    </header>
  )
}