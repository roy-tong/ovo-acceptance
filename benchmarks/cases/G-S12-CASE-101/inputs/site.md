# 站点内容快照

来源：https://github.com/chaxus/cordon/pull/51

## Summary
Strengthens search engine optimization (SEO), generative engine optimization (GEO), and discovery for both browser agents and coding agents with **zero visual or runtime impact**:

- **`index.html`**:
  - Added semantic `<main>` overview inside `<div id="shell">` (3 missions, 5 weapons, controls, browser requirements, source & agent links) so non-JS crawlers and AI fetchers receive rich first-wave HTML; `mountShell()` replaces `#shell` via `shell.replaceChildren(...)` immediately on boot.
  - Added `og:locale:alternate` for all 7 non-English locales, `robots` directive, and `<link rel="alternate">` tags for `/llms-full.txt` and `/meta.json`.
  - Expanded JSON-LD `@graph` with `WebSite`, enriched `VideoGame` fields (`numberOfPlayers`, `keywords`, `screenshot`, `softwareRequirements`, `dateModified`), and 7 citation-ready `FAQPage` Q&As.
- **`public/llms.txt` & `public/llms-full.txt`**:
  - Linked `/llms-full.txt` and `/meta.json` from `llms.txt` and added comprehensive structured reference in `llms-full.txt` (missions, 5-weapon table, controls, URL params, runtime hooks, architecture, FAQ).
- **`public/meta.json`**:
  - Added machine-readable JSON manifest exposing locales, levels, weapons, runtime capabilities, query parameters, and discovery endpoints.
- **`public/_headers`**:
  - Added HTTP `Link` discovery headers on `/` and `/index.html`, plus explicit UTF-8 `Content-Type`, `Cache-Control`, and `Access-Control-Allow-Origin: *` on `/llms.txt`, `/llms-full.txt`, and `/meta.json`.
- **`public/robots.txt`, `public/sitemap.xml`, `public/manifest.webmanifest`**:
  - Explicitly welcomed major AI search/research crawlers (`OAI-SearchBot`, `GPTBot`, `ClaudeBot`, `PerplexityBot`, `Google-Extended`), added `<lastmod>` to `sitemap.xml`, and aligned PWA manifest copy + `lang` + `screenshots`.
- **`AGENTS.md`**:
  - Updated `## Layout` with the current module map for the newly split `math/`, `hud/`, `weapon/`, `audio/`, and `game/` submodules and `public/` discovery docs.
- **`src/seo-geo.test.ts`**:
  - Added automated Vitest parity guards checking JSON-LD validity, `#shell` semantic fallback, exact `meta.json` parity with `APP_LOCALES` / `listLevelIds()` / `WEAPON_CATALOG`, `llms-full.txt` coverage, `robots.txt`, `sitemap.xml`, `_headers`, and `manifest.webmanifest`.
- **`changelogs/2026-12-01-seo-geo-agent-friendly.md` + `changelogs/README.md`**: documented the changes.

## Verification
- `pnpm typecheck`: passed (0 errors)
- `pnpm lint`: passed (0 warnings, 0 errors across 371 files)
- `pnpm fmt:check`: passed (457 files)
- `pnpm build`: passed with zero Rollup circular chunk warnings
- `pnpm test`: 97/97 test files, 562/562 tests passed
