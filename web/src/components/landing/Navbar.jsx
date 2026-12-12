import { useEffect, useState } from 'react'
import { Menu, X } from 'lucide-react'
import { getHealth } from '../../api'

const links = [
  ['HOW IT WORKS', '#how-it-works'],
  ['RESULTS', '#results'],
  ['USE CASES', '#use-cases'],
]

export function Navbar() {
  const [ready, setReady] = useState(false)
  const [open, setOpen] = useState(false)

  useEffect(() => {
    let active = true
    let timer

    async function poll() {
      try {
        await getHealth()
        if (active) setReady(true)
      } catch {
        if (active) setReady(false)
      } finally {
        if (active) timer = window.setTimeout(poll, 5000)
      }
    }

    poll()
    return () => {
      active = false
      window.clearTimeout(timer)
    }
  }, [])

  return (
    <header className="fixed inset-x-0 top-0 z-30 border-b border-line bg-page/95">
      <div className="mx-auto flex min-h-16 w-[min(100%-32px,1100px)] items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <a className="whitespace-nowrap font-display text-xs tracking-tight" href="/" aria-label="Obscura home">
            OBSCURA
          </a>
          <span role="status" aria-live="polite" className="hidden items-center gap-2 font-mono text-[10px] uppercase tracking-wider text-muted sm:inline-flex">
            <span className={`h-2 w-2 rounded-full ${ready ? 'bg-mint' : 'bg-muted'}`} />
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

        <nav className={`${open ? 'flex' : 'hidden'} absolute inset-x-0 top-16 flex-col gap-5 border-b border-line bg-page px-4 py-5 sm:static sm:flex sm:flex-row sm:items-center sm:gap-5 sm:border-0 sm:bg-transparent sm:p-0`}>
          <span className="whitespace-nowrap font-mono text-[10px] uppercase tracking-widest text-muted">PLATFORM →</span>
          {links.map(([label, href]) => (
            <a key={href} href={href} onClick={() => setOpen(false)} className="whitespace-nowrap font-mono text-[10px] uppercase tracking-wider hover:text-mint">
              {label}
            </a>
          ))}
          <a href="https://github.com/devesh-narang/Hackathon-project" target="_blank" rel="noreferrer" className="font-mono text-[10px] uppercase tracking-wider hover:text-mint">
            GITHUB
          </a>
          <a href="#playground" onClick={() => setOpen(false)} className="rounded-hud bg-mint px-5 py-3 text-center font-mono text-xs font-bold uppercase text-page">
            TRY IT
          </a>
        </nav>
        <span className="absolute bottom-1 left-4 flex items-center gap-2 font-mono text-[10px] uppercase tracking-wider text-muted sm:hidden">
          <span className={`h-2 w-2 rounded-full ${ready ? 'bg-mint' : 'bg-muted'}`} />
          ENGINE {ready ? 'READY' : 'STARTING'}
        </span>
      </div>
    </header>
  )
}
