"use client";
// WBS 1A.10.4 — BronBadge: systeem-icoon per bronsysteem (Exact/AFAS/SharePoint/Kennisbank)

export interface BronSource {
  system: string;       // "Exact Online" | "AFAS" | etc.
  bron_systeem: string; // "exact_online" | "afas" | etc.
  bron_type: string;    // "klant_systeem" | "kennisbank"
  record_id: string;
  title: string;
}

// ── Systeem-iconen (inline SVG, geen externe iconenbibliotheek) ──────────────

const SystemIcon = ({ bron_systeem }: { bron_systeem: string }) => {
  const cls = "h-3.5 w-3.5 shrink-0";

  switch (bron_systeem) {
    case "exact_online":
      // Exact Online — gestileerd 'E'
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="currentColor">
          <rect x="3" y="3" width="18" height="18" rx="3" fill="currentColor" opacity="0.15" />
          <text x="12" y="16" textAnchor="middle" fontSize="12" fontWeight="bold" fill="currentColor">E</text>
        </svg>
      );
    case "afas":
      // AFAS — gestileerd 'A'
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="currentColor">
          <rect x="3" y="3" width="18" height="18" rx="3" fill="currentColor" opacity="0.15" />
          <text x="12" y="16" textAnchor="middle" fontSize="12" fontWeight="bold" fill="currentColor">A</text>
        </svg>
      );
    case "m365":
      // Microsoft 365 — venster-icoon
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="currentColor">
          <path d="M3 3h8v8H3zM13 3h8v8h-8zM3 13h8v8H3zM13 13h8v8h-8z" opacity="0.7" />
        </svg>
      );
    case "sql":
      // SQL — database-icoon
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.75}>
          <ellipse cx="12" cy="6" rx="8" ry="3" />
          <path d="M4 6v6c0 1.66 3.58 3 8 3s8-1.34 8-3V6" />
          <path d="M4 12v6c0 1.66 3.58 3 8 3s8-1.34 8-3v-6" />
        </svg>
      );
    case "api":
      // Externe API — pijlen-icoon
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.75}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M8 9l3 3-3 3m5 0h3M5 20h14a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
        </svg>
      );
    case "kennisbank":
    default:
      // Kennisbank — boek-icoon
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.75}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
        </svg>
      );
  }
};

// ── Kleur per bron-type ───────────────────────────────────────────────────────

const _bron_color: Record<string, string> = {
  exact_online: "bg-blue-50 text-blue-700 border-blue-200",
  afas: "bg-purple-50 text-purple-700 border-purple-200",
  m365: "bg-sky-50 text-sky-700 border-sky-200",
  sql: "bg-orange-50 text-orange-700 border-orange-200",
  api: "bg-gray-50 text-gray-700 border-gray-200",
  kennisbank: "bg-green-50 text-green-700 border-green-200",
};

function _color(bron_systeem: string): string {
  return _bron_color[bron_systeem] ?? "bg-gray-50 text-gray-700 border-gray-200";
}

// ── BronBadge component ───────────────────────────────────────────────────────

interface BronBadgeProps {
  source: BronSource;
}

export function BronBadge({ source }: BronBadgeProps) {
  return (
    <span
      className={[
        "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium",
        _color(source.bron_systeem),
      ].join(" ")}
      title={`${source.system} — ${source.title} (ID: ${source.record_id})`}
    >
      <SystemIcon bron_systeem={source.bron_systeem} />
      <span className="max-w-[16ch] truncate">{source.title || source.system}</span>
    </span>
  );
}

// ── BronBadgeList component ───────────────────────────────────────────────────

interface BronBadgeListProps {
  sources: BronSource[];
  className?: string;
}

/**
 * Lijst van BronBadges — weergegeven onder een AI-antwoord.
 * Groepeert automatisch op bron_type (klant_systemen eerst, daarna kennisbank).
 */
export function BronBadgeList({ sources, className = "" }: BronBadgeListProps) {
  if (!sources.length) return null;

  return (
    <div className={["mt-2 flex flex-wrap gap-1.5", className].join(" ")}>
      <span className="text-xs text-gray-400 self-center mr-0.5">Bronnen:</span>
      {sources.map((src, i) => (
        <BronBadge key={`${src.bron_systeem}-${src.record_id}-${i}`} source={src} />
      ))}
    </div>
  );
}
