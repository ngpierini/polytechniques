#!/usr/bin/env node
"use strict";

// Every page needs an outline a screen reader can walk: one h1, no level
// skipped on the way down, and one <main> for the skip link to land on. The
// skip link itself is made by nav.js, so each page must load that.

const fs = require("fs");
const path = require("path");

const ROOT = path.join(__dirname, "..");
const read = (f) => fs.readFileSync(path.join(ROOT, f), "utf8");

function problems(html) {
  const body = html.replace(/<!--[\s\S]*?-->|<(script|style)\b[\s\S]*?<\/\1>/gi, "");
  const out = [];
  const levels = [...body.matchAll(/<h([1-6])\b[^>]*>([\s\S]*?)<\/h\1>/gi)]
    .map((m) => [+m[1], m[2].replace(/<[^>]+>/g, "").trim()]);
  if (levels.filter(([n]) => n === 1).length !== 1) out.push("needs exactly one h1");
  levels.forEach(([n, text], i) => {
    const before = i ? levels[i - 1][0] : 0;
    if (n > before + 1) out.push("h" + n + ' "' + text + '" follows ' + (before ? "h" + before : "nothing"));
  });
  if ((body.match(/<main\b/gi) || []).length !== 1) out.push("needs exactly one <main>");
  if (!/<script\b[^>]*\bsrc="nav\.js/.test(html)) out.push("does not load nav.js, so it has no skip link");
  return out;
}

// The check checks itself first: a skip and a missing <main> must both be caught.
const good = '<script src="nav.js"></script><h1>a</h1><main><h2>b</h2><h3>c</h3><h2>d</h2></main>';
if (problems(good).length || problems(good.replace(/h2/g, "h3")).length !== 1 || problems(good.replace("<main>", "")).length !== 1) {
  console.error("check-headings.js: its own examples no longer come out right");
  process.exit(1);
}

const errors = [];
// Redirect stubs have no content to outline.
const pages = fs.readdirSync(ROOT).filter((f) => f.endsWith(".html") && !/http-equiv="refresh"/i.test(read(f)));
pages.forEach((f) => problems(read(f)).forEach((p) => errors.push(f + ": " + p)));
if (!/^\s*addSkipLink\(\);/m.test(read("nav.js")) || !read("nav.js").includes('"Skip to content"')) errors.push("nav.js no longer adds the skip link");
if (!/\.skip-link:not\(:focus\)/.test(read("style.css"))) errors.push("style.css no longer hides the skip link until it has focus");

if (errors.length) {
  console.error("Heading outline or skip link problems:\n  " + errors.join("\n  "));
  process.exit(1);
}
console.log("Headings OK: " + pages.length + " pages, no skipped level, each with a main landmark and the skip link.");
