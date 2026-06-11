"use server";

import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";
import { toSlug, toSlugWithSuffix } from "@/lib/utils/slug";
import type { Profile, Tenant } from "@/lib/types/database";

export interface OnboardingActionResult {
  error?: string;
}

export async function setupWorkspace(
  _prevState: OnboardingActionResult,
  formData: FormData
): Promise<OnboardingActionResult> {
  const supabase = await createClient();

  // ── Verify session ────────────────────────────────────────────
  const {
    data: { user },
    error: sessionError,
  } = await supabase.auth.getUser();

  if (sessionError || !user) {
    redirect("/auth/login");
  }

  // ── Validate input ────────────────────────────────────────────
  const workspaceName = (formData.get("workspace_name") as string)?.trim();

  if (!workspaceName || workspaceName.length < 2) {
    return { error: "Werkruimtenaam moet minimaal 2 tekens bevatten." };
  }

  if (workspaceName.length > 64) {
    return { error: "Werkruimtenaam mag maximaal 64 tekens bevatten." };
  }

  // ── Resolve tenant_id from profile ───────────────────────────
  const profileResult = await supabase
    .from("profiles")
    .select("*")
    .eq("id", user.id)
    .single();

  const profile = profileResult.data as Profile | null;

  if (profileResult.error || !profile) {
    return { error: "Gebruikersprofiel niet gevonden. Neem contact op met support." };
  }

  // ── Generate unique slug ──────────────────────────────────────
  const baseSlug = toSlug(workspaceName);

  // Check if the base slug is already taken by another tenant
  const { data: existing } = await supabase
    .from("tenants")
    .select("*")
    .eq("slug", baseSlug)
    .neq("id", profile.tenant_id)
    .maybeSingle();

  const slug = existing ? toSlugWithSuffix(workspaceName) : baseSlug;

  // ── Update tenant ─────────────────────────────────────────────
  // `as never` is required because supabase-js v2 resolves .update()
  // parameter as `never` when using hand-written Database types.
  // Runtime behaviour is correct. Replace with `supabase gen types`
  // once the Supabase project is live. See PLANNING.md ADR.
  const { error: updateError } = await supabase
    .from("tenants")
    .update({ name: workspaceName, slug } as never)
    .eq("id", profile.tenant_id);

  if (updateError) {
    // Unique constraint violation means the suffixed slug also collided (extremely rare)
    if (updateError.code === "23505") {
      return {
        error: "Deze naam is al in gebruik. Kies een andere werkruimtenaam.",
      };
    }
    return { error: "Opslaan mislukt. Probeer het opnieuw." };
  }

  redirect("/dashboard");
}
