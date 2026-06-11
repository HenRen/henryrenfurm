import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";
import type { Profile, Tenant, UserContext } from "@/lib/types/database";

/**
 * Server-only utility — fetches the authenticated user's profile and tenant.
 * Call from Server Components and Server Actions that need user context.
 *
 * Redirects to /auth/login if unauthenticated.
 * Redirects to /onboarding if the workspace has not been named yet.
 */
export async function getAuthenticatedUser(): Promise<UserContext> {
  const supabase = await createClient();

  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    redirect("/auth/login");
  }

  const profileResult = await supabase
    .from("profiles")
    .select("*")
    .eq("id", user.id)
    .single();

  const profile = profileResult.data as Profile | null;

  if (!profile) {
    redirect("/auth/login");
  }

  const tenantResult = await supabase
    .from("tenants")
    .select("*")
    .eq("id", profile.tenant_id)
    .single();

  const tenant = tenantResult.data as Tenant | null;

  if (!tenant) {
    redirect("/auth/login");
  }

  // Onboarding not yet completed
  if (tenant.slug.startsWith("tenant-")) {
    redirect("/onboarding");
  }

  return { profile, tenant };
}
