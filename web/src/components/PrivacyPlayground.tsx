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
  getHealth,
  getSamples,
  redactText,
  type RedactMode,
  type RedactPreset,
  type RedactResponse,
  type SampleItem,
} from '@/api'
import { HighlightedText } from '@/components/HighlightedText'
import { MaskedTextOutput } from '@/components/MaskedTextOutput'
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
        await getHealth()
        if (!active) return
        setEngineReady(true)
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
    inputTextRef.current = sample.text
    setInputText(sample.text)
    setValidationError(null)
    setRedactResult(null)
    setAnalyzedText('')
    setCopied(false)
  }

  function handleClear() {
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

    try {
      const response = await redactText({
        text: inputText,
        mode,
        preset,
      })
      setAnalyzedText(inputText)
      setRedactResult(response.data)
      setUsingMockData(response.isMock)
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
    <div className="flex w-full flex-col gap-5 text-text">
      {/* Privacy Playground Card */}
      <Card className="hud-card border-border bg-dossier text-text shadow-none rounded-[4px]">
        <CardHeader className="flex flex-row items-start justify-between gap-4 pb-2 border-b border-border">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <CardTitle className="font-display text-base font-bold text-text sm:text-lg">
                PRIVACY PLAYGROUND
              </CardTitle>
              {engineReady && usingMockData && (
                <Badge
                  variant="outline"
                  className="rounded-[2px] border border-border bg-field px-2 py-0.5 font-body text-sm text-muted"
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
              className="min-h-11 font-body text-sm text-muted hover:bg-raised hover:text-text rounded-[4px]"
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
                        ? 'bg-raised text-text font-semibold hover:bg-raised/90'
                        : 'border-border bg-field text-text hover:border-border hover:bg-raised',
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
              className="min-h-[140px] resize-y p-3.5 font-body text-base leading-relaxed bg-field border border-border text-text placeholder:text-muted focus-visible:border-border focus-visible:ring-border/60 rounded-[4px]"
            />
            <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
              <div className="min-h-[1rem]">
                {validationError && (
                  <p role="alert" className="font-body text-sm font-semibold text-tape-text">
                    {validationError}
                  </p>
                )}
              </div>
              <span
                className={cn(
                  'font-body text-sm tabular-nums text-muted',
                  isOverLimit && 'font-semibold text-tape-text',
                )}
              >
                {charCount.toLocaleString()} / {MAX_CHARS.toLocaleString()}
              </span>
            </div>
          </div>
        </CardContent>

        {/* Footer controls bar */}
        <CardFooter className="flex flex-col items-stretch justify-between gap-3 border-t border-border bg-field py-3.5 sm:flex-row sm:flex-wrap sm:items-center rounded-b-[4px]">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            {/* Mode toggle */}
            <div
              role="group"
              aria-label="Detection mode"
              className="inline-flex w-full rounded-[4px] border border-border bg-raised p-0.5 sm:w-auto"
            >
              <button
                type="button"
                onClick={() => setMode('regex')}
                aria-pressed={mode === 'regex'}
                className={cn(
                  'inline-flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-[2px] px-3 py-1.5 font-body text-sm font-semibold transition-colors duration-150 sm:flex-initial',
                  mode === 'regex'
                    ? 'bg-raised text-text'
                    : 'text-muted hover:text-text',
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
                    ? 'bg-raised text-text'
                    : 'text-muted hover:text-text',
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
                <SelectTrigger className="min-h-11 w-full font-body text-sm bg-field border border-border text-text rounded-[4px] sm:w-[300px]" aria-label="Masking preset">
                  <SelectValue placeholder="Choose preset" />
                </SelectTrigger>
                <SelectContent className="bg-field border border-border text-text">
                  {PRESET_OPTIONS.map((opt) => (
                    <SelectItem key={opt.value} value={opt.value} className="font-body text-sm focus:bg-raised focus:text-text">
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

          <Button
            type="button"
            onClick={() => void handleShield()}
            disabled={redacting}
            className="min-h-11 w-full font-body font-bold text-sm text-paper bg-tape hover:bg-tape/90 rounded-[4px] px-6 sm:w-auto transition-colors"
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
        <Card className="relative hud-card border-border bg-dossier text-text shadow-none rounded-[4px]">
          {redacting && <BorderBeam duration={0.2} repeatDelay={0.8} />}
          <CardHeader className="flex flex-col gap-3 border-b border-border pb-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-2">
              <CardTitle className="font-display text-base font-bold text-text sm:text-lg">
                SHIELDED OUTPUT
              </CardTitle>
              <div className="flex flex-wrap items-center gap-2">
                <Badge
                  variant="secondary"
                  className="rounded-[2px] border border-border bg-field px-2.5 py-0.5 font-body text-sm font-medium text-muted tabular-nums"
                >
                  <Clock className="size-4 text-muted mr-1" />
                  {redactResult.latency_ms} ms
                </Badge>
                <Badge className="rounded-[2px] border border-tape bg-tape/10 px-2.5 py-0.5 font-body text-sm font-semibold text-tape-text">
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
                    className="rounded-[2px] border-border bg-field px-2.5 py-0.5 font-body text-sm text-muted"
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
              className="min-h-11 w-full rounded-[4px] border-border bg-field font-body text-sm text-text hover:bg-raised sm:w-auto"
            >
              {copied ? (
                <>
                  <Check className="size-4 text-text mr-1" />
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

          <CardContent className="pt-4">
            <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
              <div className="space-y-2">
                <div className="flex items-center justify-between font-body text-sm font-semibold text-muted">
                  <span>BEFORE (DETECTED SPANS)</span>
                </div>
                <div className="p-3 bg-field border border-border rounded-[4px]">
                  <HighlightedText text={analyzedText} spans={redactResult.spans} />
                </div>
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between font-body text-sm font-semibold text-muted">
                  <span>AFTER (RESTOREABLE PLACEHOLDERS)</span>
                  {redactResult.vault_id && (
                    <span className="inline-flex items-center gap-1.5 font-body text-sm text-muted">
                      <span className="size-1.5 rounded-full bg-raised" />
                      VAULT ACTIVE
                    </span>
                  )}
                </div>
                <div className="p-3 bg-dossier border border-border rounded-[4px]">
                  <MaskedTextOutput maskedText={redactResult.masked_text} />
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      ) : (
        <div className="relative rounded-[4px] border border-dashed border-border bg-field px-6 py-8 text-center">
          {redacting && <BorderBeam duration={0.2} repeatDelay={0.8} />}
          <div className="mx-auto flex max-w-md flex-col items-center gap-2.5">
            <div className="flex size-10 items-center justify-center rounded-[4px] border border-border bg-dossier text-text">
              <ShieldCheck className="size-5" />
            </div>
            <div className="space-y-1">
              <p className="font-display text-base font-bold text-text">
                SIDE-BY-SIDE REDACTION PREVIEW
              </p>
              <p className="font-body text-sm leading-relaxed text-muted">
                Pick a sample above or enter your text, then click{' '}
                <span className="text-text font-semibold">SHIELD IT</span> to inspect detected PII spans.
              </p>
            </div>
            <div className="mt-2 flex flex-wrap items-center justify-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-[2px] border border-tape bg-tape/10 px-2 py-0.5 font-body text-sm font-semibold text-tape-text">
                &lt;AADHAAR_1&gt;
              </span>
              <span className="inline-flex items-center gap-1 rounded-[2px] border border-tape bg-tape/10 px-2 py-0.5 font-body text-sm font-semibold text-tape-text">
                &lt;PAN_1&gt;
              </span>
              <span className="inline-flex items-center gap-1 rounded-[2px] border border-tape bg-tape/10 px-2 py-0.5 font-body text-sm font-semibold text-tape-text">
                &lt;UPI_1&gt;
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}