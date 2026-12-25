import { CloudOff, Coffee } from "lucide-react"
import { useEffect, useState } from "react"
import { server, type ServerState } from "@/lib/api"

export function useServerState(): ServerState {
  const [state, setState] = useState<ServerState>(server.state)
  useEffect(() => server.subscribe(setState), [])
  return state
}

/** Free hosting sleeps when idle; tell people why the first request is slow. */
export function ServerStatusBanner() {
  const state = useServerState()
  if (state !== "waking" && state !== "down") return null
  return (
    <div
      role="status"
      className="fixed inset-x-0 top-0 z-50 flex items-center justify-center gap-2 border-b border-amber-300/20 bg-amber-950/90 px-4 py-2 text-center text-xs text-amber-100 backdrop-blur"
    >
      {state === "waking" ? (
        <>
          <Coffee className="size-4 shrink-0" />
          Waking up the Scanify server (free hosting naps when idle). This can take up to a minute…
        </>
      ) : (
        <>
          <CloudOff className="size-4 shrink-0" />
          Can't reach the server right now. We'll keep trying when you retry.
        </>
      )}
    </div>
  )
}
