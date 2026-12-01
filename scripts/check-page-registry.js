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

// Shared assets are cached immutable for a year at their ?v= URL, so every page
// must ask for the same version, or browsers keep stale copies (PR #404: 45 pages
// were left on style.css v134/150 and nav.js v40 while one page moved on).
const allHtml = fs.readdirSync(ROOT).filter((f) => f.endsWith(".html")).map(read).join("\n") + read("scripts/build-family-pages.js");
for (const asset of ["style.css", "nav.js"]) {
  const re = new RegExp(asset.replace(".", "\\.") + "\\?v=(\\d+)", "g");
  const versions = new Set([...allHtml.matchAll(re)].map((m) => m[1]));
  if (versions.size > 1) errors.push(asset + " is referenced at more than one version: v" + [...versions].join(", v"));
  const swv = sw.match(new RegExp('"' + asset.replace(".", "\\.") + "\\?v=(\\d+)\""));
  if (swv && versions.size === 1 && !versions.has(swv[1])) errors.push("sw.js precaches " + asset + "?v=" + swv[1] + " but pages load v" + [...versions][0]);
}

// calculator.html#id opens the tab whose panel is panel-<id>; an unknown id falls
// back silently to the last-used tab (PR #441: the block-copolymer page linked #block, the id is bcp).
const app = read("app.js");
const tabIds = new Set([...app.matchAll(/^\s+id: "([a-z]+)",/gm), ...app.matchAll(/dataset\.target = "([a-z]+)"/g)].map((m) => m[1]));
for (const p of fs.readdirSync(ROOT).filter((x) => x.endsWith(".html")).concat("scripts/build-family-pages.js")) {
  for (const m of read(p).matchAll(/calculator\.html#([a-z]+)\b/g)) {
    if (!tabIds.has(m[1])) errors.push(p + " links calculator.html#" + m[1] + ", which is not a calculator tab (" + [...tabIds].join(", ") + ")");
  }
}
if (errors.length) {
  console.error("check-page-registry: " + errors.length + " problem(s):\n  " + errors.join("\n  "));
  process.exit(1);
}
console.log("check-page-registry: all " + pages.length + " content pages are in the sitemap, the precache and the palette; style.css and nav.js are at one version each.");
