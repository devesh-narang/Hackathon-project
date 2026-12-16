// Runs the rules engine (the same Python as the server) inside a Web Worker with Pyodide, so a
// text can be covered and restored on this device with no request at all.
//
// Messages in:  { id, op: 'init' | 'redact' | 'restore', ... }
// Messages out: { id, ok: true, ... } or { id, ok: false, error }
// Nothing here logs or stores the text; the vault lives in the worker's memory only.

interface PyFunction {
  (...args: unknown[]): string
  destroy?: () => void
}
interface Pyodide {
  FS: { mkdirTree(path: string): void; writeFile(path: string, data: string): void }
  runPython(code: string): unknown
  globals: { get(name: string): PyFunction }
}
interface WorkerSelf {
  location: Location
  onmessage: ((event: MessageEvent) => void) | null
  postMessage(data: unknown): void
}

type Request =
  | { id: number; op: 'init' }
  | { id: number; op: 'redact'; text: string; preset: string }
  | { id: number; op: 'restore'; text: string; vaultId: string }

const ctx = self as unknown as WorkerSelf
const origin = ctx.location.origin

// Python side: a vault per worker and two functions that return the API's JSON shapes.
const PY_HELPERS = `
import sys, json
sys.path.insert(0, '/home/pyodide')
from shield import engine
from shield.vault import VaultStore
_store = VaultStore()

def run_redact(text, preset):
    return json.dumps(engine.redact(text, "regex", preset, store=_store).to_dict(), ensure_ascii=False)

def run_restore(text, vault_id):
    try:
        return json.dumps({"ok": engine.restore(text, vault_id, store=_store).to_dict()}, ensure_ascii=False)
    except engine.VaultNotFound:
        return json.dumps({"error": "vault_not_found"})
`

export interface EngineTimings {
  /** Starting the Python runtime (download + WebAssembly compile). */
  runtimeMs: number
  /** Fetching the engine's files and importing them. */
  engineMs: number
  totalMs: number
  shieldVersion: string
}

let starting: Promise<{ py: Pyodide; timings: EngineTimings }> | null = null

function start() {
  starting ??= (async () => {
    const t0 = performance.now()
    // The runtime comes from this site, never from a CDN.
    const mod = await import(/* @vite-ignore */ `${origin}/pyodide/pyodide.mjs`)
    const py = (await mod.loadPyodide({ indexURL: `${origin}/pyodide/` })) as Pyodide
    const t1 = performance.now()
    const res = await fetch(`${origin}/engine/shield-bundle.json`, { cache: 'no-cache' })
    if (!res.ok) throw new Error(`engine bundle ${res.status}`)
    const bundle = (await res.json()) as { version: string; files: Record<string, string> }
    py.FS.mkdirTree('/home/pyodide/shield')
    for (const [path, source] of Object.entries(bundle.files)) py.FS.writeFile(`/home/pyodide/${path}`, source)
    py.runPython(PY_HELPERS)
    const t2 = performance.now()
    const timings: EngineTimings = {
      runtimeMs: Math.round(t1 - t0),
      engineMs: Math.round(t2 - t1),
      totalMs: Math.round(t2 - t0),
      shieldVersion: bundle.version,
    }
    return { py, timings }
  })()
  // A failed start must be retryable, not cached.
  starting.catch(() => {
    starting = null
  })
  return starting
}

function call(py: Pyodide, name: string, ...args: unknown[]): string {
  const fn = py.globals.get(name)
  try {
    return fn(...args)
  } finally {
    fn.destroy?.()
  }
}

ctx.onmessage = async (event: MessageEvent) => {
  const msg = event.data as Request
  try {
    const { py, timings } = await start()
    if (msg.op === 'init') {
      ctx.postMessage({ id: msg.id, ok: true, timings })
    } else if (msg.op === 'redact') {
      ctx.postMessage({ id: msg.id, ok: true, data: JSON.parse(call(py, 'run_redact', msg.text, msg.preset)) })
    } else if (msg.op === 'restore') {
      ctx.postMessage({ id: msg.id, ok: true, data: JSON.parse(call(py, 'run_restore', msg.text, msg.vaultId)) })
    }
  } catch (err) {
    // Only the kind of error goes back: a message could quote part of the text.
    ctx.postMessage({ id: msg.id, ok: false, error: err instanceof Error ? err.name : 'EngineError' })
  }
}
