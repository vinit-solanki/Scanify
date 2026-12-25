import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation } from "@tanstack/react-query"
import { useState, type ReactNode } from "react"
import { useForm } from "react-hook-form"
import { useNavigate } from "react-router-dom"
import { toast } from "sonner"
import type { z } from "zod"
import { useAuth } from "@/auth/AuthProvider"
import { Spinner } from "@/components/Loader"
import { PageHeader } from "@/components/PageHeader"
import { Button } from "@/components/ui/button"
import { ConfirmDialog } from "@/components/ui/dialog"
import { Field, Select } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { api, errorMessage, session } from "@/lib/api"
import { useMeta, useUpdateProfile } from "@/lib/queries"
import type { Diet, Mode, Preferences } from "@/lib/types"
import { changePasswordSchema } from "@/lib/validation"
import { cn } from "@/lib/utils"

function Card({ title, description, children }: { title: string; description?: string; children: ReactNode }) {
  return (
    <section className="rounded-2xl border border-border bg-card/60 p-5 sm:p-6">
      <h2 className="font-semibold">{title}</h2>
      {description ? <p className="mt-1 text-sm text-muted-foreground">{description}</p> : null}
      <div className="mt-5">{children}</div>
    </section>
  )
}

function ProfileAndPreferences() {
  const { user, setUser } = useAuth()
  const meta = useMeta()
  const update = useUpdateProfile()
  const [name, setName] = useState(user?.full_name ?? "")
  const [prefs, setPrefs] = useState<Preferences>(user?.preferences ?? { default_mode: "general", allergens: [], diet: "none" })

  const dirty = user && (name !== user.full_name || JSON.stringify(prefs) !== JSON.stringify(user.preferences))

  function toggleAllergen(code: string) {
    setPrefs((p) => ({
      ...p,
      allergens: p.allergens.includes(code) ? p.allergens.filter((a) => a !== code) : [...p.allergens, code],
    }))
  }

  function save() {
    update.mutate(
      { full_name: name.trim(), preferences: prefs },
      {
        onSuccess: (next) => {
          setUser(next)
          toast.success("Preferences saved. New scans will use them.")
        },
        onError: (e) => toast.error(errorMessage(e)),
      },
    )
  }

  return (
    <Card title="Profile & preferences" description="Used to personalise every scan: alerts for your allergens and diet, and your default goal.">
      <div className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Name" htmlFor="name">
            <Input id="name" value={name} onChange={(e) => setName(e.target.value)} maxLength={120} />
          </Field>
          <Field label="Email" htmlFor="email" hint="Contact support to change your email.">
            <Input id="email" value={user?.email ?? ""} disabled />
          </Field>
          <Field label="Default goal" htmlFor="mode">
            <Select id="mode" value={prefs.default_mode} onChange={(e) => setPrefs({ ...prefs, default_mode: e.target.value as Mode })}>
              {(meta.data?.modes ?? []).map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Diet" htmlFor="diet">
            <Select id="diet" value={prefs.diet} onChange={(e) => setPrefs({ ...prefs, diet: e.target.value as Diet })}>
              {(meta.data?.diets ?? []).map((d) => (
                <option key={d.id} value={d.id}>
                  {d.label}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        <fieldset className="space-y-2">
          <legend className="text-sm font-medium">Allergens to warn me about</legend>
          <div className="flex flex-wrap gap-2">
            {(meta.data?.allergens ?? []).map((a) => {
              const on = prefs.allergens.includes(a.id)
              return (
                <button
                  key={a.id}
                  type="button"
                  aria-pressed={on}
                  onClick={() => toggleAllergen(a.id)}
                  className={cn(
                    "rounded-full px-3 py-1.5 text-sm ring-1 transition",
                    on ? "bg-rose-400/15 text-rose-100 ring-rose-400/40" : "bg-white/[0.03] text-muted-foreground ring-white/10 hover:text-foreground",
                  )}
                >
                  {a.label}
                </button>
              )
            })}
          </div>
        </fieldset>
        <div className="flex justify-end">
          <Button onClick={save} disabled={!dirty || update.isPending}>
            {update.isPending ? <Spinner /> : null} Save changes
          </Button>
        </div>
      </div>
    </Card>
  )
}

type PasswordValues = z.infer<typeof changePasswordSchema>

function ChangePassword() {
  const { register, handleSubmit, formState, reset } = useForm<PasswordValues>({ resolver: zodResolver(changePasswordSchema) })
  async function onSubmit(values: PasswordValues) {
    try {
      await api("/users/me/password", {
        method: "POST",
        json: { current_password: values.current_password, new_password: values.new_password },
      })
      toast.success("Password changed")
      reset()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }
  return (
    <Card title="Password">
      <form onSubmit={handleSubmit(onSubmit)} className="grid gap-4 sm:grid-cols-3" noValidate>
        <Field label="Current password" htmlFor="current_password" error={formState.errors.current_password?.message}>
          <Input id="current_password" type="password" autoComplete="current-password" {...register("current_password")} />
        </Field>
        <Field label="New password" htmlFor="new_password" error={formState.errors.new_password?.message}>
          <Input id="new_password" type="password" autoComplete="new-password" {...register("new_password")} />
        </Field>
        <Field label="Confirm" htmlFor="confirm" error={formState.errors.confirm?.message}>
          <Input id="confirm" type="password" autoComplete="new-password" {...register("confirm")} />
        </Field>
        <div className="sm:col-span-3 flex justify-end">
          <Button type="submit" variant="outline" disabled={formState.isSubmitting}>
            {formState.isSubmitting ? <Spinner /> : null} Update password
          </Button>
        </div>
      </form>
    </Card>
  )
}

function DangerZone() {
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [password, setPassword] = useState("")
  const remove = useMutation({
    mutationFn: () => api("/users/me", { method: "DELETE", json: { password } }),
    onSuccess: () => {
      session.set(null)
      toast.success("Your account and all scans were deleted.")
      navigate("/", { replace: true })
    },
    onError: (e) => toast.error(errorMessage(e)),
  })
  return (
    <section className="rounded-2xl border border-rose-400/20 bg-rose-500/5 p-5 sm:p-6">
      <h2 className="font-semibold text-rose-100">Delete account</h2>
      <p className="mt-1 text-sm text-muted-foreground">Permanently deletes your account, preferences and every scan.</p>
      <Button variant="destructive" className="mt-4" onClick={() => setOpen(true)}>
        Delete my account
      </Button>
      <ConfirmDialog
        open={open}
        title="Delete your account?"
        description="This permanently deletes your account and all scans. It can't be undone."
        confirmLabel="Delete forever"
        destructive
        busy={remove.isPending}
        onClose={() => {
          setOpen(false)
          setPassword("")
        }}
        onConfirm={() => password && remove.mutate()}
      >
        <Field label="Confirm with your password" htmlFor="delete-password">
          <Input id="delete-password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
        </Field>
      </ConfirmDialog>
    </section>
  )
}

export function SettingsPage() {
  return (
    <>
      <PageHeader title="Settings" />
      <div className="space-y-6">
        <ProfileAndPreferences />
        <ChangePassword />
        <DangerZone />
      </div>
    </>
  )
}
