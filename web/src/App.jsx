import { useEffect } from 'react'
import { FeatureStrip } from './components/landing/FeatureStrip.jsx'
import { Footer } from './components/landing/Footer.jsx'
import { Hero } from './components/landing/Hero.jsx'
import { Metrics } from './components/landing/Metrics.jsx'
import { Navbar } from './components/landing/Navbar.jsx'
import { Playground } from './components/landing/Playground.jsx'
import { Results } from './components/landing/Results.jsx'
import { UseCases } from './components/landing/UseCases.jsx'
import { SectionShell } from './components/landing/SectionShell'
import { TooltipProvider } from './components/ui/tooltip'
import { Toaster } from './components/ui/sonner'

export default function App() {
  useEffect(() => {
    return () => {}
  }, [])

  return (
    <TooltipProvider>
      <div className="min-h-screen overflow-x-clip bg-field text-text">
        <Navbar />
        <main id="main">
          <SectionShell><Hero /></SectionShell>
          <SectionShell><Metrics /></SectionShell>
          <SectionShell><FeatureStrip /></SectionShell>
          <SectionShell><Playground /></SectionShell>
          <SectionShell><Results /></SectionShell>
          <SectionShell><UseCases /></SectionShell>
        </main>
        <div className="reveal-section"><Footer /></div>
        <Toaster />
      </div>
    </TooltipProvider>
  )
}