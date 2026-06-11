import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Betaling gelukt" };

export default function BillingSuccessPage() {
  return (
    <div className="flex flex-col items-center justify-center min-h-[60vh] text-center space-y-6">
      <div className="flex h-16 w-16 items-center justify-center rounded-full bg-green-100">
        <svg
          className="h-8 w-8 text-green-600"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={2}
          aria-hidden="true"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M5 13l4 4L19 7"
          />
        </svg>
      </div>

      <div className="space-y-2">
        <h1 className="text-2xl font-bold text-gray-900">Betaling geslaagd!</h1>
        <p className="text-gray-500 max-w-sm">
          Je abonnement wordt binnen enkele seconden geactiveerd. Je ontvangt
          een bevestiging per e-mail.
        </p>
      </div>

      <Link href="/dashboard" className="btn-primary">
        Naar het dashboard →
      </Link>
    </div>
  );
}
