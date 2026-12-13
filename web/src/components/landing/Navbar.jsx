import { useEffect, useState } from 'react'

import { getLive } from '../../api'
import { REPO_URL } from './links'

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

  const state = online ? 'online' : online === false ? 'offline' : 'checking'
  const label = { online: 'Server online', offline: 'Server waking up', checking: 'Checking server' }[state]

  return (
    <nav aria-label="Main" className="frame flex items-center justify-between gap-6 py-5">
      <div className="flex min-w-0 items-center gap-5">
        <a href="/" className="wordmark whitespace-nowrap text-[22px] text-on-field sm:text-[26px]">
          obscura-india
        </a>
        <span role="status" aria-live="polite" className="hidden items-center gap-2 text-[15px] text-on-field-2 sm:inline-flex">
          <span aria-hidden="true" className={`status-dot is-${state}`} />
          {label}
        </span>
      </div>
      <ul className="m-0 flex list-none items-center gap-6 p-0 text-[16px] font-medium">
        <li>
          <a href="#results" className="nav-link">
            Results
          </a>
        </li>
        <li className="hidden sm:block">
          <a href="/docs" className="nav-link">
            API docs
          </a>
        </li>
        <li>
          <a href={REPO_URL} className="nav-link">
            GitHub
          </a>
        </li>
      </ul>
    </nav>
  )
}
