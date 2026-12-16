import { useEffect, useRef, useState, type CSSProperties } from 'react'
import { Check, Copy, Loader2 } from 'lucide-react'

import {
  ApiRequestError,
  formatLatency,
  getHealth,
  redactText,
  restoreText,
  type ModelStatus,
  type RedactRequest,
  type RedactResponse,
  type ReplyCheck,
  type SampleItem,
  type Span,
} from '@/api'
import { HINGLISH_SAMPLE_TEXT, SAMPLE_COPY } from '@/components/landing/sampleText'
import { engineSupported, loadEngine, redactLocally, restoreLocally } from '@/engine/engineClient'
import samplesJson from '@/mock/samples.json'

// The five demo texts. This file is identical to shared/examples/samples.json, which
// GET /api/samples serves, so listing them costs no request.
const SAMPLES = samplesJson as SampleItem[]

const MAX_CHARS = 4000
// While the AI model wakes up (about 25 s), ask /api/health this often, for at most this long.
const MODEL_POLL_MS = 4000
const MODEL_WAIT_MAX_MS = 180_000
// While a judge is using the page, ask the server every 90 s to keep the GPU model up (it
// sleeps 5 min after the last request). Stop when the tab is hidden or nobody has touched the
// page for 2 min, so a forgotten open tab cannot keep the GPU billing.
const KEEP_AWAKE_EVERY_MS = 90_000
const KEEP_AWAKE_IDLE_MS = 2 * 60_000

// A covered value in the text that leaves: [AADHAAR_1] is a locker number (type + number,
// restorable). The other forms belong to the API's other presets and are drawn the same way.
const COVER_PATTERN = /(\[[A-Z][A-Z0-9_]*(?:_\d+|:[a-zA-Z0-9_-]+)?\]|X{2,}(?:[ -]?X+)*[ -]?\d{4})/g
const TOKEN_PARTS = /^\[([A-Z][A-Z0-9_]*?)((?:_\d+|:[a-zA-Z0-9_-]+)?)\]$/
// A label can hold underscores (VOTER_ID, API_KEY), so [API_KEY_1] must match too.
const PLACEHOLDER = /\[[A-Z]+(?:_[A-Z]+)*_\d+\]/g

function countChars(value: string): number {
  // The API counts Python characters (code points), so Devanagari is not over-counted.
  return Array.from(value).length
}

function countSpansByLabel(spans: Span[], isKept: boolean): Array<[string, number]> {
  const counts = new Map<string, number>()
  for (const span of spans) {
    if ((span.action === 'kept') !== isKept) continue
    counts.set(span.label, (counts.get(span.label) ?? 0) + 1)
  }
  return Array.from(counts.entries()).sort(([a], [b]) => a.localeCompare(b))
}

/** True when the text is one of the built-in samples, which the browser can mask on its own. */
function isSampleText(value: string): boolean {
  return SAMPLES.some((sample) => sample.text === value)
}

/** The text that leaves, with every covered value drawn as a teal locker plate. */
function Plates({ text }: { text: string }) {
  // split() with one capture group puts every covered value at an odd index: 1, 3, 5...
  const parts = text.split(COVER_PATTERN)
  return (
    <p className="copy-text">
      {parts.map((part, idx) => {
        if (idx % 2 === 0) return part ? <span key={idx}>{part}</span> : null
        // Each plate turns over a little after the one before it (--i sets the delay).
        const style = { '--i': (idx - 1) / 2 } as CSSProperties
        const token = TOKEN_PARTS.exec(part)
        if (!token) {
          return (
            <span key={idx} className="plate plate-in" style={style}>
              {part}
            </span>
          )
        }
        const [, label, suffix] = token
        return (
          <span key={idx} className="plate plate-in" style={style}>
            {label}
            {suffix && <span className="plate-index">{suffix}</span>}
          </span>
        )
      })}
    </p>
  )
}

/**
 * Step two: paste what the AI answered (it reuses the locker numbers) and get the real values
 * back from the vault. Real values appear only here, in the output the user asked for
 * (AGENTS.md section 7).
 */
/** Plain sentences about what the AI's reply did with the locker numbers (never a value). */
function replyNotes(check: ReplyCheck): string[] {
  const notes: string[] = []
  if (check.placeholders_total > 0) {
    notes.push(`The reply used ${check.placeholders_used} of ${check.placeholders_total} locker numbers.`)
  }
  if (check.unused.length > 0) notes.push(`Not mentioned: ${check.unused.join(', ')}.`)
  if (check.unknown.length > 0) notes.push(`Locker numbers we never gave: ${check.unknown.join(', ')}.`)
  if (check.new_values.length > 0) {
    const labels = Array.from(new Set(check.new_values.map((v) => v.label.toLowerCase())))
    const n = check.new_values.length
    notes.push(
      `${n} new ${n === 1 ? 'value that looks' : 'values that look'} like personal data (${labels.join(', ')}) appeared in the reply. Check it before you use it.`,
    )
  }
  return notes
}

function Putback({ vaultId, maskedText, local }: { vaultId: string; maskedText: string; local?: boolean }) {
  // A plausible AI reply that reuses the locker numbers, so the demo works with one click.
  const numbers = Array.from(new Set(maskedText.match(PLACEHOLDER) ?? []))
  const example = numbers.length ? `Noted ${numbers.join(', ')}. We will follow up.` : maskedText
  const [reply, setReply] = useState(example)
  const [restored, setRestored] = useState<string | null>(null)
  const [check, setCheck] = useState<ReplyCheck | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function handleRestore() {
    setBusy(true)
    setError(null)
    try {
      if (local) {
        // The vault lives in this page's engine, so the values never leave the device.
        const data = await restoreLocally(reply, vaultId)
        if (data === null) {
          setRestored(null)
          setCheck(null)
          setError('These values expired after 30 minutes. Cover the text again.')
          return
        }
        setRestored(data.restored_text)
        setCheck(data.reply_check ?? null)
        return
      }
      const res = await restoreText({ text: reply, vault_id: vaultId })
      if (res.isMock) {
        setRestored(null)
        setError('The server cannot be reached right now.')
        return
      }
      setRestored(res.data.restored_text)
      setCheck(res.data.reply_check ?? null)
    } catch (err) {
      setRestored(null)
      setCheck(null)
      setError(
        err instanceof ApiRequestError && err.code === 'vault_not_found'
          ? 'These values expired after 30 minutes. Cover the text again.'
          : 'Could not put the values back right now. Please try again.',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <details className="fold">
      <summary>Put the real values back</summary>
      <div className="fold-body">
        <label htmlFor="ai-reply" className="text-[15px] font-semibold text-ink-2">
          The AI&apos;s reply, with its locker numbers
        </label>
        <textarea id="ai-reply" className="reply-box" rows={2} value={reply} onChange={(e) => setReply(e.target.value)} />
        <div>
          <button type="button" className="btn-field" onClick={() => void handleRestore()} disabled={busy || !reply.trim()}>
            {busy && <Loader2 className="size-4 animate-spin" aria-hidden="true" />}
            Put the values back
          </button>
        </div>
        {error && (
          <p role="alert" className="text-[15px] font-medium text-alert">
            {error}
          </p>
        )}
        {restored !== null && (
          <p className="restored" aria-label="The reply with the real values">
            {restored}
          </p>
        )}
        {restored !== null && check && replyNotes(check).length > 0 && (
          <p role="status" className="note">
            {replyNotes(check).join(' ')}
          </p>
        )}
      </div>
    </details>
  )
}

interface Result {
  data: RedactResponse
  isMock: boolean
  /** Changes on every result, so the plates turn over again. */
  run: number
  /** Covered on this device by the in-browser engine: nothing was sent anywhere. */
  local?: boolean
}

/** The demo: pick or paste a text, cover it, copy what the AI should get, put the values back. */
export function Locker() {
  const [text, setText] = useState(HINGLISH_SAMPLE_TEXT)
  const [modelStatus, setModelStatus] = useState<ModelStatus | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<Result | null>(null)
  // Set when the copy came back rules-only because the model was asleep: it is re-run by
  // itself once /api/health reports the model ready.
  const [pendingRerun, setPendingRerun] = useState<RedactRequest | null>(null)
  const [waitFailed, setWaitFailed] = useState(false)
  const [copied, setCopied] = useState(false)
  const wakeRef = useRef<Promise<void> | null>(null)
  const [engaged, setEngaged] = useState(false)
  // The in-browser engine: off, loading (first use), ready, or failed.
  const [local, setLocal] = useState<'off' | 'loading' | 'ready' | 'failed'>('off')
  const lastActive = useRef(0)
  const copyTimer = useRef<number | null>(null)
  const runs = useRef(0)
  // The text on screen now, so a slow answer for an older text can be dropped.
  const textRef = useRef(text)

  useEffect(
    () => () => {
      if (copyTimer.current !== null) window.clearTimeout(copyTimer.current)
    },
    [],
  )

  // Keep the model up only while the page is open, visible and in use (see the constants above).
  useEffect(() => {
    if (!engaged) return
    const touch = () => {
      lastActive.current = Date.now()
    }
    touch()
    const events = ['pointerdown', 'pointermove', 'keydown', 'scroll', 'touchstart'] as const
    events.forEach((name) => window.addEventListener(name, touch, { passive: true }))
    const timer = window.setInterval(() => {
      const visible = document.visibilityState === 'visible'
      if (visible && Date.now() - lastActive.current < KEEP_AWAKE_IDLE_MS) {
        getHealth(true).catch(() => undefined)
      }
    }, KEEP_AWAKE_EVERY_MS)
    return () => {
      events.forEach((name) => window.removeEventListener(name, touch))
      window.clearInterval(timer)
    }
  }, [engaged])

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
        if (!active || textRef.current !== request.text) return
        const status = health.model_status ?? 'off'
        setModelStatus(status)
        if (status === 'off') {
          setPendingRerun(null)
          setWaitFailed(true)
          return
        }
        if (status === 'ready') {
          const response = await redactText(request)
          if (!active || textRef.current !== request.text) return
          if (response.isMock && !isSampleText(request.text)) {
            // Do not display a browser-generated mock for custom text.
            setPendingRerun(null)
            setWaitFailed(false)
            setResult(null)
            setError('The server cannot be reached right now, so this text was not covered. Try again in a minute.')
            return
          }
          runs.current += 1
          setResult({ data: response.data, isMock: response.isMock, run: runs.current })
          setPendingRerun(null)
          if (response.data.fallback_used) setWaitFailed(true)
          return
        }
      } catch (err) {
        if (!active || textRef.current !== request.text) return
        if (!isSampleText(request.text)) {
          setPendingRerun(null)
          setWaitFailed(false)
          setResult(null)
          setError(
            err instanceof ApiRequestError
              ? err.message
              : 'The server cannot be reached right now, so this text was not covered. Try again in a minute.',
          )
          return
        }
        // Keep waiting for built-in samples, which may use the browser-only mock.
      }
      if (Date.now() - started > MODEL_WAIT_MAX_MS) {
        setPendingRerun(null)
        setWaitFailed(true)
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

  // The GPU model sleeps when nobody uses it, and every /api/health call wakes it (and bills
  // for it). It is woken by the first real interaction (a click, key press, touch, scroll or
  // mouse move), so a crawler or a link preview that only loads the page never starts the GPU.
  // The model is ready about 25 s later, usually by the time a judge presses Cover it. The
  // keep-alive above then holds it up while the tab is in use, and it sleeps about 5 minutes
  // after the tab closes.
  function wakeEarly() {
    if (wakeRef.current) return
    setEngaged(true)
    wakeRef.current = getHealth()
      .then((health) => setModelStatus(health.model_status ?? null))
      .catch(() => {
        wakeRef.current = null
      })
  }

  useEffect(() => {
    const events = ['pointerdown', 'pointermove', 'keydown', 'scroll', 'touchstart'] as const
    const first = () => {
      events.forEach((name) => window.removeEventListener(name, first))
      wakeEarly()
    }
    events.forEach((name) => window.addEventListener(name, first, { passive: true }))
    return () => events.forEach((name) => window.removeEventListener(name, first))
    // Once, when the page opens: wakeEarly() only asks the first time it is called.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // A new text (typed, picked or cleared) drops the old copy, so the two sides never disagree.
  function changeText(next: string) {
    textRef.current = next
    setText(next)
    setResult(null)
    setPendingRerun(null)
    setWaitFailed(false)
    setError(null)
    setCopied(false)
  }

  function toggleLocal(on: boolean) {
    if (!on) {
      setLocal('off')
      return
    }
    setLocal('loading')
    setEngaged(false) // stop keeping the GPU model awake: nothing will be sent to the server
    loadEngine().then(
      () => setLocal('ready'),
      () => setLocal('failed'),
    )
  }

  function pickSample(id: string) {
    const sample = SAMPLES.find((s) => s.id === id)
    if (sample) changeText(sample.text)
  }

  async function handleCover() {
    if (!text.trim()) {
      setError('Paste a text or pick a sample first.')
      return
    }
    if (countChars(text) > MAX_CHARS) {
      setError(`Keep the text under ${MAX_CHARS.toLocaleString()} characters.`)
      return
    }
    setBusy(true)
    setError(null)
    setPendingRerun(null)
    setWaitFailed(false)
    setCopied(false)
    if (local === 'loading' || local === 'ready') {
      try {
        // Waits for the engine if it is still loading; no request leaves the page.
        const data = await redactLocally(text)
        runs.current += 1
        setResult({ data, isMock: false, run: runs.current, local: true })
        setLocal('ready')
      } catch {
        setLocal('failed')
        setError('The in-browser engine could not run. Switch it off to use the server.')
      } finally {
        setBusy(false)
      }
      return
    }
    setEngaged(true)
    const request: RedactRequest = { text, mode: 'finetuned', preset: 'ai_prompt' }
    try {
      // Ask the server to start waking the model first (that call never blocks), so a sleeping
      // model makes the copy below come back at once with the rules' part, not after 8 s.
      try {
        const health = await getHealth()
        if (textRef.current !== request.text) return
        setModelStatus(health.model_status ?? null)
      } catch {
        // The copy below still works with the rules alone.
      }
      // A new text while this ran makes the answer stale: drop it.
      if (textRef.current !== request.text) return
      const response = await redactText(request)
      if (textRef.current !== request.text) return
      if (response.isMock && !isSampleText(request.text)) {
        // Only the built-in samples can be covered in the browser; say so instead of showing one.
        setResult(null)
        setError('The server cannot be reached right now, so this text was not covered. Try again in a minute.')
        return
      }
      runs.current += 1
      setResult({ data: response.data, isMock: response.isMock, run: runs.current })
      if (response.data.fallback_used && !response.isMock) setPendingRerun(request)
    } catch (err) {
      if (textRef.current !== request.text) return
      setError(
        err instanceof ApiRequestError ? err.message : 'Could not cover the text right now. Please try again.',
      )
    } finally {
      setBusy(false)
    }
  }

  async function handleCopy() {
    if (!result) return
    const value = result.data.masked_text
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(value)
      } else {
        const helper = document.createElement('textarea')
        helper.value = value
        helper.setAttribute('readonly', '')
        helper.style.position = 'fixed'
        helper.style.opacity = '0'
        document.body.appendChild(helper)
        helper.select()
        document.execCommand('copy')
        document.body.removeChild(helper)
      }
      setCopied(true)
      if (copyTimer.current !== null) window.clearTimeout(copyTimer.current)
      copyTimer.current = window.setTimeout(() => setCopied(false), 2000)
    } catch {
      setError('Could not copy automatically. Select the text and copy it.')
    }
  }

  const chars = countChars(text)
  const overLimit = chars > MAX_CHARS
  const sampleId = SAMPLES.find((s) => s.text === text)?.id ?? ''
  // Before the first run, the opening ticket shows the copy the engine makes of it (stored),
  // so the page explains itself without waking anything.
  const showExample = !result && text === HINGLISH_SAMPLE_TEXT
  const spans = result?.data.spans ?? []
  const kept = spans.filter((s) => s.action === 'kept').length
  const covered = spans.length - kept
  const hiddenByType = countSpansByLabel(spans, false)
  const keptByType = countSpansByLabel(spans, true)

  return (
    <div className="panel" onPointerEnter={wakeEarly} onFocus={wakeEarly}>
      <div className="panel-bar">
        <label htmlFor="sample" className="text-[15px] font-semibold text-ink-2">
          Sample
        </label>
        <select id="sample" className="select" value={sampleId} onChange={(e) => pickSample(e.target.value)}>
          {sampleId === '' && (
            <option value="" disabled>
              Your own text
            </option>
          )}
          {SAMPLES.map((s) => (
            <option key={s.id} value={s.id}>
              {s.title}
            </option>
          ))}
        </select>
      </div>

      <div className="panes">
        <div className="pane">
          <label htmlFor="original" className="pane-head">
            Your text
          </label>
          <textarea
            id="original"
            className="original"
            rows={6}
            value={text}
            onChange={(e) => changeText(e.target.value)}
            aria-invalid={overLimit || undefined}
            placeholder="Paste a support ticket, an SMS or a chat message."
          />
          {error && (
            <p role="alert" className="px-[18px] pb-3 text-[15px] font-medium text-alert">
              {error}
            </p>
          )}
          {local !== 'off' && (
            <p role="status" className="px-[18px] pb-3 text-[15px] text-ink-2">
              {local === 'loading' && 'Loading the engine into this page, about 14 MB, once. After that it works offline.'}
              {local === 'ready' && 'Runs on this device: rules only, so no names or addresses. Nothing you type is sent anywhere.'}
              {local === 'failed' && 'The in-browser engine could not load. Switch it off to use the server.'}
            </p>
          )}
          <div className="pane-foot">
            <span className={overLimit ? 'num font-semibold text-alert' : 'num'}>
              {chars.toLocaleString()} / {MAX_CHARS.toLocaleString()}
            </span>
            <span className="flex flex-wrap items-center justify-end gap-x-3 gap-y-2">
              {engineSupported() && (
                <label className="inline-flex cursor-pointer items-center gap-2 text-[15px] text-ink-2">
                  <input
                    type="checkbox"
                    className="size-4 cursor-pointer accent-[var(--accent-deep)]"
                    checked={local === 'loading' || local === 'ready'}
                    onChange={(e) => toggleLocal(e.target.checked)}
                  />
                  Run in this browser
                </label>
              )}
              {text && (
                <button type="button" className="btn-quiet" onClick={() => changeText('')}>
                  Clear
                </button>
              )}
              <button type="button" className="btn-accent" onClick={() => void handleCover()} disabled={busy}>
                {busy && <Loader2 className="size-4 animate-spin" aria-hidden="true" />}
                {busy ? 'Covering' : 'Cover it'}
              </button>
            </span>
          </div>
        </div>

        <section className="pane" aria-labelledby="ai-gets">
          <p id="ai-gets" className="pane-head">
            What the AI gets
          </p>
          <div className="pane-body" aria-live="polite">
            {result ? (
              <Plates key={result.run} text={result.data.masked_text} />
            ) : showExample ? (
              <Plates text={SAMPLE_COPY} />
            ) : (
              <p className="text-ink-2">Press Cover it.</p>
            )}

            {pendingRerun && (
              <div role="status" className="note">
                <p className="flex items-start gap-2">
                  <Loader2 className="mt-1 size-4 shrink-0 animate-spin text-ink" aria-hidden="true" />
                  <span>Waking the AI model, about 25 s. Names and addresses appear when it is ready.</span>
                </p>
                <div className="wait-track" aria-hidden="true">
                  <div className="wait-fill" />
                </div>
              </div>
            )}
            {!pendingRerun && waitFailed && (
              <p className="note">
                {modelStatus === 'off'
                  ? 'No AI model on this server: rules only.'
                  : 'The AI model did not wake in time: rules only. Try again in a minute.'}
              </p>
            )}
            {result?.isMock && <p className="note">The server cannot be reached, so this copy was made in your browser. It finds IDs, but only the sample texts get names and addresses covered.</p>}
          </div>
          <div className="pane-foot">
            {result ? (
              <>
                <span className="num">
                  {covered} covered
                  {kept > 0 && ` · ${kept} left alone`}
                  {' · '}
                  {result.local
                    ? `${formatLatency(result.data.latency_ms)} on this device · rules only`
                    : result.isMock
                      ? 'made in your browser'
                      : formatLatency(result.data.latency_ms)}
                  {!result.local && result.data.fallback_used && ' · rules only'}
                </span>
                <button type="button" className="btn-quiet" onClick={() => void handleCopy()}>
                  {copied ? <Check className="size-4" aria-hidden="true" /> : <Copy className="size-4" aria-hidden="true" />}
                  {copied ? 'Copied' : 'Copy'}
                </button>
              </>
            ) : (
              <span>{showExample ? 'Stored example. Press Cover it to run it live.' : ''}</span>
            )}
          </div>
        </section>
      </div>

      {result && (
        <section className="fold-body border-t border-rule" aria-label="Counts by type">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <h3 className="text-[17px]">Hidden by type</h3>
              {hiddenByType.length ? (
                <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[15px] text-ink-2">
                  {hiddenByType.map(([label, count]) => <li key={label}>{label}: {count}</li>)}
                </ul>
              ) : <p className="mt-2 text-[15px] text-ink-2">None</p>}
            </div>
            <div>
              <h3 className="text-[17px]">Kept by type</h3>
              {keptByType.length ? (
                <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[15px] text-ink-2">
                  {keptByType.map(([label, count]) => <li key={label}>{label}: {count}</li>)}
                </ul>
              ) : <p className="mt-2 text-[15px] text-ink-2">None</p>}
            </div>
          </div>
        </section>
      )}

      {result?.data.vault_id && !result.isMock && (
        <Putback
          key={result.data.vault_id}
          vaultId={result.data.vault_id}
          maskedText={result.data.masked_text}
          local={result.local}
        />
      )}
    </div>
  )
}
