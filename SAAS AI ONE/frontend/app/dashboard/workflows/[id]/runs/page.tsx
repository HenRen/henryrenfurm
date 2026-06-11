// WBS 3.3.2 — Workflow run-logs pagina
import type { Metadata } from "next";

export const metadata: Metadata = { title: "Workflow Runs" };

async function fetchRuns(workflowId: string) {
  const res = await fetch(
    `${process.env.BACKEND_URL ?? "http://localhost:8000"}/api/v1/workflows/${workflowId}/runs?limit=50`,
    { next: { revalidate: 30 } }
  );
  if (!res.ok) return { runs: [], count: 0 };
  return res.json();
}

const STATUS_STYLES: Record<string, string> = {
  success: "bg-green-50 text-green-700",
  error:   "bg-red-50 text-red-700",
  waiting: "bg-amber-50 text-amber-700",
  running: "bg-blue-50 text-blue-700",
};

export default async function WorkflowRunsPage({ params }: { params: { id: string } }) {
  const data = await fetchRuns(params.id);
  const runs = data.runs ?? [];

  return (
    <div className="max-w-4xl">
      <nav className="mb-4 text-xs text-gray-400">
        <a href="/dashboard/workflows" className="hover:text-gray-600">Workflows</a>
        <span className="mx-1.5">›</span>
        <span className="text-gray-600">Run-logs</span>
      </nav>

      <div className="mb-6">
        <h1 className="text-xl font-bold text-gray-900">Workflow Runs</h1>
        <p className="mt-1 text-sm text-gray-500">{runs.length} laatste executions</p>
      </div>

      {runs.length === 0 ? (
        <div className="rounded-xl border border-dashed border-gray-200 py-12 text-center">
          <p className="text-sm text-gray-400">Geen runs gevonden voor deze workflow.</p>
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-gray-100 bg-white">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-100 text-xs font-semibold text-gray-400">
                <th className="px-4 py-3 text-left">Status</th>
                <th className="px-4 py-3 text-left">Gestart</th>
                <th className="px-4 py-3 text-left">Duur</th>
                <th className="px-4 py-3 text-left">Execution ID</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-50">
              {runs.map((run: {
                id: string;
                status: string;
                startedAt?: string;
                stoppedAt?: string;
                executionTime?: number;
              }) => {
                const duration = run.stoppedAt && run.startedAt
                  ? Math.round((new Date(run.stoppedAt).getTime() - new Date(run.startedAt).getTime()) / 1000)
                  : null;

                return (
                  <tr key={run.id} className="hover:bg-gray-50 transition-colors">
                    <td className="px-4 py-3">
                      <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${STATUS_STYLES[run.status] ?? "bg-gray-100 text-gray-600"}`}>
                        {run.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-gray-600">
                      {run.startedAt ? new Date(run.startedAt).toLocaleString("nl-NL") : "—"}
                    </td>
                    <td className="px-4 py-3 text-gray-500">
                      {duration != null ? `${duration}s` : "—"}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-gray-400 truncate max-w-[160px]">
                      {run.id}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <div className="mt-4">
        <a href="/dashboard/workflows" className="text-sm text-brand-600 hover:underline">
          ← Terug naar workflows
        </a>
      </div>
    </div>
  );
}
