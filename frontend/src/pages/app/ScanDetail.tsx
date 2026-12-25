import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Check, Heart, Image as ImageIcon, Pencil, RefreshCw, Trash2, Type, X } from "lucide-react"
import { useState } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"
import { toast } from "sonner"
import { FullPageLoader } from "@/components/Loader"
import { EmptyState } from "@/components/PageHeader"
import { ReportView } from "@/components/report/ReportView"
import { Button } from "@/components/ui/button"
import { ConfirmDialog } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { api, ApiError, errorMessage } from "@/lib/api"
import { formatDate } from "@/lib/format"
import { keys, useDeleteScan, useScan, useUpdateScan } from "@/lib/queries"
import type { Mode, Scan } from "@/lib/types"
import { cn } from "@/lib/utils"

function TitleEditor({ scan }: { scan: Scan }) {
  const update = useUpdateScan(scan.id)
  const [editing, setEditing] = useState(false)
  const [value, setValue] = useState(scan.title)

  function save() {
    const title = value.trim()
    if (!title || title === scan.title) return setEditing(false)
    update.mutate({ title }, { onSuccess: () => setEditing(false), onError: (e) => toast.error(errorMessage(e)) })
  }

  if (!editing) {
    return (
      <button
        onClick={() => {
          setValue(scan.title)
          setEditing(true)
        }}
        className="group flex items-center gap-2 text-left" title="Rename">
        <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">{scan.title}</h1>
        <Pencil className="size-4 text-muted-foreground opacity-0 transition group-hover:opacity-100" />
      </button>
    )
  }
  return (
    <form
      className="flex items-center gap-2"
      onSubmit={(e) => {
        e.preventDefault()
        save()
      }}
    >
      <Input value={value} onChange={(e) => setValue(e.target.value)} maxLength={160} autoFocus className="h-9 text-base" />
      <Button size="icon-sm" type="submit" aria-label="Save title" disabled={update.isPending}>
        <Check />
      </Button>
      <Button size="icon-sm" variant="ghost" type="button" aria-label="Cancel" onClick={() => setEditing(false)}>
        <X />
      </Button>
    </form>
  )
}

export function ScanDetailPage() {
  const { id = "" } = useParams()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const { data: scan, isLoading, error } = useScan(id)
  const update = useUpdateScan(id)
  const remove = useDeleteScan()
  const [pendingMode, setPendingMode] = useState<Mode | null>(null)
  const [confirmDelete, setConfirmDelete] = useState(false)

  const reanalyze = useMutation({
    mutationFn: () => api<Scan>(`/scans/${id}/reanalyze`, { method: "POST" }),
    onSuccess: (next) => {
      qc.setQueryData(keys.scan(id), next)
      toast.success("Re-analysed with the latest engine")
    },
    onError: (e) => toast.error(errorMessage(e)),
  })

  if (isLoading) return <FullPageLoader label="Loading scan…" />
  if (error || !scan) {
    const notFound = error instanceof ApiError && (error.status === 404 || error.status === 422)
    return (
      <EmptyState
        icon={<X className="size-6" />}
        title={notFound ? "Scan not found" : "Couldn't load this scan"}
        description={notFound ? "It may have been deleted." : errorMessage(error)}
        action={
          <Button asChild variant="outline">
            <Link to="/app/history">Back to history</Link>
          </Button>
        }
      />
    )
  }

  const mode = pendingMode ?? scan.mode

  function changeMode(next: Mode) {
    if (next === scan?.mode) return
    setPendingMode(next) // the report already holds every goal's score: switch instantly
    update.mutate({ mode: next }, { onSettled: () => setPendingMode(null), onError: (e) => toast.error(errorMessage(e)) })
  }

  return (
    <div className="space-y-4">
      <Link to="/app/history" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" /> History
      </Link>
      <ReportView
        report={scan.report}
        explanation={scan.explanation}
        mode={mode}
        onModeChange={changeMode}
        modeBusy={update.isPending}
        rawText={scan.raw_text}
        header={
          <div className="relative mb-6 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
            <div className="space-y-1">
              <TitleEditor scan={scan} />
              <div className="flex items-center gap-2 text-xs text-muted-foreground">
                {scan.source === "image" ? <ImageIcon className="size-3.5" /> : <Type className="size-3.5" />}
                {scan.source === "image" ? "Photo scan" : "Text scan"} · {formatDate(scan.created_at, { dateStyle: "medium", timeStyle: "short" })}
              </div>
            </div>
            <div className="flex gap-1.5">
              <Button
                variant="outline"
                size="icon-sm"
                aria-label={scan.is_favorite ? "Remove from favourites" : "Add to favourites"}
                aria-pressed={scan.is_favorite}
                onClick={() => update.mutate({ is_favorite: !scan.is_favorite })}
              >
                <Heart className={cn(scan.is_favorite && "fill-rose-400 text-rose-400")} />
              </Button>
              <Button
                variant="outline"
                size="icon-sm"
                aria-label="Re-analyse"
                title="Re-analyse with the latest engine"
                disabled={reanalyze.isPending}
                onClick={() => reanalyze.mutate()}
              >
                <RefreshCw className={cn(reanalyze.isPending && "animate-spin")} />
              </Button>
              <Button variant="outline" size="icon-sm" aria-label="Delete scan" onClick={() => setConfirmDelete(true)}>
                <Trash2 />
              </Button>
            </div>
          </div>
        }
      />
      <ConfirmDialog
        open={confirmDelete}
        title="Delete this scan?"
        description="It will be removed from your history. This can't be undone."
        confirmLabel="Delete"
        destructive
        busy={remove.isPending}
        onClose={() => setConfirmDelete(false)}
        onConfirm={() =>
          remove.mutate(scan.id, {
            onSuccess: () => {
              toast.success("Scan deleted")
              navigate("/app/history", { replace: true })
            },
            onError: (e) => toast.error(errorMessage(e)),
          })
        }
      />
    </div>
  )
}
