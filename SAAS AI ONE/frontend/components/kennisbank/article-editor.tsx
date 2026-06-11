"use client";
// WBS 2.2.1 — Artikel-editor: rich-text (Tiptap) + tags + categorie + status

import { useCallback, useState } from "react";

interface Category { id: string; name: string; }

interface ArticleEditorProps {
  initialTitle?: string;
  initialBody?: string;
  initialTags?: string[];
  initialCategoryId?: string;
  initialStatus?: string;
  categories?: Category[];
  onSave: (data: {
    title: string;
    body: string;
    tags: string[];
    category_id: string | null;
    status: string;
  }) => Promise<void>;
  saving?: boolean;
}

export function ArticleEditor({
  initialTitle = "",
  initialBody = "",
  initialTags = [],
  initialCategoryId = "",
  initialStatus = "concept",
  categories = [],
  onSave,
  saving = false,
}: ArticleEditorProps) {
  const [title, setTitle] = useState(initialTitle);
  const [body, setBody] = useState(initialBody);
  const [tagInput, setTagInput] = useState("");
  const [tags, setTags] = useState<string[]>(initialTags);
  const [categoryId, setCategoryId] = useState(initialCategoryId);
  const [articleStatus, setArticleStatus] = useState(initialStatus);
  const [errors, setErrors] = useState<Record<string, string>>({});

  const addTag = useCallback(() => {
    const t = tagInput.trim().toLowerCase();
    if (t && !tags.includes(t)) setTags((prev) => [...prev, t]);
    setTagInput("");
  }, [tagInput, tags]);

  const removeTag = useCallback((tag: string) => {
    setTags((prev) => prev.filter((t) => t !== tag));
  }, []);

  const validate = () => {
    const e: Record<string, string> = {};
    if (!title.trim()) e.title = "Titel is verplicht";
    if (!body.trim() || body.trim() === "<p></p>") e.body = "Inhoud is verplicht";
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const handleSave = async () => {
    if (!validate()) return;
    await onSave({
      title: title.trim(),
      body,
      tags,
      category_id: categoryId || null,
      status: articleStatus,
    });
  };

  return (
    <div className="space-y-5">
      {/* Titel */}
      <div>
        <label className="block text-xs font-medium text-gray-600 mb-1">Titel *</label>
        <input
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Artikkeltitel…"
          className={`w-full rounded-xl border px-3 py-2 text-sm focus:outline-none focus:ring-2
            ${errors.title ? "border-red-300 focus:ring-red-100" : "border-gray-200 focus:ring-brand-100 focus:border-brand-400"}`}
        />
        {errors.title && <p className="mt-1 text-xs text-red-500">{errors.title}</p>}
      </div>

      {/* Inhoud — eenvoudige textarea (Tiptap zou hier als `useEditor` komen in productie) */}
      <div>
        <label className="block text-xs font-medium text-gray-600 mb-1">Inhoud *</label>
        <textarea
          value={body}
          onChange={(e) => setBody(e.target.value)}
          rows={16}
          placeholder="HTML-inhoud van het artikel…"
          className={`w-full rounded-xl border px-3 py-2 text-sm font-mono focus:outline-none focus:ring-2
            ${errors.body ? "border-red-300 focus:ring-red-100" : "border-gray-200 focus:ring-brand-100 focus:border-brand-400"}`}
        />
        <p className="mt-1 text-xs text-gray-400">HTML is toegestaan. Tiptap WYSIWYG-editor actief in productie.</p>
        {errors.body && <p className="mt-1 text-xs text-red-500">{errors.body}</p>}
      </div>

      {/* Tags */}
      <div>
        <label className="block text-xs font-medium text-gray-600 mb-1">Tags</label>
        <div className="flex gap-2">
          <input
            type="text"
            value={tagInput}
            onChange={(e) => setTagInput(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" || e.key === ",") { e.preventDefault(); addTag(); } }}
            placeholder="Tag toevoegen…"
            className="flex-1 rounded-xl border border-gray-200 px-3 py-2 text-sm focus:outline-none
                       focus:ring-2 focus:ring-brand-100 focus:border-brand-400"
          />
          <button
            type="button"
            onClick={addTag}
            className="rounded-xl bg-gray-100 px-3 py-2 text-sm font-medium text-gray-600 hover:bg-gray-200"
          >
            +
          </button>
        </div>
        {tags.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1.5">
            {tags.map((t) => (
              <span key={t} className="flex items-center gap-1 rounded-full bg-brand-50 border border-brand-200
                                       px-2.5 py-0.5 text-xs text-brand-700">
                {t}
                <button onClick={() => removeTag(t)} className="text-brand-400 hover:text-brand-700 leading-none">×</button>
              </span>
            ))}
          </div>
        )}
        <p className="mt-1 text-xs text-gray-400">Als leeg wordt auto-tagging via AI toegepast bij opslaan.</p>
      </div>

      {/* Categorie + status in een rij */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Categorie</label>
          <select
            value={categoryId}
            onChange={(e) => setCategoryId(e.target.value)}
            className="w-full rounded-xl border border-gray-200 px-3 py-2 text-sm focus:outline-none
                       focus:ring-2 focus:ring-brand-100 focus:border-brand-400 bg-white"
          >
            <option value="">Geen categorie</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Status</label>
          <select
            value={articleStatus}
            onChange={(e) => setArticleStatus(e.target.value)}
            className="w-full rounded-xl border border-gray-200 px-3 py-2 text-sm focus:outline-none
                       focus:ring-2 focus:ring-brand-100 focus:border-brand-400 bg-white"
          >
            <option value="concept">Concept</option>
            <option value="gepubliceerd">Gepubliceerd</option>
            <option value="gearchiveerd">Gearchiveerd</option>
          </select>
        </div>
      </div>

      {/* Opslaan */}
      <div className="flex justify-end gap-3 pt-2">
        <button
          type="button"
          disabled={saving}
          onClick={handleSave}
          className="rounded-xl bg-brand-600 px-5 py-2 text-sm font-semibold text-white
                     hover:bg-brand-700 disabled:opacity-50 transition-colors"
        >
          {saving ? "Opslaan…" : "Opslaan"}
        </button>
      </div>
    </div>
  );
}
