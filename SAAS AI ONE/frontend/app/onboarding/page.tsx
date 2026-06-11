import { redirect } from "next/navigation";
import type { Metadata } from "next";
import { createClient } from "@/lib/supabase/server";
import { WorkspaceForm } from "@/components/onboarding/workspace-form";
import type { Profile, Tenant } from "@/lib/types/database";

export const metadata: Metadata = { title: "Werkruimte instellen" };

/**
 * Server Component — fetches the current tenant before rendering.
 *
 * If the tenant already has a real name (slug doesn't start with "tenant-"),
 * the user has already completed onboarding → redirect to dashboard.
 */
export default async function OnboardingPage() {
  const supabase = await createClient();

  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    redirect("/auth/login");
  }

  // Fetch profile to get tenant_id
  const profileResult = await supabase
    .from("profiles")
    .select("*")
    .eq("id", user.id)
    .single();

  const profile = profileResult.data as Profile | null;
  if (!profile) {
    redirect("/auth/login");
  }

  // Fetch tenant to check onboarding state
  const tenantResult = await supabase
    .from("tenants")
    .select("*")
    .eq("id", profile.tenant_id)
    .single();

  const tenant = tenantResult.data as Tenant | null;

  // Already onboarded: slug is no longer the auto-generated placeholder
  if (tenant && !tenant.slug.startsWith("tenant-")) {
    redirect("/dashboard");
  }

  // Pre-fill the form with the user's full name if available
  const { data: userData } = await supabase.auth.getUser();
  const defaultName: string =
    (userData.user?.user_metadata?.full_name as string | undefined) ?? "";

  return (
    <div className="card space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-gray-900">
          Geef je werkruimte een naam
        </h2>
        <p className="mt-2 text-sm text-gray-500">
          Een werkruimte is de plek waar jij en je team werken aan AI-taken,
          kennisbank en automatisering.
        </p>
      </div>

      <WorkspaceForm defaultName={defaultName} />

      <div className="rounded-lg border border-surface-border bg-surface-muted p-4 text-sm text-gray-500">
        <p className="font-medium text-gray-700">Wat er daarna gebeurt:</p>
        <ul className="mt-2 space-y-1 list-disc list-inside">
          <li>Je dashboard wordt aangemaakt</li>
          <li>Je start automatisch een gratis proefperiode</li>
          <li>Je kunt collega&apos;s uitnodigen vanuit het dashboard</li>
        </ul>
      </div>
    </div>
  );
}
