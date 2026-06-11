"use client";
// WBS 2.3.1 + 2.3.2 — Kennisbank Zoekpagina: zoekbalk + filterbar + resultatenlijst

import { useCallback, useEffect, useState } from "react";
import { FilterBar } from "@/components/kennisbank/filter-bar";
import { SearchBar } from "@/components/kennisbank/search-bar";

interface SearchResult {
  id: string;
  title: string;
  slug: string;
  snippet: string;
  tags: string[];
  category_id: string | null;
  views: number;
  score: number;
  updated_at: string;
}

interface Category { id: string; name: string; slug: string; }

export default function KennisbankPage() {
  const [results, setResults] = useState<SearchResult[]>([]);
  const [query, setQuery] = useState("");
  const [categories, setCategories] = useState<Category[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);
  const [selectedTags, setSelectedTags] = useState<string[]>([]);
  const [dateFrom, setDateFrom] = useState("");
  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);

  // Laad categorieën
  useEffect(() => {
    fetch("/api/kennisbank/categories")
      .then((r) => r.json())
      .then((d) => setCategories(d.categories ?? []))
      .catch(() => {});
  }, []);

  // Alle unieke tags uit resultaten
  const allTags = Array.from(new Set(results.flatMap((r) => r.tags)));

  const handleResults = useCallback((newResults: SearchResult[], q: string) => {
    setResults(newResults);
    setQuery(q);
    setSearched(true);
  }, []);

  const handleTagToggle = useCallback((tag: string) => {
    setSelectedTags((prev) =>
      prev.includes(tag) ? prev.filter((t) => t !== tag) : [...prev, tag]
    );
  }, []);

  // Client-side filter na serverresultaten
  const filteredResults = results.filter((r) => {
    if (selectedCategory && r.category_id !== selectedCategory) return false;
    if (selectedTags.length > 0 && !selectedTags.every((t) => r.tags.includes(t))) return false;
    if (dateFrom && r.updated_at < dateFrom) return false;
    return true;
  });

  return (
    <div className="max-w-5xl">
      {/* Header */}
      <div className="mb-6">
        <h1 className="text-xl font-bold text-gray-900">Kennisbank</h1>
        <p className="mt-1 text-sm text-gray-500">
          Doorzoek artikelen, handleidingen en procedures.
        </p>
      </div>

      {/* Zoekbalk */}
      <div className="mb-6">
        <SearchBar onResults={handleResults} autoFocus />
      </div>

      {searched && (
        <div className="flex gap-6">
          {/* Filterbar */}
          <FilterBar
            categories={categories}
            selectedCategory={selectedCategory}
            selectedTags={selectedTags}
            dateFrom={dateFrom}
            onCategoryChange={setSelectedCategory}
            onTagToggle={handleTagToggle}
            onDateFromChange={setDateFrom}
            allTags={allTags}
          />

          {/* Resultaten */}
          <div className="flex-1 min-w-0">
            <p className="text-xs text-gray-400 mb-3">
              {filteredResults.length} resultaat{filteredResults.length !== 1 ? "en" : ""} voor <span className="font-medium text-gray-600">"{query}"</span>
            </p>

            {filteredResults.length === 0 ? (
              <div className="rounded-xl border border-dashed border-gray-200 py-12 text-center">
                <p className="text-sm text-gray-400">Geen artikelen gevonden.</p>
                <p className="mt-1 text-xs text-gray-400">Probeer een andere zoekterm of verwijder filters.</p>
              </div>
            ) : (
              <ul className="space-y-3">
                {filteredResults.map((r) => (
                  <li key={r.id}>
                    <a
                      href={`/dashboard/kennisbank/${r.slug}`}
                      className="block rounded-xl border border-gray-100 bg-white p-4 hover:border-brand-200
                                 hover:shadow-sm transition-all"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <h3 className="text-sm font-semibold text-gray-900 line-clamp-1">{r.title}</h3>
                        <span className="shrink-0 text-[10px] text-gray-400 mt-0.5">
                          {new Date(r.updated_at).toLocaleDateString("nl-NL")}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-gray-500 line-clamp-2">{r.snippet}</p>
                      {r.tags.length > 0 && (
                        <div className="mt-2 flex flex-wrap gap-1">
                          {r.tags.slice(0, 4).map((t) => (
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
        </div>
      )}

      {/* Empty state vóór zoeken */}
      {!searched && (
        <div className="mt-12 flex flex-col items-center text-center gap-2">
          <svg className="w-10 h-10 text-gray-200" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
              d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
          </svg>
          <p className="text-sm font-medium text-gray-400">Typ een zoekvraag om te beginnen</p>
        </div>
      )}
    </div>
  );
}
