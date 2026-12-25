import { readLabel } from "./ocr"
import type { Mode } from "./types"

export type ScanRequest = { image?: File | Blob | null; text?: string; mode: Mode; title?: string }

/**
 * Build the multipart body for POST /scans and /demo/analyze.
 *
 * Photos are read on this device first and only their text is sent (`source=image`), which is
 * fast and keeps the photo private. If the browser can't run OCR (no WebAssembly, out of
 * memory...), the photo itself is uploaded and the server reads it instead.
 */
export async function buildScanForm(input: ScanRequest, ocr: (file: Blob) => Promise<string> = readLabel): Promise<FormData> {
  const form = new FormData()
  form.append("mode", input.mode)
  if (input.title) form.append("title", input.title)
  if (input.image) {
    const text = await ocr(input.image).catch((error: unknown) => {
      console.warn("In-browser OCR unavailable; uploading the photo instead.", error)
      return null
    })
    if (text === null) {
      form.append("image", input.image, input.image instanceof File ? input.image.name : "label.jpg")
    } else {
      form.append("text", text)
      form.append("source", "image")
    }
  } else if (input.text) {
    form.append("text", input.text)
  }
  return form
}
