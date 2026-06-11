import { getAuthenticatedUser } from "@/lib/data/user-context";
import { isSubscriptionActive } from "@/lib/billing/subscription";
import { UpgradePrompt } from "@/components/billing/upgrade-prompt";

interface SubscriptionGateProps {
  children: React.ReactNode;
}

/**
 * Server Component — wraps any content that requires an active subscription.
 * Renders children when stripe_status is 'active' or 'trialing'.
 * Shows <UpgradePrompt> for all other statuses.
 *
 * Usage (in any dashboard Server Component or page):
 *   <SubscriptionGate>
 *     <YourFeature />
 *   </SubscriptionGate>
 */
export async function SubscriptionGate({ children }: SubscriptionGateProps) {
  const { tenant } = await getAuthenticatedUser();

  if (!isSubscriptionActive(tenant.stripe_status ?? null)) {
    return <UpgradePrompt status={tenant.stripe_status ?? null} />;
  }

  return <>{children}</>;
}
