// WBS 2.3.4 — Insluitbare widget: iframe-route die kennisbankzoeker embedded
// Gebruik: <iframe src="https://app.ai-one.nl/dashboard/kennisbank/widget?tenant=SLUG" />
//
// Route geeft iframe-embeddable HTML terug (geen X-Frame-Options blokkering).
// De widget-HTML laadt een minimal client-side zoek-UI.

import { NextRequest, NextResponse } from "next/server";

export async function GET(req: NextRequest) {
  const tenant = req.nextUrl.searchParams.get("tenant") ?? "";
  const primaryColor = req.nextUrl.searchParams.get("color") ?? "#6366f1";
  const placeholder = req.nextUrl.searchParams.get("placeholder") ?? "Zoek in de kennisbank…";

  const html = `<!DOCTYPE html>
<html lang="nl">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Kennisbank Zoeker</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: system-ui, sans-serif; background: #fff; color: #111; }
    .widget { padding: 12px; }
    .search-wrap { position: relative; }
    input[type="search"] {
      width: 100%; padding: 8px 12px 8px 36px;
      border: 1.5px solid #e5e7eb; border-radius: 10px;
      font-size: 14px; outline: none;
    }
    input[type="search"]:focus { border-color: ${primaryColor}; box-shadow: 0 0 0 3px ${primaryColor}22; }
    .icon { position: absolute; left: 10px; top: 50%; transform: translateY(-50%); color: #9ca3af; pointer-events: none; }
    .results { margin-top: 10px; display: flex; flex-direction: column; gap: 6px; }
    .result-item { padding: 10px 12px; border: 1px solid #f3f4f6; border-radius: 10px; cursor: pointer; text-decoration: none; color: inherit; display: block; }
    .result-item:hover { border-color: ${primaryColor}55; background: ${primaryColor}08; }
    .result-title { font-size: 13px; font-weight: 600; color: #111; }
    .result-snippet { font-size: 12px; color: #6b7280; margin-top: 2px; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
    .empty { font-size: 13px; color: #9ca3af; text-align: center; padding: 20px 0; }
    .spinner { display: inline-block; width: 14px; height: 14px; border: 2px solid #e5e7eb; border-top-color: ${primaryColor}; border-radius: 50%; animation: spin .6s linear infinite; }
    @keyframes spin { to { transform: rotate(360deg); } }
  </style>
</head>
<body>
<div class="widget">
  <div class="search-wrap">
    <svg class="icon" width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
        d="M21 21l-4.35-4.35M17 11A6 6 0 115 11a6 6 0 0112 0z"/>
    </svg>
    <input id="q" type="search" placeholder="${placeholder}" autocomplete="off" />
  </div>
  <div id="results" class="results"></div>
</div>
<script>
  const TENANT = "${tenant}";
  let timer = null;
  document.getElementById("q").addEventListener("input", function() {
    clearTimeout(timer);
    const q = this.value.trim();
    if (q.length < 2) { document.getElementById("results").innerHTML = ""; return; }
    document.getElementById("results").innerHTML = '<span class="spinner"></span>';
    timer = setTimeout(() => search(q), 300);
  });

  async function search(q) {
    try {
      const url = new URL("/api/v1/search", window.location.origin);
      url.searchParams.set("q", q);
      url.searchParams.set("limit", "6");
      const res = await fetch(url.toString(), { headers: { "X-Tenant": TENANT } });
      if (!res.ok) throw new Error();
      const data = await res.json();
      const items = data.results ?? [];
      if (!items.length) {
        document.getElementById("results").innerHTML = '<p class="empty">Geen resultaten gevonden</p>';
        return;
      }
      document.getElementById("results").innerHTML = items.map(r => \`
        <a class="result-item" href="\${r.slug ? '/kennisbank/' + r.slug : '#'}" target="_parent">
          <div class="result-title">\${esc(r.title)}</div>
          <div class="result-snippet">\${esc(r.snippet)}</div>
        </a>
      \`).join("");
    } catch {
      document.getElementById("results").innerHTML = '<p class="empty">Zoeken niet beschikbaar</p>';
    }
  }

  function esc(str) {
    const d = document.createElement("div"); d.textContent = str; return d.innerHTML;
  }
</script>
</body>
</html>`;

  return new NextResponse(html, {
    status: 200,
    headers: {
      "Content-Type": "text/html; charset=utf-8",
      // Sta embedding toe (iframe)
      "X-Frame-Options": "ALLOWALL",
      "Content-Security-Policy": "frame-ancestors *",
    },
  });
}
