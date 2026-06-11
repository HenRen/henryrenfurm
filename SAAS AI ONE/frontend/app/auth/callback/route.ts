import { NextRequest, NextResponse } from "next/server";
import { createClient } from "@/lib/supabase/server";

/**
 * Supabase Auth email confirmation callback.
 * Supabase redirects here after a user clicks the confirmation link:
 *   https://yourapp.com/auth/callback?code=<one-time-code>
 *
 * We exchange the code for a session, then redirect to onboarding
 * (WBS 0.3.2) so the user can set up their workspace.
 */
export async function GET(request: NextRequest) {
  const { searchParams, origin } = new URL(request.url);
  const code = searchParams.get("code");
  const next = searchParams.get("next") ?? "/onboarding";

  if (!code) {
    return NextResponse.redirect(`${origin}/auth/login?error=missing_code`);
  }

  const supabase = await createClient();
  const { error } = await supabase.auth.exchangeCodeForSession(code);

  if (error) {
    return NextResponse.redirect(
      `${origin}/auth/login?error=confirmation_failed`
    );
  }

  return NextResponse.redirect(`${origin}${next}`);
}
