// WBS 4.3.2 + 4.3.4 — Project detail: backlog-overzicht + nieuw verzoek wizard
"use client";

import { useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_BACKEND_URL ?? "http://localhost:8000";

interface FbItem {
  id: string;
  type: string;
  titel: string;
  status: string;
  prioriteit: string;
  ai_model?: string;
  kwaliteits_score?: number;
  versie: number;
  created_at: string;
}

interface Project {
  id: string;
  naam: string;
  omschrijving?: string;
  status: string;
  jira_project?: string;
  ado_project?: string;
  confluence_space?: string;
}

const TYPE_LABELS: Record<string, string> = {
  user_story:          "User Story",
  requirement:         "Requirement",
  testcase:            "Testcase",
  acceptatiecriterium: "Acceptatiecriterium",
  procesbeschrijving:  "Procesbeschrijving",
  impactanalyse:       "Impactanalyse",
};

const TYPE_COLORS: Record<string, string> = {
  user_story:          "bg-blue-50 text-blue-700",
  requirement:         "bg-purple-50 text-purple-700",
  testcase:            "bg-green-50 text-green-700",
  acceptatiecriterium: "bg-teal-50 text-teal-700",
  procesbeschrijving:  "bg-amber-50 text-amber-700",
  impactanalyse:       "bg-red-50 text-red-700",
};

const STATUS_STYLES: Record<string, string> = {
  concept:      "bg-gray-100 text-gray-600",
  review:       "bg-amber-50 text-amber-700",
  geaccepteerd: "bg-green-50 text-green-700",
  afgekeurd:    "bg-red-50 text-red-700",
};

const PRIO_STYLES: Record<string, string> = {
  kritiek: "text-red-600",
  hoog:    "text-orange-500",
  medium:  "text-gray-500",
  laag:    "text-gray-400",
};

// ── Wizard tab types ──────────────────────────────────────────────────────────

type WizardType = "user_story" | "requirements" | "gherkin" | "impact" | "process";

const WIZARD_TYPES: { id: WizardType; label: string; icon: string; endpoint: string }[] = [
  { id: "user_story",    label: "User Story",       icon: "📝", endpoint: "/api/v1/fb/user-story" },
  { id: "requirements",  label: "Requirements",     icon: "📋", endpoint: "/api/v1/fb/requirements" },
  { id: "impact",        label: "Impactanalyse",    icon: "🔍", endpoint: "/api/v1/fb/impact" },
  { id: "process",       label: "Procesbeschrijving", icon: "🔄", endpoint: "/api/v1/fb/process" },
  { id: "gherkin",       label: "Gherkin",          icon: "✅", endpoint: "/api/v1/fb/gherkin" },
];

export default function ProjectDetailPage({ params }: { params: { id: string } }) {
  const projectId = params.id;

  const [project, setProject]       = useState<Project | null>(null);
  const [items, setItems]           = useState<FbItem[]>([]);
  const [loading, setLoading]       = useState(true);
  const [typeFilter, setTypeFilter] = useState<string>("");
  const [showWizard, setShowWizard] = useState(false);
  const [wizardType, setWizardType] = useState<WizardType>("user_story");
  const [beschrijving, setBeschr]   = useState("");
  const [generating, setGenerating] = useState(false);
  const [resultaat, setResultaat]   = useState<string | null>(null);
  const [exportLoading, setExport]  = useState(false);

  useEffect(() => {
    fetch(`${API}/api/v1/fb/projects/${projectId}`)
      .then(r => r.ok ? r.json() : null)
      .then(d => {
        if (d) {
          setProject(d.project);
          setItems(d.items ?? []);
        }
      })
      .finally(() => setLoading(false));
  }, [projectId]);

  const filteredItems = typeFilter
    ? items.filter(i => i.type === typeFilter)
    : items;

  async function handleGenerate(e: React.FormEvent) {
    e.preventDefault();
    if (!beschrijving.trim()) return;
    setGenerating(true);
    setResultaat(null);

    const wt = WIZARD_TYPES.find(w => w.id === wizardType)!;
    const body: Record<string, unknown> = {
      beschrijving,
      project_id: projectId,
      opslaan: true,
    };
    if (wizardType === "gherkin") {
      body["user_story"] = beschrijving;
      delete body["beschrijving"];
    }
    if (wizardType === "impact") {
      body["wijzigingsverzoek"] = beschrijving;
      delete body["beschrijving"];
    }

    try {
      const r = await fetch(`${API}${wt.endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await r.json();
      if (r.ok) {
        setResultaat(data.markdown ?? data.gherkin ?? JSON.stringify(data, null, 2));
        // Herlaad items
        const reload = await fetch(`${API}/api/v1/fb/projects/${projectId}`);
        if (reload.ok) {
          const d = await reload.json();
          setItems(d.items ?? []);
        }
      } else {
        setResultaat(`Fout: ${data.detail ?? "Onbekende fout"}`);
      }
    } catch {
      setResultaat("Verbindingsfout — controleer de backend.");
    } finally {
      setGenerating(false);
    }
  }

  async function handleExport() {
    setExport(true);
    try {
      const r = await fetch(`${API}/api/v1/fb/export?project_id=${projectId}`);
      if (r.ok) {
        const blob = await r.blob();
        const url  = URL.createObjectURL(blob);
        const a    = document.createElement("a");
        a.href     = url;
        a.download = `fb_${project?.naam ?? "export"}.docx`;
        a.click();
        URL.revokeObjectURL(url);
      }
    } finally {
      setExport(false);
    }
  }

  if (loading) {
    return (
      <div className="flex h-48 items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-brand-200 border-t-brand-600" />
      </div>
    );
  }

  if (!project) {
    return <p className="text-sm text-gray-400">Project niet gevonden.</p>;
  }

  return (
    <div className="max-w-5xl space-y-6">
      {/* Breadcrumb */}
      <nav className="text-xs text-gray-400">
        <a href="/dashboard/fb" className="hover:text-gray-600">Functioneel Beheer</a>
        <span className="mx-1.5">›</span>
        <span className="text-gray-600">{project.naam}</span>
      </nav>

      {/* Project header */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">{project.naam}</h1>
          {project.omschrijving && (
            <p className="mt-1 text-sm text-gray-500">{project.omschrijving}</p>
          )}
          <div className="mt-2 flex gap-2">
            {project.jira_project && (
              <span className="rounded-md bg-blue-50 px-2 py-0.5 text-xs text-blue-700">
                Jira: {project.jira_project}
              </span>
            )}
            {project.ado_project && (
              <span className="rounded-md bg-indigo-50 px-2 py-0.5 text-xs text-indigo-700">
                ADO: {project.ado_project}
              </span>
            )}
            {project.confluence_space && (
              <span className="rounded-md bg-teal-50 px-2 py-0.5 text-xs text-teal-700">
                Confluence: {project.confluence_space}
              </span>
            )}
          </div>
        </div>
        <div className="flex gap-2">
          <button
            onClick={handleExport}
            disabled={exportLoading || items.length === 0}
            className="rounded-lg border border-gray-200 px-3 py-2 text-xs font-medium text-gray-600 hover:bg-gray-50 disabled:opacity-40"
          >
            {exportLoading ? "Exporteren…" : "⬇ Word-export"}
          </button>
          <button
            onClick={() => setShowWizard(v => !v)}
            className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
          >
            + Nieuw verzoek
          </button>
        </div>
      </div>

      {/* Wizard */}
      {showWizard && (
        <div className="rounded-xl border border-brand-200 bg-brand-50 p-5 space-y-4">
          <h2 className="text-sm font-semibold text-brand-900">Nieuw verzoek — AI generatie</h2>

          {/* Type selector */}
          <div className="flex flex-wrap gap-2">
            {WIZARD_TYPES.map(wt => (
              <button
                key={wt.id}
                onClick={() => setWizardType(wt.id)}
                className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                  wizardType === wt.id
                    ? "bg-brand-600 text-white"
                    : "border border-gray-200 bg-white text-gray-600 hover:bg-gray-50"
                }`}
              >
                {wt.icon} {wt.label}
              </button>
            ))}
          </div>

          <form onSubmit={handleGenerate} className="space-y-3">
            <textarea
              value={beschrijving}
              onChange={e => setBeschr(e.target.value)}
              placeholder={
                wizardType === "user_story"    ? "Beschrijf de gewenste functionaliteit of het probleem…" :
                wizardType === "requirements"  ? "Beschrijf het bedrijfsproces om te analyseren…" :
                wizardType === "gherkin"       ? "Plak een user story voor Gherkin generatie…" :
                wizardType === "impact"        ? "Beschrijf de gewenste wijziging of het wijzigingsverzoek…" :
                                                 "Beschrijf het proces voor de BPMN-beschrijving…"
              }
              required
              rows={4}
              className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-400"
            />
            <div className="flex gap-2">
              <button
                type="submit"
                disabled={generating}
                className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60"
              >
                {generating ? (
                  <span className="flex items-center gap-2">
                    <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white/30 border-t-white" />
                    Genereren…
                  </span>
                ) : "Genereren"}
              </button>
              <button
                type="button"
                onClick={() => { setShowWizard(false); setResultaat(null); }}
                className="rounded-lg border border-gray-200 px-4 py-2 text-sm text-gray-600 hover:bg-gray-50"
              >
                Sluiten
              </button>
            </div>
          </form>

          {/* Resultaat */}
          {resultaat && (
            <div className="rounded-lg border border-gray-200 bg-white p-4">
              <p className="mb-2 text-xs font-semibold text-gray-400 uppercase tracking-wide">Gegenereerd resultaat</p>
              <pre className="whitespace-pre-wrap text-sm text-gray-700 font-sans">{resultaat}</pre>
            </div>
          )}
        </div>
      )}

      {/* Items backlog */}
      <div>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-gray-700">
            Backlog — {filteredItems.length} items
          </h2>
          <select
            value={typeFilter}
            onChange={e => setTypeFilter(e.target.value)}
            className="rounded-lg border border-gray-200 px-2 py-1 text-xs text-gray-600 focus:outline-none"
          >
            <option value="">Alle typen</option>
            {Object.entries(TYPE_LABELS).map(([k, v]) => (
              <option key={k} value={k}>{v}</option>
            ))}
          </select>
        </div>

        {filteredItems.length === 0 ? (
          <div className="rounded-xl border border-dashed border-gray-200 py-12 text-center">
            <p className="text-sm text-gray-400">
              {items.length === 0 ? "Nog geen items — gebruik de wizard om te starten." : "Geen items voor dit filter."}
            </p>
          </div>
        ) : (
          <div className="overflow-hidden rounded-xl border border-gray-100 bg-white">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-gray-100 text-xs font-semibold text-gray-400">
                  <th className="px-4 py-3 text-left">Type</th>
                  <th className="px-4 py-3 text-left">Titel</th>
                  <th className="px-4 py-3 text-left">Status</th>
                  <th className="px-4 py-3 text-left">Prio</th>
                  <th className="px-4 py-3 text-left">Score</th>
                  <th className="px-4 py-3 text-left">Versie</th>
                  <th className="px-4 py-3 text-left">Datum</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-50">
                {filteredItems.map(item => (
                  <tr
                    key={item.id}
                    className="hover:bg-gray-50 transition-colors cursor-pointer"
                    onClick={() => window.location.href = `/dashboard/fb/items/${item.id}`}
                  >
                    <td className="px-4 py-3">
                      <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${TYPE_COLORS[item.type] ?? "bg-gray-100 text-gray-600"}`}>
                        {TYPE_LABELS[item.type] ?? item.type}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-medium text-gray-800 max-w-[220px] truncate">
                      {item.titel}
                    </td>
                    <td className="px-4 py-3">
                      <span className={`rounded-full px-2 py-0.5 text-xs ${STATUS_STYLES[item.status] ?? "bg-gray-100 text-gray-600"}`}>
                        {item.status}
                      </span>
                    </td>
                    <td className={`px-4 py-3 text-xs font-medium ${PRIO_STYLES[item.prioriteit] ?? "text-gray-500"}`}>
                      {item.prioriteit}
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-500">
                      {item.kwaliteits_score != null ? `${item.kwaliteits_score}/10` : "—"}
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-400">v{item.versie}</td>
                    <td className="px-4 py-3 text-xs text-gray-400">
                      {new Date(item.created_at).toLocaleDateString("nl-NL")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
