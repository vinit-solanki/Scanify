import { scoreTone, TONE } from "@/lib/format"
import { cn } from "@/lib/utils"

export function ScoreRing({
  score,
  size = 132,
  stroke = 10,
  label,
  className,
}: {
  score: number
  size?: number
  stroke?: number
  label?: string
  className?: string
}) {
  const tone = TONE[scoreTone(score)]
  const radius = (size - stroke) / 2
  const circumference = 2 * Math.PI * radius
  const offset = circumference * (1 - Math.max(0, Math.min(100, score)) / 100)
  return (
    <div
      className={cn("relative inline-grid place-items-center", className)}
      style={{ width: size, height: size }}
      role="img"
      aria-label={`Score ${score} out of 100${label ? `, ${label}` : ""}`}
    >
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={radius} stroke="rgba(255,255,255,0.08)" strokeWidth={stroke} fill="none" />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke={tone.stroke}
          strokeWidth={stroke}
          strokeLinecap="round"
          fill="none"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          style={{ transition: "stroke-dashoffset 700ms ease" }}
        />
      </svg>
      <div className="absolute inset-0 grid place-items-center text-center">
        <div>
          <div className={cn("font-bold tabular-nums leading-none", tone.text)} style={{ fontSize: size * 0.3 }}>
            {score}
          </div>
          {label ? <div className="mt-1 text-xs font-medium text-muted-foreground">{label}</div> : null}
        </div>
      </div>
    </div>
  )
}

export function ScorePill({ score, className }: { score: number; className?: string }) {
  const tone = TONE[scoreTone(score)]
  return (
    <span
      className={cn(
        "inline-flex min-w-10 items-center justify-center rounded-md px-2 py-0.5 text-sm font-bold tabular-nums ring-1",
        tone.bg,
        tone.text,
        tone.ring,
        className,
      )}
    >
      {score}
    </span>
  )
}
