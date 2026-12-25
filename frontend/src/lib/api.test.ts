import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { api, ApiError, refreshSession, server, session } from "./api"
import type { TokenOut } from "./types"

const json = (status: number, body: unknown, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json", ...headers } })

const token = (access: string): TokenOut => ({
  access_token: access,
  token_type: "bearer",
  expires_in: 900,
  user: {
    id: "u1",
    email: "ada@example.com",
    full_name: "Ada",
    preferences: { default_mode: "general", allergens: [], diet: "none" },
    plan: "free",
    plan_status: "active",
    plan_renews_at: null,
    created_at: "2026-01-01T00:00:00Z",
  },
})

describe("api client", () => {
  const fetchMock = vi.fn<typeof fetch>()

  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    vi.stubGlobal("fetch", fetchMock)
    fetchMock.mockReset()
    session.set(null)
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it("sends the bearer token and parses JSON", async () => {
    session.set(token("abc"))
    fetchMock.mockResolvedValueOnce(json(200, { ok: true }))
    await expect(api("/users/me")).resolves.toEqual({ ok: true })
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe("/api/v1/users/me")
    expect((init?.headers as Record<string, string>).Authorization).toBe("Bearer abc")
    expect(init?.credentials).toBe("include")
  })

  it("turns the error envelope into an ApiError", async () => {
    fetchMock.mockResolvedValueOnce(
      json(402, { error: { code: "quota_exceeded", message: "Out of scans", details: { scans_limit: 30 } }, request_id: "r1" }),
    )
    const error = (await api("/scans", { method: "POST", json: {} }).catch((e: unknown) => e)) as ApiError
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 402, code: "quota_exceeded", message: "Out of scans", requestId: "r1" })
    expect(error.details).toEqual({ scans_limit: 30 })
  })

  it("refreshes once on 401 and retries with the new token", async () => {
    session.set(token("old"))
    fetchMock
      .mockResolvedValueOnce(json(401, { error: { code: "token_expired", message: "expired" } }))
      .mockResolvedValueOnce(json(200, token("new")))
      .mockResolvedValueOnce(json(200, { id: 1 }))
    await expect(api("/scans/stats")).resolves.toEqual({ id: 1 })
    expect(fetchMock.mock.calls[1][0]).toBe("/api/v1/auth/refresh")
    expect((fetchMock.mock.calls[2][1]?.headers as Record<string, string>).Authorization).toBe("Bearer new")
    expect(session.token).toBe("new")
  })

  it("signs out when the refresh cookie is gone", async () => {
    session.set(token("old"))
    fetchMock
      .mockResolvedValueOnce(json(401, { error: { code: "token_expired", message: "expired" } }))
      .mockResolvedValueOnce(json(401, { error: { code: "no_session", message: "Not signed in." } }))
    await expect(api("/scans/stats")).rejects.toMatchObject({ status: 401 })
    expect(session.token).toBeNull()
  })

  it("retries the refresh when another tab rotated the cookie first", async () => {
    fetchMock
      .mockResolvedValueOnce(json(401, { error: { code: "session_rotated", message: "rotated" } }))
      .mockResolvedValueOnce(json(200, token("fresh")))
    await expect(refreshSession()).resolves.toMatchObject({ access_token: "fresh" })
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it("dedupes concurrent refreshes", async () => {
    fetchMock.mockResolvedValue(json(200, token("one")))
    await Promise.all([refreshSession(), refreshSession(), refreshSession()])
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it("waits for a sleeping server on GET requests", async () => {
    const states: string[] = []
    const unsubscribe = server.subscribe((s) => states.push(s))
    fetchMock
      .mockRejectedValueOnce(new TypeError("Failed to fetch"))
      .mockResolvedValueOnce(new Response("Bad gateway", { status: 502, headers: { "content-type": "text/html" } }))
      .mockResolvedValueOnce(json(200, { status: "ok" }))
    const pending = api("/health")
    await vi.runAllTimersAsync()
    await expect(pending).resolves.toEqual({ status: "ok" })
    expect(states).toContain("waking")
    expect(server.state).toBe("ready")
    unsubscribe()
  })

  it("does not retry non-idempotent requests while waking", async () => {
    fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"))
    await expect(api("/scans", { method: "POST", form: new FormData() })).rejects.toMatchObject({ code: "network_error" })
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it("does not treat our own 503 errors as a sleeping server", async () => {
    fetchMock.mockResolvedValueOnce(json(503, { error: { code: "ocr_unavailable", message: "OCR is down" } }))
    await expect(api("/meta")).rejects.toMatchObject({ code: "ocr_unavailable" })
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it("drops empty query params", async () => {
    session.set(token("t"))
    fetchMock.mockResolvedValueOnce(json(200, { items: [] }))
    await api("/scans", { query: { q: "", mode: "diabetes", page: 2, favorite: undefined } })
    expect(fetchMock.mock.calls[0][0]).toBe("/api/v1/scans?mode=diabetes&page=2")
  })
})
