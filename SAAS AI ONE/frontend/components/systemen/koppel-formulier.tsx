"use client";

import { useState } from "react";
import { createSysteem } from "@/lib/api/systemen";
import type { Systeem } from "@/lib/api/systemen";

// Credential fields per source system
const CREDENTIAL_FIELDS: Record<string, Array<{ key: string; label: string; placeholder: string; secret?: boolean }>> = {
  exact_online: [
    { key: "client_id", label: "Client ID", placeholder: "Exact Online app client ID" },
    { key: "client_secret", label: "Client Secret", placeholder: "Exact Online app secret", secret: true },
    { key: "refresh_token", label: "Refresh Token", placeholder: "OAuth2 refresh token", secret: true },
    { key: "division", label: "Divisie code", placeholder: "bijv. 12345" },
  ],
  afas: [
    { key: "environment_nr", label: "Omgevingsnummer", placeholder: "bijv. 12345" },
    { key: "app_token", label: "App Token", placeholder: "AFAS App Connector token", secret: true },
    { key: "connectors", label: "Connectors (komma-gescheiden)", placeholder: "Profit_employees,Profit_projects" },
  ],
  m365: [
    { key: "client_id", label: "Azure App Client ID", placeholder: "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx" },
    { key: "client_secret", label: "Client Secret", placeholder: "Azure app secret", secret: true },
    { key: "tenant_id", label: "Azure Tenant ID", placeholder: "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx" },
    { key: "sharepoint_site_id", label: "SharePoint Site ID (optioneel)", placeholder: "laat leeg voor Exchange-only" },
    { key: "mailbox_user", label: "Mailbox gebruiker (optioneel)", placeholder: "naam@bedrijf.nl" },
  ],
  sql: [
    { key: "dialect", label: "Database type", placeholder: "postgresql / mysql / mssql" },
    { key: "host", label: "Host", placeholder: "db.example.com" },
    { key: "port", label: "Poort", placeholder: "5432" },
    { key: "database", label: "Database naam", placeholder: "mijn_database" },
    { key: "username", label: "Gebruikersnaam", placeholder: "db_user" },
    { key: "password", label: "Wachtwoord", placeholder: "••••••••", secret: true },
    { key: "tables", label: "Tabellen (optioneel, komma-gescheiden)", placeholder: "laat leeg voor alle tabellen" },
  ],
  api: [
    { key: "api_config_yaml", label: "API configuratie (YAML)", placeholder: "base_url: https://api.example.com\nauth:\n  type: bearer\n  token: ${API_TOKEN}\nendpoints:\n  - path: /orders\n    label: Bestelling\n    record_id_field: id" },
  ],
};

const SYSTEMS = [
  { value: "exact_online", label: "Exact Online" },
  { value: "afas", label: "AFAS" },
  { value: "m365", label: "Microsoft 365" },
  { value: "sql", label: "SQL-database" },
  { value: "api", label: "Externe API" },
];

interface Props {
  onCreated: (systeem: Systeem) => void;
  onCancel: () => void;
}

export function KoppelFormulier({ onCreated, onCancel }: Props) {
  const [sourceSystem, setSourceSystem] = useState("");
  const [label, setLabel] = useState("");
  const [credentials, setCredentials] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fields = sourceSystem ? (CREDENTIAL_FIELDS[sourceSystem] ?? []) : [];

  function setField(key: string, value: string) {
    setCredentials((prev) => ({ ...prev, [key]: value }));
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!sourceSystem) return;
    setLoading(true);
    setError(null);
    try {
      const systeem = await createSysteem({ source_system: sourceSystem, label: label || undefined, credentials });
      onCreated(systeem);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Opslaan mislukt");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="rounded-xl border border-brand-200 bg-brand-50/30 p-6 space-y-4">
      <h3 className="font-semibold text-gray-800">Systeem koppelen</h3>

      {/* System type */}
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">Bronsysteem</label>
        <select
          value={sourceSystem}
          onChange={(e) => { setSourceSystem(e.target.value); setCredentials({}); }}
          required
          className="w-full rounded-lg border border-surface-border px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
        >
          <option value="">Kies een systeem…</option>
          {SYSTEMS.map((s) => (
            <option key={s.value} value={s.value}>{s.label}</option>
          ))}
        </select>
      </div>

      {/* Label */}
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">Naam (optioneel)</label>
        <input
          type="text"
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          placeholder="bijv. Exact Productie"
          className="w-full rounded-lg border border-surface-border px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
        />
      </div>

      {/* Credential fields */}
      {fields.map((f) => (
        <div key={f.key}>
          <label className="block text-sm font-medium text-gray-700 mb-1">{f.label}</label>
          {f.key === "api_config_yaml" ? (
            <textarea
              value={credentials[f.key] ?? ""}
              onChange={(e) => setField(f.key, e.target.value)}
              placeholder={f.placeholder}
              rows={6}
              className="w-full rounded-lg border border-surface-border px-3 py-2 text-xs font-mono focus:border-brand-500 focus:outline-none"
            />
          ) : (
            <input
              type={f.secret ? "password" : "text"}
              value={credentials[f.key] ?? ""}
              onChange={(e) => setField(f.key, e.target.value)}
              placeholder={f.placeholder}
              className="w-full rounded-lg border border-surface-border px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
            />
          )}
        </div>
      ))}

      {error && (
        <p className="rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-sm text-red-700">{error}</p>
      )}

      <div className="flex gap-2 pt-1">
        <button
          type="submit"
          disabled={loading || !sourceSystem}
          className="rounded-lg bg-brand-500 px-4 py-2 text-sm font-medium text-white hover:bg-brand-600 disabled:opacity-50 transition-colors"
        >
          {loading ? "Opslaan…" : "Systeem koppelen"}
        </button>
        <button
          type="button"
          onClick={onCancel}
          className="rounded-lg border border-surface-border px-4 py-2 text-sm font-medium text-gray-600 hover:bg-surface-muted transition-colors"
        >
          Annuleren
        </button>
      </div>
    </form>
  );
}
