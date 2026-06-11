// WBS 1A.8.1–1A.8.5 — API client voor Systemen + Sync
import { createClient } from "@/lib/supabase/browser";

const BACKEND = process.env.NEXT_PUBLIC_BACKEND_URL ?? "";

async function authHeaders(): Promise<HeadersInit> {
  const supabase = createClient();
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token ?? "";
  return { Authorization: `Bearer ${token}`, "Content-Type": "application/json" };
}

// ── Types ─────────────────────────────────────────────────────────

export interface Systeem {
  id: string;
  source_system: string;
  label: string | null;
  enabled: boolean;
  created_at: string;
}

export interface SyncRun {
  id: string;
  bron_systeem: string;
  gestart_op: string;
  voltooid_op: string | null;
  records_verwerkt: number;
  records_nieuw: number;
  fouten: number;
  status: "running" | "voltooid" | "mislukt" | "rate_limited";
}

export interface DataPreview {
  source_system: string;
  label: string | null;
  chunks_geindexeerd: number;
  laatste_sync: SyncRun | null;
}

// ── Systemen CRUD ─────────────────────────────────────────────────

export async function listSystemen(): Promise<Systeem[]> {
  const resp = await fetch(`${BACKEND}/api/v1/systemen`, {
    headers: await authHeaders(),
  });
  if (!resp.ok) throw new Error(await resp.text());
  return resp.json();
}

export async function createSysteem(data: {
  source_system: string;
  label?: string;
  credentials: Record<string, string>;
}): Promise<Systeem> {
  const resp = await fetch(`${BACKEND}/api/v1/systemen`, {
    method: "POST",
    headers: await authHeaders(),
    body: JSON.stringify(data),
  });
  if (!resp.ok) throw new Error(await resp.text());
  return resp.json();
}

export async function deleteSysteem(id: string): Promise<void> {
  const resp = await fetch(`${BACKEND}/api/v1/systemen/${id}`, {
    method: "DELETE",
    headers: await authHeaders(),
  });
  if (!resp.ok) throw new Error(await resp.text());
}

// ── Verbindingstest ───────────────────────────────────────────────

export async function testVerbinding(
  id: string
): Promise<{ status: string; bericht: string }> {
  const resp = await fetch(`${BACKEND}/api/v1/systemen/${id}/test-verbinding`, {
    method: "POST",
    headers: await authHeaders(),
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: resp.statusText }));
    throw new Error(err.detail ?? "Verbindingstest mislukt");
  }
  return resp.json();
}

// ── Data preview ─────────────────────────────────────────────────

export async function getDataPreview(id: string): Promise<DataPreview> {
  const resp = await fetch(`${BACKEND}/api/v1/systemen/${id}/preview`, {
    headers: await authHeaders(),
  });
  if (!resp.ok) throw new Error(await resp.text());
  return resp.json();
}

// ── Sync ─────────────────────────────────────────────────────────

export async function triggerSync(sourceSystem?: string): Promise<unknown> {
  const url = sourceSystem
    ? `${BACKEND}/api/v1/sync/trigger?source_system=${sourceSystem}`
    : `${BACKEND}/api/v1/sync/trigger`;
  const resp = await fetch(url, {
    method: "POST",
    headers: await authHeaders(),
  });
  if (!resp.ok) throw new Error(await resp.text());
  return resp.json();
}

export async function listSyncRuns(bron?: string): Promise<SyncRun[]> {
  const url = bron
    ? `${BACKEND}/api/v1/sync/runs?bron=${bron}`
    : `${BACKEND}/api/v1/sync/runs`;
  const resp = await fetch(url, { headers: await authHeaders() });
  if (!resp.ok) throw new Error(await resp.text());
  const body = await resp.json();
  return body.runs ?? [];
}
