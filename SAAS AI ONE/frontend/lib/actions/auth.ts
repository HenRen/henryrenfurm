"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";

export interface AuthActionResult {
  error?: string;
}

export async function login(
  _prevState: AuthActionResult,
  formData: FormData
): Promise<AuthActionResult> {
  const supabase = await createClient();

  const email = formData.get("email") as string;
  const password = formData.get("password") as string;

  if (!email || !password) {
    return { error: "E-mailadres en wachtwoord zijn verplicht." };
  }

  const { error } = await supabase.auth.signInWithPassword({ email, password });

  if (error) {
    // Map Supabase error messages to user-friendly Dutch messages
    if (error.message.includes("Invalid login credentials")) {
      return { error: "Onjuist e-mailadres of wachtwoord." };
    }
    if (error.message.includes("Email not confirmed")) {
      return {
        error: "Bevestig eerst je e-mailadres via de link in je inbox.",
      };
    }
    return { error: "Inloggen mislukt. Probeer het opnieuw." };
  }

  revalidatePath("/", "layout");
  redirect("/dashboard");
}

export async function register(
  _prevState: AuthActionResult,
  formData: FormData
): Promise<AuthActionResult> {
  const supabase = await createClient();

  const email = formData.get("email") as string;
  const password = formData.get("password") as string;
  const fullName = formData.get("full_name") as string;

  if (!email || !password) {
    return { error: "E-mailadres en wachtwoord zijn verplicht." };
  }

  if (password.length < 8) {
    return { error: "Wachtwoord moet minimaal 8 tekens lang zijn." };
  }

  const { error } = await supabase.auth.signUp({
    email,
    password,
    options: {
      data: { full_name: fullName || "" },
      // After email confirmation, redirect to onboarding (WBS 0.3.2)
      emailRedirectTo: `${process.env.NEXT_PUBLIC_APP_URL}/auth/callback`,
    },
  });

  if (error) {
    if (error.message.includes("already registered")) {
      return {
        error: "Dit e-mailadres is al in gebruik. Probeer in te loggen.",
      };
    }
    if (error.message.includes("Password should be")) {
      return {
        error:
          "Wachtwoord moet minimaal 8 tekens bevatten, inclusief letters en cijfers.",
      };
    }
    return { error: "Registratie mislukt. Probeer het opnieuw." };
  }

  // Supabase sends a confirmation email — redirect to a waiting page
  redirect("/auth/check-email");
}

export async function logout(): Promise<void> {
  const supabase = await createClient();
  await supabase.auth.signOut();
  revalidatePath("/", "layout");
  redirect("/auth/login");
}
