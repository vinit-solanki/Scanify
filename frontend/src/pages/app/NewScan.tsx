import { Lightbulb, Zap } from "lucide-react"
import { useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import { toast } from "sonner"
import { useAuth } from "@/auth/AuthProvider"
import { PageHeader } from "@/components/PageHeader"
import { ScanInput } from "@/components/ScanInput"
import { Button } from "@/components/ui/button"
import { ApiError, errorMessage } from "@/lib/api"
import { useCreateScan, useMeta, useUsage } from "@/lib/queries"

const TIPS = [
  "Fill the frame with the nutrition table and the ingredient list.",
  "Use daylight or a bright room and avoid glare on glossy packs.",
  "Hold the phone parallel to the label; flatten crinkled packets.",
  "Two photos? Scan the nutrition side; paste the ingredients as text if needed.",
]

export function NewScanPage() {
  const { user } = useAuth()
  const meta = useMeta()
  const usage = useUsage()
  const create = useCreateScan()
  const navigate = useNavigate()
  const [quotaHit, setQuotaHit] = useState(false)
  const remaining = usage.data ? usage.data.scans_limit - usage.data.scans_used : null

  return (
    <>
      <PageHeader
        title="New scan"
        description={
          remaining !== null ? `${remaining} of ${usage.data?.scans_limit} scans left this month.` : "Photo or text, scored for your goal."
        }
      />
      <div className="grid gap-6 lg:grid-cols-[1.5fr_1fr]">
        <div className="rounded-2xl border border-border bg-card/60 p-5 sm:p-6">
          {quotaHit || remaining === 0 ? (
            <div className="mb-5 flex flex-col gap-3 rounded-xl border border-amber-300/30 bg-amber-400/10 p-4 text-sm sm:flex-row sm:items-center sm:justify-between">
              <span>You've used all your scans for this month.</span>
              <Button asChild size="sm">
                <Link to="/app/billing">
                  <Zap /> Upgrade to Pro
                </Link>
              </Button>
            </div>
          ) : null}
          <ScanInput
            defaultMode={user?.preferences.default_mode ?? "general"}
            maxMb={meta.data?.limits.max_upload_mb}
            maxChars={meta.data?.limits.max_text_chars}
            busy={create.isPending}
            onSubmit={(value) =>
              create.mutate(
                { image: value.image, text: value.text, mode: value.mode },
                {
                  onSuccess: (scan) => navigate(`/app/scans/${scan.id}`),
                  onError: (error) => {
                    if (error instanceof ApiError && error.code === "quota_exceeded") setQuotaHit(true)
                    toast.error(errorMessage(error))
                  },
                },
              )
            }
          />
        </div>
        <aside className="space-y-4">
          <div className="rounded-2xl border border-border bg-card/40 p-5">
            <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold">
              <Lightbulb className="size-4 text-primary" /> For the best results
            </h2>
            <ul className="space-y-2.5 text-sm text-muted-foreground">
              {TIPS.map((tip) => (
                <li key={tip} className="flex gap-2">
                  <span className="mt-2 size-1 shrink-0 rounded-full bg-primary" />
                  {tip}
                </li>
              ))}
            </ul>
          </div>
          {user && user.preferences.allergens.length === 0 ? (
            <div className="rounded-2xl border border-primary/20 bg-primary/5 p-5 text-sm">
              <p>
                Tell us your allergens and diet once and we'll flag them on every scan.{" "}
                <Link to="/app/settings" className="font-medium text-primary hover:underline">
                  Set preferences
                </Link>
              </p>
            </div>
          ) : null}
        </aside>
      </div>
    </>
  )
}
