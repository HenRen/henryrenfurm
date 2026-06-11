import type { Metadata } from "next";
import { UpgradeButton } from "@/components/billing/upgrade-button";

export const metadata: Metadata = { title: "Abonnement kiezen" };

const plans = [
  {
    name: "Starter",
    price: "€29",
    period: "/maand",
    description: "Voor kleine teams die starten met AI.",
    features: [
      "5 gebruikers",
      "Bedrijfsassistent (onbeperkt)",
      "Kennisbank — 500 documenten",
      "10 automatiserings-runs/dag",
      "E-mail support",
    ],
    priceIdEnv: "NEXT_PUBLIC_STRIPE_PRICE_ID_STARTER",
    highlight: false,
  },
  {
    name: "Pro",
    price: "€99",
    period: "/maand",
    description: "Voor groeiende bedrijven met hoge AI-behoeften.",
    features: [
      "25 gebruikers",
      "Bedrijfsassistent (onbeperkt)",
      "Kennisbank — 5.000 documenten",
      "Onbeperkte automatiserings-runs",
      "Prioriteitsondersteuning",
    ],
    priceIdEnv: "NEXT_PUBLIC_STRIPE_PRICE_ID_PRO",
    highlight: true,
  },
] as const;

export default function UpgradePage() {
  const starterPriceId =
    process.env.NEXT_PUBLIC_STRIPE_PRICE_ID_STARTER ?? "";
  const proPriceId =
    process.env.NEXT_PUBLIC_STRIPE_PRICE_ID_PRO ?? "";

  const priceIds: Record<string, string> = {
    NEXT_PUBLIC_STRIPE_PRICE_ID_STARTER: starterPriceId,
    NEXT_PUBLIC_STRIPE_PRICE_ID_PRO: proPriceId,
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">
          Kies een abonnement
        </h1>
        <p className="mt-1 text-sm text-gray-500">
          Geen verborgen kosten. Annuleer op elk moment.
        </p>
      </div>

      <div className="grid gap-6 sm:grid-cols-2 max-w-3xl">
        {plans.map((plan) => {
          const priceId = priceIds[plan.priceIdEnv] ?? "";
          return (
            <div
              key={plan.name}
              className={[
                "card flex flex-col gap-5",
                plan.highlight
                  ? "border-brand-300 ring-1 ring-brand-300"
                  : "",
              ].join(" ")}
            >
              {plan.highlight && (
                <div className="-mt-6 -mx-6 rounded-t-lg bg-brand-500 px-6 py-2 text-center text-xs font-semibold text-white">
                  Meest gekozen
                </div>
              )}

              <div>
                <h2 className="text-lg font-semibold text-gray-900">
                  {plan.name}
                </h2>
                <p className="mt-0.5 text-sm text-gray-500">
                  {plan.description}
                </p>
              </div>

              <div className="flex items-baseline gap-1">
                <span className="text-3xl font-bold text-gray-900">
                  {plan.price}
                </span>
                <span className="text-sm text-gray-500">{plan.period}</span>
              </div>

              <ul className="space-y-2 text-sm text-gray-600">
                {plan.features.map((f) => (
                  <li key={f} className="flex items-center gap-2">
                    <span className="text-green-500" aria-hidden="true">
                      ✓
                    </span>
                    {f}
                  </li>
                ))}
              </ul>

              <div className="mt-auto">
                {priceId ? (
                  <UpgradeButton
                    priceId={priceId}
                    label={`${plan.name} kiezen`}
                    className={
                      plan.highlight ? "btn-primary w-full" : "btn-secondary w-full"
                    }
                  />
                ) : (
                  <p className="text-center text-xs text-gray-400">
                    Configureer STRIPE_PRICE_ID in .env
                  </p>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
