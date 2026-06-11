"use client";

import { useState } from "react";
import { createCheckoutSession } from "@/lib/api/billing";
import { ApiRequestError } from "@/lib/api/client";

interface UpgradeButtonProps {
  priceId: string;
  label?: string;
  className?: string;
}

export function UpgradeButton({
  priceId,
  label = "Nu upgraden",
  className = "btn-primary w-full",
}: UpgradeButtonProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleClick() {
    setLoading(true);
    setError(null);
    try {
      const checkoutUrl = await createCheckoutSession(priceId);
      window.location.href = checkoutUrl;
    } catch (err) {
      if (err instanceof ApiRequestError) {
        setError(err.message);
      } else {
        setError("Er is een onverwachte fout opgetreden.");
      }
      setLoading(false);
    }
  }

  return (
    <div className="space-y-2">
      <button
        onClick={handleClick}
        disabled={loading}
        className={className}
        aria-busy={loading}
      >
        {loading ? "Doorsturen naar betaling…" : label}
      </button>
      {error && (
        <p role="alert" className="text-center text-xs text-red-600">
          {error}
        </p>
      )}
    </div>
  );
}
