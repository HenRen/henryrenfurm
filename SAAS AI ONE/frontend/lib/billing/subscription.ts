import type { StripeStatus } from "@/lib/types/database";

export const ACTIVE_STATUSES: ReadonlySet<StripeStatus> = new Set([
  "active",
  "trialing",
]);

export function isSubscriptionActive(status: StripeStatus | null): boolean {
  if (!status) return false;
  return ACTIVE_STATUSES.has(status);
}

export function getStatusLabel(status: StripeStatus | null): string {
  const labels: Record<StripeStatus, string> = {
    active: "Actief",
    trialing: "Proefperiode",
    past_due: "Betaling mislukt",
    canceled: "Geannuleerd",
    incomplete: "Onvolledig",
    inactive: "Inactief",
  };
  return status ? (labels[status] ?? status) : "Onbekend";
}

export type StatusColor = "green" | "blue" | "yellow" | "red" | "gray";

export function getStatusColor(status: StripeStatus | null): StatusColor {
  switch (status) {
    case "active":
      return "green";
    case "trialing":
      return "blue";
    case "past_due":
      return "yellow";
    case "canceled":
    case "incomplete":
      return "red";
    default:
      return "gray";
  }
}

export function getStatusMessage(status: StripeStatus | null): string {
  switch (status) {
    case "past_due":
      return "Er is een probleem met je betaling. Update je betaalgegevens om toegang te herstellen.";
    case "canceled":
      return "Je abonnement is geannuleerd. Kies een plan om weer toegang te krijgen.";
    case "incomplete":
      return "Je abonnement is nog niet volledig geactiveerd. Rond de betaling af om door te gaan.";
    case "inactive":
    default:
      return "Je hebt geen actief abonnement. Kies een plan om AI ONE te gebruiken.";
  }
}
