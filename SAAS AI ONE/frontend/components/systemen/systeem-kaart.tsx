"use client";

import { useState } from "react";
import type { Systeem, DataPreview } from "@/lib/api/systemen";
import { deleteSysteem, testVerbinding, triggerSync, getDataPreview } from "@/lib/api/systemen";

const SYSTEEM_LABELS: Record<string, string> = {
  exact_online: "Exact Online",
  afas: "AFAS",
  m365: "Microsoft 365",
  sql: "SQL-database",
  api: "Externe API",
};

const SYSTEEM_ICONS: Record<string, string> = {
  exact_online: "🔵",
  afas: "🟠",
  m365: "🔷",
  sql: "🗄️",
  api: "🔌",
};

interface Props {
  systeem: Systeem;
  onDeleted: (id: string) => void;
}

export function SysteemKaart({ systeem, onDeleted }: Props) {
  const [testStatus, setTestStatus] = useState<"idle" | "loading" | "ok" | "error">("idle");
  const [testBericht, setTestBericht] = useState("");
  const [syncing, setSyncing] = useState(false);
  const [preview, setPreview] = useState<DataPreview | null>(null);
  const [showPreview, setShowPreview] = useState(false);
  const [deleting, setDeleting] = useState(false);

  async function handleTest() {
    setTestStatus("loading");
    setTestBericht("");
    try {
      const result = await testVerbinding(systeem.id);
      setTestStatus("ok");
      setTestBericht(result.bericht);
    } catch (err: unknown) {
      setTestStatus("error");
      setTestBericht(err instanceof Error ? err.message : "Verbinding mislukt");
    }
  }

  async function handleSync() {
    setSyncing(true);
    try {
      await triggerSync(systeem.source_system);
    } finally {
      setSyncing(false);
    }
  }

  async function handlePreview() {
    if (!showPreview) {
      const data = await getDataPreview(systeem.id);
      setPreview(data);
    }
    setShowPreview((v) => !v);
  }

  async function handleDelete() {
    if (!confirm(`${systeem.label ?? systeem.source_system} verwijderen? Alle geïndexeerde data wordt ook verwijderd.`)) return;
    setDeleting(true);
    try {
      await deleteSysteem(systeem.id);
      onDeleted(systeem.id);
    } finally {
      setDeleting(false);
    }
  }

  const systemLabel = SYSTEEM_LABELS[systeem.source_system] ?? systeem.source_system;
  const icon = SYSTEEM_ICONS[systeem.source_system] ?? "🔗";

  return (
    <div className="rounded-xl border border-surface-border bg-white p-5 shadow-sm">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="text-2xl">{icon}</span>
          <div>
            <h3 className="font-semibold text-gray-800">{systeem.label ?? systemLabel}</h3>
            <p className="text-xs text-gray-400">{systemLabel}</p>
          </div>
        </div>
        <span
          className={`rounded-full px-2 py-0.5 text-xs font-medium ${
            systeem.enabled
              ? "bg-green-50 text-green-700"
              : "bg-gray-100 text-gray-500"
          }`}
        >
          {systeem.enabled ? "Actief" : "Uitgeschakeld"}
        </span>
      </div>

      {/* Test verbinding status */}
      {testStatus !== "idle" && (
        <div
          className={`mt-3 rounded-lg px-3 py-2 text-sm ${
            testStatus === "ok"
              ? "bg-green-50 text-green-700"
              : testStatus === "error"
              ? "bg-red-50 text-red-700"
              : "bg-blue-50 text-blue-600"
          }`}
        >
          {testStatus === "loading" ? "Verbinding testen…" : testBericht}
        </div>
      )}

      {/* Preview */}
      {showPreview && preview && (
        <div className="mt-3 rounded-lg bg-surface-muted px-4 py-3 text-sm">
          <p className="text-gray-500">
            <span className="font-medium text-gray-700">{preview.chunks_geindexeerd.toLocaleString("nl-NL")}</span>{" "}
            chunks geïndexeerd
          </p>
          {preview.laatste_sync && (
            <p className="mt-1 text-gray-400 text-xs">
              Laatste sync:{" "}
              {new Date(preview.laatste_sync.gestart_op).toLocaleString("nl-NL")} —{" "}
              <span
                className={
                  preview.laatste_sync.status === "voltooid"
                    ? "text-green-600"
                    : "text-red-500"
                }
              >
                {preview.laatste_sync.status}
              </span>
            </p>
          )}
        </div>
      )}

      {/* Actions */}
      <div className="mt-4 flex flex-wrap gap-2">
        <button
          onClick={handleTest}
          disabled={testStatus === "loading"}
          className="rounded-lg border border-surface-border px-3 py-1.5 text-xs font-medium text-gray-600 hover:bg-surface-muted disabled:opacity-50 transition-colors"
        >
          {testStatus === "loading" ? "Testen…" : "Test verbinding"}
        </button>

        <button
          onClick={handleSync}
          disabled={syncing}
          className="rounded-lg border border-brand-200 bg-brand-50 px-3 py-1.5 text-xs font-medium text-brand-700 hover:bg-brand-100 disabled:opacity-50 transition-colors"
        >
          {syncing ? "Synchroniseren…" : "Sync starten"}
        </button>

        <button
          onClick={handlePreview}
          className="rounded-lg border border-surface-border px-3 py-1.5 text-xs font-medium text-gray-600 hover:bg-surface-muted transition-colors"
        >
          {showPreview ? "Verberg data" : "Bekijk data"}
        </button>

        <button
          onClick={handleDelete}
          disabled={deleting}
          className="ml-auto rounded-lg border border-red-200 px-3 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50 disabled:opacity-50 transition-colors"
        >
          {deleting ? "Verwijderen…" : "Verwijder"}
        </button>
      </div>
    </div>
  );
}
