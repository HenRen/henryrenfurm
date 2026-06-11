import { getAuthenticatedUser } from "@/lib/data/user-context";
import { Sidebar } from "@/components/dashboard/sidebar";
import { Header } from "@/components/dashboard/header";

export default async function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  // Redirects to /auth/login or /onboarding if needed
  const { profile, tenant } = await getAuthenticatedUser();

  return (
    <div className="flex h-screen overflow-hidden bg-surface-muted">
      <Sidebar tenant={tenant} />

      <div className="flex flex-1 flex-col overflow-hidden">
        <Header profile={profile} />

        <main className="flex-1 overflow-y-auto p-6">{children}</main>
      </div>
    </div>
  );
}
