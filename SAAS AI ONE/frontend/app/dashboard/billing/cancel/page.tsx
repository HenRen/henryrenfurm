import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Betaling geannuleerd" };

export default function BillingCancelPage() {
  return (
    <div className="flex flex-col items-center justify-center min-h-[60vh] text-center space-y-6">
      <div className="flex h-16 w-16 items-center justify-center rounded-full bg-surface-subtle">
        <svg
          className="h-8 w-8 text-gray-400"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={2}
          aria-hidden="true"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M6 18L18 6M6 6l12 12"
          />
        </svg>
      </div>

      <div className="space-y-2">
        <h1 className="text-2xl font-bold text-gray-900">
          Betaling geannuleerd
        </h1>
        <p className="text-gray-500 max-w-sm">
          Je hebt de betaling geannuleerd. Je abonnement is niet gewijzigd. Je
          kunt altijd later upgraden.
        </p>
      </div>

      <div className="flex gap-3">
        <Link href="/dashboard/upgrade" className="btn-primary">
          Opnieuw proberen
        </Link>
        <Link href="/dashboard" className="btn-secondary">
          Terug naar dashboard
        </Link>
      </div>
    </div>
  );
}
