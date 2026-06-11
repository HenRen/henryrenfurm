// WBS 1A.12.3 — Admin-dashboard 'Ollama & RAG' — alleen platform-admin zichtbaar
import type { Metadata } from "next";

export const metadata: Metadata = { title: "Ollama & RAG Monitoring" };

// Fetch helpers — server-side, geen client auth nodig (service role key)
async function fetchOllamaMetrics() {
  const url = `${process.env.BACKEND_URL ?? "http://localhost:8000"}/api/v1/admin/ollama/metrics?limit=60`;
  try {
    const res = await fetch(url, {
      headers: { Authorization: `Bearer ${process.env.ADMIN_SERVICE_TOKEN ?? ""}` },
      next: { revalidate: 60 },
    });
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

async function fetchRagSummary() {
  const url = `${process.env.BACKEND_URL ?? "http://localhost:8000"}/api/v1/admin/rag/summary`;
  try {
    const res = await fetch(url, {
      headers: { Authorization: `Bearer ${process.env.ADMIN_SERVICE_TOKEN ?? ""}` },
      next: { revalidate: 300 },
    });
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

// ── Stat Card ──────────────────────────────────────────────────────

function StatCard({ label, value, unit = "", color = "gray" }: {
  label: string;
  value: string | number;
  unit?: string;
  color?: "gray" | "green" | "red" | "blue";
}) {
  const colorMap = {
    gray: "text-gray-800",
    green: "text-green-600",
    red: "text-red-600",
    blue: "text-blue-600",
  };
  return (
    <div className="rounded-xl border border-surface-border bg-white p-4">
      <p className="text-xs font-medium text-gray-400 uppercase tracking-wide">{label}</p>
      <p className={`mt-1 text-2xl font-bold ${colorMap[color]}`}>
        {value}<span className="text-sm font-normal text-gray-500 ml-1">{unit}</span>
      </p>
    </div>
  );
}

// ── Mini-tabel ─────────────────────────────────────────────────────

function DistributionTable({ data, title }: { data: Record<string, number>; title: string }) {
  const entries = Object.entries(data).sort((a, b) => b[1] - a[1]);
  const total = entries.reduce((s, [, v]) => s + v, 0);
  return (
    <div>
      <p className="text-xs font-semibold text-gray-500 mb-2">{title}</p>
      <div className="space-y-1">
        {entries.map(([key, count]) => (
          <div key={key} className="flex items-center gap-2">
            <span className="text-xs text-gray-600 w-28 truncate">{key}</span>
            <div className="flex-1 bg-gray-100 rounded-full h-1.5">
              <div
                className="bg-brand-500 h-1.5 rounded-full"
                style={{ width: `${Math.round((count / total) * 100)}%` }}
              />
            </div>
            <span className="text-xs text-gray-500 w-8 text-right">{count}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

// ── Page ───────────────────────────────────────────────────────────

export default async function AdminMonitoringPage() {
  const [ollamaData, ragSummary] = await Promise.all([
    fetchOllamaMetrics(),
    fetchRagSummary(),
  ]);

  const latestMetric = ollamaData?.metrics?.[0];
  const ollamaOk = latestMetric?.ollama_ok ?? false;

  return (
    <div className="max-w-5xl space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-xl font-bold text-gray-900">Ollama & RAG Monitoring</h1>
        <p className="mt-1 text-sm text-gray-500">
          Alleen zichtbaar voor platform-admins. Verversing: elke 60s (server revalidate).
        </p>
      </div>

      {/* Ollama status */}
      <section>
        <h2 className="text-sm font-semibold text-gray-700 mb-3">Ollama Status</h2>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <StatCard
            label="Status"
            value={ollamaOk ? "Online" : "Offline"}
            color={ollamaOk ? "green" : "red"}
          />
          <StatCard
            label="CPU"
            value={latestMetric?.cpu_percent?.toFixed(1) ?? "—"}
            unit="%"
            color={latestMetric?.cpu_percent > 80 ? "red" : "gray"}
          />
          <StatCard
            label="RAM gebruikt"
            value={latestMetric?.ram_used_gb?.toFixed(1) ?? "—"}
            unit="GB"
            color={latestMetric?.ram_percent > 85 ? "red" : "gray"}
          />
          <StatCard
            label="VRAM"
            value={latestMetric?.vram_used_mb != null
              ? `${Math.round(latestMetric.vram_used_mb)}`
              : "n.v.t."}
            unit={latestMetric?.vram_used_mb != null ? "MB" : ""}
          />
        </div>
        {latestMetric && (
          <p className="mt-2 text-xs text-gray-400">
            Laatste meting: {new Date(latestMetric.collected_at).toLocaleString("nl-NL")}
            {latestMetric.active_models?.length > 0 &&
              ` · Actieve modellen: ${latestMetric.active_models.join(", ")}`}
          </p>
        )}
        {!latestMetric && (
          <p className="mt-2 text-xs text-amber-600">
            Geen metrics beschikbaar — is de OllamaMetricsCollector daemon actief?
          </p>
        )}
      </section>

      {/* RAG kwaliteitsoverzicht */}
      <section>
        <h2 className="text-sm font-semibold text-gray-700 mb-3">
          RAG Kwaliteit (afgelopen 7 dagen)
        </h2>
        {ragSummary && ragSummary.total_queries > 0 ? (
          <>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4">
              <StatCard label="Queries" value={ragSummary.total_queries} />
              <StatCard
                label="Antwoord gevonden"
                value={ragSummary.answer_rate_pct}
                unit="%"
                color={ragSummary.answer_rate_pct >= 80 ? "green" : "red"}
              />
              <StatCard
                label="Gem. latentie"
                value={ragSummary.avg_latency_ms}
                unit="ms"
                color={ragSummary.avg_latency_ms > 5000 ? "red" : "gray"}
              />
              <StatCard
                label="Gem. similarity"
                value={ragSummary.avg_similarity_score?.toFixed(3) ?? "—"}
                color={ragSummary.avg_similarity_score >= 0.7 ? "green" : "gray"}
              />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 bg-white rounded-xl border border-surface-border p-4">
              {ragSummary.provider_distribution &&
                <DistributionTable data={ragSummary.provider_distribution} title="Provider verdeling" />
              }
              {ragSummary.query_mode_distribution &&
                <DistributionTable data={ragSummary.query_mode_distribution} title="Query-mode verdeling" />
              }
            </div>
          </>
        ) : (
          <p className="text-sm text-gray-400 rounded-xl border border-dashed border-surface-border py-6 text-center">
            Nog geen RAG-queries gelogd. Start de eerste query om metrics te zien.
          </p>
        )}
      </section>
    </div>
  );
}
