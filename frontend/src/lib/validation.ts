import { z } from "zod"

export const emailSchema = z.email("Enter a valid email address.")

// Mirrors the server rule (backend/app/schemas.py): 8+ chars, not only digits or only letters.
export const passwordSchema = z
  .string()
  .min(8, "Use at least 8 characters.")
  .max(128, "Use at most 128 characters.")
  .refine((v) => !/^\d+$/.test(v) && !/^[a-zA-Z]+$/.test(v), "Mix letters with numbers or symbols.")

export const loginSchema = z.object({
  email: emailSchema,
  password: z.string().min(1, "Enter your password."),
})

export const registerSchema = z.object({
  full_name: z.string().trim().max(120).optional().default(""),
  email: emailSchema,
  password: passwordSchema,
})

export const forgotSchema = z.object({ email: emailSchema })

export const resetSchema = z
  .object({ password: passwordSchema, confirm: z.string() })
  .refine((v) => v.password === v.confirm, { message: "Passwords don't match.", path: ["confirm"] })

export const changePasswordSchema = z
  .object({ current_password: z.string().min(1, "Enter your current password."), new_password: passwordSchema, confirm: z.string() })
  .refine((v) => v.new_password === v.confirm, { message: "Passwords don't match.", path: ["confirm"] })
