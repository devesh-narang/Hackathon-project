// The page's side of the in-browser engine: one worker, promise-based calls.
import type { RedactResponse, RestoreResponse } from '@/api'
import type { EngineTimings } from './engine.worker'

export type { EngineTimings }

let worker: Worker | null = null
let nextId = 1
const pending = new Map<number, { resolve: (value: any) => void; reject: (error: Error) => void }>()

/** True when this browser can run the engine (Web Workers and WebAssembly). */
export function engineSupported(): boolean {
  return typeof Worker !== 'undefined' && typeof WebAssembly !== 'undefined'
}

function failAll(reason: string) {
  for (const { reject } of pending.values()) reject(new Error(reason))
  pending.clear()
  worker?.terminate()
  worker = null
}

function getWorker(): Worker {
  if (worker) return worker
  worker = new Worker(new URL('./engine.worker.ts', import.meta.url), { type: 'module' })
  worker.onmessage = (event: MessageEvent) => {
    const { id, ok, error, ...rest } = event.data as { id: number; ok: boolean; error?: string }
    const entry = pending.get(id)
    if (!entry) return
    pending.delete(id)
    if (ok) entry.resolve(rest)
    else entry.reject(new Error(error ?? 'EngineError'))
  }
  worker.onerror = () => failAll('WorkerError')
  return worker
}

function call<T>(message: Record<string, unknown>): Promise<T> {
  const id = nextId++
  return new Promise<T>((resolve, reject) => {
    pending.set(id, { resolve, reject })
    getWorker().postMessage({ id, ...message })
  })
}

let loading: Promise<EngineTimings> | null = null

/** Starts the engine (about 14 MB, once; the browser keeps it for next time). Safe to call twice. */
export function loadEngine(): Promise<EngineTimings> {
  loading ??= call<{ timings: EngineTimings }>({ op: 'init' }).then((r) => r.timings)
  loading.catch(() => {
    loading = null
  })
  return loading
}

/** Covers a text on this device. Same shape as POST /api/redact; rules only, so no names. */
export async function redactLocally(text: string, preset = 'ai_prompt'): Promise<RedactResponse> {
  const { data } = await call<{ data: RedactResponse }>({ op: 'redact', text, preset })
  return data
}

/** Puts the values back on this device, or null if the vault is unknown or older than 30 min. */
export async function restoreLocally(text: string, vaultId: string): Promise<RestoreResponse | null> {
  const { data } = await call<{ data: { ok?: RestoreResponse; error?: string } }>({
    op: 'restore',
    text,
    vaultId,
  })
  return data.ok ?? null
}
