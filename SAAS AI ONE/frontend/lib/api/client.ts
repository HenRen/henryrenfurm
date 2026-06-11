import { createClient } from "@/lib/supabase/client";

const BACKEND_URL = process.env.NEXT_PUBLIC_BACKEND_URL ?? "http://localhost:8000";

export interface ApiError {
  error: string;
  code: string;
  details?: Record<string, unknown>;
}

export class ApiRequestError extends Error {
  constructor(
    public readonly code: string,
    message: string,
    public readonly status: number
  ) {
    super(message);
    this.name = "ApiRequestError";
  }
}

/**
 * Authenticated fetch wrapper.
 * Attaches the Supabase access token as Bearer and hits the FastAPI backend.
 * Throws ApiRequestError on non-2xx responses.
 */
export async function apiFetch<T>(
  path: string,
  init: RequestInit = {}
): Promise<T> {
  const supabase = createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();

  if (!session) {
    throw new ApiRequestError("UNAUTHENTICATED", "Niet ingelogd", 401);
  }

  const response = await fetch(`${BACKEND_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${session.access_token}`,
      ...init.headers,
    },
  });

  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = body.detail as ApiError | string | undefined;
    const message =
      typeof detail === "string"
        ? detail
        : detail?.error ?? "Er is een fout opgetreden";
    const code =
      typeof detail === "object" && detail?.code ? detail.code : "API_ERROR";
    throw new ApiRequestError(code, message, response.status);
  }

  return response.json() as Promise<T>;
}
