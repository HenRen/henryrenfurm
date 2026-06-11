"use client";

import Link from "next/link";
import { useActionState } from "react";
import { login, type AuthActionResult } from "@/lib/actions/auth";
import { FormError } from "@/components/ui/form-error";

const initialState: AuthActionResult = {};

export function LoginForm() {
  const [state, formAction, isPending] = useActionState(login, initialState);

  return (
    <div className="card space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-gray-900">Inloggen</h2>
        <p className="mt-1 text-sm text-gray-500">
          Welkom terug bij AI ONE.
        </p>
      </div>

      <form action={formAction} className="space-y-4">
        <FormError message={state.error} />

        <div className="space-y-1">
          <label htmlFor="email" className="text-sm font-medium text-gray-700">
            E-mailadres
          </label>
          <input
            id="email"
            name="email"
            type="email"
            autoComplete="email"
            required
            className="input"
            placeholder="jij@bedrijf.nl"
          />
        </div>

        <div className="space-y-1">
          <label
            htmlFor="password"
            className="text-sm font-medium text-gray-700"
          >
            Wachtwoord
          </label>
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="current-password"
            required
            className="input"
            placeholder="••••••••"
          />
        </div>

        <button
          type="submit"
          disabled={isPending}
          className="btn-primary w-full"
        >
          {isPending ? "Bezig met inloggen…" : "Inloggen"}
        </button>
      </form>

      <p className="text-center text-sm text-gray-500">
        Nog geen account?{" "}
        <Link
          href="/auth/register"
          className="font-medium text-brand-500 hover:text-brand-600"
        >
          Registreer gratis
        </Link>
      </p>
    </div>
  );
}
