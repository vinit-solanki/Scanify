import { Link } from "react-router-dom"
import { Button } from "@/components/ui/button"

export function NotFoundPage() {
  return (
    <div className="grid min-h-[70vh] place-items-center px-4 text-center">
      <div className="space-y-4">
        <div className="text-gradient text-7xl font-bold">404</div>
        <h1 className="text-xl font-semibold">This page isn't on the label.</h1>
        <p className="text-sm text-muted-foreground">The link may be broken or the page may have moved.</p>
        <Button asChild>
          <Link to="/">Back home</Link>
        </Button>
      </div>
    </div>
  )
}
