// Every content page must be registered in the three places a new page is easy
// to forget: sitemap.xml (search engines), the service worker's PRECACHE_URLS
// (works offline before its first visit) and nav.js PALETTE_PAGES (Ctrl+K).
//
// All three drifted in practice: eight pages were missing from the precache
// and twelve (Chain Dimensions and every family page) from the palette, found
// on 30 Nov 2026 by hand. Redirect stubs and noindex pages are exempt, and the
// homepage needs no palette entry.
"use strict";

const fs = require("fs");
const path = require("path");
const ROOT = path.join(__dirname, "..");
const read = (f) => fs.readFileSync(path.join(ROOT, f), "utf8");

const sitemap = read("sitemap.xml");
const sw = read("sw.js");
const nav = read("nav.js");
const palette = new Set([...nav.matchAll(/\["([a-z0-9-]+\.html)(?:#[a-z]+)?", "[^"]+", "/g)].map((m) => m[1]));

const errors = [];
const pages = fs.readdirSync(ROOT).filter((f) => f.endsWith(".html")).filter((f) => {
  const html = read(f);
  return !/http-equiv="refresh"/i.test(html) && !/name="robots" content="noindex"/i.test(html);
});

for (const p of pages) {
  const slug = p.replace(/\.html$/, "");
  const inSitemap = p === "index.html" ? /getpolytechniques\.com\/?</.test(sitemap) : (sitemap.includes("/" + p + "<") || sitemap.includes("/" + slug + "<"));
  if (!inSitemap) errors.push(p + " is not in sitemap.xml");
  if (!sw.includes('"' + p + '"')) errors.push(p + " is not in sw.js PRECACHE_URLS");
  if (p !== "index.html" && !palette.has(p)) errors.push(p + " has no nav.js PALETTE_PAGES entry (Ctrl+K cannot find it)");
}

if (errors.length) {
  console.error("check-page-registry: " + errors.length + " problem(s):\n  " + errors.join("\n  "));
  process.exit(1);
}
console.log("check-page-registry: all " + pages.length + " content pages are in the sitemap, the precache and the palette.");
