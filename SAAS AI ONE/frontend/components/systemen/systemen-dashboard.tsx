"use client";

import { useState } from "react";
import type { Systeem } from "@/lib/api/systemen";
import { SysteemKaart } from "./systeem-kaart";
import { KoppelFormulier } from "./koppel-formulier";

interface Props {
  initialSystemen: Systeem[];
}

export function SystemenDashboard({ initialSystemen }: Props) {
  const [systemen, setSystemen] = useState<Systeem[]>(initialSystemen);
  const [showForm, setShowForm] = useState(false);

  function handleCreated(systeem: Systeem) {
    setSystemen((prev) => [...prev, systeem]);
    setShowForm(false);
  }

  function handleDeleted(id: string) {
    setSystemen((prev) => prev.filter((s) => s.id !== id));
  }

  return (
    <div className="space-y-4">
      {/* Existing systems */}
      {systemen.length === 0 && !showForm && (
        <div className="rounded-xl border border-dashed border-surface-border bg-white px-6 py-10 text-center">
          <p className="text-sm text-gray-400">Nog geen systemen gekoppeld.</p>
          <p className="mt-1 text-xs text-gray-300">Klik op 'Systeem toevoegen' om te beginnen.</p>
        </div>
      )}

      {systemen.map((s) => (
        <SysteemKaart key={s.id} systeem={s} onDeleted={handleDeleted} />
      ))}

      {/* Add form */}
      {showForm ? (
        <KoppelFormulier
          onCreated={handleCreated}
          onCancel={() => setShowForm(false)}
        />
      ) : (
        <button
          onClick={() => setShowForm(true)}
          className="flex w-full items-center justify-center gap-2 rounded-xl border border-dashed border-brand-300 py-3 text-sm font-medium text-brand-600 hover:bg-brand-50 transition-colors"
        >
          <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M12 4v16m8-8H4" />
          </svg>
          Systeem toevoegen
        </button>
      )}
    </div>
  );
}
