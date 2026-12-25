/**
 * Fetch wrapper for the Scanify API.
 *
 * - The access token lives only in memory; the refresh token is an httpOnly cookie scoped
 *   to /api/v1/auth, so XSS can't read either one from storage.
 * - A 401 triggers one silent refresh (serialised across tabs with the Web Locks API, so
 *   two tabs never race the rotating refresh token), then the request is retried.
 * - Free hosting sleeps when idle. Idempotent requests that hit a sleeping server are
 *   retried with backoff while `server.state` reports "waking" so the UI can say so.
 */
import type { TokenOut } from "./types"

export const API_BASE = ((import.meta.env.VITE_API_URL as string | undefined) ?? "/api/v1").replace(/\/$/, "")

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: Record<string, unknown>
  readonly requestId?: string

  constructor(status: number, code: string, message: string, details: Record<string, unknown> = {}, requestId?: string) {
    super(message)
    this.name = "ApiError"
    this.status = status
    this.code = code
    this.details = details
    this.requestId = requestId
  }
}

// --- Session (access token in memory) ------------------------------------------------

type SessionListener = (session: TokenOut | null) => void
let accessToken: string | null = null
let refreshTimer: ReturnType<typeof setTimeout> | undefined
const sessionListeners = new Set<SessionListener>()

export const session = {
  get token(): string | null {
    return accessToken
  },
  set(next: TokenOut | null): void {
    accessToken = next?.access_token ?? null
    clearTimeout(refreshTimer)
    if (next) {
      // Refresh a minute before the access token expires so requests never stall on a 401.
      const ms = Math.max(30, next.expires_in - 60) * 1000
      refreshTimer = setTimeout(() => void refreshSession(), ms)
    }
    sessionListeners.forEach((listener) => listener(next))
  },
  subscribe(listener: SessionListener): () => void {
    sessionListeners.add(listener)
    return () => sessionListeners.delete(listener)
  },
}

// --- Server wake state ---------------------------------------------------------------

export type ServerState = "unknown" | "waking" | "ready" | "down"
let serverState: ServerState = "unknown"
const serverListeners = new Set<(state: ServerState) => void>()

function setServerState(next: ServerState): void {
  if (next === serverState) return
  serverState = next
  serverListeners.forEach((listener) => listener(next))
}

export const server = {
  get state(): ServerState {
    return serverState
  },
  subscribe(listener: (state: ServerState) => void): () => void {
    serverListeners.add(listener)
    return () => serverListeners.delete(listener)
  },
}

const WAKE_RETRIES = 8 // ~70 s in total: enough for a free-tier cold start
const wakeDelay = (attempt: number) => Math.min(2000 * 1.35 ** attempt, 12_000)
export const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms))

// --- Requests ------------------------------------------------------------------------

type Query = Record<string, string | number | boolean | null | undefined>

export interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE"
  json?: unknown
  form?: FormData
  query?: Query
  auth?: boolean
  signal?: AbortSignal
  /** Retry while the server wakes up. Defaults to true for GET requests only. */
  retryWhileWaking?: boolean
}

function buildUrl(path: string, query?: Query): string {
  const url = `${API_BASE}${path}`
  if (!query) return url
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== "") params.set(key, String(value))
  }
  const qs = params.toString()
  return qs ? `${url}?${qs}` : url
}

const FALLBACK_MESSAGES: Record<number, string> = {
  400: "That request didn't look right.",
  401: "Please sign in to continue.",
  403: "You don't have access to that.",
  404: "We couldn't find that.",
  413: "That file is too large.",
  422: "Please check the highlighted fields.",
  429: "Too many requests. Please slow down a little.",
}

async function toApiError(res: Response): Promise<ApiError> {
  let body: { error?: { code?: string; message?: string; details?: Record<string, unknown> }; request_id?: string } | null =
    null
  try {
    body = await res.json()
  } catch {
    body = null
  }
  const err = body?.error
  return new ApiError(
    res.status,
    err?.code ?? `http_${res.status}`,
    err?.message ?? FALLBACK_MESSAGES[res.status] ?? "Something went wrong on our side. Please try again.",
    err?.details ?? {},
    body?.request_id,
  )
}

/** A 5xx that isn't our JSON error envelope comes from a proxy/host: the API isn't up yet. */
function isWakeResponse(res: Response): boolean {
  return res.status >= 500 && !(res.headers.get("content-type") ?? "").includes("application/json")
}

async function send(path: string, opts: RequestOptions, attempt = 0, refreshed = false): Promise<Response> {
  const method = opts.method ?? (opts.json !== undefined || opts.form ? "POST" : "GET")
  const retryWhileWaking = opts.retryWhileWaking ?? method === "GET"
  const headers: Record<string, string> = { Accept: "application/json" }
  if (opts.json !== undefined) headers["Content-Type"] = "application/json"
  if (opts.auth !== false && accessToken) headers.Authorization = `Bearer ${accessToken}`

  let res: Response
  try {
    res = await fetch(buildUrl(path, opts.query), {
      method,
      headers,
      body: opts.form ?? (opts.json !== undefined ? JSON.stringify(opts.json) : undefined),
      credentials: "include",
      signal: opts.signal,
    })
  } catch (error) {
    if ((error as Error).name === "AbortError") throw error
    if (retryWhileWaking && attempt < WAKE_RETRIES) {
      setServerState("waking")
      await sleep(wakeDelay(attempt))
      return send(path, opts, attempt + 1, refreshed)
    }
    setServerState("down")
    throw new ApiError(0, "network_error", "Can't reach Scanify right now. Check your connection and try again.")
  }

  if (isWakeResponse(res)) {
    if (retryWhileWaking && attempt < WAKE_RETRIES) {
      setServerState("waking")
      await sleep(wakeDelay(attempt))
      return send(path, opts, attempt + 1, refreshed)
    }
    setServerState("down")
    throw new ApiError(res.status, "server_unavailable", "Scanify is starting up. Please try again in a moment.")
  }
  setServerState("ready")

  if (res.status === 401 && opts.auth !== false && !refreshed && !path.startsWith("/auth/")) {
    const renewed = await refreshSession()
    if (renewed) return send(path, opts, attempt, true)
  }
  if (!res.ok) throw await toApiError(res)
  return res
}

export async function api<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const res = await send(path, opts)
  if (res.status === 204) return undefined as T
  if ((res.headers.get("content-type") ?? "").includes("application/json")) return (await res.json()) as T
  return (await res.text()) as unknown as T
}

export async function apiBlob(path: string): Promise<Blob> {
  return (await send(path, {})).blob()
}

// --- Refresh -------------------------------------------------------------------------

let refreshInFlight: Promise<TokenOut | null> | null = null

async function withRefreshLock<T>(fn: () => Promise<T>): Promise<T> {
  const locks = typeof navigator !== "undefined" ? navigator.locks : undefined
  return locks ? locks.request("scanify-refresh", fn) : fn()
}

/** Exchange the refresh cookie for a new access token. Resolves to null when signed out. */
export function refreshSession(): Promise<TokenOut | null> {
  refreshInFlight ??= withRefreshLock(async () => {
    for (let attempt = 0; attempt < 3; attempt++) {
      try {
        const res = await send("/auth/refresh", { method: "POST", auth: false, retryWhileWaking: true })
        const next = (await res.json()) as TokenOut
        session.set(next)
        return next
      } catch (error) {
        if (error instanceof ApiError && error.code === "session_rotated") {
          await sleep(250) // another tab just rotated the cookie; use the new one
          continue
        }
        // Only an auth answer ends the session; outages and timeouts keep local state.
        if (error instanceof ApiError && error.status === 401) session.set(null)
        return null
      }
    }
    session.set(null)
    return null
  }).finally(() => {
    refreshInFlight = null
  })
  return refreshInFlight
}

/** Ping the API so a sleeping free-tier instance starts booting while the user reads. */
export function warmUp(): Promise<void> {
  return api<unknown>("/health", { auth: false })
    .then(() => undefined)
    .catch(() => undefined)
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message
  if (error instanceof Error && error.name !== "AbortError") return error.message
  return "Something went wrong. Please try again."
}
