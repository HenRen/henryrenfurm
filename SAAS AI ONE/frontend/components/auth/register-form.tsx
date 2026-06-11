"use client";

import Link from "next/link";
import { useActionState } from "react";
import { register, type AuthActionResult } from "@/lib/actions/auth";
import { FormError } from "@/components/ui/form-error";

const initialState: AuthActionResult = {};

export function RegisterForm() {
  const [state, formAction, isPending] = useActionState(register, initialState);

  return (
    <div className="card space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-gray-900">
          Account aanmaken
        </h2>
        <p className="mt-1 text-sm text-gray-500">
          Start gratis — geen creditcard vereist.
        </p>
      </div>

      <form action={formAction} className="space-y-4">
        <FormError message={state.error} />

        <div className="space-y-1">
          <label
            htmlFor="full_name"
            className="text-sm font-medium text-gray-700"
          >
            Volledige naam
          </label>
          <input
            id="full_name"
            name="full_name"
            type="text"
            autoComplete="name"
            className="input"
            placeholder="Jan de Vries"
          />
        </div>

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
            autoComplete="new-password"
            required
            minLength={8}
            className="input"
            placeholder="Minimaal 8 tekens"
          />
        </div>

        <button
          type="submit"
          disabled={isPending}
          className="btn-primary w-full"
        >
          {isPending ? "Account aanmaken…" : "Account aanmaken"}
        </button>
      </form>

      <p className="text-sm text-gray-400 text-center">
        Door te registreren ga je akkoord met onze voorwaarden.
      </p>

      <p className="text-center text-sm text-gray-500">
        Al een account?{" "}
        <Link
          href="/auth/login"
          className="font-medium text-brand-500 hover:text-brand-600"
        >
          Inloggen
        </Link>
      </p>
    </div>
  );
}
