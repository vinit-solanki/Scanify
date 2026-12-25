import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { api } from "./api"
import type { Category, Meta, Mode, Page, Scan, ScanSummary, Stats, Subscription, Usage, User } from "./types"

export const keys = {
  meta: ["meta"] as const,
  scans: ["scans"] as const,
  scanList: (params: ScanListParams) => ["scans", "list", params] as const,
  scan: (id: string) => ["scans", "detail", id] as const,
  stats: ["scans", "stats"] as const,
  usage: ["usage"] as const,
  subscription: ["subscription"] as const,
}

export function useMeta() {
  return useQuery({ queryKey: keys.meta, queryFn: () => api<Meta>("/meta", { auth: false }), staleTime: 10 * 60_000 })
}

export interface ScanListParams {
  q?: string
  mode?: Mode
  category?: Category
  favorite?: boolean
  sort?: "newest" | "oldest" | "score_desc" | "score_asc"
  page?: number
  page_size?: number
}

export function useScanList(params: ScanListParams) {
  return useQuery({
    queryKey: keys.scanList(params),
    queryFn: () => api<Page<ScanSummary>>("/scans", { query: { ...params } }),
    placeholderData: keepPreviousData,
  })
}

export function useScan(id: string | undefined) {
  return useQuery({
    queryKey: keys.scan(id ?? ""),
    queryFn: () => api<Scan>(`/scans/${id}`),
    enabled: Boolean(id),
    // The AI explanation is written in the background: poll until it lands.
    refetchInterval: (query) => (query.state.data?.explanation.status === "pending" ? 2500 : false),
  })
}

export function useStats() {
  return useQuery({ queryKey: keys.stats, queryFn: () => api<Stats>("/scans/stats") })
}

export function useUsage() {
  return useQuery({ queryKey: keys.usage, queryFn: () => api<Usage>("/users/me/usage") })
}

export function useSubscription() {
  return useQuery({ queryKey: keys.subscription, queryFn: () => api<Subscription>("/billing/subscription") })
}

export function useCreateScan() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (input: { image?: File | Blob | null; text?: string; mode: Mode; title?: string }) => {
      const form = new FormData()
      if (input.image) form.append("image", input.image, input.image instanceof File ? input.image.name : "label.jpg")
      if (input.text) form.append("text", input.text)
      form.append("mode", input.mode)
      if (input.title) form.append("title", input.title)
      return api<Scan>("/scans", { method: "POST", form })
    },
    onSuccess: (scan) => {
      qc.setQueryData(keys.scan(scan.id), scan)
      void qc.invalidateQueries({ queryKey: keys.scans })
      void qc.invalidateQueries({ queryKey: keys.usage })
    },
  })
}

export function useUpdateScan(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (patch: { title?: string; is_favorite?: boolean; mode?: Mode }) =>
      api<Scan>(`/scans/${id}`, { method: "PATCH", json: patch }),
    onMutate: async (patch) => {
      await qc.cancelQueries({ queryKey: keys.scan(id) })
      const previous = qc.getQueryData<Scan>(keys.scan(id))
      if (previous && patch.is_favorite !== undefined) {
        qc.setQueryData<Scan>(keys.scan(id), { ...previous, is_favorite: patch.is_favorite })
      }
      return { previous }
    },
    onError: (_error, _patch, context) => {
      if (context?.previous) qc.setQueryData(keys.scan(id), context.previous)
    },
    onSuccess: (scan) => {
      qc.setQueryData(keys.scan(id), scan)
      void qc.invalidateQueries({ queryKey: ["scans", "list"] })
      void qc.invalidateQueries({ queryKey: keys.stats })
    },
  })
}

export function useDeleteScan() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => api<void>(`/scans/${id}`, { method: "DELETE" }),
    onSuccess: (_data, id) => {
      qc.removeQueries({ queryKey: keys.scan(id) })
      void qc.invalidateQueries({ queryKey: keys.scans })
    },
  })
}

export function useToggleFavorite() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, value }: { id: string; value: boolean }) =>
      api<Scan>(`/scans/${id}`, { method: "PATCH", json: { is_favorite: value } }),
    onSuccess: (scan) => {
      qc.setQueryData(keys.scan(scan.id), scan)
      void qc.invalidateQueries({ queryKey: ["scans", "list"] })
      void qc.invalidateQueries({ queryKey: keys.stats })
    },
  })
}

export function useUpdateProfile() {
  return useMutation({
    mutationFn: (patch: Partial<Pick<User, "full_name" | "preferences">>) =>
      api<User>("/users/me", { method: "PATCH", json: patch }),
  })
}
