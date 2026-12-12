import { useEffect, useState } from 'react'

import { getLive } from '../../api'

const links = [
  ['Try it', '#try'],
  ['Results', '#results'],
  ['Use it', '#use'],
  ['How it decides', '#how'],
]

export function Navbar() {
  const [online, setOnline] = useState(null)

  // Polls /api/live, never /api/health: every /api/health call wakes the GPU model, so a
  // timer on it kept the model (and its bill) running for as long as any tab was open.
  useEffect(() => {
    let active = true
    let timer

    async function poll() {
      try {
        await getLive()
        if (active) setOnline(true)
      } catch {
        if (active) setOnline(false)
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
    <nav aria-label="Main" className="frame flex flex-wrap items-center justify-between gap-x-8 gap-y-3 py-5">
      <div className="flex items-baseline gap-4">
        <a href="/" className="font-display text-[28px] font-extrabold leading-none text-on-pen no-underline">
          Obscura
        </a>
        <span role="status" aria-live="polite" className="inline-flex items-center gap-2 text-[14px] text-on-pen-2">
          <span
            aria-hidden="true"
            className={`size-2 rounded-full ${online ? 'bg-[#7ee2a8]' : online === false ? 'bg-[#ffb4a8]' : 'bg-on-pen-2'}`}
          />
          {/* On a phone only the dot shows, so the nav stays on one row; the words stay readable to
              screen readers. */}
          <span className="sr-only sm:not-sr-only">
            {online ? 'server online' : online === false ? 'server waking up' : 'checking server'}
          </span>
        </span>
      </div>
      <ul className="m-0 flex list-none flex-wrap items-center gap-x-6 gap-y-1 p-0 text-[15px] font-medium">
        {links.map(([label, href], i) => (
          <li key={href} className={i === 0 ? '' : 'hidden sm:block'}>
            <a href={href} className="text-on-pen underline-offset-4 hover:underline">
              {label}
            </a>
          </li>
        ))}
        <li className="hidden sm:block">
          <a
            href="https://github.com/devesh-narang/Hackathon-project"
            className="text-on-pen underline-offset-4 hover:underline"
          >
            GitHub
          </a>
        </li>
      </ul>
    </nav>
  )
}
