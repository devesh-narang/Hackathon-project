import { useState } from 'react'

import { CopyText } from '../MaskedTextOutput'
import { PurposeNote } from '../PurposeNote'
import { Navbar } from './Navbar.jsx'
import { HINGLISH_SAMPLE_TEXT, SAMPLE_COPIES } from './sampleText'

const PURPOSES = [
  [
    'ai_prompt',
    'AI prompt',
    'Numbered placeholders. The same value always gets the same number, so the answer can be filled back in.',
  ],
  [
    'support_screen',
    'Support screen',
    'The agent sees XXXX XXXX 2346, the way UIDAI masks an Aadhaar: enough to confirm it with the customer, nothing more.',
  ],
  [
    'log_file',
    'Log file',
    'Nothing is kept to restore. Four characters of a keyed hash let you spot the same value twice without storing it.',
  ],
]

/** Masthead: the promise, then one ticket as two sheets, the original and the copy that leaves. */
export function Hero() {
  const [purpose, setPurpose] = useState('ai_prompt')
  const explanation = PURPOSES.find(([id]) => id === purpose)[2]

  return (
    <header className="on-pen bg-pen text-on-pen">
      <Navbar />
      <div className="frame pb-16 pt-6 sm:pb-20 sm:pt-10">
        <div className="grid gap-x-12 gap-y-5 lg:grid-cols-[minmax(0,8fr)_minmax(0,4fr)] lg:items-end">
        <h1 className="max-w-[15ch] text-[clamp(2.75rem,6vw,5rem)] text-on-pen">
          Never hand over the original.
        </h1>
        <p className="m-0 max-w-[60ch] text-[18px] leading-[1.55] text-on-pen-2 lg:pb-2">
          Obscura makes a copy of a text before it goes into a log file or an AI tool. Aadhaar,
          PAN, UPI IDs, phone numbers, names and addresses are covered, in English, Hinglish or
          Devanagari. The original stays with you, and the real values go back in when the answer
          comes back.
        </p>
        </div>

        <div className="mt-10 grid gap-4 lg:grid-cols-2">
          <figure className="sheet m-0 flex flex-col">
            <figcaption className="sheet-label">
              <span>The original</span>
              <span className="font-normal">kept back</span>
            </figcaption>
            <p className="px-[18px] py-4 text-[17px] leading-[1.8]">{HINGLISH_SAMPLE_TEXT}</p>
          </figure>
          <figure className="sheet m-0 flex flex-col">
            <figcaption className="sheet-label">
              <span>The copy</span>
              <span className="font-normal">what leaves</span>
            </figcaption>
            <div className="flex flex-1 flex-col justify-between gap-3 px-[18px] py-4">
              <CopyText text={SAMPLE_COPIES[purpose]} className="text-[17px] leading-[1.8]" />
              <div className="flex justify-end">
                <PurposeNote preset={purpose} />
              </div>
            </div>
          </figure>
        </div>

        <div className="mt-5 flex flex-col gap-3 lg:flex-row lg:items-center lg:gap-6">
          <div className="flex flex-wrap items-center gap-3">
            <span id="hero-purpose" className="text-[15px] font-semibold">
              Purpose of the copy
            </span>
            <div className="seg" role="group" aria-labelledby="hero-purpose">
              {PURPOSES.map(([id, label]) => (
                <button key={id} type="button" aria-pressed={purpose === id} onClick={() => setPurpose(id)}>
                  {label}
                </button>
              ))}
            </div>
          </div>
          <p className="m-0 max-w-[62ch] text-[15px] leading-[1.5] text-on-pen-2" aria-live="polite">
            {explanation}
          </p>
        </div>

        <div className="mt-10 flex flex-wrap items-center gap-x-6 gap-y-3">
          <a className="btn-pen no-underline" href="#try">
            Try it on your own text
          </a>
          <span className="text-[15px] text-on-pen-2">
            The ticket is one of our demo samples. Every ID in it is made up.
          </span>
        </div>
      </div>
    </header>
  )
}
