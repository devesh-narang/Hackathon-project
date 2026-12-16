import healthMock from './mock/health.json'
import redactFallbackMock from './mock/redact_fallback.json'
import redactMock from './mock/redact.json'
import restoreMock from './mock/restore.json'
import samplesMock from './mock/samples.json'

export type RedactMode = 'regex' | 'finetuned'
export type RedactPreset = 'ai_prompt' | 'support_screen' | 'log_file'
export type SpanSource = 'rule' | 'model'
export type SpanAction = 'masked' | 'kept' | 'ask'

export type ModelStatus = 'off' | 'asleep' | 'waking' | 'ready'

export interface HealthResponse {
  status: 'ok'
  model_loaded: boolean
  engine_version: string
  /** The fine-tuned model's state (shared/contract.md). */
  model_status: ModelStatus
}

export interface SampleItem {
  id: string
  title: string
  text: string
  tags: string[]
}

export interface Span {
  start: number
  end: number
  label: string
  source: SpanSource
  confidence: number
  action: SpanAction
}

export interface RedactRequest {
  text: string
  mode: RedactMode
  preset: RedactPreset
}

export interface RedactResponse {
  masked_text: string
  spans: Span[]
  vault_id: string | null
  latency_ms: number
  fallback_used: boolean
}

export interface RestoreRequest {
  text: string
  vault_id: string
}

export interface RestoreResponse {
  restored_text: string
  replaced: number
}

export interface ApiResult<T> {
  data: T
  isMock: boolean
}

/** The server or a proxy in front of it answered 5xx, so the same call may work a moment later. */
export class ApiUnavailableError extends Error {
  status: number

  constructor(status: number) {
    super(`Server unavailable (${status})`)
    this.name = 'ApiUnavailableError'
    this.status = status
  }
}

export class ApiRequestError extends Error {
  code: string
  status: number

  constructor(message: string, code = 'api_error', status = 400) {
    super(message)
    this.name = 'ApiRequestError'
    this.code = code
    this.status = status
  }
}

const RAW_API_URL: string = import.meta.env.VITE_API_URL ?? ''
export const API_BASE_URL = RAW_API_URL.replace(/\/+$/, '')

export function apiUrl(path: string): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  const requestBase = import.meta.env.DEV ? '' : API_BASE_URL
  return `${requestBase}${normalizedPath}`
}

async function fetchJsonWithTimeout<T>(
  path: string,
  init: RequestInit = {},
  timeoutMs = 8000,
  externalSignal?: AbortSignal,
): Promise<T> {
  const controller = new AbortController()
  const abortRequest = () => controller.abort(externalSignal?.reason)
  if (externalSignal?.aborted) {
    abortRequest()
  } else {
    externalSignal?.addEventListener('abort', abortRequest, { once: true })
  }
  const timer = window.setTimeout(() => controller.abort(), timeoutMs)

  try {
    const response = await fetch(apiUrl(path), {
      ...init,
      headers: {
        'Content-Type': 'application/json',
        ...init.headers,
      },
      signal: controller.signal,
    })

    if (!response.ok) {
      // Treat 502/503/504 as unreachable/sleeping gateway so callers can handle or fall back.
      if (response.status >= 500) {
        throw new ApiUnavailableError(response.status)
      }

      let message = `Request failed (${response.status})`
      let code = 'request_failed'
      try {
        const body = (await response.json()) as { error?: { code?: string; message?: string } }
        if (body?.error?.message) {
          message = body.error.message
        }
        if (body?.error?.code) {
          code = body.error.code
        }
      } catch {
        // Ignore JSON parse error on non-JSON error responses.
      }
      throw new ApiRequestError(message, code, response.status)
    }

    return (await response.json()) as T
  } finally {
    window.clearTimeout(timer)
    externalSignal?.removeEventListener('abort', abortRequest)
  }
}

/**
 * Checks whether the backend engine is awake and ready.
 * Throws if the server is still waking up or unreachable.
 * Every call also wakes the GPU model (billed while awake), so never poll this on a timer;
 * use getLive() for a repeating "is the server up" check.
 */
export async function getHealth(keep = false, signal?: AbortSignal): Promise<HealthResponse> {
  // keep=true is the keep-alive of a page that is open and in use (see useKeepModelAwake).
  return fetchJsonWithTimeout<HealthResponse>(keep ? '/api/health?keep=1' : '/api/health', {
    method: 'GET',
  }, 5000, signal)
}

/** Is the API server up? Touches neither the model nor any data, so it is safe to poll. */
export async function getLive(): Promise<{ status: string }> {
  return fetchJsonWithTimeout<{ status: string }>('/api/live', { method: 'GET' }, 5000)
}

export function getMockHealth(): HealthResponse {
  return healthMock as HealthResponse
}

/**
 * Loads demo sample inputs from GET /api/samples, falling back to mock JSON if unreachable.
 */
export async function getSamples(): Promise<ApiResult<SampleItem[]>> {
  try {
    const data = await fetchJsonWithTimeout<SampleItem[]>('/api/samples', { method: 'GET' }, 4000)
    return { data, isMock: false }
  } catch (err) {
    if (err instanceof ApiRequestError) {
      throw err
    }
    return { data: samplesMock as SampleItem[], isMock: true }
  }
}

/**
 * Finds the start/end character offsets (counting Python/Unicode code points) of target in text.
 */
function findCodePointSpan(
  text: string,
  target: string,
  label: string,
  source: SpanSource,
  confidence: number,
  action: SpanAction,
): Span | null {
  const index = text.indexOf(target)
  if (index === -1) return null
  const start = Array.from(text.slice(0, index)).length
  const end = start + Array.from(target).length
  return { start, end, label, source, confidence, action }
}

/**
 * Formats a replacement token according to the selected preset for offline demo fallback.
 */
function formatMockPlaceholder(
  label: string,
  value: string,
  index: number,
  preset: RedactPreset,
): string {
  if (preset === 'support_screen') {
    const digits = value.replace(/\D/g, '')
    if (label === 'AADHAAR' && digits.length >= 4) {
      return `XXXX XXXX ${digits.slice(-4)}`
    }
    if ((label === 'CARD' || label === 'ACCOUNT') && digits.length >= 4) {
      return `XXXX${digits.slice(-4)}`
    }
    return `[${label}]`
  }

  if (preset === 'log_file') {
    return `[${label}:demo]`
  }

  return `[${label}_${index}]`
}

/**
 * Builds a consistent offline mock response when the live API is unreachable.
 * Uses the exact shared/examples mock files for sample 0 (ai_prompt) and computes
 * offset-accurate demo spans for the other samples or custom text.
 */
function buildMockRedact(request: RedactRequest): RedactResponse {
  const samples = samplesMock as SampleItem[]
  const { text, mode, preset } = request

  if (text.trim() === samples[0].text.trim() && preset === 'ai_prompt') {
    if (mode === 'regex') {
      return redactFallbackMock as RedactResponse
    }
    return redactMock as RedactResponse
  }

  const candidateTargets: Array<{
    regex: RegExp
    label: string
    source: SpanSource
    confidence: number
    action: SpanAction
  }> = [
    {
      regex: /\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b/g,
      label: 'AADHAAR',
      source: 'rule',
      confidence: 0.99,
      action: 'masked',
    },
    {
      regex: /\b[A-Z]{5}\d{4}[A-Z]\b/g,
      label: 'PAN',
      source: 'rule',
      confidence: 0.99,
      action: 'masked',
    },
    {
      regex: /\b[a-zA-Z0-9._-]+@(?:okaxis|okicici|oksbi|okhdfcbank|ybl|upi|paytm)\b/g,
      label: 'UPI',
      source: 'rule',
      confidence: 0.98,
      action: 'masked',
    },
    {
      regex: /\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b/g,
      label: 'EMAIL',
      source: 'rule',
      confidence: 0.98,
      action: 'masked',
    },
    {
      regex: /(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}\b/g,
      label: 'PHONE',
      source: 'rule',
      confidence: 0.97,
      action: 'masked',
    },
    {
      regex: /\bOTP\s+(\d{4,8})\b/gi,
      label: 'OTP',
      source: 'rule',
      confidence: 0.96,
      action: 'masked',
    },
    {
      regex: /\b\d{11,16}\b/g,
      label: 'ACCOUNT',
      source: 'rule',
      confidence: 0.9,
      action: 'ask',
    },
  ]

  const foundSpans: Span[] = []

  // Recognise the synthetic order ID decoy in sample 4 ("order-vs-aadhaar").
  if (text.includes('483917250263')) {
    const decoySpan = findCodePointSpan(text, '483917250263', 'AADHAAR', 'rule', 0.94, 'kept')
    if (decoySpan) foundSpans.push(decoySpan)
  }

  for (const rule of candidateTargets) {
    const matches = text.matchAll(rule.regex)
    for (const match of matches) {
      const matchedText = rule.label === 'OTP' && match[1] ? match[1] : match[0]
      if (matchedText === '483917250263') continue
      const span = findCodePointSpan(
        text,
        matchedText,
        rule.label,
        rule.source,
        rule.confidence,
        rule.action,
      )
      if (!span) continue

      const overlaps = foundSpans.some(
        (existing) => !(span.end <= existing.start || span.start >= existing.end),
      )
      if (!overlaps) {
        foundSpans.push(span)
      }
    }
  }

  if (mode === 'finetuned') {
    const knownEntities: Array<{ text: string; label: string; confidence: number }> = [
      { text: 'Rahul Sharma', label: 'NAME', confidence: 0.93 },
      { text: 'रमेश कुमार', label: 'NAME', confidence: 0.91 },
      { text: 'Sunita Verma', label: 'NAME', confidence: 0.94 },
      {
        text: 'Flat 12B, Rose Apartments, Andheri East, Mumbai 400069',
        label: 'ADDRESS',
        confidence: 0.89,
      },
    ]

    for (const entity of knownEntities) {
      const span = findCodePointSpan(
        text,
        entity.text,
        entity.label,
        'model',
        entity.confidence,
        'masked',
      )
      if (!span) continue
      const overlaps = foundSpans.some(
        (existing) => !(span.end <= existing.start || span.start >= existing.end),
      )
      if (!overlaps) {
        foundSpans.push(span)
      }
    }
  }

  foundSpans.sort((a, b) => a.start - b.start)

  const chars = Array.from(text)
  const typeCounters: Record<string, number> = {}
  const valueToPlaceholder = new Map<string, string>()
  let maskedText = ''
  let cursor = 0

  for (const span of foundSpans) {
    if (span.start > cursor) {
      maskedText += chars.slice(cursor, span.start).join('')
    }

    const originalSlice = chars.slice(span.start, span.end).join('')
    if (span.action === 'kept') {
      maskedText += originalSlice
    } else {
      const cacheKey = `${span.label}:${originalSlice}`
      let replacement = valueToPlaceholder.get(cacheKey)
      if (!replacement) {
        typeCounters[span.label] = (typeCounters[span.label] ?? 0) + 1
        replacement = formatMockPlaceholder(
          span.label,
          originalSlice,
          typeCounters[span.label],
          preset,
        )
        valueToPlaceholder.set(cacheKey, replacement)
      }
      maskedText += replacement
    }

    cursor = span.end
  }

  if (cursor < chars.length) {
    maskedText += chars.slice(cursor).join('')
  }

  return {
    masked_text: maskedText,
    spans: foundSpans,
    vault_id: preset === 'ai_prompt' ? 'vault_demo_offline' : null,
    latency_ms: mode === 'finetuned' ? 380 : 8,
    fallback_used: false,
  }
}

/**
 * Redacts PII in the provided text via POST /api/redact, falling back to mock JSON if unreachable.
 */
export async function redactText(request: RedactRequest): Promise<ApiResult<RedactResponse>> {
  try {
    const data = await fetchJsonWithTimeout<RedactResponse>(
      '/api/redact',
      {
        method: 'POST',
        body: JSON.stringify(request),
      },
      12000,
    )
    return { data, isMock: false }
  } catch (err) {
    if (err instanceof ApiRequestError) {
      throw err
    }
    return { data: buildMockRedact(request), isMock: true }
  }
}

/** Redacts one file chunk without the browser-only mock fallback. */
export async function redactFileChunk(
  text: string,
  mode: RedactMode,
  signal?: AbortSignal,
): Promise<RedactResponse> {
  return fetchJsonWithTimeout<RedactResponse>(
    '/api/redact',
    {
      method: 'POST',
      body: JSON.stringify({ text, mode, preset: 'log_file' } satisfies RedactRequest),
    },
    12000,
    signal,
  )
}

/**
 * Restores placeholders via POST /api/restore, falling back to mock JSON if unreachable.
 */
export async function restoreText(request: RestoreRequest): Promise<ApiResult<RestoreResponse>> {
  try {
    const data = await fetchJsonWithTimeout<RestoreResponse>(
      '/api/restore',
      {
        method: 'POST',
        body: JSON.stringify(request),
      },
      8000,
    )
    return { data, isMock: false }
  } catch (err) {
    if (err instanceof ApiRequestError) {
      throw err
    }
    return { data: restoreMock as RestoreResponse, isMock: true }
  }
}

// ---- Compare and metrics (shared/contract.md, real data since 12 Dec) ----

export const COMPARE_SYSTEMS = [
  'finetuned',
  'regex',
  'privacy_filter',
  'presidio',
  'indic_pii',
  'base_qwen',
] as const
export type CompareSystem = (typeof COMPARE_SYSTEMS)[number]

export const SYSTEM_NAMES: Record<string, string> = {
  finetuned: 'obscura-india (rules + model)',
  regex: 'obscura-india, rules only',
  privacy_filter: 'OpenAI privacy filter',
  presidio: 'Microsoft Presidio',
  indic_pii: 'indic-pii',
  base_qwen: 'Qwen3.5-2B before fine-tuning',
}

export interface CompareResult {
  masked_text: string
  spans: Span[]
  latency_ms: number
}

export interface CompareResponse {
  sample_id: string | null
  /** null means "not run for this input". */
  results: Record<CompareSystem, CompareResult | null>
}

/** POST /api/compare for a built-in sample. No mock: the caller shows a message on failure. */
export async function compareSample(sampleId: string): Promise<CompareResponse> {
  return fetchJsonWithTimeout<CompareResponse>(
    '/api/compare',
    { method: 'POST', body: JSON.stringify({ sample_id: sampleId }) },
    20000,
  )
}

export interface MetricsOverall {
  leak_rate_all_labels: number | null
  over_redaction: number | null
  fidelity: number | null
  latency_p50_ms: number | null
}

export interface MetricsSystem {
  status: string
  is_placeholder: boolean
  note?: string
  overall: MetricsOverall | null
}

export interface MetricsResponse {
  is_placeholder: boolean
  rows: number
  entities: number
  decoys: number
  generated_at?: string
  systems: Record<string, MetricsSystem>
  extra_systems?: Record<string, MetricsSystem>
}

/** GET /api/metrics: data/results.json exactly as ml/eval.py wrote it. */
export async function getMetrics(): Promise<MetricsResponse> {
  return fetchJsonWithTimeout<MetricsResponse>('/api/metrics', { method: 'GET' }, 10000)
}

/** "842 ms" below a second, "2.9 s" above. */
export function formatLatency(ms: number): string {
  if (ms < 1) return '<1 ms'
  if (ms < 1000) return `${Math.round(ms)} ms`
  return `${(ms / 1000).toFixed(1)} s`
}
