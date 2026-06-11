import Link from "next/link";
import type { StripeStatus } from "@/lib/types/database";
import {
  getStatusColor,
  getStatusLabel,
  getStatusMessage,
} from "@/lib/billing/subscription";

interface UpgradePromptProps {
  status: StripeStatus | null;
  /** When true, fills the available vertical space (for full-page gates). */
  fullHeight?: boolean;
}

const colorClasses: Record<
  "green" | "blue" | "yellow" | "red" | "gray",
  { dot: string; badge: string }
> = {
  green: { dot: "bg-green-400", badge: "bg-green-50 text-green-700 border-green-200" },
  blue: { dot: "bg-blue-400", badge: "bg-blue-50 text-blue-700 border-blue-200" },
  yellow: { dot: "bg-yellow-400", badge: "bg-yellow-50 text-yellow-700 border-yellow-200" },
  red: { dot: "bg-red-400", badge: "bg-red-50 text-red-700 border-red-200" },
  gray: { dot: "bg-gray-300", badge: "bg-gray-50 text-gray-600 border-gray-200" },
};

export function UpgradePrompt({ status, fullHeight = true }: UpgradePromptProps) {
  const color = getStatusColor(status);
  const { dot, badge } = colorClasses[color];
  const label = getStatusLabel(status);
  const message = getStatusMessage(status);

  return (
    <div
      className={[
        "flex flex-col items-center justify-center text-center space-y-6 px-4",
        fullHeight ? "min-h-[60vh]" : "py-12",
      ].join(" ")}
    >
      {/* Lock icon */}
      <div className="flex h-16 w-16 items-center justify-center rounded-full bg-surface-subtle">
        <svg
          className="h-7 w-7 text-gray-400"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={2}
          aria-hidden="true"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"
          />
        </svg>
      </div>

      {/* Status + message */}
      <div className="space-y-3">
        <span
          className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${badge}`}
        >
          <span className={`h-1.5 w-1.5 rounded-full ${dot}`} />
          {label}
        </span>
        <h2 className="text-xl font-bold text-gray-900">
          Toegang niet beschikbaar
        </h2>
        <p className="max-w-sm text-sm text-gray-500">{message}</p>
      </div>

      {/* CTA */}
      <div className="flex gap-3">
        <Link href="/dashboard/upgrade" className="btn-primary">
          Abonnement kiezen
        </Link>
        <Link href="/dashboard" className="btn-secondary">
          Terug naar overzicht
        </Link>
      </div>
    </div>
  );
}
