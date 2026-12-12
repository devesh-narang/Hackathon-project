import { useEffect, useRef, useState } from 'react'
import {
  Check,
  Copy,
  ExternalLink,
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
import { ComparePanel } from '@/components/ComparePanel'
import { HighlightedText } from '@/components/HighlightedText'
import { MaskedTextOutput } from '@/components/MaskedTextOutput'
import { RestorePanel } from '@/components/RestorePanel'
import { ResultsPanel } from '@/components/ResultsPanel'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Toaster } from '@/components/ui/sonner'
import { Textarea } from '@/components/ui/textarea'
import { TooltipProvider } from '@/components/ui/tooltip'
import { cn } from '@/lib/utils'

const MAX_CHARS = 4000
// While the AI model wakes up (about 25 s), poll /api/health this often, for at most this long.
const MODEL_POLL_MS = 4000
const MODEL_WAIT_MAX_MS = 180_000
const REPO_URL = 'https://github.com/devesh-narang/Hackathon-project'
const MODEL_URL = 'https://huggingface.co/swaggerlatino/dpdp-shield-qwen3.5-2b-lora-v1'

const PRESET_OPTIONS: Array<{ value: RedactPreset; label: string; hint: string }> = [
  { value: 'ai_prompt', label: 'AI prompt', hint: '[AADHAAR_1]' },
  { value: 'support_screen', label: 'Support screen', hint: 'XXXX XXXX 2346' },
  { value: 'log_file', label: 'Log file', hint: '[AADHAAR:hash]' },
]

function countCodePoints(value: string): number {
  return Array.from(value).length
}

function App() {
  const [engineReady, setEngineReady] = useState(false)
  const [modelStatus, setModelStatus] = useState<ModelStatus | null>(null)
  // Set when an AI request came back rules-only because the model was asleep: the request is
  // re-run automatically once /api/health reports the model ready.
  const [pendingRerun, setPendingRerun] = useState<RedactRequest | null>(null)
  const [modelWaitFailed, setModelWaitFailed] = useState(false)
  const [samples, setSamples] = useState<SampleItem[]>([])
  const [samplesLoading, setSamplesLoading] = useState(true)
  const [usingMockData, setUsingMockData] = useState(false)

  const [inputText, setInputText] = useState('')
  const [mode, setMode] = useState<RedactMode>('finetuned')
  const [preset, setPreset] = useState<RedactPreset>('ai_prompt')
  const [validationError, setValidationError] = useState<string | null>(null)

  const [redacting, setRedacting] = useState(false)
  const [analyzedText, setAnalyzedText] = useState('')
  const [redactResult, setRedactResult] = useState<RedactResponse | null>(null)
  const [copied, setCopied] = useState(false)

  const copyTimerRef = useRef<number | null>(null)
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
        // Refresh samples from the live server now that it is awake.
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
          const response = await redactText(pendingRerun!)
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
    setInputText(nextValue)
    const nextCount = countCodePoints(nextValue)
    if (nextCount > MAX_CHARS) {
      setValidationError(`Text exceeds the ${MAX_CHARS.toLocaleString()} character limit.`)
    } else if (validationError) {
      setValidationError(null)
    }
  }

  function handleSelectSample(sample: SampleItem) {
    setInputText(sample.text)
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
    <TooltipProvider>
      <div className="min-h-screen bg-background text-foreground">
        <div className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-6 sm:px-6 sm:py-8">
          {/* 7. Waking up banner while GET /api/health has not yet answered */}
          {!engineReady && (
            <div
              role="status"
              aria-live="polite"
              className="flex items-center gap-2.5 rounded-lg border border-amber-300 bg-amber-50 px-4 py-2.5 text-sm text-amber-950 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-100"
            >
              <Loader2 className="size-4 shrink-0 animate-spin" />
              <span>Waking up the engine… (free servers sleep, about 1 minute)</span>
            </div>
          )}

          {/* 1. Header */}
          <header className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2.5">
                <span className="inline-flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
                  <ShieldCheck className="size-5" />
                </span>
                <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">DPDP-Shield</h1>
                {usingMockData && (
                  <Badge variant="outline" className="border-amber-400 text-amber-700 dark:text-amber-300">
                    demo data
                  </Badge>
                )}
              </div>
              <p className="text-sm text-muted-foreground sm:text-base">
                Keep Aadhaar, PAN and UPI out of your logs and AI prompts
              </p>
            </div>
            <nav className="flex flex-wrap gap-3 text-xs text-muted-foreground sm:pt-2">
              <a href={REPO_URL} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 hover:text-foreground">
                GitHub <ExternalLink className="size-3" />
              </a>
              <a href={MODEL_URL} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 hover:text-foreground">
                Model on Hugging Face <ExternalLink className="size-3" />
              </a>
            </nav>
          </header>

          {/* 2, 3, 4. Input, Samples, Controls */}
          <Card>
            <CardHeader className="pb-4">
              <CardTitle className="text-base sm:text-lg">Playground</CardTitle>
              <CardDescription>
                Paste a ticket, SMS log, or customer message in English, Hinglish, or Devanagari.
              </CardDescription>
            </CardHeader>

            <CardContent className="space-y-4">
              {/* 3. Sample buttons loaded from GET /api/samples */}
              <div className="space-y-2">
                <div className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
                  <span>Try an example</span>
                  {samplesLoading && <Loader2 className="size-3.5 animate-spin" />}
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
                        className="h-auto py-1.5 text-left text-xs"
                      >
                        {sample.title}
                      </Button>
                    )
                  })}
                </div>
              </div>

              {/* 2. Large textarea with 4,000-character limit and counter */}
              <div className="space-y-2">
                <Textarea
                  value={inputText}
                  onChange={(e) => handleTextChange(e.target.value)}
                  placeholder="Paste text containing Aadhaar, PAN, UPI, phone numbers, names, or addresses..."
                  rows={6}
                  aria-label="Input text to shield"
                  aria-invalid={Boolean(validationError) || isOverLimit}
                  className="min-h-[150px] resize-y text-sm leading-relaxed"
                />
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div className="min-h-[1rem]">
                    {validationError && (
                      <p role="alert" className="font-medium text-destructive">
                        {validationError}
                      </p>
                    )}
                  </div>
                  <span
                    className={cn(
                      'font-mono tabular-nums text-muted-foreground',
                      isOverLimit && 'font-semibold text-destructive',
                    )}
                  >
                    {charCount.toLocaleString()} / {MAX_CHARS.toLocaleString()}
                  </span>
                </div>
              </div>

              {/* 4 & 5. Mode toggle, Preset dropdown, and Shield it button */}
              <div className="flex flex-col gap-3 pt-1 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
                  {/* Mode toggle */}
                  <div
                    role="group"
                    aria-label="Detection mode"
                    className="inline-flex w-full rounded-lg border bg-muted p-1 sm:w-auto"
                  >
                    <button
                      type="button"
                      onClick={() => setMode('regex')}
                      aria-pressed={mode === 'regex'}
                      className={cn(
                        'inline-flex flex-1 items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors sm:flex-initial',
                        mode === 'regex'
                          ? 'bg-background text-foreground shadow-xs'
                          : 'text-muted-foreground hover:text-foreground',
                      )}
                    >
                      <Wrench className="size-3.5" />
                      Rules only
                    </button>
                    <button
                      type="button"
                      onClick={() => setMode('finetuned')}
                      aria-pressed={mode === 'finetuned'}
                      className={cn(
                        'inline-flex flex-1 items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors sm:flex-initial',
                        mode === 'finetuned'
                          ? 'bg-background text-foreground shadow-xs'
                          : 'text-muted-foreground hover:text-foreground',
                      )}
                    >
                      <Sparkles className="size-3.5" />
                      DPDP-Shield AI
                    </button>
                  </div>

                  {/* Preset dropdown */}
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-medium text-muted-foreground">Preset</span>
                    <Select
                      value={preset}
                      onValueChange={(value) => setPreset(value as RedactPreset)}
                    >
                      <SelectTrigger className="w-full sm:w-[220px]" aria-label="Masking preset">
                        <SelectValue placeholder="Choose preset" />
                      </SelectTrigger>
                      <SelectContent>
                        {PRESET_OPTIONS.map((opt) => (
                          <SelectItem key={opt.value} value={opt.value}>
                            <span>{opt.label}</span>
                            <span className="ml-1.5 font-mono text-xs text-muted-foreground">
                              {opt.hint}
                            </span>
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                </div>

                {mode === 'finetuned' && (modelStatus === 'waking' || modelStatus === 'asleep') && !pendingRerun && (
                  <span role="status" className="inline-flex items-center gap-1.5 text-xs text-amber-800 dark:text-amber-200">
                    <Loader2 className="size-3 animate-spin" /> AI model warming up (about 25 s)
                  </span>
                )}

                {/* Shield it button */}
                <Button
                  type="button"
                  onClick={() => void handleShield()}
                  disabled={redacting}
                  className="w-full sm:w-auto"
                >
                  {redacting ? (
                    <>
                      <Loader2 className="size-4 animate-spin" />
                      Shielding...
                    </>
                  ) : (
                    <>
                      <ShieldCheck className="size-4" />
                      Shield it
                    </>
                  )}
                </Button>
              </div>
            </CardContent>
          </Card>

          {/* 5 & 6. Side-by-side output + badges + Copy masked text */}
          {redactResult && (
            <Card>
              <CardHeader className="flex flex-col gap-3 pb-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="space-y-1">
                  <CardTitle className="text-base sm:text-lg">Shielded Output</CardTitle>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="secondary" className="font-mono">
                      {formatLatency(redactResult.latency_ms)}
                    </Badge>
                    <Badge variant="default">
                      {maskedCount} {maskedCount === 1 ? 'item' : 'items'} masked
                    </Badge>
                    {keptCount > 0 && (
                      <Badge variant="outline">
                        {keptCount} {keptCount === 1 ? 'decoy' : 'decoys'} kept
                      </Badge>
                    )}
                    {redactResult.fallback_used && (
                      <Badge
                        variant="outline"
                        className="border-amber-400 bg-amber-50 text-amber-800 dark:bg-amber-950/60 dark:text-amber-200"
                      >
                        rules-only fallback
                      </Badge>
                    )}
                    {usingMockData && (
                      <Badge
                        variant="outline"
                        className="border-amber-400 text-amber-700 dark:text-amber-300"
                      >
                        demo data
                      </Badge>
                    )}
                  </div>
                </div>

                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => void handleCopyMasked()}
                  className="w-full sm:w-auto"
                >
                  {copied ? (
                    <>
                      <Check className="size-4" />
                      Copied
                    </>
                  ) : (
                    <>
                      <Copy className="size-4" />
                      Copy masked text
                    </>
                  )}
                </Button>
              </CardHeader>

              <CardContent className="space-y-4">
                {pendingRerun && (
                  <div
                    role="status"
                    aria-live="polite"
                    className="flex items-start gap-2.5 rounded-lg border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-100"
                  >
                    <Loader2 className="mt-0.5 size-3.5 shrink-0 animate-spin" />
                    <span>
                      The AI model was asleep and is waking up (usually about 25 s). Below is the
                      rules-only result, which cannot find names or addresses; it will update by
                      itself when the model is ready.
                    </span>
                  </div>
                )}
                {!pendingRerun && modelWaitFailed && (
                  <p className="text-xs text-amber-800 dark:text-amber-200">
                    {modelStatus === 'off'
                      ? 'The AI model is not available on this server, so this is the rules-only result.'
                      : 'The AI model is busy or still starting, so this is the rules-only result. Try "Shield it" again in a minute.'}
                  </p>
                )}
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div className="space-y-2">
                    <div className="flex items-center justify-between text-xs font-medium text-muted-foreground">
                      <span>Detected spans (hover or focus for details)</span>
                    </div>
                    <HighlightedText text={analyzedText} spans={redactResult.spans} />
                  </div>

                  <div className="space-y-2">
                    <div className="flex items-center justify-between text-xs font-medium text-muted-foreground">
                      <span>Masked text</span>
                      {redactResult.vault_id && (
                        <span className="font-mono text-[11px] opacity-80">
                          vault active
                        </span>
                      )}
                    </div>
                    <MaskedTextOutput maskedText={redactResult.masked_text} />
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
          )}

          {samples.length > 0 && <ComparePanel samples={samples} />}
          <ResultsPanel />
        </div>
      </div>
      <Toaster />
    </TooltipProvider>
  )
}

export default App
