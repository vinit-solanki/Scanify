import { ChevronLeft, ChevronRight, Heart, Image as ImageIcon, Search, ShieldAlert, Trash2, Type } from "lucide-react"
import { useState } from "react"
import { Link, useSearchParams } from "react-router-dom"
import { toast } from "sonner"
import { EmptyState, PageHeader } from "@/components/PageHeader"
import { ScorePill } from "@/components/ScoreRing"
import { Button } from "@/components/ui/button"
import { ConfirmDialog } from "@/components/ui/dialog"
import { Select, Skeleton } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { useDebounced } from "@/hooks/useDebounced"
import { errorMessage } from "@/lib/api"
import { MODE_SHORT, NUTRI_COLORS, relativeTime } from "@/lib/format"
import { useDeleteScan, useScanList, useToggleFavorite, type ScanListParams } from "@/lib/queries"
import type { Category, Mode, ScanSummary } from "@/lib/types"
import { cn } from "@/lib/utils"

const PAGE_SIZE = 15

function Row({ scan, onDelete }: { scan: ScanSummary; onDelete: () => void }) {
  const favorite = useToggleFavorite()
  return (
    <li className="group flex items-center gap-3 px-4 py-3 transition hover:bg-white/[0.02]">
      <ScorePill score={scan.score} />
      <Link to={`/app/scans/${scan.id}`} className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className="truncate text-sm font-medium group-hover:text-primary">{scan.title}</span>
          {scan.alerts ? <ShieldAlert className="size-3.5 shrink-0 text-rose-300" aria-label="Personal alert" /> : null}
        </div>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          {scan.source === "image" ? <ImageIcon className="size-3" /> : <Type className="size-3" />}
          <span>{MODE_SHORT[scan.mode]}</span>
          <span>·</span>
          <span>{relativeTime(scan.created_at)}</span>
          {scan.top_concern ? <span className="hidden truncate sm:inline">· {scan.top_concern}</span> : null}
        </div>
      </Link>
      {scan.nutri_grade ? (
        <span className={cn("hidden size-6 place-items-center rounded text-xs font-bold sm:grid", NUTRI_COLORS[scan.nutri_grade])} title="Nutri-Score">
          {scan.nutri_grade}
        </span>
      ) : null}
      <Button
        variant="ghost"
        size="icon-sm"
        aria-label={scan.is_favorite ? "Remove from favourites" : "Add to favourites"}
        aria-pressed={scan.is_favorite}
        disabled={favorite.isPending}
        onClick={() => favorite.mutate({ id: scan.id, value: !scan.is_favorite })}
      >
        <Heart className={cn(scan.is_favorite && "fill-rose-400 text-rose-400")} />
      </Button>
      <Button variant="ghost" size="icon-sm" aria-label="Delete scan" onClick={onDelete} className="text-muted-foreground">
        <Trash2 />
      </Button>
    </li>
  )
}

export function HistoryPage() {
  const [params, setParams] = useSearchParams()
  const [search, setSearch] = useState(params.get("q") ?? "")
  const q = useDebounced(search.trim(), 300)
  const [toDelete, setToDelete] = useState<ScanSummary | null>(null)
  const remove = useDeleteScan()

  const filters: ScanListParams = {
    q: q || undefined,
    mode: (params.get("mode") as Mode) || undefined,
    category: (params.get("category") as Category) || undefined,
    favorite: params.get("favorite") === "1" ? true : undefined,
    sort: (params.get("sort") as ScanListParams["sort"]) || "newest",
    page: Number(params.get("page") ?? 1),
    page_size: PAGE_SIZE,
  }
  const { data, isLoading, isFetching } = useScanList(filters)
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1
  const filtered = Boolean(filters.q || filters.mode || filters.category || filters.favorite)

  function setFilter(key: string, value: string | null) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key !== "page") next.delete("page")
    setParams(next, { replace: true })
  }

  return (
    <>
      <PageHeader
        title="History"
        description={data ? `${data.total} scan${data.total === 1 ? "" : "s"}${filtered ? " match your filters" : ""}` : undefined}
        actions={
          <Button asChild>
            <Link to="/app/scan">New scan</Link>
          </Button>
        }
      />
      <div className="mb-4 grid gap-2 sm:grid-cols-[1fr_auto_auto_auto_auto]">
        <div className="relative">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search}
            onChange={(e) => {
              setSearch(e.target.value)
              setFilter("page", null)
            }}
            placeholder="Search products or ingredients…"
            className="pl-9"
            aria-label="Search scans"
          />
        </div>
        <Select value={filters.mode ?? ""} onChange={(e) => setFilter("mode", e.target.value || null)} aria-label="Goal">
          <option value="">All goals</option>
          <option value="general">General</option>
          <option value="diabetes">Diabetes</option>
          <option value="weight_loss">Weight loss</option>
        </Select>
        <Select value={filters.category ?? ""} onChange={(e) => setFilter("category", e.target.value || null)} aria-label="Category">
          <option value="">All scores</option>
          <option value="Excellent">Excellent</option>
          <option value="Good">Good</option>
          <option value="Fair">Fair</option>
          <option value="Poor">Poor</option>
        </Select>
        <Select value={filters.sort} onChange={(e) => setFilter("sort", e.target.value)} aria-label="Sort">
          <option value="newest">Newest first</option>
          <option value="oldest">Oldest first</option>
          <option value="score_desc">Best score</option>
          <option value="score_asc">Worst score</option>
        </Select>
        <Button
          variant={filters.favorite ? "default" : "outline"}
          onClick={() => setFilter("favorite", filters.favorite ? null : "1")}
          aria-pressed={!!filters.favorite}
        >
          <Heart className={cn(filters.favorite && "fill-current")} /> Favourites
        </Button>
      </div>

      {isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 6 }, (_, i) => (
            <Skeleton key={i} className="h-14" />
          ))}
        </div>
      ) : !data || data.items.length === 0 ? (
        <EmptyState
          icon={<Search className="size-6" />}
          title={filtered ? "No scans match" : "No scans yet"}
          description={filtered ? "Try a different search or clear the filters." : "Your scanned labels will appear here."}
          action={
            filtered ? (
              <Button
                variant="outline"
                onClick={() => {
                  setSearch("")
                  setParams(new URLSearchParams(), { replace: true })
                }}
              >
                Clear filters
              </Button>
            ) : (
              <Button asChild>
                <Link to="/app/scan">Scan a label</Link>
              </Button>
            )
          }
        />
      ) : (
        <>
          <ul className={cn("divide-y divide-border/60 overflow-hidden rounded-xl border border-border bg-card/50", isFetching && "opacity-70")}>
            {data.items.map((scan) => (
              <Row key={scan.id} scan={scan} onDelete={() => setToDelete(scan)} />
            ))}
          </ul>
          {pages > 1 ? (
            <div className="mt-4 flex items-center justify-between text-sm">
              <Button variant="outline" size="sm" disabled={filters.page === 1} onClick={() => setFilter("page", String((filters.page ?? 1) - 1))}>
                <ChevronLeft /> Previous
              </Button>
              <span className="text-muted-foreground tabular-nums">
                Page {filters.page} of {pages}
              </span>
              <Button variant="outline" size="sm" disabled={(filters.page ?? 1) >= pages} onClick={() => setFilter("page", String((filters.page ?? 1) + 1))}>
                Next <ChevronRight />
              </Button>
            </div>
          ) : null}
        </>
      )}

      <ConfirmDialog
        open={toDelete !== null}
        title="Delete this scan?"
        description={toDelete ? `“${toDelete.title}” will be removed from your history.` : undefined}
        confirmLabel="Delete"
        destructive
        busy={remove.isPending}
        onClose={() => setToDelete(null)}
        onConfirm={() =>
          toDelete &&
          remove.mutate(toDelete.id, {
            onSuccess: () => {
              toast.success("Scan deleted")
              setToDelete(null)
            },
            onError: (e) => toast.error(errorMessage(e)),
          })
        }
      />
    </>
  )
}
