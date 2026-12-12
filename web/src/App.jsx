import { CompareSection } from './components/ComparePanel'
import { Footer } from './components/landing/Footer.jsx'
import { Hero } from './components/landing/Hero.jsx'
import { HowItDecides } from './components/landing/HowItDecides.jsx'
import { Limits } from './components/landing/Limits.jsx'
import { Playground } from './components/landing/Playground.jsx'
import { Results } from './components/landing/Results.jsx'
import { UseIt } from './components/landing/UseIt.jsx'
import { Toaster } from './components/ui/sonner'
import { TooltipProvider } from './components/ui/tooltip'

// One argument, in order: the promise (masthead), the tool, the hard case, the numbers, where it
// fits, how it works, and what it still gets wrong. Nothing is hidden until scrolled into view.
export default function App() {
  return (
    <TooltipProvider>
      <div className="min-h-screen overflow-x-clip bg-paper text-ink">
        <Hero />
        <main id="main">
          <Playground />
          <CompareSection />
          <Results />
          <UseIt />
          <HowItDecides />
          <Limits />
        </main>
        <Footer />
      </div>
      <Toaster />
    </TooltipProvider>
  )
}
