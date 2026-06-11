import type { Metadata } from "next";
import { SubscriptionGate } from "@/components/billing/subscription-gate";
import { SystemenDashboard } from "@/components/systemen/systemen-dashboard";
import { listSystemen } from "@/lib/api/systemen";

export const metadata: Metadata = { title: "Systemen koppelen" };

export default async function SystemenPage() {
  const systemen = await listSystemen().catch(() => []);

  return (
    <SubscriptionGate>
      <div className="max-w-3xl space-y-6">
        <div>
          <h1 className="text-xl font-bold text-gray-900">Systemen koppelen</h1>
          <p className="mt-1 text-sm text-gray-500">
            Koppel Exact Online, AFAS, Microsoft 365 of SQL-databases. Gegevens worden lokaal verwerkt en nooit naar externe AI-diensten gestuurd.
          </p>
        </div>
        <SystemenDashboard initialSystemen={systemen} />
      </div>
    </SubscriptionGate>
  );
}
