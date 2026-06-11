"use client";

import { useActionState } from "react";
import {
  setupWorkspace,
  type OnboardingActionResult,
} from "@/lib/actions/onboarding";
import { FormError } from "@/components/ui/form-error";

const initialState: OnboardingActionResult = {};

interface WorkspaceFormProps {
  defaultName: string;
}

export function WorkspaceForm({ defaultName }: WorkspaceFormProps) {
  const [state, formAction, isPending] = useActionState(
    setupWorkspace,
    initialState
  );

  return (
    <form action={formAction} className="space-y-4">
      <FormError message={state.error} />

      <div className="space-y-1">
        <label
          htmlFor="workspace_name"
          className="text-sm font-medium text-gray-700"
        >
          Naam van je werkruimte
        </label>
        <input
          id="workspace_name"
          name="workspace_name"
          type="text"
          required
          minLength={2}
          maxLength={64}
          defaultValue={defaultName}
          className="input"
          placeholder="Bijv. Acme BV of Marketing Team"
          autoFocus
        />
        <p className="text-xs text-gray-400">
          Dit is de naam die je collega&apos;s zien. Je kunt dit later
          wijzigen.
        </p>
      </div>

      <button
        type="submit"
        disabled={isPending}
        className="btn-primary w-full"
      >
        {isPending ? "Werkruimte aanmaken…" : "Werkruimte aanmaken →"}
      </button>
    </form>
  );
}
