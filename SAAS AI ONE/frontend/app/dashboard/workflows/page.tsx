"use client";
// WBS 3.3.1 + 3.1.4 — Workflow-overzicht + Template gallerij

import { useEffect, useState } from "react";

interface Workflow {
  id: string;
  name: string;
  active: boolean;
  tags?: { name: string }[];
  updatedAt?: string;
}

interface Template {
  template_id: string;
  name: string;
  description: string;
  wbs: string;
}

interface TemplateCategory {
  category: string;
  label: string;
  templates: Template[];
}

// ── Icoon-map ─────────────────────────────────────────────────────────────────
const CATEGORY_ICONS: Record<string, string> = {
  finance:          "💰",
  "customer-service": "🎧",
  sales:            "📈",
  hr:               "👥",
  operations:       "⚙️",
};

// ── WorkflowCard ──────────────────────────────────────────────────────────────
function WorkflowCard({ wf, onToggle, onDelete }: {
  wf: Workflow;
  onToggle: (id: string, active: boolean) => void;
  onDelete: (id: string) => void;
}) {
  return (
    <div className="flex items-center justify-between rounded-xl border border-gray-100 bg-white px-4 py-3 hover:border-brand-200 transition-all">
      <div className="flex items-center gap-3 min-w-0">
        <span className={`h-2.5 w-2.5 rounded-full shrink-0 ${wf.active ? "bg-green-500" : "bg-gray-300"}`} />
        <div className="min-w-0">
          <p className="text-sm font-medium text-gray-900 truncate">{wf.name}</p>
          {wf.updatedAt && (
            <p className="text-xs text-gray-400">{new Date(wf.updatedAt).toLocaleDateString("nl-NL")}</p>
          )}
        </div>
      </div>
      <div className="flex items-center gap-2 shrink-0">
        <a href={`/dashboard/workflows/${wf.id}/runs`}
           className="text-xs text-gray-400 hover:text-brand-600 transition-colors px-1">
          Logs
        </a>
        <button
          onClick={() => onToggle(wf.id, wf.active)}
          className={`rounded-lg px-3 py-1 text-xs font-medium transition-colors
            ${wf.active
              ? "bg-amber-50 text-amber-700 hover:bg-amber-100"
              : "bg-green-50 text-green-700 hover:bg-green-100"}`}
        >
          {wf.active ? "Deactiveer" : "Activeer"}
        </button>
        <button
          onClick={() => { if (confirm("Workflow verwijderen?")) onDelete(wf.id); }}
          className="rounded-lg p-1 text-gray-300 hover:text-red-500 transition-colors"
          title="Verwijderen"
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
              d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6M9 7V4h6v3M3 7h18" />
          </svg>
        </button>
      </div>
    </div>
  );
}

// ── TemplateCard ──────────────────────────────────────────────────────────────
function TemplateCard({ tpl, onActivate, activating }: {
  tpl: Template;
  onActivate: (id: string) => void;
  activating: string | null;
}) {
  return (
    <div className="rounded-xl border border-gray-100 bg-white p-4 flex flex-col gap-2 hover:border-brand-200 hover:shadow-sm transition-all">
      <p className="text-sm font-semibold text-gray-900 line-clamp-1">{tpl.name}</p>
      <p className="text-xs text-gray-500 line-clamp-3 flex-1">{tpl.description}</p>
      <button
        onClick={() => onActivate(tpl.template_id)}
        disabled={activating === tpl.template_id}
        className="mt-1 w-full rounded-lg bg-brand-600 py-1.5 text-xs font-semibold text-white
                   hover:bg-brand-700 disabled:opacity-50 transition-colors"
      >
        {activating === tpl.template_id ? "Activeren…" : "Activeer template"}
      </button>
    </div>
  );
}

// ── Page ──────────────────────────────────────────────────────────────────────
export default function WorkflowsPage() {
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [categories, setCategories] = useState<TemplateCategory[]>([]);
  const [usage, setUsage] = useState<{ current_runs: number; limit: number; pct_used: number } | null>(null);
  const [activating, setActivating] = useState<string | null>(null);
  const [tab, setTab] = useState<"workflows" | "templates">("workflows");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      fetch("/api/workflows").then(r => r.json()),
      fetch("/api/workflows/templates").then(r => r.json()),
      fetch("/api/workflows/usage").then(r => r.json()),
    ]).then(([wf, tpl, usg]) => {
      setWorkflows(wf.workflows ?? []);
      setCategories(tpl.categories ?? []);
      setUsage(usg);
    }).catch(() => setError("Laden mislukt")).finally(() => setLoading(false));
  }, []);

  const handleToggle = async (id: string, currentlyActive: boolean) => {
    await fetch(`/api/workflows/${id}/toggle`, { method: "POST" });
    setWorkflows(prev => prev.map(w => w.id === id ? { ...w, active: !currentlyActive } : w));
  };

  const handleDelete = async (id: string) => {
    await fetch(`/api/workflows/${id}`, { method: "DELETE" });
    setWorkflows(prev => prev.filter(w => w.id !== id));
  };

  const handleActivateTemplate = async (templateId: string) => {
    setActivating(templateId);
    try {
      const res = await fetch(`/api/workflows/templates/${templateId}/activate`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: "{}",
      });
      if (res.ok) {
        const data = await res.json();
        setWorkflows(prev => [...prev, { id: data.workflow_id, name: data.name, active: data.active }]);
        setTab("workflows");
      } else {
        const err = await res.json();
        alert(err.detail?.error ?? "Activatie mislukt");
      }
    } finally {
      setActivating(null);
    }
  };

  return (
    <div className="max-w-4xl">
      <div className="mb-6 flex items-start justify-between">
        <div>
          <h1 className="text-xl font-bold text-gray-900">Procesautomatisering</h1>
          <p className="mt-1 text-sm text-gray-500">Beheer workflows en activeer kant-en-klare templates.</p>
        </div>
        {usage && (
          <div className="rounded-xl border border-gray-100 bg-white px-4 py-2 text-right">
            <p className="text-xs text-gray-400">Runs deze maand</p>
            <p className="text-lg font-bold text-gray-900">
              {usage.current_runs}<span className="text-xs font-normal text-gray-400">/{usage.limit === 999999 ? "∞" : usage.limit}</span>
            </p>
            {usage.limit < 999999 && (
              <div className="mt-1 h-1.5 w-24 rounded-full bg-gray-100">
                <div className="h-1.5 rounded-full bg-brand-500 transition-all"
                     style={{ width: `${Math.min(usage.pct_used, 100)}%` }} />
              </div>
            )}
          </div>
        )}
      </div>

      {/* Tabs */}
      <div className="mb-5 flex gap-1 border-b border-gray-100">
        {(["workflows", "templates"] as const).map(t => (
          <button key={t} onClick={() => setTab(t)}
            className={`px-4 py-2 text-sm font-medium transition-colors border-b-2 -mb-px
              ${tab === t ? "border-brand-500 text-brand-600" : "border-transparent text-gray-500 hover:text-gray-700"}`}>
            {t === "workflows" ? `Mijn workflows (${workflows.length})` : "Template gallerij"}
          </button>
        ))}
      </div>

      {loading && <p className="text-sm text-gray-400">Laden…</p>}
      {error  && <p className="text-sm text-red-500">{error}</p>}

      {/* Workflows tab */}
      {!loading && tab === "workflows" && (
        <div className="space-y-2">
          {workflows.length === 0 ? (
            <div className="rounded-xl border border-dashed border-gray-200 py-12 text-center">
              <p className="text-sm text-gray-400">Nog geen workflows. Activeer een template om te beginnen.</p>
              <button onClick={() => setTab("templates")} className="mt-2 text-sm text-brand-600 hover:underline">
                Bekijk templates →
              </button>
            </div>
          ) : (
            workflows.map(wf => (
              <WorkflowCard key={wf.id} wf={wf} onToggle={handleToggle} onDelete={handleDelete} />
            ))
          )}
        </div>
      )}

      {/* Templates tab */}
      {!loading && tab === "templates" && (
        <div className="space-y-6">
          {categories.map(cat => (
            <section key={cat.category}>
              <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-gray-700">
                <span>{CATEGORY_ICONS[cat.category] ?? "🔧"}</span>
                {cat.label}
              </h2>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {cat.templates.map(tpl => (
                  <TemplateCard key={tpl.template_id} tpl={tpl}
                    onActivate={handleActivateTemplate} activating={activating} />
                ))}
              </div>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
