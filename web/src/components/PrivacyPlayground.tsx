import { useEffect, useRef, useState } from 'react'
import { Check, Copy, Loader2 } from 'lucide-react'
import { toast } from 'sonner'

import {
  ApiRequestError,
  formatLatency,
  getHealth,
  getSamples,
  redactText,
  type ModelStatus,
  type RedactMode,
  type RedactRequest,
  type RedactPreset,
  type RedactResponse,
  type SampleItem,
} from '@/api'
import { HighlightedText } from '@/components/HighlightedText'
import { CopyText } from '@/components/MaskedTextOutput'
import { PurposeNote } from '@/components/PurposeNote'
import { RestorePanel } from '@/components/RestorePanel'
import { HINGLISH_SAMPLE_TEXT } from '@/components/landing/sampleText'

const MAX_CHARS = 4000
// While the AI model wakes up (about 25 s), poll /api/health this often, for at most this long.
const MODEL_POLL_MS = 4000
const MODEL_WAIT_MAX_MS = 180_000

const PURPOSES: Array<{ value: RedactPreset; label: string }> = [
  { value: 'ai_prompt', label: 'AI prompt' },
  { value: 'support_screen', label: 'Support screen' },
  { value: 'log_file', label: 'Log file' },
]

const MODES: Array<{ value: RedactMode; label: string }> = [
  { value: 'regex', label: 'Rules only' },
  { value: 'finetuned', label: 'Rules + AI model' },
]

function countCodePoints(value: string): number {
  return Array.from(value).length
}

export function PrivacyPlayground() {
  const [modelStatus, setModelStatus] = useState<ModelStatus | null>(null)
  // Set when an AI request came back rules-only because the model was asleep: the request is
  // re-run automatically once /api/health reports the model ready.
  const [pendingRerun, setPendingRerun] = useState<RedactRequest | null>(null)
  const [modelWaitFailed, setModelWaitFailed] = useState(false)
  const [samples, setSamples] = useState<SampleItem[]>([])
  const [samplesLoading, setSamplesLoading] = useState(true)
  const [usingMockData, setUsingMockData] = useState(false)

  const [inputText, setInputText] = useState(HINGLISH_SAMPLE_TEXT)
  const [mode, setMode] = useState<RedactMode>('finetuned')
  const [preset, setPreset] = useState<RedactPreset>('ai_prompt')
  const [validationError, setValidationError] = useState<string | null>(null)

  const [redacting, setRedacting] = useState(false)
  const [analyzedText, setAnalyzedText] = useState('')
  const [resultPreset, setResultPreset] = useState<RedactPreset>('ai_prompt')
  const [redactResult, setRedactResult] = useState<RedactResponse | null>(null)
  // After a copy is made the original sheet shows what was found; "Edit the text" goes back.
  const [editing, setEditing] = useState(true)
  const [copied, setCopied] = useState(false)

  const copyTimerRef = useRef<number | null>(null)
  const inputTextRef = useRef(HINGLISH_SAMPLE_TEXT)
  const autoShieldAttemptedRef = useRef(false)
  const charCount = countCodePoints(inputText)
  const isOverLimit = charCount > MAX_CHARS

  // Load the samples, then call /api/health once: it tells us whether the AI model is up and
  // starts waking it (it sleeps when idle). Retries only while the server itself is unreachable.
  useEffect(() => {
    let active = true
    let retryTimer: number | undefined

    async function loadSamplesFromApi() {
      setSamplesLoading(true)
      try {
        const res = await getSamples()
        if (!active) return
        setSamples(res.data)
        setUsingMockData(res.isMock)
      } catch {
        // Ignore transient sample fetch errors; mock fallback handles offline mode.
      } finally {
        if (active) setSamplesLoading(false)
      }
    }

    async function checkHealth() {
      try {
        const health = await getHealth()
        if (!active) return
        setModelStatus(health.model_status ?? null)
        // Show a finished example straight away, on the sample the page opens with.
        if (!autoShieldAttemptedRef.current && inputTextRef.current === HINGLISH_SAMPLE_TEXT) {
          autoShieldAttemptedRef.current = true
          void handleShield()
        }
        const res = await getSamples()
        if (!active) return
        setSamples(res.data)
        setUsingMockData(res.isMock)
      } catch {
        if (!active) return
        retryTimer = window.setTimeout(checkHealth, 5000)
      }
    }

    void loadSamplesFromApi()
    void checkHealth()

    return () => {
      active = false
      if (retryTimer !== undefined) window.clearTimeout(retryTimer)
      if (copyTimerRef.current !== null) window.clearTimeout(copyTimerRef.current)
    }
    // Runs once on mount; handleShield reads the initial text, mode and preset on purpose.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Wait for the AI model to wake, then re-run the request that fell back to the rules.
  useEffect(() => {
    if (!pendingRerun) return
    const request = pendingRerun
    let active = true
    const started = Date.now()
    let timer: number | undefined

    async function poll() {
      try {
        const health = await getHealth()
        if (!active) return
        setModelStatus(health.model_status ?? null)
        if (health.model_status === 'off' || health.model_status === undefined) {
          // No model on this server: nothing to wait for.
          setPendingRerun(null)
          setModelWaitFailed(true)
          return
        }
        if (health.model_status === 'ready') {
          const response = await redactText(request)
          if (!active) return
          setRedactResult(response.data)
          setUsingMockData(response.isMock)
          setPendingRerun(null)
          if (response.data.fallback_used) setModelWaitFailed(true)
          return
        }
      } catch {
        // Keep polling; the rules-only result stays on screen meanwhile.
      }
      if (Date.now() - started > MODEL_WAIT_MAX_MS) {
        setPendingRerun(null)
        setModelWaitFailed(true)
        return
      }
      timer = window.setTimeout(() => void poll(), MODEL_POLL_MS)
    }

    timer = window.setTimeout(() => void poll(), MODEL_POLL_MS)
    return () => {
      active = false
      if (timer !== undefined) window.clearTimeout(timer)
    }
  }, [pendingRerun])

  function handleTextChange(nextValue: string) {
    inputTextRef.current = nextValue
    setInputText(nextValue)
    if (countCodePoints(nextValue) > MAX_CHARS) {
      setValidationError(`The text is longer than ${MAX_CHARS.toLocaleString()} characters.`)
    } else if (validationError) {
      setValidationError(null)
    }
  }

  function resetResult() {
    setPendingRerun(null)
    setModelWaitFailed(false)
    setValidationError(null)
    setRedactResult(null)
    setAnalyzedText('')
    setCopied(false)
    setEditing(true)
  }

  function handleSelectSample(sample: SampleItem) {
    resetResult()
    inputTextRef.current = sample.text
    setInputText(sample.text)
  }

  function handleClear() {
    resetResult()
    inputTextRef.current = ''
    setInputText('')
  }

  async function handleShield() {
    const text = inputTextRef.current
    if (!text.trim()) {
      setValidationError('Paste or pick some text first.')
      return
    }
    if (countCodePoints(text) > MAX_CHARS) {
      setValidationError(`The text is longer than ${MAX_CHARS.toLocaleString()} characters.`)
      return
    }

    setValidationError(null)
    setRedacting(true)
    setCopied(false)
    setPendingRerun(null)
    setModelWaitFailed(false)

    try {
      const request: RedactRequest = { text, mode, preset }
      const response = await redactText(request)
      setAnalyzedText(text)
      setResultPreset(preset)
      setRedactResult(response.data)
      setUsingMockData(response.isMock)
      setEditing(false)
      // Rules-only because the model is asleep or waking: re-run when it is ready.
      if (mode === 'finetuned' && response.data.fallback_used && !response.isMock) {
        setPendingRerun(request)
      }
    } catch (err) {
      if (err instanceof ApiRequestError) {
        setValidationError(err.message)
      } else {
        setValidationError('Could not make the copy right now. Please try again.')
      }
    } finally {
      setRedacting(false)
    }
  }

  async function handleCopyMasked() {
    if (!redactResult) return
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(redactResult.masked_text)
      } else {
        const helper = document.createElement('textarea')
        helper.value = redactResult.masked_text
        helper.setAttribute('readonly', '')
        helper.style.position = 'fixed'
        helper.style.opacity = '0'
        document.body.appendChild(helper)
        helper.select()
        document.execCommand('copy')
        document.body.removeChild(helper)
      }
      setCopied(true)
      toast.success('The copy is on your clipboard')
      if (copyTimerRef.current !== null) window.clearTimeout(copyTimerRef.current)
      copyTimerRef.current = window.setTimeout(() => setCopied(false), 2000)
    } catch {
      toast.error('Could not copy automatically. Please select the text and copy it.')
    }
  }

  const coveredCount = redactResult
    ? redactResult.spans.filter((span) => span.action === 'masked' || span.action === 'ask').length
    : 0
  const keptCount = redactResult ? redactResult.spans.filter((span) => span.action === 'kept').length : 0
  const modelWaking = mode === 'finetuned' && (modelStatus === 'waking' || modelStatus === 'asleep')

  return (
    <div className="text-ink">
      <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Sample texts">
        <span className="mr-1 text-[15px] font-semibold text-ink-2">Try a sample:</span>
        {samples.map((sample) => (
          <button
            key={sample.id}
            type="button"
            className="btn-plain"
            aria-pressed={inputText === sample.text}
            onClick={() => handleSelectSample(sample)}
          >
            {sample.title}
          </button>
        ))}
        {samplesLoading && <Loader2 className="size-4 animate-spin text-ink-2" aria-label="Loading samples" />}
        {usingMockData && (
          <span className="text-[14px] text-ink-2">The server is offline: showing stored examples.</span>
        )}
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        {/* The original: editable until a copy is made, then marked with what was found. */}
        <section className="sheet flex flex-col" aria-label="The original">
          <div className="sheet-label">
            <span>The original</span>
            <span className="font-normal">kept back</span>
          </div>
          {redactResult && !editing ? (
            <div className="flex flex-1 flex-col justify-between gap-4 px-[18px] py-4">
              <HighlightedText text={analyzedText} spans={redactResult.spans} />
              <div>
                <button type="button" className="btn-plain" onClick={() => setEditing(true)}>
                  Edit the text
                </button>
              </div>
            </div>
          ) : (
            <div className="flex flex-1 flex-col">
              <textarea
                value={inputText}
                onChange={(e) => handleTextChange(e.target.value)}
                placeholder="Paste a support ticket, an SMS log line or a chat message with Aadhaar, PAN, UPI, phone numbers, names or addresses."
                rows={7}
                aria-label="Text to copy"
                aria-invalid={Boolean(validationError) || isOverLimit}
                className="block min-h-[220px] w-full flex-1 resize-y border-0 bg-transparent px-[18px] py-4 text-[17px] leading-[1.8] text-ink placeholder:text-ink-2 focus:outline-none focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-pen"
              />
              <div className="flex items-center justify-between gap-3 border-t border-rule px-[18px] py-2 text-[14px] text-ink-2">
                <span className={isOverLimit ? 'num font-semibold text-alert' : 'num'}>
                  {charCount.toLocaleString()} / {MAX_CHARS.toLocaleString()} characters
                </span>
                {inputText.length > 0 && (
                  <button type="button" className="link-pen min-h-11 font-medium" onClick={handleClear}>
                    Clear
                  </button>
                )}
              </div>
            </div>
          )}
        </section>

        {/* The copy: what would leave, with the purpose written across it. */}
        <section className="sheet flex flex-col" aria-label="The copy" aria-live="polite">
          <div className="sheet-label">
            <span>The copy</span>
            <span className="font-normal">what leaves</span>
          </div>
          {redactResult ? (
            <>
              <div className="flex flex-1 flex-col justify-between gap-4 px-[18px] py-4">
                <CopyText text={redactResult.masked_text} className="text-[17px] leading-[1.8]" />
                <div className="flex justify-end">
                  <PurposeNote preset={resultPreset} />
                </div>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-rule px-[18px] py-2 text-[14px] text-ink-2">
                <span className="num">
                  {coveredCount} covered
                  {keptCount > 0 && ` · ${keptCount} left alone`}
                  {' · '}
                  {formatLatency(redactResult.latency_ms)}
                  {redactResult.fallback_used && ' · rules only'}
                </span>
                <button
                  type="button"
                  className="link-pen inline-flex min-h-11 items-center gap-1.5 font-medium"
                  onClick={() => void handleCopyMasked()}
                >
                  {copied ? <Check className="size-4" aria-hidden="true" /> : <Copy className="size-4" aria-hidden="true" />}
                  {copied ? 'Copied' : 'Copy to clipboard'}
                </button>
              </div>
            </>
          ) : (
            <div className="flex flex-1 items-center px-[18px] py-10 text-ink-2">
              <p className="max-w-[36ch]">
                The copy appears here: every ID, phone number, name and address covered by a
                placeholder, the rest of the text untouched.
              </p>
            </div>
          )}
        </section>
      </div>

      <div className="mt-5 flex flex-wrap items-end gap-x-8 gap-y-4">
        <div>
          <p id="purpose-label" className="mb-1.5 text-[14px] font-semibold text-ink-2">
            Purpose of the copy
          </p>
          <div className="seg" role="group" aria-labelledby="purpose-label">
            {PURPOSES.map((opt) => (
              <button
                key={opt.value}
                type="button"
                aria-pressed={preset === opt.value}
                onClick={() => setPreset(opt.value)}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
        <div>
          <p id="mode-label" className="mb-1.5 text-[14px] font-semibold text-ink-2">
            Checked by
          </p>
          <div className="seg" role="group" aria-labelledby="mode-label">
            {MODES.map((opt) => (
              <button
                key={opt.value}
                type="button"
                aria-pressed={mode === opt.value}
                onClick={() => setMode(opt.value)}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-4">
          <button type="button" className="btn-pen" onClick={() => void handleShield()} disabled={redacting}>
            {redacting && <Loader2 className="size-4 animate-spin" aria-hidden="true" />}
            {redacting ? 'Making the copy' : 'Make the copy'}
          </button>
          {modelWaking && !pendingRerun && (
            <span role="status" className="text-[14px] text-ink-2">
              The AI model is waking up (about 25 s).
            </span>
          )}
        </div>
      </div>

      {validationError && (
        <p role="alert" className="mt-4 font-medium text-alert">
          {validationError}
        </p>
      )}

      {pendingRerun && (
        <p role="status" aria-live="polite" className="mt-4 flex max-w-[70ch] items-start gap-2.5 text-[15px]">
          <Loader2 className="mt-1 size-4 shrink-0 animate-spin text-pen" aria-hidden="true" />
          <span>
            <span className="mark-ask px-1">The AI model was asleep</span> and is waking up, usually
            in about 25 seconds. Until then this copy comes from the rules alone, which do not find
            names or addresses. It updates by itself when the model is ready.
          </span>
        </p>
      )}
      {!pendingRerun && modelWaitFailed && (
        <p className="mt-4 max-w-[70ch] text-[15px] text-ink-2">
          {modelStatus === 'off'
            ? 'The AI model is not connected to this server, so this copy comes from the rules alone.'
            : 'The AI model is busy or still starting, so this copy comes from the rules alone. Try again in a minute.'}
        </p>
      )}

      {redactResult?.vault_id && !usingMockData && (
        <RestorePanel key={redactResult.vault_id} vaultId={redactResult.vault_id} maskedText={redactResult.masked_text} />
      )}
    </div>
  )
}
