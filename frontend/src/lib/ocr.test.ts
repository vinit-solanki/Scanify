import { describe, expect, it, vi } from "vitest"
import { autocontrast, labelScore, otsuThreshold, sharpen, targetScale, toGray } from "./ocr"
import { buildScanForm } from "./scanForm"

describe("in-browser OCR helpers", () => {
  it("scores label-like text like the server does", () => {
    expect(labelScore("")).toBe(0)
    expect(labelScore("Nutrition Facts Energy 160 kcal Sugar 14g")).toBe(40)
  })

  it("upscales small photos and caps large ones", () => {
    expect(targetScale(1000, 800)).toBe(2)
    expect(targetScale(2000, 1500)).toBe(1)
    expect(targetScale(4800, 3600)).toBe(0.5)
  })

  it("converts RGBA to luminance", () => {
    expect(Array.from(toGray(new Uint8ClampedArray([255, 255, 255, 255, 0, 0, 0, 255, 255, 0, 0, 255])))).toEqual([
      255, 0, 76,
    ])
  })

  it("stretches contrast to the full range", () => {
    const gray = new Uint8ClampedArray([100, 110, 120, 130, 140, 150])
    autocontrast(gray, 0)
    expect(gray[0]).toBe(0)
    expect(gray[5]).toBe(255)
  })

  it("sharpens edges and leaves flat areas alone", () => {
    const flat = new Uint8ClampedArray(9).fill(100)
    expect(Array.from(sharpen(flat, 3, 3))).toEqual(Array(9).fill(100))
    const dot = new Uint8ClampedArray([0, 0, 0, 0, 100, 0, 0, 0, 0])
    expect(sharpen(dot, 3, 3)[4]).toBe(200)
  })

  it("splits dark text from a light background", () => {
    const pixels = new Uint8ClampedArray([...Array(50).fill(20), ...Array(50).fill(230)])
    const t = otsuThreshold(pixels)
    expect(t).toBeGreaterThanOrEqual(20)
    expect(t).toBeLessThan(230)
  })
})

describe("buildScanForm", () => {
  const photo = new File(["x"], "label.jpg", { type: "image/jpeg" })

  it("sends text read on the device instead of the photo", async () => {
    const form = await buildScanForm({ image: photo, mode: "diabetes" }, async () => "Sugar 5g")
    expect(form.get("text")).toBe("Sugar 5g")
    expect(form.get("source")).toBe("image")
    expect(form.get("image")).toBeNull()
    expect(form.get("mode")).toBe("diabetes")
  })

  it("uploads the photo when the browser can't run OCR", async () => {
    vi.spyOn(console, "warn").mockImplementation(() => {})
    const form = await buildScanForm({ image: photo, mode: "general" }, async () => {
      throw new Error("no WebAssembly")
    })
    expect(form.get("image")).toBeInstanceOf(File)
    expect(form.get("text")).toBeNull()
  })

  it("sends pasted text as text", async () => {
    const form = await buildScanForm({ text: "Energy 100 kcal", mode: "general", title: "Oats" })
    expect(form.get("text")).toBe("Energy 100 kcal")
    expect(form.get("source")).toBeNull()
    expect(form.get("title")).toBe("Oats")
  })
})
