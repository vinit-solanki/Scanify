import { Component, type ErrorInfo, type ReactNode } from "react"
import { Button } from "./ui/button"

/** Keeps a rendering bug in one page from blanking the whole app. */
export class ErrorBoundary extends Component<{ children: ReactNode; resetKey?: string }, { error: Error | null }> {
  state = { error: null as Error | null }

  static getDerivedStateFromError(error: Error) {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("UI error", error, info.componentStack)
  }

  componentDidUpdate(prev: { resetKey?: string }) {
    if (this.state.error && prev.resetKey !== this.props.resetKey) this.setState({ error: null })
  }

  render() {
    if (!this.state.error) return this.props.children
    return (
      <div role="alert" className="grid min-h-[50vh] place-items-center px-4 text-center">
        <div className="space-y-3">
          <h1 className="text-lg font-semibold">Something went wrong on this page.</h1>
          <p className="text-sm text-muted-foreground">Try again, or go back. If it keeps happening, please let us know.</p>
          <Button onClick={() => window.location.reload()}>Reload</Button>
        </div>
      </div>
    )
  }
}
