/**
 * In-browser OCR with Tesseract.js: the server's engine compiled to WebAssembly.
 *
 * Reading the photo on the user's device is many times faster than the free server's fraction
 * of a CPU, scales with the number of users at no cost, and keeps the photo private: only the
 * extracted text is uploaded. The preprocessing mirrors backend/app/integrations/ocr.py.
 * Assets are self-hosted under __OCR_BASE__ (see scripts/copy-ocr-assets.mjs).
 */
import type { Worker } from "tesseract.js"

// ---------------------------------------------------------------- progress for the UI

export type OcrStatus = { active: boolean; label: string; progress: number | null }

const IDLE: OcrStatus = { active: false, label: "", progress: null }
let status: OcrStatus = IDLE
const listeners = new Set<() => void>()

function setStatus(next: OcrStatus) {
  status = next
  listeners.forEach((listener) => listener())
}

export const ocrStatus = {
  get: () => status,
  subscribe(listener: () => void) {
    listeners.add(listener)
    return () => void listeners.delete(listener)
  },
}

// ---------------------------------------------------------------- pure image helpers

const LABEL_WORDS =
  /ingredient|nutrition|energy|calorie|protein|carbohydrate|sugar|fat|sodium|salt|fib(?:er|re)|serving|kcal/gi

/** Same heuristic as the server: how much this looks like a food label. */
export function labelScore(text: string): number {
  return (text.match(LABEL_WORDS)?.length ?? 0) * 10 + Math.floor(Math.min(text.length, 2000) / 100)
}

/** Processing size: upscale small photos (tiny text OCRs badly), cap big ones (speed). */
export function targetScale(width: number, height: number): number {
  const longest = Math.max(width, height)
  if (longest < 1600) return 2000 / longest
  if (longest > 2400) return 2400 / longest
  return 1
}

export function toGray(rgba: Uint8ClampedArray): Uint8ClampedArray {
  const gray = new Uint8ClampedArray(rgba.length / 4)
  for (let i = 0, j = 0; j < gray.length; i += 4, j++) {
    gray[j] = (rgba[i] * 299 + rgba[i + 1] * 587 + rgba[i + 2] * 114) / 1000 // ITU-R 601, like PIL "L"
  }
  return gray
}

/** Stretch contrast after ignoring the darkest and lightest `cutoff` share of pixels. */
export function autocontrast(gray: Uint8ClampedArray, cutoff = 0.01): void {
  const hist = new Uint32Array(256)
  for (const v of gray) hist[v]++
  const skip = gray.length * cutoff
  let lo = 0
  for (let seen = 0; lo < 255 && seen + hist[lo] <= skip; lo++) seen += hist[lo]
  let hi = 255
  for (let seen = 0; hi > 0 && seen + hist[hi] <= skip; hi--) seen += hist[hi]
  if (hi <= lo) return
  const scale = 255 / (hi - lo)
  for (let i = 0; i < gray.length; i++) gray[i] = (gray[i] - lo) * scale
}

/** PIL's SHARPEN kernel: [-2 x8 around 32] / 16. Edge pixels are kept. */
export function sharpen(gray: Uint8ClampedArray, width: number, height: number): Uint8ClampedArray {
  const out = new Uint8ClampedArray(gray)
  for (let y = 1; y < height - 1; y++) {
    for (let x = 1; x < width - 1; x++) {
      const i = y * width + x
      const ring =
        gray[i - width - 1] + gray[i - width] + gray[i - width + 1] +
        gray[i - 1] + gray[i + 1] +
        gray[i + width - 1] + gray[i + width] + gray[i + width + 1]
      out[i] = (32 * gray[i] - 2 * ring) / 16
    }
  }
  return out
}

/** Otsu's threshold, as on the server. */
export function otsuThreshold(gray: Uint8ClampedArray): number {
  const hist = new Float64Array(256)
  for (const v of gray) hist[v]++
  const total = gray.length
  let sumAll = 0
  for (let i = 0; i < 256; i++) sumAll += i * hist[i]
  let sumB = 0
  let wB = 0
  let best = 0
  let threshold = 127
  for (let i = 0; i < 256; i++) {
    wB += hist[i]
    if (wB === 0) continue
    const wF = total - wB
    if (wF === 0) break
    sumB += i * hist[i]
    const between = wB * wF * (sumB / wB - (sumAll - sumB) / wF) ** 2
    if (between > best) {
      best = between
      threshold = i
    }
  }
  return threshold
}

// ---------------------------------------------------------------- canvas plumbing

type Prepared = { canvas: HTMLCanvasElement; gray: Uint8ClampedArray }

function paint(canvas: HTMLCanvasElement, gray: Uint8ClampedArray): void {
  const ctx = canvas.getContext("2d")!
  const image = ctx.createImageData(canvas.width, canvas.height)
  for (let i = 0, j = 0; j < gray.length; i += 4, j++) {
    image.data[i] = image.data[i + 1] = image.data[i + 2] = gray[j]
    image.data[i + 3] = 255
  }
  ctx.putImageData(image, 0, 0)
}

async function prepare(file: Blob): Promise<Prepared> {
  const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" })
  const scale = targetScale(bitmap.width, bitmap.height)
  const canvas = document.createElement("canvas")
  canvas.width = Math.round(bitmap.width * scale)
  canvas.height = Math.round(bitmap.height * scale)
  const ctx = canvas.getContext("2d", { willReadFrequently: true })!
  ctx.imageSmoothingQuality = "high"
  ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
  bitmap.close()
  const gray = toGray(ctx.getImageData(0, 0, canvas.width, canvas.height).data)
  autocontrast(gray)
  const sharp = sharpen(gray, canvas.width, canvas.height)
  paint(canvas, sharp)
  return { canvas, gray: sharp }
}

// ---------------------------------------------------------------- the worker

let workerPromise: Promise<Worker> | null = null
let idleTimer: ReturnType<typeof setTimeout> | undefined
const IDLE_MS = 2 * 60_000 // free the engine's memory (~100 MB) when not scanning

function onLog(message: { status: string; progress: number }) {
  if (!status.active) return
  if (message.status === "recognizing text") {
    setStatus({ active: true, label: "Reading the label…", progress: message.progress })
  } else if (/loading|initializ/.test(message.status)) {
    setStatus({ active: true, label: "Preparing the text reader…", progress: null })
  }
}

function getWorker(): Promise<Worker> {
  if (!workerPromise) {
    // The worker runs from a blob URL, so every asset URL must be absolute.
    const base = new URL(__OCR_BASE__, window.location.origin).href
    workerPromise = import("tesseract.js").then(({ createWorker, OEM }) =>
      createWorker("eng", OEM.LSTM_ONLY, {
        workerPath: `${base}/worker.min.js`,
        corePath: base,
        langPath: base,
        logger: onLog,
      }),
    )
    workerPromise.catch(() => {
      workerPromise = null
    })
  }
  return workerPromise
}

function scheduleIdleShutdown() {
  clearTimeout(idleTimer)
  idleTimer = setTimeout(() => {
    const pending = workerPromise
    workerPromise = null
    void pending?.then((worker) => worker.terminate())
  }, IDLE_MS)
}

/** Extract the text of a label photo on this device. Throws if the browser can't run OCR. */
export async function readLabel(file: Blob): Promise<string> {
  clearTimeout(idleTimer)
  setStatus({ active: true, label: "Preparing the text reader…", progress: null })
  try {
    const [worker, { PSM }, prepared] = await Promise.all([getWorker(), import("tesseract.js"), prepare(file)])
    // psm 3 keeps side-by-side blocks (nutrition panel next to ingredients) apart.
    await worker.setParameters({ tessedit_pageseg_mode: PSM.AUTO })
    let text = (await worker.recognize(prepared.canvas)).data.text
    if (labelScore(text) < 40) {
      // Low-contrast or busy packaging: try a binarised image as a single block.
      const threshold = otsuThreshold(prepared.gray)
      paint(prepared.canvas, prepared.gray.map((v) => (v > threshold ? 255 : 0)))
      await worker.setParameters({ tessedit_pageseg_mode: PSM.SINGLE_BLOCK })
      const alt = (await worker.recognize(prepared.canvas)).data.text
      if (labelScore(alt) > labelScore(text)) text = alt
    }
    return text.trim()
  } finally {
    setStatus(IDLE)
    scheduleIdleShutdown()
  }
}
