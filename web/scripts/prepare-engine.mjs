// Gets the in-browser engine ready: copies the Pyodide runtime (a Python interpreter compiled to
// WebAssembly) and the rules engine's own Python files into public/, so the page serves both from
// its own address. Nothing is loaded from a CDN: a privacy tool must not make a third-party
// request when the page opens. Runs before `dev` and `build`; the output is not committed.
import { cpSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const web = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const pyodide = join(web, 'node_modules', 'pyodide')
// In the Docker build stage the engine sits at /shield next to /web, the same place as here.
const shield = resolve(web, '..', 'shield')
const out = join(web, 'public')

function fail(message) {
  console.error(`prepare-engine: ${message}`)
  process.exit(1)
}

// 1) The Pyodide runtime. Only the files needed to start Python (no extra packages).
if (!existsSync(pyodide)) fail('node_modules/pyodide is missing. Run npm install first.')
mkdirSync(join(out, 'pyodide'), { recursive: true })
for (const name of [
  'pyodide.mjs',
  'pyodide.asm.mjs',
  'pyodide.asm.wasm',
  'python_stdlib.zip',
  'pyodide-lock.json',
]) {
  cpSync(join(pyodide, name), join(out, 'pyodide', name))
}

// 2) The rules engine: the same Python files the server runs, so there is one source of truth.
// model.py is included because engine.py imports it; the browser never calls the model.
if (!existsSync(shield)) fail(`the engine folder ${shield} is missing.`)
const names = ['__init__.py', 'validators.py', 'apikeys.py', 'rules.py', 'policy.py', 'vault.py', 'engine.py', 'model.py']
const files = {}
for (const name of names) files[`shield/${name}`] = readFileSync(join(shield, name), 'utf8')
const version = /__version__\s*=\s*"([^"]+)"/.exec(files['shield/__init__.py'])?.[1] ?? 'unknown'
const hash = createHash('sha256').update(JSON.stringify(files)).digest('hex').slice(0, 12)
mkdirSync(join(out, 'engine'), { recursive: true })
writeFileSync(join(out, 'engine', 'shield-bundle.json'), JSON.stringify({ version, hash, files }))
console.log(`prepare-engine: Pyodide runtime and shield ${version} (${hash}) are in public/`)
