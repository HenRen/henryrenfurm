// WBS 2.3.3 — Artikelweergave + gerelateerde artikelen (vector)
import type { Metadata } from "next";

async function fetchItem(slug: string) {
  const res = await fetch(
    `${process.env.BACKEND_URL ?? "http://localhost:8000"}/api/v1/kennisbank/items/${slug}`,
    { next: { revalidate: 60 } }
  );
  if (!res.ok) return null;
  return res.json();
}

async function fetchRelated(itemId: string, tags: string[]) {
  if (!tags.length) return [];
  const tagsParam = tags.slice(0, 3).join(",");
  const res = await fetch(
    `${process.env.BACKEND_URL ?? "http://localhost:8000"}/api/v1/search?q=${encodeURIComponent(tags[0])}&tags=${encodeURIComponent(tagsParam)}&limit=4`,
    { next: { revalidate: 300 } }
  );
  if (!res.ok) return [];
  const data = await res.json();
  // Filter huidig artikel eruit
  return (data.results ?? []).filter((r: { id: string }) => r.id !== itemId).slice(0, 3);
}

export async function generateMetadata({ params }: { params: { slug: string } }): Promise<Metadata> {
  const data = await fetchItem(params.slug);
  return { title: data?.item?.title ?? "Kennisbankartikel" };
}

export default async function KennisbankArticlePage({ params }: { params: { slug: string } }) {
  const data = await fetchItem(params.slug);
  if (!data?.item) {
    return (
      <div className="max-w-2xl">
        <p className="text-sm text-gray-400">Artikel niet gevonden.</p>
        <a href="/dashboard/kennisbank" className="mt-2 text-sm text-brand-600 hover:underline">
          ← Terug naar kennisbank
        </a>
      </div>
    );
  }

  const item = data.item;
  const related = await fetchRelated(item.id, item.tags ?? []);

  return (
    <div className="max-w-3xl">
      {/* Breadcrumb */}
      <nav className="mb-4 text-xs text-gray-400">
        <a href="/dashboard/kennisbank" className="hover:text-gray-600">Kennisbank</a>
        <span className="mx-1.5">›</span>
        <span className="text-gray-600">{item.title}</span>
      </nav>

      {/* Artikel */}
      <article className="rounded-2xl border border-gray-100 bg-white p-6 shadow-sm">
        {/* Header */}
        <div className="mb-4 flex items-start justify-between gap-4">
          <h1 className="text-xl font-bold text-gray-900">{item.title}</h1>
          <span className="shrink-0 rounded-full bg-green-50 px-2.5 py-1 text-xs font-medium text-green-700">
            {item.status}
          </span>
        </div>

        {/* Meta */}
        <div className="mb-5 flex flex-wrap gap-4 text-xs text-gray-400 border-b border-gray-100 pb-4">
          <span>Versie {item.version}</span>
          <span>{item.views} keer bekeken</span>
          <span>Bijgewerkt: {new Date(item.updated_at).toLocaleDateString("nl-NL")}</span>
        </div>

        {/* Tags */}
        {item.tags?.length > 0 && (
          <div className="mb-5 flex flex-wrap gap-1.5">
            {item.tags.map((t: string) => (
              <span key={t} className="rounded-full bg-gray-100 px-3 py-1 text-xs text-gray-600">{t}</span>
            ))}
          </div>
        )}

        {/* Body */}
        <div
          className="prose prose-sm max-w-none text-gray-800 prose-headings:font-semibold
                     prose-a:text-brand-600 prose-a:no-underline hover:prose-a:underline"
          dangerouslySetInnerHTML={{ __html: item.body }}
        />
      </article>

      {/* Gerelateerde artikelen */}
      {related.length > 0 && (
        <section className="mt-8">
          <h2 className="mb-3 text-sm font-semibold text-gray-700">Gerelateerde artikelen</h2>
          <div className="grid gap-3 sm:grid-cols-3">
            {related.map((r: { id: string; slug: string; title: string; snippet: string }) => (
              <a
                key={r.id}
                href={`/dashboard/kennisbank/${r.slug}`}
                className="rounded-xl border border-gray-100 bg-white p-3 hover:border-brand-200
                           hover:shadow-sm transition-all"
              >
                <p className="text-sm font-medium text-gray-800 line-clamp-2">{r.title}</p>
                <p className="mt-1 text-xs text-gray-500 line-clamp-2">{r.snippet}</p>
              </a>
            ))}
          </div>
        </section>
      )}

      {/* Terug-knop */}
      <div className="mt-6">
        <a href="/dashboard/kennisbank" className="text-sm text-brand-600 hover:underline">
          ← Terug naar kennisbank
        </a>
      </div>
    </div>
  );
}
