import { Locker } from './components/Locker'
import { Footer } from './components/landing/Footer.jsx'
import { Navbar } from './components/landing/Navbar.jsx'
import { Proof } from './components/landing/Proof.jsx'
import { UseIt } from './components/landing/UseIt.jsx'

// The headline and the demo on the oxblood locker field, two charts that prove it, where it fits,
// and the footer. Nothing waits for a scroll.
export default function App() {
  return (
    <div className="min-h-screen overflow-x-clip bg-paper text-ink">
      <header className="band">
        <Navbar />
      </header>
      <main id="main">
        <section aria-labelledby="page-title" className="band">
          <div className="frame pt-6 sm:pt-10">
            <h1 id="page-title" className="max-w-[18ch] text-[clamp(2.4rem,5.2vw,4.5rem)]">
              Send the AI a locker number, not the Aadhaar.
            </h1>
            <p className="mt-5 max-w-[56ch] text-[18px] text-on-field-2">
              Covers Aadhaar, PAN, UPI IDs, phone numbers, names and addresses before text reaches an AI
              tool or a log.
            </p>
            <div className="mt-8 sm:mt-10">
              <Locker />
            </div>
          </div>
          <div className="locker-wall mt-12" aria-hidden="true" />
        </section>
        <Proof />
        <UseIt />
      </main>
      <Footer />
    </div>
  )
}
