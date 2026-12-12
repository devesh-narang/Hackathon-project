import { useEffect, useState } from 'react'
import { Menu, X } from 'lucide-react'
import { getLive } from '../../api'

const links = [
  ['How it works', '#how-it-works'],
  ['Results', '#results'],
  ['Use cases', '#use-cases'],
]

export function Navbar() {
  const [ready, setReady] = useState(false)
  const [open, setOpen] = useState(false)

  // Polls /api/live, never /api/health: every /api/health call wakes the GPU model, so a
  // timer on it kept the model (and its bill) running for as long as any tab was open.
  useEffect(() => {
    let active = true
    let timer

    async function poll() {
      try {
        await getLive()
        if (active) setReady(true)
      } catch {
        if (active) setReady(false)
      } finally {
        if (active) timer = window.setTimeout(poll, 30000)
      }
    }

    poll()
    return () => {
      active = false
      window.clearTimeout(timer)
    }
  }, [])

  return (
    <header className="fixed inset-x-0 top-0 z-30 border-b border-border bg-page">
      <div className="mx-auto flex min-h-16 w-[min(100%-32px,1100px)] items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <a className="whitespace-nowrap font-display text-base tracking-tight" href="/" aria-label="Obscura home">
            OBSCURA
          </a>
          <span role="status" aria-live="polite" className="hidden items-center gap-2 font-body text-sm text-muted sm:inline-flex">
            <span className={`h-2 w-2 rounded-full ${ready ? 'bg-[#1f9d55]' : 'bg-muted'}`} />
            ENGINE {ready ? 'READY' : 'STARTING'}
          </span>
        </div>

        <button
          type="button"
          className="inline-flex h-10 w-10 items-center justify-center sm:hidden"
          aria-label={open ? 'Close menu' : 'Open menu'}
          aria-expanded={open}
          onClick={() => setOpen((value) => !value)}
        >
          {open ? <X size={20} /> : <Menu size={20} />}
        </button>

        <nav className={`${open ? 'flex' : 'hidden'} absolute inset-x-0 top-16 flex-col gap-5 border-b border-border bg-page px-4 py-5 sm:static sm:flex sm:flex-row sm:items-center sm:gap-5 sm:border-0 sm:bg-transparent sm:p-0`}>
          {links.map(([label, href]) => (
            <a key={href} href={href} onClick={() => setOpen(false)} className="whitespace-nowrap font-body text-base text-ink hover:text-ink-blue">
              {label}
            </a>
          ))}
          <a href="https://github.com/devesh-narang/Hackathon-project" target="_blank" rel="noreferrer" className="font-body text-base text-ink hover:text-ink-blue">
            GitHub
          </a>
          <a href="#playground" onClick={() => setOpen(false)} className="inline-flex min-h-10 items-center justify-center rounded-[4px] bg-stamp px-5 py-2 text-center font-body text-base font-bold text-page transition-colors hover:bg-stamp/90">
            Try it
          </a>
        </nav>
        <span className="absolute bottom-1 left-4 flex items-center gap-2 font-body text-sm text-muted sm:hidden">
          <span className={`h-2 w-2 rounded-full ${ready ? 'bg-[#1f9d55]' : 'bg-muted'}`} />
          ENGINE {ready ? 'READY' : 'STARTING'}
        </span>
      </div>
    </header>
  )
}