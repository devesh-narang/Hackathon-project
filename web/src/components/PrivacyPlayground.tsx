import { useEffect, useRef, useState } from 'react'
import {
  Check,
  Clock,
  Copy,
  Eraser,
  Loader2,
  ShieldCheck,
  Sparkles,
  Wrench,
} from 'lucide-react'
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
import { MaskedTextOutput } from '@/components/MaskedTextOutput'
import { RestorePanel } from '@/components/RestorePanel'
import { BorderBeam } from '@/components/ui/border-beam'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { HINGLISH_SAMPLE_TEXT } from '@/components/landing/sampleText'
import { cn } from '@/lib/utils'

const MAX_CHARS = 4000
// While the AI model wakes up (about 25 s), poll /api/health this often, for at most this long.
const MODEL_POLL_MS = 4000
const MODEL_WAIT_MAX_MS = 180_000

const PRESET_OPTIONS: Array<{ value: RedactPreset; label: string; hint: string }> = [
  { value: 'ai_prompt', label: 'AI prompt', hint: '[AADHAAR_1]' },
  { value: 'support_screen', label: 'Support screen', hint: 'XXXX XXXX 2346' },
  { value: 'log_file', label: 'Log file', hint: '[AADHAAR:hash]' },
]

function countCodePoints(value: string): number {
  return Array.from(value).length
}

export function PrivacyPlayground() {
  const [engineReady, setEngineReady] = useState(false)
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
  const [redactResult, setRedactResult] = useState<RedactResponse | null>(null)
  const [copied, setCopied] = useState(false)

  const copyTimerRef = useRef<number | null>(null)
  const inputTextRef = useRef(HINGLISH_SAMPLE_TEXT)
  const autoShieldAttemptedRef = useRef(false)
  const charCount = countCodePoints(inputText)
  const isOverLimit = charCount > MAX_CHARS

  // Poll GET /api/health until the backend wakes up. Never show raw errors.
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
        if (active) {
          setSamplesLoading(false)
        }
      }
    }

    async function checkHealth() {
      try {
        const health = await getHealth()
        if (!active) return
        setEngineReady(true)
        setModelStatus(health.model_status ?? null)
        if (
          !autoShieldAttemptedRef.current &&
          inputTextRef.current === HINGLISH_SAMPLE_TEXT
        ) {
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
      if (retryTimer !== undefined) {
        window.clearTimeout(retryTimer)
      }
      if (copyTimerRef.current !== null) {
        window.clearTimeout(copyTimerRef.current)
      }
    }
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
    const nextCount = countCodePoints(nextValue)
    if (nextCount > MAX_CHARS) {
      setValidationError(`Text exceeds the ${MAX_CHARS.toLocaleString()} character limit.`)
    } else if (validationError) {
      setValidationError(null)
    }
  }

  function handleSelectSample(sample: SampleItem) {
    setPendingRerun(null)
    setModelWaitFailed(false)
    inputTextRef.current = sample.text
    setInputText(sample.text)
    setValidationError(null)
    setRedactResult(null)
    setAnalyzedText('')
    setCopied(false)
  }

  function handleClear() {
    setPendingRerun(null)
    setModelWaitFailed(false)
    inputTextRef.current = ''
    setInputText('')
    setValidationError(null)
    setRedactResult(null)
    setAnalyzedText('')
    setCopied(false)
  }

  async function handleShield() {
    if (!inputText.trim()) {
      setValidationError('Please enter or choose some text to shield.')
      return
    }
    if (isOverLimit) {
      setValidationError(`Text exceeds the ${MAX_CHARS.toLocaleString()} character limit.`)
      return
    }

    setValidationError(null)
    setRedacting(true)
    setCopied(false)
    setPendingRerun(null)
    setModelWaitFailed(false)

    try {
      const request: RedactRequest = { text: inputText, mode, preset }
      const response = await redactText(request)
      setAnalyzedText(inputText)
      setRedactResult(response.data)
      setUsingMockData(response.isMock)
      // Rules-only because the model is asleep or waking: re-run when it is ready.
      if (mode === 'finetuned' && response.data.fallback_used && !response.isMock) {
        setPendingRerun(request)
      }
    } catch (err) {
      if (err instanceof ApiRequestError) {
        setValidationError(err.message)
      } else {
        setValidationError('Could not shield the text right now. Please try again.')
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
      toast.success('Masked text copied to clipboard')

      if (copyTimerRef.current !== null) {
        window.clearTimeout(copyTimerRef.current)
      }
      copyTimerRef.current = window.setTimeout(() => setCopied(false), 2000)
    } catch {
      toast.error('Could not copy automatically. Please select and copy the text.')
    }
  }

  const maskedCount = redactResult
    ? redactResult.spans.filter((span) => span.action === 'masked' || span.action === 'ask').length
    : 0
  const keptCount = redactResult
    ? redactResult.spans.filter((span) => span.action === 'kept').length
    : 0

  return (
    <div className="flex w-full flex-col gap-5 text-ink">
      {/* Privacy Playground Card */}
      <Card className="hud-card border-border bg-panel text-ink shadow-none rounded-[4px]">
        <CardHeader className="flex flex-row items-start justify-between gap-4 pb-2 border-b border-border">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <CardTitle className="font-display text-base font-bold text-ink sm:text-lg">
                PRIVACY PLAYGROUND
              </CardTitle>
              {engineReady && usingMockData && (
                <Badge
                  variant="outline"
                  className="rounded-[2px] border border-border bg-page px-2 py-0.5 font-body text-sm text-muted"
                >
                  DEMO MODE
                </Badge>
              )}
            </div>
            <CardDescription className="font-body text-sm text-muted">
              Test English, Hinglish, or Devanagari messages before sending them to an LLM or log sink.
            </CardDescription>
          </div>
          {inputText.length > 0 && (
            <Button
              type="button"
              variant="ghost"
              size="xs"
              onClick={handleClear}
              className="min-h-11 font-body text-sm text-muted hover:bg-dim hover:text-ink rounded-[4px]"
            >
              <Eraser className="size-3.5 mr-1" />
              CLEAR
            </Button>
          )}
        </CardHeader>

        <CardContent className="space-y-4 pt-4">
          {/* Sample buttons */}
          <div className="space-y-2">
            <div className="flex items-center gap-2 font-body text-sm font-semibold text-muted">
              <span>SAMPLES:</span>
              {samplesLoading && (
                <Loader2 className="size-4 animate-spin text-muted [animation-duration:200ms] motion-reduce:animate-none" />
              )}
            </div>
            <div className="flex flex-wrap gap-2">
              {samples.map((sample) => {
                const isSelected = inputText === sample.text
                return (
                  <Button
                    key={sample.id}
                    type="button"
                    variant={isSelected ? 'default' : 'outline'}
                    size="sm"
                    onClick={() => handleSelectSample(sample)}
                    className={cn(
                      'min-h-11 h-auto rounded-[4px] px-3 py-1.5 font-body text-sm transition-colors duration-150',
                      isSelected
                        ? 'bg-ink-blue text-ink-on-blue font-semibold hover:bg-ink-blue/90'
                        : 'border-border bg-page text-ink hover:border-ink-blue hover:bg-dim',
                    )}
                  >
                    {sample.title}
                  </Button>
                )
              })}
            </div>
          </div>

          {/* Large textarea */}
          <div className="space-y-2">
            <Textarea
              value={inputText}
              onChange={(e) => handleTextChange(e.target.value)}
              placeholder="Paste a support ticket, SMS log, or customer message containing Aadhaar, PAN, UPI, phone numbers, names, or addresses..."
              rows={5}
              aria-label="Input text to shield"
              aria-invalid={Boolean(validationError) || isOverLimit}
              className="min-h-[140px] resize-y p-3.5 font-body text-base leading-relaxed bg-page border border-border text-ink placeholder:text-muted focus-visible:border-ink-blue focus-visible:ring-ink-blue/20 rounded-[4px]"
            />
            <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
              <div className="min-h-[1rem]">
                {validationError && (
                  <p role="alert" className="font-body text-sm font-semibold text-ink-blue">
                    {validationError}
                  </p>
                )}
              </div>
              <span
                className={cn(
                  'font-body text-sm tabular-nums text-muted',
                  isOverLimit && 'font-semibold text-ink-blue',
                )}
              >
                {charCount.toLocaleString()} / {MAX_CHARS.toLocaleString()}
              </span>
            </div>
          </div>
        </CardContent>

        {/* Footer controls bar */}
        <CardFooter className="flex flex-col items-stretch justify-between gap-3 border-t border-border bg-page py-3.5 sm:flex-row sm:flex-wrap sm:items-center rounded-b-[4px]">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            {/* Mode toggle */}
            <div
              role="group"
              aria-label="Detection mode"
              className="inline-flex w-full rounded-[4px] border border-border bg-dim p-0.5 sm:w-auto"
            >
              <button
                type="button"
                onClick={() => setMode('regex')}
                aria-pressed={mode === 'regex'}
                className={cn(
                  'inline-flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-[2px] px-3 py-1.5 font-body text-sm font-semibold transition-colors duration-150 sm:flex-initial',
                  mode === 'regex'
                    ? 'bg-ink-blue text-ink-on-blue'
                    : 'text-muted hover:text-ink',
                )}
              >
                <Wrench className="size-3.5" />
                RULES ONLY
              </button>
              <button
                type="button"
                onClick={() => setMode('finetuned')}
                aria-pressed={mode === 'finetuned'}
                className={cn(
                  'inline-flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-[2px] px-3 py-1.5 font-body text-sm font-semibold transition-colors duration-150 sm:flex-initial',
                  mode === 'finetuned'
                    ? 'bg-ink-blue text-ink-on-blue'
                    : 'text-muted hover:text-ink',
                )}
              >
                <Sparkles className="size-3.5" />
                OBSCURA AI
              </button>
            </div>

            {/* Preset dropdown */}
            <div className="flex w-full flex-col items-stretch gap-2 sm:w-auto sm:flex-row sm:items-center">
              <span className="font-body text-sm text-muted">PRESET:</span>
              <Select
                value={preset}
                onValueChange={(value) => setPreset(value as RedactPreset)}
              >
                <SelectTrigger className="min-h-11 w-full font-body text-sm bg-page border border-border text-ink rounded-[4px] sm:w-[300px]" aria-label="Masking preset">
                  <SelectValue placeholder="Choose preset" />
                </SelectTrigger>
                <SelectContent className="bg-page border border-border text-ink">
                  {PRESET_OPTIONS.map((opt) => (
                    <SelectItem key={opt.value} value={opt.value} className="font-body text-sm focus:bg-dim focus:text-ink">
                      <span className="font-semibold">{opt.label}</span>
                      <span className="ml-1.5 text-sm text-muted">
                        {opt.hint}
                      </span>
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>

          {mode === 'finetuned' &&
            (modelStatus === 'waking' || modelStatus === 'asleep') &&
            !pendingRerun && (
              <span role="status" className="inline-flex items-center gap-1.5 font-mono text-[11px] text-amber-700">
                <Loader2 className="size-3 animate-spin" /> AI MODEL WARMING UP (~25 S)
              </span>
            )}

          <Button
            type="button"
            onClick={() => void handleShield()}
            disabled={redacting}
            className="min-h-11 w-full font-body font-bold text-sm text-page bg-stamp hover:bg-stamp/90 rounded-[4px] px-6 sm:w-auto transition-colors"
          >
            {redacting ? (
              <>
                <Loader2 className="mr-1 size-4 animate-spin [animation-duration:200ms] motion-reduce:animate-none" />
                SHIELDING...
              </>
            ) : (
              <>
                <ShieldCheck className="size-4 mr-1" />
                SHIELD IT
              </>
            )}
          </Button>
        </CardFooter>
      </Card>

      {/* Output Card or Empty State */}
      {redactResult ? (
        <Card className="relative hud-card border-border bg-panel text-ink shadow-none rounded-[4px]">
          {redacting && <BorderBeam duration={0.2} repeatDelay={0.8} />}
          <CardHeader className="flex flex-col gap-3 border-b border-border pb-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-2">
              <CardTitle className="font-display text-base font-bold text-ink sm:text-lg">
                SHIELDED OUTPUT
              </CardTitle>
              <div className="flex flex-wrap items-center gap-2">
                <Badge
                  variant="secondary"
                  className="rounded-[2px] border border-border bg-page px-2.5 py-0.5 font-body text-sm font-medium text-muted tabular-nums"
                >
                  <Clock className="size-4 text-muted mr-1" />
                  {formatLatency(redactResult.latency_ms)}
                </Badge>
                <Badge className="rounded-[2px] border border-stamp bg-stamp/10 px-2.5 py-0.5 font-body text-sm font-semibold text-stamp">
                  {maskedCount} {maskedCount === 1 ? 'ITEM' : 'ITEMS'} MASKED
                </Badge>
                {keptCount > 0 && (
                  <Badge
                    variant="outline"
                    className="rounded-[2px] border-border px-2.5 py-0.5 font-body text-sm text-muted"
                  >
                    {keptCount} {keptCount === 1 ? 'DECOY' : 'DECOYS'} KEPT
                  </Badge>
                )}
                {redactResult.fallback_used && (
                  <Badge
                    variant="outline"
                    className="rounded-[2px] border-border bg-page px-2.5 py-0.5 font-body text-sm text-muted"
                  >
                    RULES FALLBACK
                  </Badge>
                )}
              </div>
            </div>

            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void handleCopyMasked()}
              className="min-h-11 w-full rounded-[4px] border-border bg-page font-body text-sm text-ink-blue hover:bg-dim sm:w-auto"
            >
              {copied ? (
                <>
                  <Check className="size-4 text-ink-blue mr-1" />
                  COPIED
                </>
              ) : (
                <>
                  <Copy className="size-3.5 mr-1" />
                  COPY MASKED TEXT
                </>
              )}
            </Button>
          </CardHeader>

          <CardContent className="space-y-4 pt-4">
            {pendingRerun && (
              <div
                role="status"
                aria-live="polite"
                className="flex items-start gap-2.5 rounded-[4px] border border-amber-500/40 bg-amber-500/10 px-4 py-2.5 font-mono text-xs leading-relaxed text-amber-800"
              >
                <Loader2 className="mt-0.5 size-3.5 shrink-0 animate-spin" />
                <span>
                  The AI model was asleep and is waking up (usually about 25 s). Below is the
                  rules-only result, which cannot find names or addresses; it updates by itself
                  when the model is ready.
                </span>
              </div>
            )}
            {!pendingRerun && modelWaitFailed && (
              <p className="font-mono text-xs text-amber-700">
                {modelStatus === 'off'
                  ? 'The AI model is not available on this server, so this is the rules-only result.'
                  : 'The AI model is busy or still starting, so this is the rules-only result. Try SHIELD IT again in a minute.'}
              </p>
            )}
            <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
              <div className="space-y-2">
                <div className="flex items-center justify-between font-body text-sm font-semibold text-muted">
                  <span>BEFORE (DETECTED SPANS)</span>
                </div>
                <div className="p-3 bg-page border border-border rounded-[4px]">
                  <HighlightedText text={analyzedText} spans={redactResult.spans} />
                </div>
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between font-body text-sm font-semibold text-muted">
                  <span>AFTER (RESTOREABLE PLACEHOLDERS)</span>
                  {redactResult.vault_id && (
                    <span className="inline-flex items-center gap-1.5 font-body text-sm text-muted">
                      <span className="size-1.5 rounded-full bg-ink-blue" />
                      VAULT ACTIVE
                    </span>
                  )}
                </div>
                <div className="p-3 bg-page border border-border rounded-[4px]">
                  <MaskedTextOutput maskedText={redactResult.masked_text} />
                </div>
              </div>
            </div>
            {redactResult.vault_id && !usingMockData && (
              <RestorePanel
                key={redactResult.vault_id}
                vaultId={redactResult.vault_id}
                maskedText={redactResult.masked_text}
              />
            )}
          </CardContent>
        </Card>
      ) : (
        <div className="relative rounded-[4px] border border-dashed border-border bg-page px-6 py-8 text-center">
          {redacting && <BorderBeam duration={0.2} repeatDelay={0.8} />}
          <div className="mx-auto flex max-w-md flex-col items-center gap-2.5">
            <div className="flex size-10 items-center justify-center rounded-[4px] border border-border bg-panel text-ink-blue">
              <ShieldCheck className="size-5" />
            </div>
            <div className="space-y-1">
              <p className="font-display text-base font-bold text-ink">
                SIDE-BY-SIDE REDACTION PREVIEW
              </p>
              <p className="font-body text-sm leading-relaxed text-muted">
                Pick a sample above or enter your text, then click{' '}
                <span className="text-ink-blue font-semibold">SHIELD IT</span> to inspect detected PII spans.
              </p>
            </div>
            <div className="mt-2 flex flex-wrap items-center justify-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-[2px] border border-stamp bg-stamp/10 px-2 py-0.5 font-body text-sm font-semibold text-stamp">
                &lt;AADHAAR_1&gt;
              </span>
              <span className="inline-flex items-center gap-1 rounded-[2px] border border-stamp bg-stamp/10 px-2 py-0.5 font-body text-sm font-semibold text-stamp">
                &lt;PAN_1&gt;
              </span>
              <span className="inline-flex items-center gap-1 rounded-[2px] border border-stamp bg-stamp/10 px-2 py-0.5 font-body text-sm font-semibold text-stamp">
                &lt;UPI_1&gt;
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}