import type { Metadata } from "next";
import Link from "next/link";
import { getAuthenticatedUser } from "@/lib/data/user-context";
import {
  getStatusColor,
  getStatusLabel,
  isSubscriptionActive,
} from "@/lib/billing/subscription";

export const metadata: Metadata = { title: "Overzicht" };

const modules = [
  {
    name: "Bedrijfsassistent",
    description: "Stel vragen, genereer teksten en automatiseer taken met AI.",
    href: "/dashboard/assistent",
    status: "Binnenkort beschikbaar",
    color: "bg-blue-50 border-blue-200 text-blue-700",
    dot: "bg-blue-400",
  },
  {
    name: "Kennisbank",
    description:
      "Upload documenten en doorzoek ze met AI-zoekopdrachten (RAG).",
    href: "/dashboard/kennisbank",
    status: "Binnenkort beschikbaar",
    color: "bg-purple-50 border-purple-200 text-purple-700",
    dot: "bg-purple-400",
  },
  {
    name: "Automatisering",
    description: "Verbind tools en automatiseer processen met n8n workflows.",
    href: "/dashboard/automatisering",
    status: "Binnenkort beschikbaar",
    color: "bg-orange-50 border-orange-200 text-orange-700",
    dot: "bg-orange-400",
  },
] as const;

export default async function DashboardPage() {
  const { tenant, profile } = await getAuthenticatedUser();

  const firstName = profile.full_name?.split(" ")[0] ?? "daar";

  return (
    <div className="space-y-6">
      {/* Welcome */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">
          Welkom, {firstName}!
        </h1>
        <p className="mt-1 text-sm text-gray-500">
          Werkruimte{" "}
          <span className="font-medium text-gray-700">{tenant.name}</span> —
          hier is het overzicht van je AI ONE platform.
        </p>
      </div>

      {/* Module cards */}
      <div>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-gray-400">
          Modules
        </h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {modules.map((mod) => (
            <div
              key={mod.name}
              className="card flex flex-col gap-3"
            >
              <div className="flex items-start justify-between">
                <h3 className="font-semibold text-gray-900">{mod.name}</h3>
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs font-medium ${mod.color}`}
                >
                  <span className={`h-1.5 w-1.5 rounded-full ${mod.dot}`} />
                  {mod.status}
                </span>
              </div>
              <p className="text-sm text-gray-500">{mod.description}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Subscription status card — shown when not active */}
      {!isSubscriptionActive(tenant.stripe_status ?? null) && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <div className="flex items-start gap-3">
            <svg
              className="mt-0.5 h-5 w-5 shrink-0 text-amber-500"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={2}
              aria-hidden="true"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"
              />
            </svg>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-amber-800">
                Abonnement vereist —{" "}
                <span className="font-normal">
                  {getStatusLabel(tenant.stripe_status ?? null)}
                </span>
              </p>
              <p className="mt-0.5 text-xs text-amber-700">
                Kies een abonnement om toegang te krijgen tot alle AI ONE modules.
              </p>
            </div>
            <Link
              href="/dashboard/upgrade"
              className="shrink-0 rounded-md bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-700 transition-colors"
            >
              Upgraden
            </Link>
          </div>
        </div>
      )}

      {/* Platform status */}
      <div>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-gray-400">
          Platform status
        </h2>
        <div className="card space-y-3">
          {[
            { label: "Database (Supabase)", done: true },
            { label: "Authenticatie", done: true },
            { label: "Multi-tenant isolatie", done: true },
            { label: "Stripe betalingen", done: true },
            { label: "Bedrijfsassistent (Module 1)", done: false },
            { label: "Kennisbank (Module 2)", done: false },
            { label: "Automatisering (Module 3)", done: false },
          ].map((item) => (
            <div key={item.label} className="flex items-center gap-3">
              <span
                className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-xs ${
                  item.done
                    ? "bg-green-100 text-green-600"
                    : "bg-surface-subtle text-gray-400"
                }`}
                aria-hidden="true"
              >
                {item.done ? "✓" : "·"}
              </span>
              <span
                className={`text-sm ${
                  item.done ? "text-gray-700" : "text-gray-400"
                }`}
              >
                {item.label}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
