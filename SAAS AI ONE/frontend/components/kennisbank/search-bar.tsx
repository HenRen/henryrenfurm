"use client";
// WBS 2.3.1 — Zoekbalk met live suggesties (debounce 300ms)

import { useCallback, useEffect, useRef, useState } from "react";

interface SearchResult {
  id: string;
  title: string;
  slug: string;
  snippet: string;
  tags: string[];
  score: number;
}

interface SearchBarProps {
  onResults?: (results: SearchResult[], query: string) => void;
  placeholder?: string;
  autoFocus?: boolean;
}

export function SearchBar({ onResults, placeholder = "Zoek in de kennisbank…", autoFocus = false }: SearchBarProps) {
  const [query, setQuery] = useState("");
  const [suggestions, setSuggestions] = useState<SearchResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [open, setOpen] = useState(false);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const fetchSuggestions = useCallback(async (q: string) => {
    if (q.trim().length < 2) {
      setSuggestions([]);
      setOpen(false);
      return;
    }
    setLoading(true);
    try {
      const res = await fetch(`/api/kennisbank/search?q=${encodeURIComponent(q)}&limit=5`);
      if (!res.ok) return;
      const data = await res.json();
      setSuggestions(data.results ?? []);
      setOpen(true);
      onResults?.(data.results ?? [], q);
    } catch {
      // stil falen
    } finally {
      setLoading(false);
    }
  }, [onResults]);

  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => fetchSuggestions(query), 300);
    return () => { if (debounceRef.current) clearTimeout(debounceRef.current); };
  }, [query, fetchSuggestions]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Escape") { setOpen(false); inputRef.current?.blur(); }
    if (e.key === "Enter")  { setOpen(false); onResults?.(suggestions, query); }
  };

  return (
    <div className="relative w-full">
      {/* Invoerveld */}
      <div className="relative">
        <span className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400">
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
              d="M21 21l-4.35-4.35M17 11A6 6 0 1 1 5 11a6 6 0 0 1 12 0z" />
          </svg>
        </span>
        <input
          ref={inputRef}
          autoFocus={autoFocus}
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={handleKeyDown}
          onFocus={() => suggestions.length > 0 && setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 150)}
          placeholder={placeholder}
          className="w-full rounded-xl border border-gray-200 bg-white py-2.5 pl-9 pr-4 text-sm
                     shadow-sm transition focus:border-brand-500 focus:outline-none focus:ring-2
                     focus:ring-brand-200"
        />
        {loading && (
          <span className="absolute right-3 top-1/2 -translate-y-1/2">
            <svg className="h-4 w-4 animate-spin text-gray-400" viewBox="0 0 24 24" fill="none">
              <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" className="opacity-25" />
              <path d="M4 12a8 8 0 018-8" stroke="currentColor" strokeWidth="4" className="opacity-75" />
            </svg>
          </span>
        )}
      </div>

      {/* Suggesties dropdown */}
      {open && suggestions.length > 0 && (
        <ul className="absolute z-50 mt-1 w-full rounded-xl border border-gray-100 bg-white shadow-lg
                       divide-y divide-gray-50 overflow-hidden">
          {suggestions.map((r) => (
            <li key={r.id}>
              <a
                href={`/dashboard/kennisbank/${r.slug}`}
                className="flex flex-col gap-0.5 px-4 py-3 hover:bg-brand-50 transition-colors"
              >
                <span className="text-sm font-medium text-gray-900 line-clamp-1">{r.title}</span>
                <span className="text-xs text-gray-500 line-clamp-1">{r.snippet}</span>
                {r.tags.length > 0 && (
                  <div className="flex gap-1 flex-wrap mt-0.5">
                    {r.tags.slice(0, 3).map((t) => (
                      <span key={t} className="rounded-full bg-gray-100 px-2 py-0.5 text-[10px] text-gray-500">{t}</span>
                    ))}
                  </div>
                )}
              </a>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
