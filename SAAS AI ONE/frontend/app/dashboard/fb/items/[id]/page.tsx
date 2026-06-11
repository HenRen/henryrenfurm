// WBS 4.3.3 — FB-item editor: bewerk AI-output + versie-switcher
"use client";

import { useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_BACKEND_URL ?? "http://localhost:8000";

interface FbItem {
  id: string;
  type: string;
  titel: string;
  inhoud: string;
  status: string;
  prioriteit: string;
  ai_model?: string;
  kwaliteits_score?: number;
  kwaliteits_feedback?: string;
  versie: number;
  jira_issue_key?: string;
  ado_work_item_id?: string;
  confluence_page_id?: string;
  project_id: string;
  created_at: string;
  updated_at: string;
}

interface Versie {
  versie: number;
  inhoud: string;
  ai_model?: string;
  created_at: string;
}

const TYPE_LABELS: Record<string, string> = {
  user_story:          "User Story",
  requirement:         "Requirement",
  testcase:            "Testcase",
  acceptatiecriterium: "Acceptatiecriterium",
  procesbeschrijving:  "Procesbeschrijving",
  impactanalyse:       "Impactanalyse",
};

const STATUS_OPTIONS = ["concept", "review", "geaccepteerd", "afgekeurd", "gearchiveerd"];
const PRIO_OPTIONS   = ["kritiek", "hoog", "medium", "laag"];

export default function FbItemPage({ params }: { params: { id: string } }) {
  const itemId = params.id;

  const [item, setItem]             = useState<FbItem | null>(null);
  const [versies, setVersies]       = useState<Versie[]>([]);
  const [loading, setLoading]       = useState(true);
  const [editMode, setEditMode]     = useState(false);
  const [inhoudEdit, setInhoudEdit] = useState("");
  const [titelEdit, setTitelEdit]   = useState("");
  const [statusEdit, setStatusEdit] = useState("");
  const [prioEdit, setPrioEdit]     = useState("");
  const [saving, setSaving]         = useState(false);
  const [checking, setChecking]     = useState(false);
  const [selectedVersie, setSelVersie] = useState<number | null>(null);
  const [pushTarget, setPushTarget] = useState<string | null>(null);
  const [pushInput, setPushInput]   = useState("");
  const [pushing, setPushing]       = useState(false);

  useEffect(() => {
    Promise.all([
      fetch(`${API}/api/v1/fb/items/${itemId}`).then(r => r.ok ? r.json() : null),
      fetch(`${API}/api/v1/fb/items/${itemId}/versions`).then(r => r.ok ? r.json() : { versies: [] }),
    ]).then(([itemData, versData]) => {
      if (itemData?.item) {
        const it = itemData.item as FbItem;
        setItem(it);
        setInhoudEdit(it.inhoud);
        setTitelEdit(it.titel);
        setStatusEdit(it.status);
        setPrioEdit(it.prioriteit);
      }
      setVersies(versData.versies ?? []);
    }).finally(() => setLoading(false));
  }, [itemId]);

  async function handleSave() {
    setSaving(true);
    try {
      const r = await fetch(`${API}/api/v1/fb/items/${itemId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          titel: titelEdit,
          inhoud: inhoudEdit,
          status: statusEdit,
          prioriteit: prioEdit,
        }),
      });
      if (r.ok) {
        const data = await r.json();
        setItem(prev => prev ? {
          ...prev,
          titel: titelEdit,
          inhoud: inhoudEdit,
          status: statusEdit,
          prioriteit: prioEdit,
          versie: data.versie,
        } : prev);
        // Herlaad versies
        const vr = await fetch(`${API}/api/v1/fb/items/${itemId}/versions`);
        if (vr.ok) setVersies((await vr.json()).versies ?? []);
        setEditMode(false);
      }
    } finally {
      setSaving(false);
    }
  }

  async function handleQualityCheck() {
    setChecking(true);
    try {
      const r = await fetch(`${API}/api/v1/fb/quality-check`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ item_id: itemId }),
      });
      if (r.ok) {
        const data = await r.json();
        setItem(prev => prev ? {
          ...prev,
          kwaliteits_score: data.score,
          kwaliteits_feedback: data.feedback,
        } : prev);
      }
    } finally {
      setChecking(false);
    }
  }

  async function handlePush() {
    if (!pushTarget || !pushInput.trim()) return;
    setPushing(true);
    try {
      const endpoint = pushTarget === "jira"
        ? `/api/v1/fb/items/${itemId}/push-jira`
        : pushTarget === "ado"
        ? `/api/v1/fb/items/${itemId}/push-ado`
        : `/api/v1/fb/items/${itemId}/push-confluence`;

      const body = pushTarget === "jira"
        ? { project_key: pushInput }
        : pushTarget === "confluence"
        ? { space_key: pushInput }
        : {};

      const r = await fetch(`${API}${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (r.ok) {
        const data = await r.json();
        alert(`Succesvol gepusht! ${data.jira_url ?? data.ado_url ?? data.confluence_url ?? ""}`);
        setPushTarget(null);
      } else {
        const err = await r.json();
        alert(`Fout: ${err.detail}`);
      }
    } finally {
      setPushing(false);
    }
  }

  if (loading) {
    return (
      <div className="flex h-48 items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-brand-200 border-t-brand-600" />
      </div>
    );
  }

  if (!item) return <p className="text-sm text-gray-400">Item niet gevonden.</p>;

  const displayInhoud = selectedVersie != null
    ? (versies.find(v => v.versie === selectedVersie)?.inhoud ?? item.inhoud)
    : item.inhoud;

  return (
    <div className="max-w-4xl space-y-6">
      {/* Breadcrumb */}
      <nav className="text-xs text-gray-400">
        <a href="/dashboard/fb" className="hover:text-gray-600">Functioneel Beheer</a>
        <span className="mx-1.5">›</span>
        <a href={`/dashboard/fb/projects/${item.project_id}`} className="hover:text-gray-600">
          Project
        </a>
        <span className="mx-1.5">›</span>
        <span className="text-gray-600">{TYPE_LABELS[item.type] ?? item.type}</span>
      </nav>

      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1 min-w-0">
          {editMode ? (
            <input
              value={titelEdit}
              onChange={e => setTitelEdit(e.target.value)}
              className="w-full rounded-lg border border-gray-200 px-3 py-2 text-xl font-bold focus:outline-none focus:ring-2 focus:ring-brand-400"
            />
          ) : (
            <h1 className="text-xl font-bold text-gray-900">{item.titel}</h1>
          )}
          <div className="mt-2 flex flex-wrap gap-2">
            <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-700">
              {TYPE_LABELS[item.type] ?? item.type}
            </span>
            {editMode ? (
              <>
                <select value={statusEdit} onChange={e => setStatusEdit(e.target.value)}
                  className="rounded-lg border border-gray-200 px-2 py-0.5 text-xs focus:outline-none">
                  {STATUS_OPTIONS.map(s => <option key={s} value={s}>{s}</option>)}
                </select>
                <select value={prioEdit} onChange={e => setPrioEdit(e.target.value)}
                  className="rounded-lg border border-gray-200 px-2 py-0.5 text-xs focus:outline-none">
                  {PRIO_OPTIONS.map(p => <option key={p} value={p}>{p}</option>)}
                </select>
              </>
            ) : (
              <>
                <span className="rounded-full bg-gray-100 px-2.5 py-0.5 text-xs text-gray-600">{item.status}</span>
                <span className="rounded-full bg-gray-100 px-2.5 py-0.5 text-xs text-gray-500">{item.prioriteit}</span>
              </>
            )}
            <span className="text-xs text-gray-400">v{item.versie} · {item.ai_model ?? "AI"}</span>
          </div>
        </div>

        <div className="flex gap-2 shrink-0">
          {!editMode ? (
            <button
              onClick={() => setEditMode(true)}
              className="rounded-lg border border-gray-200 px-3 py-1.5 text-xs font-medium text-gray-600 hover:bg-gray-50"
            >
              ✏️ Bewerken
            </button>
          ) : (
            <>
              <button
                onClick={handleSave}
                disabled={saving}
                className="rounded-lg bg-brand-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-brand-700 disabled:opacity-60"
              >
                {saving ? "Opslaan…" : "Opslaan"}
              </button>
              <button
                onClick={() => { setEditMode(false); setInhoudEdit(item.inhoud); }}
                className="rounded-lg border border-gray-200 px-3 py-1.5 text-xs text-gray-600 hover:bg-gray-50"
              >
                Annuleren
              </button>
            </>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        {/* Inhoud */}
        <div className="lg:col-span-2 space-y-4">
          <div className="rounded-xl border border-gray-100 bg-white p-5">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-gray-700">Inhoud</h2>
              {selectedVersie != null && (
                <span className="text-xs text-amber-600 font-medium">
                  Versie {selectedVersie} (alleen-lezen)
                </span>
              )}
            </div>
            {editMode && selectedVersie == null ? (
              <textarea
                value={inhoudEdit}
                onChange={e => setInhoudEdit(e.target.value)}
                rows={16}
                className="w-full rounded-lg border border-gray-200 p-3 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-brand-400"
              />
            ) : (
              <pre className="whitespace-pre-wrap text-sm text-gray-700 font-sans leading-relaxed">
                {displayInhoud}
              </pre>
            )}
          </div>

          {/* Kwaliteitscheck */}
          <div className="rounded-xl border border-gray-100 bg-white p-5">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-semibold text-gray-700">Kwaliteitsscore</h2>
              <button
                onClick={handleQualityCheck}
                disabled={checking}
                className="rounded-lg border border-gray-200 px-3 py-1.5 text-xs font-medium text-gray-600 hover:bg-gray-50 disabled:opacity-60"
              >
                {checking ? "Beoordelen…" : "🔍 Kwaliteitscheck"}
              </button>
            </div>
            {item.kwaliteits_score != null ? (
              <div className="space-y-2">
                <div className="flex items-center gap-3">
                  <span className={`text-2xl font-bold ${
                    item.kwaliteits_score >= 8 ? "text-green-600" :
                    item.kwaliteits_score >= 6 ? "text-amber-500" : "text-red-500"
                  }`}>{item.kwaliteits_score}/10</span>
                  <div className="flex-1 h-2 rounded-full bg-gray-100">
                    <div
                      className={`h-full rounded-full ${
                        item.kwaliteits_score >= 8 ? "bg-green-500" :
                        item.kwaliteits_score >= 6 ? "bg-amber-500" : "bg-red-500"
                      }`}
                      style={{ width: `${item.kwaliteits_score * 10}%` }}
                    />
                  </div>
                </div>
                {item.kwaliteits_feedback && (
                  <p className="text-xs text-gray-500">{item.kwaliteits_feedback}</p>
                )}
              </div>
            ) : (
              <p className="text-xs text-gray-400">Nog niet beoordeeld — klik op Kwaliteitscheck.</p>
            )}
          </div>
        </div>

        {/* Zijpaneel */}
        <div className="space-y-4">
          {/* Versie-switcher */}
          {versies.length > 0 && (
            <div className="rounded-xl border border-gray-100 bg-white p-4">
              <h3 className="mb-3 text-sm font-semibold text-gray-700">Versies</h3>
              <div className="space-y-1.5">
                <button
                  onClick={() => setSelVersie(null)}
                  className={`w-full text-left rounded-lg px-3 py-2 text-xs transition-colors ${
                    selectedVersie == null ? "bg-brand-50 text-brand-700 font-medium" : "hover:bg-gray-50 text-gray-600"
                  }`}
                >
                  v{item.versie} (huidig)
                </button>
                {versies.filter(v => v.versie !== item.versie).map(v => (
                  <button
                    key={v.versie}
                    onClick={() => setSelVersie(v.versie)}
                    className={`w-full text-left rounded-lg px-3 py-2 text-xs transition-colors ${
                      selectedVersie === v.versie ? "bg-amber-50 text-amber-700 font-medium" : "hover:bg-gray-50 text-gray-600"
                    }`}
                  >
                    v{v.versie} — {new Date(v.created_at).toLocaleDateString("nl-NL")}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Externe koppelingen */}
          <div className="rounded-xl border border-gray-100 bg-white p-4">
            <h3 className="mb-3 text-sm font-semibold text-gray-700">Externe koppelingen</h3>

            {item.jira_issue_key && (
              <div className="mb-2 flex items-center justify-between rounded-lg bg-blue-50 px-3 py-2">
                <span className="text-xs font-medium text-blue-700">Jira: {item.jira_issue_key}</span>
              </div>
            )}
            {item.ado_work_item_id && (
              <div className="mb-2 flex items-center justify-between rounded-lg bg-indigo-50 px-3 py-2">
                <span className="text-xs font-medium text-indigo-700">ADO: #{item.ado_work_item_id}</span>
              </div>
            )}
            {item.confluence_page_id && (
              <div className="mb-2 flex items-center justify-between rounded-lg bg-teal-50 px-3 py-2">
                <span className="text-xs font-medium text-teal-700">Confluence ✓</span>
              </div>
            )}

            {/* Push knoppen */}
            <div className="mt-3 space-y-1.5">
              {[
                { id: "jira",       label: "→ Jira",       placeholder: "Project key (b.v. PROJ)" },
                { id: "ado",        label: "→ Azure DevOps", placeholder: "" },
                { id: "confluence", label: "→ Confluence",  placeholder: "Space key (b.v. IT)" },
              ].map(t => (
                <div key={t.id}>
                  <button
                    onClick={() => setPushTarget(pushTarget === t.id ? null : t.id)}
                    className="w-full text-left rounded-lg border border-gray-100 px-3 py-2 text-xs text-gray-600 hover:bg-gray-50"
                  >
                    {t.label}
                  </button>
                  {pushTarget === t.id && t.placeholder && (
                    <div className="mt-1.5 flex gap-1.5">
                      <input
                        value={pushInput}
                        onChange={e => setPushInput(e.target.value)}
                        placeholder={t.placeholder}
                        className="flex-1 rounded-lg border border-gray-200 px-2 py-1.5 text-xs focus:outline-none"
                      />
                      <button
                        onClick={handlePush}
                        disabled={pushing}
                        className="rounded-lg bg-brand-600 px-2.5 py-1.5 text-xs text-white hover:bg-brand-700 disabled:opacity-60"
                      >
                        {pushing ? "…" : "Push"}
                      </button>
                    </div>
                  )}
                  {pushTarget === t.id && !t.placeholder && (
                    <div className="mt-1.5">
                      <button
                        onClick={handlePush}
                        disabled={pushing}
                        className="w-full rounded-lg bg-brand-600 py-1.5 text-xs text-white hover:bg-brand-700 disabled:opacity-60"
                      >
                        {pushing ? "Pushen…" : "Pushen"}
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* Meta */}
          <div className="rounded-xl border border-gray-100 bg-white p-4 text-xs text-gray-400 space-y-1">
            <p>Aangemaakt: {new Date(item.created_at).toLocaleString("nl-NL")}</p>
            <p>Bijgewerkt: {new Date(item.updated_at).toLocaleString("nl-NL")}</p>
            {item.ai_model && <p>Model: {item.ai_model}</p>}
          </div>
        </div>
      </div>
    </div>
  );
}
