import { apiFetch } from "@/lib/api/client";

interface CheckoutResponse {
  data: { checkout_url: string };
  meta: { count: number };
}

/**
 * Calls POST /api/v1/billing/checkout and returns the Stripe Checkout URL.
 * Throws ApiRequestError on failure — handle in the calling component.
 */
export async function createCheckoutSession(
  priceId: string
): Promise<string> {
  const response = await apiFetch<CheckoutResponse>("/api/v1/billing/checkout", {
    method: "POST",
    body: JSON.stringify({ price_id: priceId }),
  });
  return response.data.checkout_url;
}
