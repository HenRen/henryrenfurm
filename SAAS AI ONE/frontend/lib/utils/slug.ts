/**
 * Converts a workspace name to a URL-safe slug.
 * Examples: "Acme BV" → "acme-bv", "Café & Co." → "cafe-co"
 */
export function toSlug(name: string): string {
  return name
    .toLowerCase()
    .normalize("NFD")                     // decompose accented chars
    .replace(/[̀-ͯ]/g, "")      // strip diacritics
    .replace(/[^a-z0-9\s-]/g, "")        // keep alphanumeric, spaces, hyphens
    .trim()
    .replace(/\s+/g, "-")                 // spaces → hyphens
    .replace(/-+/g, "-")                  // collapse multiple hyphens
    .slice(0, 48);                        // max length
}

/**
 * Appends a short random suffix to resolve slug collisions.
 * "acme-bv" → "acme-bv-k3f9"
 */
export function toSlugWithSuffix(name: string): string {
  const base = toSlug(name);
  const suffix = Math.random().toString(36).slice(2, 6);
  return `${base}-${suffix}`;
}
