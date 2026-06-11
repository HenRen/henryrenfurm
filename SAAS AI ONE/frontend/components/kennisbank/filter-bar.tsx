"use client";
// WBS 2.3.2 — Filterbar: categorie, tag, datum

interface Category { id: string; name: string; slug: string; }

interface FilterBarProps {
  categories: Category[];
  selectedCategory: string | null;
  selectedTags: string[];
  dateFrom: string;
  onCategoryChange: (id: string | null) => void;
  onTagToggle: (tag: string) => void;
  onDateFromChange: (date: string) => void;
  allTags?: string[];
}

export function FilterBar({
  categories,
  selectedCategory,
  selectedTags,
  dateFrom,
  onCategoryChange,
  onTagToggle,
  onDateFromChange,
  allTags = [],
}: FilterBarProps) {
  return (
    <aside className="flex flex-col gap-5 w-56 shrink-0">
      {/* Categorieën */}
      {categories.length > 0 && (
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-gray-400 mb-2">Categorie</p>
          <ul className="space-y-1">
            <li>
              <button
                onClick={() => onCategoryChange(null)}
                className={`w-full text-left text-sm px-2 py-1.5 rounded-lg transition-colors
                  ${!selectedCategory ? "bg-brand-50 font-medium text-brand-700" : "text-gray-600 hover:bg-gray-50"}`}
              >
                Alle categorieën
              </button>
            </li>
            {categories.map((c) => (
              <li key={c.id}>
                <button
                  onClick={() => onCategoryChange(selectedCategory === c.id ? null : c.id)}
                  className={`w-full text-left text-sm px-2 py-1.5 rounded-lg transition-colors truncate
                    ${selectedCategory === c.id ? "bg-brand-50 font-medium text-brand-700" : "text-gray-600 hover:bg-gray-50"}`}
                >
                  {c.name}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Tags */}
      {allTags.length > 0 && (
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-gray-400 mb-2">Tags</p>
          <div className="flex flex-wrap gap-1.5">
            {allTags.slice(0, 20).map((tag) => {
              const active = selectedTags.includes(tag);
              return (
                <button
                  key={tag}
                  onClick={() => onTagToggle(tag)}
                  className={`rounded-full border px-2.5 py-0.5 text-xs transition-colors
                    ${active
                      ? "border-brand-500 bg-brand-500 text-white"
                      : "border-gray-200 text-gray-500 hover:border-brand-300"
                    }`}
                >
                  {tag}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Datum-filter */}
      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-gray-400 mb-2">Datum vanaf</p>
        <input
          type="date"
          value={dateFrom}
          onChange={(e) => onDateFromChange(e.target.value)}
          className="w-full rounded-lg border border-gray-200 px-3 py-1.5 text-sm focus:outline-none
                     focus:border-brand-500 focus:ring-2 focus:ring-brand-100"
        />
      </div>
    </aside>
  );
}
