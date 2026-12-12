import { useEffect } from 'react'
import { CompareSection } from '@/components/ComparePanel'
import { FeatureStripSection } from '@/components/landing/FeatureStripSection'
import { FooterSection } from '@/components/landing/FooterSection'
import { HeroSection } from '@/components/landing/HeroSection'
import { MetricsSection } from '@/components/landing/MetricsSection'
import { PlaygroundSection } from '@/components/landing/PlaygroundSection'
import { ResultsSection } from '@/components/landing/ResultsSection'
import { UseCasesSection } from '@/components/landing/UseCasesSection'
import { NavbarSection } from '@/components/landing/NavbarSection'
import { Toaster } from '@/components/ui/sonner'
import { TooltipProvider } from '@/components/ui/tooltip'

function App() {
  useEffect(() => {
    const sections = document.querySelectorAll<HTMLElement>('[data-reveal]')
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
      <div className="min-h-screen w-full overflow-x-clip bg-[#05090a] text-[#e6f2ef]">
        <NavbarSection />
        <main id="main">
          <div data-reveal className="reveal"><HeroSection /></div>
          <div data-reveal className="reveal"><MetricsSection /></div>
          <div data-reveal className="reveal"><FeatureStripSection /></div>
          <div data-reveal className="reveal"><PlaygroundSection /></div>
          <CompareSection />
          <div data-reveal className="reveal"><ResultsSection /></div>
          <div data-reveal className="reveal"><UseCasesSection /></div>
        </main>
        <div data-reveal className="reveal"><FooterSection /></div>
      </div>
      <Toaster />
    </TooltipProvider>
  )
}

export default App