import { useId } from "react"
import { Link } from "react-router-dom"
import { cn } from "@/lib/utils"

export function LogoMark({ className }: { className?: string }) {
  // Unique per instance: a shared id would resolve to the first copy, which may be hidden.
  const gradientId = useId()
  return (
    <svg viewBox="0 0 64 64" aria-hidden className={cn("size-8", className)}>
      <defs>
        <linearGradient id={gradientId} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#34d399" />
          <stop offset="1" stopColor="#22d3ee" />
        </linearGradient>
      </defs>
      <rect width="64" height="64" rx="16" fill="#0b1f1a" />
      <path
        d="M18 24v-6h6M46 24v-6h-6M18 40v6h6M46 40v6h-6"
        stroke={`url(#${gradientId})`}
        strokeWidth="4"
        strokeLinecap="round"
        strokeLinejoin="round"
        fill="none"
      />
      <path d="M24 32h16" stroke={`url(#${gradientId})`} strokeWidth="4" strokeLinecap="round" />
    </svg>
  )
}

export function Logo({ to = "/", className }: { to?: string; className?: string }) {
  return (
    <Link to={to} className={cn("inline-flex items-center gap-2.5 font-semibold tracking-tight", className)}>
      <LogoMark />
      <span className="text-lg">Scanify</span>
    </Link>
  )
}
