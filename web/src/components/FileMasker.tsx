import { useEffect, useRef, useState, type ChangeEvent } from 'react'
import { Loader2 } from 'lucide-react'

import {
  ApiRequestError,
  ApiUnavailableError,
  getHealth,
  redactFileChunk,
  type RedactMode,
  type RedactResponse,
  type Span,
} from '@/api'

const FILE_LIMITS = {
  regex: { bytes: 200 * 1024, chunkChars: 3999 },
  finetuned: { bytes: 10 * 1024, chunkChars: 399 },
} as const
const MODEL_POLL_MS = 4000
const MODEL_WAIT_MS = 3 * 60 * 1000
const REQUEST_GAP_MS = 2500
const MAX_FALLBACK_RETRIES = 2
// A restarting or overloaded gateway answers 502/503/504, so the same chunk is asked again.
const RETRYABLE_STATUSES = new Set([502, 503, 504])
const MAX_UNAVAILABLE_RETRIES = 3
const UNAVAILABLE_RETRY_MS = 5000

function splitLongLine(line: string, maxChunkChars: number): string[] {
  let content = line
  let lineEnding = ''
  if (content.endsWith('\r\n')) {
    content = content.slice(0, -2)
    lineEnding = '\r\n'
  } else if (content.endsWith('\n') || content.endsWith('\r')) {
    lineEnding = content.slice(-1)
    content = content.slice(0, -1)
  }

  const characters = Array.from(content)
  const parts: string[] = []
  while (characters.length > maxChunkChars) {
    let splitAt = -1
    for (let index = maxChunkChars - 1; index >= 0; index -= 1) {
      if (/\s/u.test(characters[index])) {
        splitAt = index + 1
        break
      }
    }
    if (splitAt < 0) throw new Error('A line is too long to split at whitespace.')
    parts.push(characters.splice(0, splitAt).join(''))
  }
  if (characters.length) parts.push(characters.join(''))
  if (lineEnding) {
    if (
      parts.length &&
      Array.from(parts[parts.length - 1]).length + lineEnding.length <= maxChunkChars
    ) {
      parts[parts.length - 1] += lineEnding
    } else {
      parts.push(lineEnding)
    }
  }
  return parts
}

function splitIntoChunks(text: string, maxChunkChars: number): string[] {
  if (!text.length) return ['']
  const lines = text.match(/[^\r\n]*(?:\r\n|\n|\r|$)/g)?.filter(Boolean) ?? []
  const chunks: string[] = []
  let chunk = ''
  let chunkLength = 0

  for (const line of lines) {
    for (const part of splitLongLine(line, maxChunkChars)) {
      const partLength = Array.from(part).length
      if (chunkLength + partLength > maxChunkChars) {
        if (chunk) chunks.push(chunk)
        chunk = ''
        chunkLength = 0
      }
      chunk += part
      chunkLength += partLength
    }
  }

  if (chunk) chunks.push(chunk)
  return chunks
}

function fileNameForDownload(fileName: string): string {
  return fileName.replace(/\.(?:txt|log)$/i, '') + '-masked.txt'
}

function fileLimitMessage(mode: RedactMode): string {
  return mode === 'regex' ? 'Files must be 200 KB or smaller.' : 'Files must be 10 KB or smaller.'
}

function wait(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    let timer: number | undefined
    const cleanup = () => {
      if (timer !== undefined) window.clearTimeout(timer)
      signal.removeEventListener('abort', handleAbort)
    }
    const handleAbort = () => {
      cleanup()
      reject(new DOMException('Masking cancelled.', 'AbortError'))
    }

    if (signal.aborted) {
      handleAbort()
      return
    }
    signal.addEventListener('abort', handleAbort, { once: true })
    timer = window.setTimeout(() => {
      cleanup()
      resolve()
    }, ms)
  })
}

async function waitForModelReady(signal: AbortSignal): Promise<void> {
  const deadline = performance.now() + MODEL_WAIT_MS
  while (performance.now() < deadline) {
    if (signal.aborted) throw new DOMException('Masking cancelled.', 'AbortError')
    const health = await getHealth(false, signal)
    if (signal.aborted) throw new DOMException('Masking cancelled.', 'AbortError')
    if (performance.now() >= deadline) break
    if (health.model_status === 'ready') return
    const remaining = deadline - performance.now()
    if (remaining <= 0) {
      break
    }
    await wait(Math.min(MODEL_POLL_MS, remaining), signal)
  }
  throw new Error('The AI model did not become ready within 3 minutes.')
}

/** One chunk, retrying the 502/503/504 answers of a gateway that is not up yet. */
async function redactChunkWithRetry(
  chunk: string,
  mode: RedactMode,
  signal: AbortSignal,
  onRequestStart: () => void,
): Promise<RedactResponse> {
  for (let retry = 0; ; retry += 1) {
    try {
      onRequestStart()
      return await redactFileChunk(chunk, mode, signal)
    } catch (err) {
      const retryable = err instanceof ApiUnavailableError && RETRYABLE_STATUSES.has(err.status)
      if (!retryable || retry >= MAX_UNAVAILABLE_RETRIES) throw err
      // wait() rejects with AbortError the moment Cancel is pressed.
      await wait(UNAVAILABLE_RETRY_MS, signal)
    }
  }
}

function countSpansByAction(spans: Span[], kept: boolean): Array<[string, number]> {
  const counts = new Map<string, number>()
  for (const span of spans) {
    if ((span.action === 'kept') !== kept) continue
    counts.set(span.label, (counts.get(span.label) ?? 0) + 1)
  }
  return Array.from(counts.entries()).sort(([a], [b]) => a.localeCompare(b))
}

export function FileMasker() {
  const [file, setFile] = useState<File | null>(null)
  const [mode, setMode] = useState<RedactMode>('finetuned')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [maskedText, setMaskedText] = useState<string | null>(null)
  const [counts, setCounts] = useState<{ hidden: Array<[string, number]>; kept: Array<[string, number]> } | null>(null)
  const [phase, setPhase] = useState<string | null>(null)
  const [progress, setProgress] = useState<{ completed: number; total: number } | null>(null)
  const abortController = useRef<AbortController | null>(null)

  useEffect(() => () => abortController.current?.abort(), [])

  function resetResult() {
    setMaskedText(null)
    setCounts(null)
    setError(null)
    setPhase(null)
    setProgress(null)
  }

  function chooseFile(event: ChangeEvent<HTMLInputElement>) {
    const selected = event.target.files?.[0] ?? null
    setFile(selected)
    resetResult()
    if (!selected) return

    if (!/\.(txt|log)$/i.test(selected.name)) {
      setFile(null)
      setError('Choose a .txt or .log file.')
    } else if (selected.size > FILE_LIMITS[mode].bytes) {
      setFile(null)
      setError(fileLimitMessage(mode))
    }
  }

  function changeMode(event: ChangeEvent<HTMLSelectElement>) {
    const nextMode: RedactMode = event.target.value === 'regex' ? 'regex' : 'finetuned'
    setMode(nextMode)
    resetResult()
    if (file && file.size > FILE_LIMITS[nextMode].bytes) {
      setError(fileLimitMessage(nextMode))
    }
  }

  async function maskFile() {
    if (!file) return
    if (file.size > FILE_LIMITS[mode].bytes) {
      setError(fileLimitMessage(mode))
      return
    }
    const activeMode = mode
    const controller = new AbortController()
    abortController.current = controller
    setBusy(true)
    resetResult()
    setPhase('Preparing file…')

    try {
      const text = await file.text()
      const chunks = splitIntoChunks(text, FILE_LIMITS[activeMode].chunkChars)
      if (activeMode === 'finetuned') {
        setPhase('Waiting for the AI model to be ready…')
        await waitForModelReady(controller.signal)
      }
      setPhase(null)

      const maskedChunks: string[] = []
      const spans: Span[] = []
      let lastRequestStarted: number | null = null
      setProgress({ completed: 0, total: chunks.length })
      for (const [index, chunk] of chunks.entries()) {
        let chunkResponse: Awaited<ReturnType<typeof redactFileChunk>> | null = null
        for (let attempt = 0; attempt <= MAX_FALLBACK_RETRIES; attempt += 1) {
          const delay = activeMode !== 'finetuned' || lastRequestStarted === null
            ? 0
            : Math.max(0, REQUEST_GAP_MS - (performance.now() - lastRequestStarted))
          if (delay > 0) await wait(delay, controller.signal)
          if (controller.signal.aborted) {
            throw new DOMException('Masking cancelled.', 'AbortError')
          }
          const response = await redactChunkWithRetry(
            chunk,
            activeMode,
            controller.signal,
            () => {
              lastRequestStarted = performance.now()
            },
          )
          if (activeMode === 'finetuned' && response.fallback_used) {
            if (attempt === MAX_FALLBACK_RETRIES) {
              throw new Error('The AI model kept returning rules-only results. No file was downloaded.')
            }
            continue
          }
          if (typeof response.masked_text !== 'string' || !Array.isArray(response.spans)) {
            throw new Error('The server returned an invalid response.')
          }
          chunkResponse = response
          break
        }
        if (!chunkResponse) throw new Error('Could not get an AI result for this chunk.')
        maskedChunks.push(chunkResponse.masked_text)
        spans.push(...chunkResponse.spans)
        setProgress({ completed: index + 1, total: chunks.length })
      }
      if (controller.signal.aborted) {
        throw new DOMException('Masking cancelled.', 'AbortError')
      }
      setMaskedText(maskedChunks.join(''))
      setCounts({
        hidden: countSpansByAction(spans, false),
        kept: countSpansByAction(spans, true),
      })
    } catch (err) {
      setMaskedText(null)
      setCounts(null)
      setError(controller.signal.aborted
        ? 'Masking cancelled.'
        : err instanceof ApiRequestError
          ? `Could not mask the file: ${err.message}`
          : err instanceof Error
            ? err.message
            : 'Could not mask the file. Please try again.')
    } finally {
      if (abortController.current === controller) abortController.current = null
      setBusy(false)
      setPhase(null)
    }
  }

  function download() {
    if (maskedText === null || !file) return
    const url = URL.createObjectURL(new Blob([maskedText], { type: 'text/plain;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url
    link.download = fileNameForDownload(file.name)
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  return (
    <section className="panel mt-6" aria-labelledby="file-mask-title">
      <div className="panel-bar">
        <div>
          <h2 id="file-mask-title" className="text-[clamp(1.7rem,3vw,2.4rem)]">
            Mask a file
          </h2>
          <p className="mt-1 text-[15px] text-ink-2">
            {mode === 'regex'
              ? 'Names and addresses are not covered.'
              : 'AI can still miss items, so check the result.'}{' '}
            File text is sent to our server. Use sample data only.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <label htmlFor="file-mode" className="text-[15px] font-semibold text-ink-2">
            Mode
          </label>
          <select id="file-mode" className="select" value={mode} onChange={changeMode} disabled={busy}>
            <option value="regex">Rules only</option>
            <option value="finetuned">Rules + AI model</option>
          </select>
        </div>
      </div>
      <div className="fold-body">
        <label htmlFor="mask-file" className="text-[15px] font-semibold text-ink-2">
          Choose a .txt or .log file (up to {mode === 'regex' ? '200 KB' : '10 KB'})
        </label>
        <input
          id="mask-file"
          className="block w-full text-[15px] text-ink file:mr-3 file:min-h-11 file:rounded file:border-0 file:bg-tint file:px-4 file:font-semibold file:text-ink"
          type="file"
          accept=".txt,.log,text/plain"
          onChange={chooseFile}
          disabled={busy}
        />
        {file && <p className="text-[15px] text-ink-2">{file.name}</p>}
        {error && <p role="alert" className="text-[15px] font-medium text-alert">{error}</p>}
        {busy && (
          <div className="grid gap-1">
            <label htmlFor="mask-progress" className="text-[15px] text-ink-2">
              {progress
                ? `Masking chunk ${progress.completed} of ${progress.total}`
                : phase}
            </label>
            <progress
              id="mask-progress"
              className="h-2 w-full accent-[var(--accent)]"
              value={progress?.completed}
              max={progress?.total}
            />
          </div>
        )}
        <div className="flex flex-wrap items-center gap-4">
          <button
            type="button"
            className="btn-field"
            onClick={() => void maskFile()}
            disabled={!file || busy || file.size > FILE_LIMITS[mode].bytes}
          >
            {busy && <Loader2 className="size-4 animate-spin" aria-hidden="true" />}
            {busy ? 'Masking file' : 'Mask file'}
          </button>
          {busy && (
            <button type="button" className="btn-quiet" onClick={() => abortController.current?.abort()}>
              Cancel
            </button>
          )}
          {maskedText !== null && (
            <button type="button" className="btn-quiet" onClick={download}>
              Download masked file
            </button>
          )}
        </div>
        {counts && (
          <div className="grid gap-4 sm:grid-cols-2" aria-label="File masking counts">
            <div>
              <h3 className="text-[17px]">Hidden by type</h3>
              {counts.hidden.length ? (
                <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[15px] text-ink-2">
                  {counts.hidden.map(([label, count]) => <li key={label}>{label}: {count}</li>)}
                </ul>
              ) : <p className="mt-2 text-[15px] text-ink-2">None</p>}
            </div>
            <div>
              <h3 className="text-[17px]">Kept by type</h3>
              {counts.kept.length ? (
                <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[15px] text-ink-2">
                  {counts.kept.map(([label, count]) => <li key={label}>{label}: {count}</li>)}
                </ul>
              ) : <p className="mt-2 text-[15px] text-ink-2">None</p>}
            </div>
          </div>
        )}
      </div>
    </section>
  )
}
