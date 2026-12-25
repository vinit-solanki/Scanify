import { describe, expect, it } from "vitest"
import { categoryTone, formatAmount, formatDate, relativeTime, scoreTone, teaspoons } from "./format"

describe("format", () => {
  it("formats amounts with sensible precision", () => {
    expect(formatAmount(512, "kcal")).toBe("512 kcal")
    expect(formatAmount(28.57, "g")).toBe("28.6 g")
    expect(formatAmount(0.875, "g")).toBe("0.88 g")
    expect(formatAmount(null, "g")).toBe("—")
  })

  it("maps scores and categories to tones", () => {
    expect(scoreTone(85)).toBe("good")
    expect(scoreTone(45)).toBe("fair")
    expect(scoreTone(12)).toBe("poor")
    expect(categoryTone("Excellent")).toBe("good")
    expect(categoryTone("Poor")).toBe("poor")
  })

  it("describes relative times", () => {
    const now = Date.parse("2026-06-10T12:00:00Z")
    expect(relativeTime("2026-06-10T11:59:30Z", now)).toBe("just now")
    expect(relativeTime("2026-06-10T09:00:00Z", now)).toMatch(/3 hours ago/)
  })

  it("formats dates with and without a time", () => {
    expect(formatDate("2026-06-10T12:00:00Z")).toMatch(/2026/)
    expect(() => formatDate("2026-06-10T12:00:00Z", { dateStyle: "medium", timeStyle: "short" })).not.toThrow()
  })

  it("converts sugar grams to teaspoons", () => {
    expect(teaspoons(14)).toBe("3.5")
    expect(teaspoons(8)).toBe("2")
  })
})
