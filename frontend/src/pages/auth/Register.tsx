import { zodResolver } from "@hookform/resolvers/zod"
import { useForm } from "react-hook-form"
import { Link, useNavigate } from "react-router-dom"
import { toast } from "sonner"
import type { z } from "zod"
import { useAuth } from "@/auth/AuthProvider"
import { Spinner } from "@/components/Loader"
import { Button } from "@/components/ui/button"
import { Field } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { ApiError, errorMessage } from "@/lib/api"
import { registerSchema } from "@/lib/validation"
import { AuthShell } from "./AuthShell"

type Values = z.input<typeof registerSchema>

export function RegisterPage() {
  const { register: signUp } = useAuth()
  const navigate = useNavigate()
  const { register, handleSubmit, formState, setError } = useForm<Values>({ resolver: zodResolver(registerSchema) })

  async function onSubmit(values: Values) {
    try {
      await signUp({ email: values.email, password: values.password, full_name: values.full_name ?? "" })
      toast.success("Your account is ready. Let's scan something!")
      navigate("/app/scan", { replace: true })
    } catch (error) {
      if (error instanceof ApiError && error.code === "email_taken") {
        setError("email", { message: "An account with this email already exists." })
      } else toast.error(errorMessage(error))
    }
  }

  return (
    <AuthShell
      title="Create your account"
      subtitle="Free forever plan. No card required."
      footer={
        <>
          Already have an account?{" "}
          <Link to="/login" className="font-medium text-primary hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        <Field label="Name (optional)" htmlFor="full_name" error={formState.errors.full_name?.message}>
          <Input id="full_name" autoComplete="name" autoFocus {...register("full_name")} />
        </Field>
        <Field label="Email" htmlFor="email" error={formState.errors.email?.message}>
          <Input id="email" type="email" autoComplete="email" aria-invalid={!!formState.errors.email} {...register("email")} />
        </Field>
        <Field
          label="Password"
          htmlFor="password"
          error={formState.errors.password?.message}
          hint="At least 8 characters, mixing letters with numbers or symbols."
        >
          <Input id="password" type="password" autoComplete="new-password" aria-invalid={!!formState.errors.password} {...register("password")} />
        </Field>
        <Button type="submit" className="w-full" disabled={formState.isSubmitting}>
          {formState.isSubmitting ? <Spinner /> : null} Create account
        </Button>
        <p className="text-center text-xs text-muted-foreground">
          Scanify provides general nutrition information, not medical advice.
        </p>
      </form>
    </AuthShell>
  )
}
