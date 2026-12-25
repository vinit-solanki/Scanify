// Copies the Tesseract.js worker, its WebAssembly engine and the English model into
// public/ocr/<version>/ so browsers load them from our own domain, never a third-party CDN.
// Runs before `dev` and `build` (npm pre-scripts), including on Vercel.
import { copyFileSync, existsSync, mkdirSync, readFileSync, rmSync } from "node:fs"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"

const root = join(dirname(fileURLToPath(import.meta.url)), "..")
const modules = join(root, "node_modules")
const version = JSON.parse(readFileSync(join(modules, "tesseract.js", "package.json"), "utf8")).version
const outRoot = join(root, "public", "ocr")
const out = join(outRoot, version)

// Only the LSTM engines are needed (we run --oem 1); the browser fetches just one of them.
const files = [
  [join(modules, "tesseract.js", "dist", "worker.min.js"), "worker.min.js"],
  [join(modules, "tesseract.js-core", "tesseract-core-lstm.wasm.js"), "tesseract-core-lstm.wasm.js"],
  [join(modules, "tesseract.js-core", "tesseract-core-simd-lstm.wasm.js"), "tesseract-core-simd-lstm.wasm.js"],
  [join(modules, "tesseract.js-core", "tesseract-core-relaxedsimd-lstm.wasm.js"), "tesseract-core-relaxedsimd-lstm.wasm.js"],
  [join(modules, "@tesseract.js-data", "eng", "4.0.0_best_int", "eng.traineddata.gz"), "eng.traineddata.gz"],
]

if (files.every(([, name]) => existsSync(join(out, name)))) process.exit(0)

rmSync(outRoot, { recursive: true, force: true }) // drop assets of older versions
mkdirSync(out, { recursive: true })
for (const [from, name] of files) {
  if (!existsSync(from)) throw new Error(`OCR asset missing: ${from}. Run npm install.`)
  copyFileSync(from, join(out, name))
}
console.log(`OCR assets copied to public/ocr/${version}`)
