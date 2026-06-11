// WBS 4.3.1 — FB-dashboard: projectenoverzicht per tenant
"use client";

import { useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_BACKEND_URL ?? "http://localhost:8000";

interface Project {
  id: string;
  naam: string;
  omschrijving?: string;
  status: string;
  jira_project?: string;
  ado_project?: string;
  confluence_space?: string;
  created_at: string;
}

interface Usage {
  current_items: number;
  limit: number;
  remaining: number;
  plan: string;
  percentage: number;
}

const STATUS_STYLES: Record<string, string> = {
  actief:       "bg-green-50 text-green-700",
  concept:      "bg-amber-50 text-amber-700",
  gearchiveerd: "bg-gray-100 text-gray-500",
};

const CONNECTOR_ICONS: Record<string, string> = {
  jira:          "J",
  azure_devops:  "A",
  confluence:    "C",
};

export default function FbDashboardPage() {
  const [projects, setProjects]     = useState<Project[]>([]);
  const [usage, setUsage]           = useState<Usage | null>(null);
  const [loading, setLoading]       = useState(true);
  const [showNew, setShowNew]       = useState(false);
  const [newNaam, setNewNaam]       = useState("");
  const [newOmschr, setNewOmschr]   = useState("");
  const [creating, setCreating]     = useState(false);

  useEffect(() => {
    Promise.all([
      fetch(`${API}/api/v1/fb/projects`).then(r => r.ok ? r.json() : { projects: [] }),
      fetch(`${API}/api/v1/fb/usage`).then(r => r.ok ? r.json() : null),
    ]).then(([proj, use]) => {
      setProjects(proj.projects ?? []);
      setUsage(use);
    }).finally(() => setLoading(false));
  }, []);

  async function handleCreateProject(e: React.FormEvent) {
    e.preventDefault();
    if (!newNaam.trim()) return;
    setCreating(true);
    try {
      const r = await fetch(`${API}/api/v1/fb/projects`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ naam: newNaam, omschrijving: newOmschr }),
      });
      if (r.ok) {
        const { project } = await r.json();
        setProjects(p => [project, ...p]);
        setShowNew(false);
        setNewNaam("");
        setNewOmschr("");
      }
    } finally {
      setCreating(false);
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-48">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-brand-200 border-t-brand-600" />
      </div>
    );
  }

  return (
    <div className="max-w-5xl space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Functioneel Beheer</h1>
          <p className="mt-1 text-sm text-gray-500">
            AI-gestuurde user stories, requirements, testcases en impactanalyses
          </p>
        </div>
        <button
          onClick={() => setShowNew(v => !v)}
          className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 transition-colors"
        >
          + Nieuw project
        </button>
      </div>

      {/* Plan-gebruik meter */}
      {usage && (
        <div className="rounded-xl border border-gray-100 bg-white p-4">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-gray-700">
              Maandelijks gebruik — {usage.plan} plan
            </span>
            <span className="text-sm text-gray-500">
              {usage.current_items} / {usage.limit === 999999 ? "∞" : usage.limit} items
            </span>
          </div>
          <div className="h-2 rounded-full bg-gray-100 overflow-hidden">
            <div
              className={`h-full rounded-full transition-all ${
                usage.percentage >= 90 ? "bg-red-500" :
                usage.percentage >= 70 ? "bg-amber-500" : "bg-brand-500"
              }`}
              style={{ width: `${Math.min(usage.percentage, 100)}%` }}
            />
          </div>
          {usage.percentage >= 90 && (
            <p className="mt-2 text-xs text-red-600">
              Bijna vol — {usage.remaining} items resterend.{" "}
              <a href="/dashboard/billing" className="underline">Upgrade plan</a>
            </p>
          )}
        </div>
      )}

      {/* Nieuw project formulier */}
      {showNew && (
        <div className="rounded-xl border border-brand-200 bg-brand-50 p-5">
          <h2 className="mb-4 text-sm font-semibold text-brand-900">Nieuw project</h2>
          <form onSubmit={handleCreateProject} className="space-y-3">
            <input
              value={newNaam}
              onChange={e => setNewNaam(e.target.value)}
              placeholder="Projectnaam *"
              required
              className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-400"
            />
            <textarea
              value={newOmschr}
              onChange={e => setNewOmschr(e.target.value)}
              placeholder="Omschrijving (optioneel)"
              rows={2}
              className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-400"
            />
            <div className="flex gap-2">
              <button
                type="submit"
                disabled={creating}
                className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60"
              >
                {creating ? "Aanmaken…" : "Aanmaken"}
              </button>
              <button
                type="button"
                onClick={() => setShowNew(false)}
                className="rounded-lg border border-gray-200 px-4 py-2 text-sm text-gray-600 hover:bg-gray-50"
              >
                Annuleren
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Projecten grid */}
      {projects.length === 0 ? (
        <div className="rounded-xl border border-dashed border-gray-200 py-16 text-center">
          <p className="text-sm text-gray-400">Nog geen projecten — maak er een aan om te starten.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {projects.map(p => (
            <a
              key={p.id}
              href={`/dashboard/fb/projects/${p.id}`}
              className="group rounded-xl border border-gray-100 bg-white p-5 hover:border-brand-200 hover:shadow-sm transition-all"
            >
              <div className="flex items-start justify-between mb-3">
                <h3 className="font-semibold text-gray-900 group-hover:text-brand-700 transition-colors line-clamp-1">
                  {p.naam}
                </h3>
                <span className={`ml-2 shrink-0 rounded-full px-2 py-0.5 text-xs font-medium ${STATUS_STYLES[p.status] ?? "bg-gray-100 text-gray-500"}`}>
                  {p.status}
                </span>
              </div>

              {p.omschrijving && (
                <p className="mb-3 text-xs text-gray-400 line-clamp-2">{p.omschrijving}</p>
              )}

              {/* Connector badges */}
              <div className="flex gap-1.5">
                {p.jira_project && (
                  <span className="rounded-md bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-700">
                    Jira: {p.jira_project}
                  </span>
                )}
                {p.ado_project && (
                  <span className="rounded-md bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">
                    ADO
                  </span>
                )}
                {p.confluence_space && (
                  <span className="rounded-md bg-teal-50 px-2 py-0.5 text-xs font-medium text-teal-700">
                    Confluence
                  </span>
                )}
              </div>

              <p className="mt-3 text-xs text-gray-300">
                {new Date(p.created_at).toLocaleDateString("nl-NL")}
              </p>
            </a>
          ))}
        </div>
      )}

      {/* Quick actions */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          { label: "User Story",     href: "/dashboard/fb/wizard?type=user_story",    icon: "📝" },
          { label: "Requirements",   href: "/dashboard/fb/wizard?type=requirements",  icon: "📋" },
          { label: "Impactanalyse",  href: "/dashboard/fb/wizard?type=impact",        icon: "🔍" },
          { label: "Connectors",     href: "/dashboard/fb/connectors",                icon: "🔗" },
        ].map(a => (
          <a
            key={a.href}
            href={a.href}
            className="flex flex-col items-center justify-center gap-2 rounded-xl border border-gray-100 bg-white p-4 text-center hover:border-brand-200 hover:bg-brand-50 transition-all"
          >
            <span className="text-2xl">{a.icon}</span>
            <span className="text-xs font-medium text-gray-600">{a.label}</span>
          </a>
        ))}
      </div>
    </div>
  );
}
