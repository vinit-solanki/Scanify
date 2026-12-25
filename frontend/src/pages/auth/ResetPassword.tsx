import { zodResolver } from "@hookform/resolvers/zod"
import { useForm } from "react-hook-form"
import { Link, useNavigate, useSearchParams } from "react-router-dom"
import { toast } from "sonner"
import type { z } from "zod"
import { Spinner } from "@/components/Loader"
import { Button } from "@/components/ui/button"
import { Field } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { api, errorMessage } from "@/lib/api"
import { resetSchema } from "@/lib/validation"
import { AuthShell } from "./AuthShell"

type Values = z.infer<typeof resetSchema>

export function ResetPasswordPage() {
  const [params] = useSearchParams()
  const token = params.get("token") ?? ""
  const navigate = useNavigate()
  const { register, handleSubmit, formState } = useForm<Values>({ resolver: zodResolver(resetSchema) })

  async function onSubmit(values: Values) {
    try {
      await api("/auth/password/reset", { method: "POST", json: { token, password: values.password }, auth: false })
      toast.success("Password updated. Please sign in.")
      navigate("/login", { replace: true })
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  if (!token) {
    return (
      <AuthShell title="Invalid link" subtitle="This password-reset link is incomplete.">
        <Button asChild className="w-full">
          <Link to="/forgot-password">Request a new link</Link>
        </Button>
      </AuthShell>
    )
  }

  return (
    <AuthShell title="Choose a new password">
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        <Field label="New password" htmlFor="password" error={formState.errors.password?.message}>
          <Input id="password" type="password" autoComplete="new-password" autoFocus {...register("password")} />
        </Field>
        <Field label="Confirm password" htmlFor="confirm" error={formState.errors.confirm?.message}>
          <Input id="confirm" type="password" autoComplete="new-password" {...register("confirm")} />
        </Field>
        <Button type="submit" className="w-full" disabled={formState.isSubmitting}>
          {formState.isSubmitting ? <Spinner /> : null} Update password
        </Button>
      </form>
    </AuthShell>
  )
}
