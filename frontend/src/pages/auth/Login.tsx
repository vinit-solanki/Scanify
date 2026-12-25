import { zodResolver } from "@hookform/resolvers/zod"
import { useForm } from "react-hook-form"
import { Link, useLocation, useNavigate } from "react-router-dom"
import { toast } from "sonner"
import type { z } from "zod"
import { useAuth } from "@/auth/AuthProvider"
import { Spinner } from "@/components/Loader"
import { Button } from "@/components/ui/button"
import { Field } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { errorMessage } from "@/lib/api"
import { loginSchema } from "@/lib/validation"
import { AuthShell } from "./AuthShell"

type Values = z.infer<typeof loginSchema>

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from ?? "/app"
  const { register, handleSubmit, formState } = useForm<Values>({ resolver: zodResolver(loginSchema) })

  async function onSubmit(values: Values) {
    try {
      const user = await login(values.email, values.password)
      toast.success(`Welcome back${user.full_name ? `, ${user.full_name.split(" ")[0]}` : ""}!`)
      navigate(from, { replace: true })
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  return (
    <AuthShell
      title="Welcome back"
      subtitle="Sign in to your Scanify account"
      footer={
        <>
          New to Scanify?{" "}
          <Link to="/register" className="font-medium text-primary hover:underline">
            Create a free account
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        <Field label="Email" htmlFor="email" error={formState.errors.email?.message}>
          <Input id="email" type="email" autoComplete="email" autoFocus aria-invalid={!!formState.errors.email} {...register("email")} />
        </Field>
        <Field label="Password" htmlFor="password" error={formState.errors.password?.message}>
          <Input id="password" type="password" autoComplete="current-password" aria-invalid={!!formState.errors.password} {...register("password")} />
        </Field>
        <div className="text-right">
          <Link to="/forgot-password" className="text-xs text-muted-foreground hover:text-foreground">
            Forgot your password?
          </Link>
        </div>
        <Button type="submit" className="w-full" disabled={formState.isSubmitting}>
          {formState.isSubmitting ? <Spinner /> : null} Sign in
        </Button>
      </form>
    </AuthShell>
  )
}
