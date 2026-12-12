import type { ReactNode } from 'react'

export const GITHUB_URL = 'https://github.com/devesh-narang/Hackathon-project'

export function GitHubIcon({ className = 'size-4' }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" className={className}>
      <path d="M12 1.5C6.2 1.5 1.5 6.2 1.5 12c0 4.64 3.01 8.58 7.18 9.97.52.1.71-.23.71-.5v-1.76c-2.92.63-3.54-1.41-3.54-1.41-.48-1.21-1.17-1.53-1.17-1.53-.95-.65.07-.64.07-.64 1.06.07 1.61 1.08 1.61 1.08.94 1.61 2.46 1.14 3.06.87.1-.68.37-1.14.67-1.41-2.33-.27-4.78-1.17-4.78-5.19 0-1.15.41-2.09 1.08-2.82-.11-.27-.47-1.33.1-2.78 0 0 .88-.28 2.89 1.08A10.1 10.1 0 0 1 12 6.58c.89 0 1.79.12 2.63.35 2.01-1.36 2.89-1.08 2.89-1.08.57 1.45.21 2.51.1 2.78.67.73 1.08 1.67 1.08 2.82 0 4.03-2.46 4.92-4.8 5.18.38.33.72.97.72 1.96v2.91c0 .28.19.6.72.5A10.5 10.5 0 0 0 22.5 12c0-5.8-4.7-10.5-10.5-10.5Z" />
    </svg>
  )
}

/**
 * Simple wrapper - no scroll animations per design system.
 * Content shows at rest.
 */
export function SectionShell({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={className}>{children}</div>
}

interface DiagonalEdgeProps {
  nextColor: string
  direction?: 'left-to-right' | 'right-to-left'
}

/**
 * Renders a crisp full-width diagonal wedge at the bottom edge of a section
 * matching the flat background color of the section immediately below it.
 */
export function DiagonalEdge({ nextColor, direction = 'left-to-right' }: DiagonalEdgeProps) {
  const points =
    direction === 'left-to-right' ? '0,48 1440,0 1440,48' : '0,0 1440,48 0,48'

  return (
    <div aria-hidden="true" className="w-full overflow-hidden leading-none">
      <svg
        viewBox="0 0 1440 48"
        preserveAspectRatio="none"
        className="block h-8 w-full sm:h-12 md:h-14"
      >
        <polygon points={points} fill={nextColor} />
      </svg>
    </div>
  )
}