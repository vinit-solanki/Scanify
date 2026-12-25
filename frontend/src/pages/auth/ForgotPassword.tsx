import { zodResolver } from "@hookform/resolvers/zod"
import { MailCheck } from "lucide-react"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { Link } from "react-router-dom"
import { toast } from "sonner"
import type { z } from "zod"
import { Spinner } from "@/components/Loader"
import { Button } from "@/components/ui/button"
import { Field } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { api, errorMessage } from "@/lib/api"
import { useMeta } from "@/lib/queries"
import { forgotSchema } from "@/lib/validation"
import { AuthShell } from "./AuthShell"

type Values = z.infer<typeof forgotSchema>

export function ForgotPasswordPage() {
  const [sentTo, setSentTo] = useState<string | null>(null)
  const meta = useMeta()
  const emailDisabled = meta.data?.features.password_reset_email === false
  const { register, handleSubmit, formState } = useForm<Values>({ resolver: zodResolver(forgotSchema) })

  async function onSubmit(values: Values) {
    try {
      await api("/auth/password/forgot", { method: "POST", json: values, auth: false })
      setSentTo(values.email)
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  return (
    <AuthShell
      title={sentTo ? "Check your inbox" : "Reset your password"}
      subtitle={sentTo ? undefined : "We'll email you a link to choose a new password."}
      footer={
        <Link to="/login" className="font-medium text-primary hover:underline">
          Back to sign in
        </Link>
      }
    >
      {emailDisabled ? (
        <p className="text-center text-sm text-muted-foreground">
          Password reset by email isn't set up on this server yet. Please contact support to regain access.
        </p>
      ) : sentTo ? (
        <div className="space-y-3 text-center text-sm text-muted-foreground">
          <MailCheck className="mx-auto size-10 text-primary" />
          <p>
            If an account exists for <strong className="text-foreground">{sentTo}</strong>, a reset link is on its way. It
            expires in one hour.
          </p>
        </div>
      ) : (
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
          <Field label="Email" htmlFor="email" error={formState.errors.email?.message}>
            <Input id="email" type="email" autoComplete="email" autoFocus {...register("email")} />
          </Field>
          <Button type="submit" className="w-full" disabled={formState.isSubmitting}>
            {formState.isSubmitting ? <Spinner /> : null} Send reset link
          </Button>
        </form>
      )}
    </AuthShell>
  )
}
