/**
 * Shrink phone photos before upload: a 12 MP photo is 4-10 MB, while OCR needs ~2400 px.
 * Saves mobile data and keeps uploads well under the server limit.
 */
export async function compressImage(file: File, maxSide = 2400, quality = 0.88): Promise<File> {
  if (!file.type.startsWith("image/") || typeof createImageBitmap === "undefined") return file
  try {
    const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" })
    const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height))
    if (scale === 1 && file.size < 1.5 * 1024 * 1024) {
      bitmap.close()
      return file
    }
    const canvas = document.createElement("canvas")
    canvas.width = Math.round(bitmap.width * scale)
    canvas.height = Math.round(bitmap.height * scale)
    const ctx = canvas.getContext("2d")
    if (!ctx) return file
    ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
    bitmap.close()
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", quality))
    if (!blob || blob.size >= file.size) return file
    return new File([blob], file.name.replace(/\.\w+$/, "") + ".jpg", { type: "image/jpeg" })
  } catch {
    return file // unsupported format (e.g. HEIC on some browsers): let the server decide
  }
}
