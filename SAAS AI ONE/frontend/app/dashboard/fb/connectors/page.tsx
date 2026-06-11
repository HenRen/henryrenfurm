// WBS 4.2.10 — Connector-dashboard: Jira/DevOps/Confluence koppelen via wizard
"use client";

import { useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_BACKEND_URL ?? "http://localhost:8000";

interface Connector {
  id: string;
  type: string;
  base_url: string;
  auth_type: string;
  actief: boolean;
  getest_op?: string;
  created_at: string;
}

const CONNECTOR_INFO = {
  jira: {
    naam:  "Jira",
    icon:  "🔵",
    kleur: "blue",
    beschrijving: "Koppel Jira Cloud om user stories automatisch als Issues aan te maken en backlog te indexeren.",
    auth_types: ["api_token"],
    velden: [
      { key: "base_url",         label: "Jira URL",         placeholder: "https://bedrijf.atlassian.net" },
      { key: "credentials.email",       label: "E-mail",           placeholder: "jira@bedrijf.nl" },
      { key: "credentials.api_token",   label: "API-token",        placeholder: "ATATT3x..." },
    ],
  },
  azure_devops: {
    naam:  "Azure DevOps",
    icon:  "🟣",
    kleur: "indigo",
    beschrijving: "Verbind Azure DevOps voor Work Items en Wiki-integratie via Personal Access Token.",
    auth_types: ["pat"],
    velden: [
      { key: "base_url",                  label: "ADO URL",          placeholder: "https://dev.azure.com/org" },
      { key: "credentials.organization",  label: "Organisatie",      placeholder: "mijnbedrijf" },
      { key: "credentials.project",       label: "Project",          placeholder: "AI-ONE" },
      { key: "credentials.pat",           label: "PAT",              placeholder: "Personal Access Token" },
    ],
  },
  confluence: {
    naam:  "Confluence",
    icon:  "🟦",
    kleur: "teal",
    beschrijving: "Koppel Confluence Cloud om requirements-pagina's automatisch aan te maken in jouw space.",
    auth_types: ["api_token"],
    velden: [
      { key: "base_url",               label: "Confluence URL",   placeholder: "https://bedrijf.atlassian.net/wiki" },
      { key: "credentials.email",      label: "E-mail",           placeholder: "confluence@bedrijf.nl" },
      { key: "credentials.api_token",  label: "API-token",        placeholder: "ATATT3x..." },
    ],
  },
} as const;

type ConnectorType = keyof typeof CONNECTOR_INFO;

export default function ConnectorsDashboard() {
  const [connectors, setConnectors]       = useState<Connector[]>([]);
  const [loading, setLoading]             = useState(true);
  const [activeWizard, setActiveWizard]   = useState<ConnectorType | null>(null);
  const [formData, setFormData]           = useState<Record<string, string>>({});
  const [saving, setSaving]               = useState(false);
  const [testing, setTesting]             = useState<string | null>(null);
  const [testResult, setTestResult]       = useState<Record<string, boolean | null>>({});

  useEffect(() => {
    fetch(`${API}/api/v1/fb/connectors`)
      .then(r => r.ok ? r.json() : { connectors: [] })
      .then(d => setConnectors(d.connectors ?? []))
      .finally(() => setLoading(false));
  }, []);

  function setField(key: string, value: string) {
    setFormData(prev => ({ ...prev, [key]: value }));
  }

  function buildPayload(type: ConnectorType) {
    const info = CONNECTOR_INFO[type];
    const credentials: Record<string, string> = {};
    let base_url = "";

    for (const veld of info.velden) {
      if (veld.key === "base_url") {
        base_url = formData["base_url"] ?? "";
      } else if (veld.key.startsWith("credentials.")) {
        const ckey = veld.key.replace("credentials.", "");
        credentials[ckey] = formData[veld.key] ?? "";
      }
    }

    return {
      type,
      base_url,
      auth_type: info.auth_types[0],
      credentials,
    };
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (!activeWizard) return;
    setSaving(true);
    try {
      const payload = buildPayload(activeWizard);
      const r = await fetch(`${API}/api/v1/fb/connectors`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (r.ok) {
        const data = await r.json();
        setConnectors(prev => {
          const filtered = prev.filter(c => c.type !== activeWizard);
          return [...filtered, data.connector];
        });
        setActiveWizard(null);
        setFormData({});
      }
    } finally {
      setSaving(false);
    }
  }

  async function handleTest(type: string) {
    setTesting(type);
    setTestResult(prev => ({ ...prev, [type]: null }));
    try {
      const r = await fetch(`${API}/api/v1/fb/connectors/${type}/test`, { method: "POST" });
      setTestResult(prev => ({ ...prev, [type]: r.ok }));
    } catch {
      setTestResult(prev => ({ ...prev, [type]: false }));
    } finally {
      setTesting(null);
    }
  }

  async function handleDelete(type: string) {
    if (!confirm(`Connector ${type} verwijderen?`)) return;
    const r = await fetch(`${API}/api/v1/fb/connectors/${type}`, { method: "DELETE" });
    if (r.ok) setConnectors(prev => prev.filter(c => c.type !== type));
  }

  if (loading) {
    return (
      <div className="flex h-48 items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-brand-200 border-t-brand-600" />
      </div>
    );
  }

  const connectedTypes = new Set(connectors.map(c => c.type));

  return (
    <div className="max-w-4xl space-y-6">
      <nav className="text-xs text-gray-400">
        <a href="/dashboard/fb" className="hover:text-gray-600">Functioneel Beheer</a>
        <span className="mx-1.5">›</span>
        <span className="text-gray-600">Connectoren</span>
      </nav>

      <div>
        <h1 className="text-2xl font-bold text-gray-900">Externe connectoren</h1>
        <p className="mt-1 text-sm text-gray-500">
          Koppel Jira, Azure DevOps en Confluence voor automatisch pushen van FB-items.
        </p>
      </div>

      {/* Beschikbare connectors */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        {(Object.entries(CONNECTOR_INFO) as [ConnectorType, typeof CONNECTOR_INFO[ConnectorType]][]).map(([type, info]) => {
          const connected = connectedTypes.has(type);
          const connector = connectors.find(c => c.type === type);
          const tr        = testResult[type];

          return (
            <div key={type} className={`rounded-xl border p-5 ${
              connected ? "border-green-200 bg-green-50" : "border-gray-100 bg-white"
            }`}>
              <div className="flex items-start justify-between mb-3">
                <div className="flex items-center gap-2">
                  <span className="text-2xl">{info.icon}</span>
                  <div>
                    <h3 className="font-semibold text-gray-900">{info.naam}</h3>
                    <span className={`text-xs font-medium ${
                      connected ? "text-green-600" : "text-gray-400"
                    }`}>
                      {connected ? "● Gekoppeld" : "○ Niet gekoppeld"}
                    </span>
                  </div>
                </div>
              </div>

              <p className="text-xs text-gray-500 mb-4 line-clamp-2">{info.beschrijving}</p>

              {connected && connector ? (
                <div className="space-y-2">
                  <p className="text-xs text-gray-400 truncate">{connector.base_url}</p>
                  {tr != null && (
                    <p className={`text-xs font-medium ${tr ? "text-green-600" : "text-red-500"}`}>
                      {tr ? "✓ Verbinding OK" : "✗ Verbinding mislukt"}
                    </p>
                  )}
                  <div className="flex gap-1.5">
                    <button
                      onClick={() => handleTest(type)}
                      disabled={testing === type}
                      className="flex-1 rounded-lg border border-gray-200 py-1.5 text-xs text-gray-600 hover:bg-gray-50 disabled:opacity-60"
                    >
                      {testing === type ? "Testen…" : "Testen"}
                    </button>
                    <button
                      onClick={() => { setActiveWizard(type); setFormData({}); }}
                      className="flex-1 rounded-lg border border-gray-200 py-1.5 text-xs text-gray-600 hover:bg-gray-50"
                    >
                      Bewerken
                    </button>
                    <button
                      onClick={() => handleDelete(type)}
                      className="rounded-lg border border-red-100 px-2 py-1.5 text-xs text-red-500 hover:bg-red-50"
                    >
                      ✕
                    </button>
                  </div>
                </div>
              ) : (
                <button
                  onClick={() => { setActiveWizard(type); setFormData({}); }}
                  className="w-full rounded-lg bg-brand-600 py-2 text-xs font-medium text-white hover:bg-brand-700"
                >
                  Koppelen
                </button>
              )}
            </div>
          );
        })}
      </div>

      {/* Wizard */}
      {activeWizard && (
        <div className="rounded-xl border border-brand-200 bg-brand-50 p-6">
          <h2 className="mb-4 text-sm font-semibold text-brand-900">
            {CONNECTOR_INFO[activeWizard].icon} {CONNECTOR_INFO[activeWizard].naam} koppelen
          </h2>
          <form onSubmit={handleSave} className="space-y-3 max-w-md">
            {CONNECTOR_INFO[activeWizard].velden.map(veld => (
              <div key={veld.key}>
                <label className="block mb-1 text-xs font-medium text-gray-700">{veld.label}</label>
                <input
                  value={formData[veld.key] ?? ""}
                  onChange={e => setField(veld.key, e.target.value)}
                  placeholder={veld.placeholder}
                  required
                  type={veld.key.includes("token") || veld.key.includes("pat") ? "password" : "text"}
                  className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-400"
                />
              </div>
            ))}
            <div className="flex gap-2 pt-1">
              <button
                type="submit"
                disabled={saving}
                className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60"
              >
                {saving ? "Opslaan…" : "Opslaan"}
              </button>
              <button
                type="button"
                onClick={() => { setActiveWizard(null); setFormData({}); }}
                className="rounded-lg border border-gray-200 px-4 py-2 text-sm text-gray-600 hover:bg-gray-50"
              >
                Annuleren
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
