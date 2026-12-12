import { useEffect } from 'react'
import { FeatureStrip } from './components/landing/FeatureStrip.jsx'
import { Footer } from './components/landing/Footer.jsx'
import { Hero } from './components/landing/Hero.jsx'
import { Metrics } from './components/landing/Metrics.jsx'
import { Navbar } from './components/landing/Navbar.jsx'
import { Playground } from './components/landing/Playground.jsx'
import { Results } from './components/landing/Results.jsx'
import { UseCases } from './components/landing/UseCases.jsx'
import { CompareSection } from './components/ComparePanel'
import { TooltipProvider } from './components/ui/tooltip'
import { Toaster } from './components/ui/sonner'

export default function App() {
  useEffect(() => {
    const sections = document.querySelectorAll('.reveal-section')
    if (!('IntersectionObserver' in window)) {
      sections.forEach((section) => section.classList.add('is-visible'))
      return
    }

    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible')
          observer.unobserve(entry.target)
        }
      })
    }, { threshold: 0.08 })

    sections.forEach((section) => observer.observe(section))
    return () => observer.disconnect()
  }, [])

  return (
    <TooltipProvider>
      <div className="min-h-screen overflow-x-clip bg-page text-ink">
        <Navbar />
        <main id="main">
          <div className="reveal-section"><Hero /></div>
          <div className="reveal-section"><Metrics /></div>
          <div className="reveal-section"><FeatureStrip /></div>
          <div className="reveal-section"><Playground /></div>
          <CompareSection />
          <div className="reveal-section"><Results /></div>
          <div className="reveal-section"><UseCases /></div>
        </main>
        <div className="reveal-section"><Footer /></div>
      </div>
      <Toaster />
    </TooltipProvider>
  )
}
