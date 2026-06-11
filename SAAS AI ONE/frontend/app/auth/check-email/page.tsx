import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Bevestig je e-mail" };

export default function CheckEmailPage() {
  return (
    <div className="card space-y-4 text-center">
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-brand-50">
        <svg
          className="h-6 w-6 text-brand-500"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={2}
          aria-hidden="true"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z"
          />
        </svg>
      </div>

      <div>
        <h2 className="text-lg font-semibold text-gray-900">
          Controleer je inbox
        </h2>
        <p className="mt-2 text-sm text-gray-500">
          We hebben een bevestigingslink naar je e-mailadres gestuurd. Klik op
          de link om je account te activeren.
        </p>
      </div>

      <p className="text-sm text-gray-400">
        Geen e-mail ontvangen?{" "}
        <Link
          href="/auth/register"
          className="font-medium text-brand-500 hover:text-brand-600"
        >
          Probeer opnieuw
        </Link>
      </p>
    </div>
  );
}
