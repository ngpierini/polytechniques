// Checks the journal article list under a matched polymer: which titles count,
// how Crossref and Europe PMC results merge, and what happens when one fails.
//
// Why this exists. The list once kept only a handful of papers for polymers with
// thousands, and every other check passed. The replies here are fixed samples,
// so nothing touches the network.
//
// The functions are lifted out of the shipped source and run unchanged, as
// check-monomer-search.js does, so a copy here cannot drift from the page.
"use strict";

const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ROOT = path.join(__dirname, "..");
const SRC = fs.readFileSync(path.join(ROOT, "polymer-search.js"), "utf8").replace(/\r\n/g, "\n");

// A four-space-indented `function name(` or `var NAME =`, through its closing line.
function grab(re, what) {
  const m = re.exec(SRC);
  if (!m) throw new Error("polymer-search.js has no " + what);
  return m[0];
}
const FUNCS = ["journalWeight", "pubKey", "pubTerms", "pubNextWords", "pubTitleMatch", "pubEuropeQuery", "pubGet",
  "newPubSearch", "pubCrossrefPage", "pubEuropePage", "loadPubs", "pubSummary", "pubTitle", "normalizePub", "normalizeEuropePub"];

const window = {};
new Function("window", fs.readFileSync(path.join(ROOT, "polymer-data.js"), "utf8"))(window);

let reply;   // each case sets this: (url) => { status, body }
const asked = [];
const ctx = {
  window,
  CROSSREF_CONTACT: "contact",
  decodeEntities: (s) => String(s).replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&"),
  fetch(url) {
    asked.push(url);
    const r = reply(url);
    return r ? Promise.resolve({ status: r.status || 200, ok: !r.status, json: () => Promise.resolve(r.body) }) : Promise.reject(new Error("offline"));
  },
  // The 429 pause runs at once; the 20 s timeout never fires.
  setTimeout: (f, ms) => { if (ms < 5000) setImmediate(f); }
};
vm.createContext(ctx);
vm.runInContext([
  grab(/\n    var JOURNAL_WEIGHTS = [\s\S]*?\n    \];/, "JOURNAL_WEIGHTS"),
  grab(/\n    var PUB_AMBIGUOUS = .*/, "PUB_AMBIGUOUS")
].concat(FUNCS.map((n) => grab(new RegExp("\\n    function " + n + "\\([\\s\\S]*?\\n    }(?=\\n)"), "function " + n))).join("\n"), ctx);

const entry = (name) => window.POLYMER_DB.find((p) => p.name === name) || assert.fail("library has no " + name);
const search = (name, from) => ctx.newPubSearch(entry(name), from || "");
const crossref = (rows) => ({ body: { message: { items: rows.map(([title, DOI, journal]) => ({ title: [title], DOI, "container-title": [journal || "J"] })) } } });
const europe = (rows, hitCount, nextCursorMark) => ({ body: { hitCount, nextCursorMark, resultList: { result: rows.map(([title, doi], i) => ({ id: "" + i, source: "MED", title, doi })) } } });
const isCrossref = (url) => url.startsWith("https://api.crossref.org/");
const titles = (s) => Array.from(s.papers, (p) => p.title);
const range = { days: 0, label: "Anytime" };

(async () => {
  // Which titles name the polymer: 1 yes, 0 no, -1 a different one.
  [
    ["Poly(lactide)", "Crystallisation of Poly(lactic acid) films", 1],
    ["Poly(lactide)", "Ring-opening routes to poly(L-lactide)", 1],
    ["Poly(lactide)", "Polylactic acid scaffolds", 1],
    ["Poly(lactide)", "Poly(lactide-co-glycolide) microspheres", -1],
    ["Poly(lactide)", "Lactic acid from corn stover", 0],
    ["Polyethylene", "Polyethylene glycol hydrogels", -1],
    ["Polyethylene", "Polyethylene glycol grafted to polyethylene", 1],
    ["Polystyrene", "Emulsion polymerization of styrene", 0],
    ["Nylon 6", "Hydrolysis of polyamide-6 and PA66", 1],
    ["Nylon 6", "Fatigue of nylon 6,6", -1],
    ["Nylon 6", "Anionic polycaprolactam", 1],
    ["Poly(N-isopropylacrylamide)", "Poly-N-isopropylacrylamide microgels", 1],
    ["Poly(methyl methacrylate)", "Polymethylmethacrylate bone cement", 1],
    ["4-arm PEG-thiol, 10 kDa", "PEG hydrogels by thiol-ene coupling", 1],
    ["4-arm PEG-thiol, 10 kDa", "Thiol oxidation in proteins", 0]
  ].forEach(([name, title, want]) => {
    assert.strictEqual(ctx.pubTitleMatch(title, search(name).terms), want, name + " / " + title);
  });

  // Abbreviations of four letters or fewer are never searched on their own.
  window.POLYMER_DB.forEach((p) => ctx.pubTerms(p).slice(1).forEach((t) => {
    assert(t.length > 1 || t[0].replace(/[^a-z0-9]/gi, "").length > 4 || t[0] === p.name || /^(nylon|poly)/i.test(t[0]), p.name + " searches for " + t[0]);
  }));
  assert(/TITLE_ABS:"polyethylene" NOT \(.*TITLE_ABS:"polyethylene glycol"/i.test(ctx.pubEuropeQuery(search("Polyethylene").terms, "")));

  // Merge: duplicates go by DOI in any case, then by title; notices and other
  // polymers are dropped; a title match outranks an abstract match.
  reply = (url) => isCrossref(url)
    ? crossref([["Polystyrene <i>foams</i>", "10.1/A"], ["Styrene kinetics", "10.1/x"], ["Polystyrene glass", "10.1/b", "Macromolecules"]])
    : europe([["Nanoplastics in rivers.", "10.1/n"], ["Polystyrene foams, again.", "10.1/a"], ["Polystyrene Glass.", ""],
      ["Correction: polystyrene foams", "10.1/c"], ["Polystyrene sulfonate resin", "10.1/s"]], 4424, "*");
  let s = search("Polystyrene");
  await ctx.loadPubs(s, 10, 1);
  assert.deepStrictEqual(titles(s), ["Polystyrene glass", "Polystyrene foams", "Nanoplastics in rivers"]);
  s.shown = 3;
  assert(ctx.pubSummary(s, entry("Polystyrene"), range).startsWith("Showing 3 of 3 found so far. 4,424 papers in Europe PMC name it in the title or abstract."));

  // Later pages add to the list without moving what is already on screen.
  let page = 0;
  reply = (url) => isCrossref(url)
    ? crossref(Array.from({ length: 100 }, (_, i) => ["Polystyrene study " + (page++), "10.2/" + page]))
    : europe([], 0);
  s = search("Polystyrene");
  await ctx.loadPubs(s, 10, 3);
  assert.strictEqual(s.papers.length, 100);
  s.shown = 90;
  const before = titles(s).slice(0, 90);
  await ctx.loadPubs(s, 20, 3);
  assert.strictEqual(s.papers.length, 200);
  assert.deepStrictEqual(titles(s).slice(0, 90), before);
  assert(asked.some((u) => /&offset=100&/.test(u)));

  // One service down: the other still fills the list, and the text says which.
  for (const down of ["Crossref", "Europe PMC"]) {
    reply = (url) => isCrossref(url) === (down === "Crossref") ? null
      : isCrossref(url) ? crossref([["Polystyrene A", "10.3/a"]]) : europe([["Polystyrene A", "10.3/a"]], 1);
    s = search("Polystyrene");
    await ctx.loadPubs(s, 10, 1);
    assert.deepStrictEqual(titles(s), ["Polystyrene A"]);
    assert(ctx.pubSummary(s, entry("Polystyrene"), range).endsWith(down + " did not answer, so some papers may be missing."));
  }
  reply = () => null;
  s = search("Polystyrene");
  await ctx.loadPubs(s, 10, 3);
  assert(/^Neither Crossref nor Europe PMC answered/.test(ctx.pubSummary(s, entry("Polystyrene"), range)));

  // Throttled once: one retry, then a normal list.
  let calls = 0;
  reply = (url) => isCrossref(url) ? (calls++ ? crossref([["Polystyrene rheology", "10.4/b"]]) : { status: 429 }) : europe([], 0);
  s = search("Polystyrene");
  await ctx.loadPubs(s, 10, 1);
  assert.deepStrictEqual(titles(s), ["Polystyrene rheology"]);

  // The contact address goes to Crossref only.
  assert(asked.filter((u) => /mailto|contact/.test(u)).every(isCrossref));

  console.log("Paper search OK.");
})().catch((e) => { console.error(e); process.exit(1); });
