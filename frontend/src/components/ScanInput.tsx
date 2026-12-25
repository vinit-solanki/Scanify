import { Camera, ClipboardPaste, ImageUp, ScanLine, X } from "lucide-react"
import { useEffect, useId, useRef, useState, useSyncExternalStore, type DragEvent, type FormEvent } from "react"
import { compressImage } from "@/lib/image"
import { ocrStatus } from "@/lib/ocr"
import type { Mode } from "@/lib/types"
import { cn } from "@/lib/utils"
import { Spinner } from "./Loader"
import { ModeTabs } from "./report/ModeTabs"
import { Button } from "./ui/button"
import { Textarea } from "./ui/field"

// Shown after the photo has been read (or straight away for pasted text).
const BUSY_STEPS = ["Analysing the label…", "Scoring for your goal…"]

export interface ScanInputValue {
  image: File | null
  text: string
  mode: Mode
}

export function ScanInput({
  onSubmit,
  busy,
  defaultMode = "general",
  maxMb = 8,
  maxChars = 12000,
  submitLabel = "Analyze label",
  compact,
}: {
  onSubmit: (value: ScanInputValue) => void
  busy?: boolean
  defaultMode?: Mode
  maxMb?: number
  maxChars?: number
  submitLabel?: string
  compact?: boolean
}) {
  const [tab, setTab] = useState<"photo" | "text">("photo")
  const [mode, setMode] = useState<Mode>(defaultMode)
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [text, setText] = useState("")
  const [error, setError] = useState<string | null>(null)
  const [dragging, setDragging] = useState(false)
  const [step, setStep] = useState(0)
  const fileInput = useRef<HTMLInputElement>(null)
  const cameraInput = useRef<HTMLInputElement>(null)
  const textId = useId()

  // Follow the user's default goal once it loads (adjusting state during render, not in an effect).
  const [prevDefault, setPrevDefault] = useState(defaultMode)
  if (prevDefault !== defaultMode) {
    setPrevDefault(defaultMode)
    setMode(defaultMode)
  }
  const [wasBusy, setWasBusy] = useState(busy)
  if (wasBusy !== busy) {
    setWasBusy(busy)
    if (!busy) setStep(0)
  }
  const ocr = useSyncExternalStore(ocrStatus.subscribe, ocrStatus.get)
  const busyLabel = ocr.active
    ? `${ocr.label}${ocr.progress === null ? "" : ` ${Math.round(ocr.progress * 100)}%`}`
    : BUSY_STEPS[step]
  useEffect(() => () => void (preview && URL.revokeObjectURL(preview)), [preview])
  useEffect(() => {
    if (!busy) return
    const timer = setInterval(() => setStep((s) => Math.min(s + 1, BUSY_STEPS.length - 1)), 1600)
    return () => clearInterval(timer)
  }, [busy])

  async function pick(next: File | undefined | null) {
    setError(null)
    if (!next) return
    if (!next.type.startsWith("image/")) {
      setError("Please choose an image (JPG, PNG or WEBP).")
      return
    }
    const compressed = await compressImage(next)
    if (compressed.size > maxMb * 1024 * 1024) {
      setError(`Images must be smaller than ${maxMb} MB.`)
      return
    }
    setFile(compressed)
    setPreview(URL.createObjectURL(compressed))
  }

  function clearFile() {
    setFile(null)
    setPreview(null)
    if (fileInput.current) fileInput.current.value = ""
    if (cameraInput.current) cameraInput.current.value = ""
  }

  function onDrop(e: DragEvent) {
    e.preventDefault()
    setDragging(false)
    void pick(e.dataTransfer.files?.[0])
  }

  async function pasteFromClipboard() {
    try {
      const value = await navigator.clipboard.readText()
      if (value) setText(value.slice(0, maxChars))
    } catch {
      setError("Clipboard access was blocked. Paste with Ctrl/Cmd + V instead.")
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    if (tab === "photo" && !file) return setError("Add a photo of the label first.")
    if (tab === "text" && text.trim().length < 10) return setError("Paste the label's nutrition table or ingredient list.")
    onSubmit({ image: tab === "photo" ? file : null, text: tab === "text" ? text.trim() : "", mode })
  }

  return (
    <form onSubmit={submit} className="space-y-4" aria-busy={busy}>
      <div className="flex gap-1 rounded-lg bg-white/[0.04] p-1 ring-1 ring-white/5" role="tablist" aria-label="Input type">
        {(
          [
            ["photo", "Photo", ImageUp],
            ["text", "Paste text", ClipboardPaste],
          ] as const
        ).map(([id, label, Icon]) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={tab === id}
            onClick={() => setTab(id)}
            className={cn(
              "flex flex-1 items-center justify-center gap-2 rounded-md py-2 text-sm font-medium transition",
              tab === id ? "bg-white/10 text-foreground" : "text-muted-foreground hover:text-foreground",
            )}
          >
            <Icon className="size-4" /> {label}
          </button>
        ))}
      </div>

      {tab === "photo" ? (
        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={cn(
            "relative grid place-items-center overflow-hidden rounded-xl border-2 border-dashed transition",
            compact ? "min-h-48" : "min-h-64",
            dragging ? "border-primary bg-primary/5" : "border-white/10 bg-white/[0.02]",
          )}
        >
          {preview ? (
            <>
              <img src={preview} alt="Label preview" className="max-h-80 w-full object-contain p-2" />
              {busy ? (
                <div className="pointer-events-none absolute inset-x-6 top-4 h-0.5 rounded-full bg-gradient-to-r from-transparent via-emerald-300 to-transparent shadow-[0_0_20px_#34d399] scan-line" />
              ) : (
                <button
                  type="button"
                  onClick={clearFile}
                  className="absolute top-3 right-3 rounded-full bg-black/60 p-1.5 text-white hover:bg-black/80"
                  aria-label="Remove photo"
                >
                  <X className="size-4" />
                </button>
              )}
            </>
          ) : (
            <div className="space-y-4 p-6 text-center">
              <div className="mx-auto grid size-12 place-items-center rounded-full bg-primary/10 text-primary">
                <ScanLine className="size-6" />
              </div>
              <div>
                <p className="font-medium">Drop a photo of the back of the pack</p>
                <p className="text-sm text-muted-foreground">Nutrition table and ingredient list in frame, in good light.</p>
              </div>
              <div className="flex flex-wrap justify-center gap-2">
                <Button type="button" variant="outline" onClick={() => fileInput.current?.click()}>
                  <ImageUp /> Choose photo
                </Button>
                <Button type="button" variant="outline" className="sm:hidden" onClick={() => cameraInput.current?.click()}>
                  <Camera /> Take photo
                </Button>
              </div>
            </div>
          )}
          <input
            ref={fileInput}
            type="file"
            accept="image/*"
            className="sr-only"
            tabIndex={-1}
            onChange={(e) => void pick(e.target.files?.[0])}
          />
          <input
            ref={cameraInput}
            type="file"
            accept="image/*"
            capture="environment"
            className="sr-only"
            tabIndex={-1}
            onChange={(e) => void pick(e.target.files?.[0])}
          />
        </div>
      ) : (
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <label htmlFor={textId} className="text-sm text-muted-foreground">
              Paste the nutrition table and/or ingredients
            </label>
            <button type="button" onClick={() => void pasteFromClipboard()} className="text-xs text-primary hover:underline">
              Paste from clipboard
            </button>
          </div>
          <Textarea
            id={textId}
            value={text}
            onChange={(e) => setText(e.target.value.slice(0, maxChars))}
            rows={compact ? 7 : 10}
            placeholder={"Nutrition per 100g\nEnergy 512 kcal\nProtein 6.2g\n…\nIngredients: Wheat flour, sugar, palm oil…"}
            className="font-mono text-xs"
          />
          <div className="text-right text-xs text-muted-foreground tabular-nums">
            {text.length.toLocaleString()} / {maxChars.toLocaleString()}
          </div>
        </div>
      )}

      <div className="space-y-2">
        <div className="text-xs font-medium text-muted-foreground">Score it for</div>
        <ModeTabs value={mode} onChange={setMode} />
      </div>

      {error ? (
        <p role="alert" className="text-sm text-rose-300">
          {error}
        </p>
      ) : null}

      <Button
        type="submit"
        size="lg"
        disabled={busy}
        className="w-full bg-gradient-to-r from-emerald-400 to-cyan-400 font-semibold text-emerald-950 hover:opacity-95"
      >
        {busy ? (
          <>
            <Spinner /> {busyLabel}
          </>
        ) : (
          <>
            <ScanLine /> {submitLabel}
          </>
        )}
      </Button>
    </form>
  )
}
