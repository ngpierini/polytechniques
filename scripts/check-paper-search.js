// Checks the journal article list under a matched polymer: which polymer a typed
// name means, which titles count,
// how Crossref and Europe PMC results merge in either order, and what happens
// when one fails.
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
  "newPubSearch", "pubCrossrefPage", "pubEuropePage", "addPubs", "pubReady", "loadPubs", "pubBroad", "pubWithin", "pubJumpText", "pubSummary", "pubTitle", "normalizePub", "normalizeEuropePub"];

const window = {};
new Function("window", fs.readFileSync(path.join(ROOT, "polymer-data.js"), "utf8"))(window);

let reply;   // each case sets this: (url) => { status, body }, a promise of it, or null for no answer
const asked = [];
const ctx = {
  window,
  CROSSREF_CONTACT: "contact",
  decodeEntities: (s) => String(s).replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&"),
  fetch(url) {
    asked.push(url);
    return Promise.resolve(reply(url)).then((r) => {
      if (!r) throw new Error("offline");
      return { status: r.status || 200, ok: !r.status, json: () => Promise.resolve(r.body) };
    });
  },
  // The 429 pause runs at once; the 20 s timeout never fires.
  setTimeout: (f, ms) => { if (ms < 5000) setImmediate(f); }
};
vm.createContext(ctx);
vm.runInContext([
  grab(/\n    var JOURNAL_WEIGHTS = [\s\S]*?\n    \];/, "JOURNAL_WEIGHTS"),
  grab(/\n    var PUB_AMBIGUOUS = .*/, "PUB_AMBIGUOUS"),
  grab(/\n    var PUB_NOT_CHEMISTRY = .*/, "PUB_NOT_CHEMISTRY")
].concat(FUNCS.map((n) => grab(new RegExp("\\n    function " + n + "\\([\\s\\S]*?\\n    }(?=\\n)"), "function " + n))).join("\n"), ctx);

// The name box against a stand-in page: which polymer gets papers, and when.
function checkNamePick() {
  const els = {}, el = (id) => els[id] || (els[id] = { value: "", textContent: "", hidden: false });
  const calls = [];
  let cards = [], timer = null, moved = 0;
  const c = {
    window, PG: require(path.join(ROOT, "polymer-graph.js")), nameInput: el("mol-name-search"), document: { getElementById: el, querySelectorAll: () => [] },
    renderResults(list) { cards = list; c.renderPublications(null); },
    renderFacetResults(list) { c.renderResults(list.slice(0, 24)); },
    pubCard: (p) => p && cards.includes(p),
    placePubs() { moved++; },
    // As the page's own, less the drawing.
    renderPublications(p) {
      if (c.pubQuiet) { c.pubPick = p; return; }
      c.clearTimeout();
      c.pubPolymer = c.pubWanted = p;
      if (p) calls.push(p.name);
    },
    renderCopolymer() { c.renderPublications({ name: "copolymer report" }); },
    renderFacetBar() {}, specialQuery: () => null, saveRecent() {}, escapeHtml: String,
    pubPolymer: null, pubWanted: null,
    setTimeout(fn, ms) { if (ms === 700) timer = fn; }, clearTimeout(t) { if (t !== c.recentTimer || !t) timer = null; }
  };
  vm.createContext(c);
  vm.runInContext("var activeFacets = [], recentTimer = {}, pubTimer = null;" +
    ["runNameSearch", "listNameMatches", "suggestPubs", "runExploreFilter", "propRangeOn", "propInput", "parseTemp", "trueMinus", "facetNorm",
      "classTerms", "facetTermsOf", "tacticityState", "termMatches", "facetQuery", "facetLabel", "canonName", "resolveComponent",
      "parseCopolymerQuery", "rescueNameSearch", "editDistLe2"]
      .map((n) => grab(new RegExp("\\n    function " + n + "\\([\\s\\S]*?\\n    }(?=\\n)"), "function " + n)).join("\n"), c);
  const type = (q) => { el("mol-name-search").value = q; c.runNameSearch(); };
  const stop = () => { const t = timer; timer = null; if (t) t(); return c.pubPolymer && c.pubPolymer.name; };

  const cas = window.POLYMER_DB.find((p) => p.name === "Polystyrene").cas;
  for (const [q, want] of [["polystyrene", "Polystyrene"], ["PLA", "Poly(lactide)"], ["nylon 6", "Nylon 6"], ["nylon-6", "Nylon 6"], ["PEG", "Poly(ethylene oxide)"],
    ["PNIPAM", "Poly(N-isopropylacrylamide)"], ["poly(2-ethyl-2-oxazoline)", "Poly(2-ethyl-2-oxazoline)"], [cas, "Polystyrene"],
    ["PS-b-PCL", "copolymer report"], ["polyester", null], ["biodegradable", null], ["", null], ["p", null], ["zzzzzzz", null]]) {
    type("");
    type(q);
    assert.strictEqual(stop(), want, "typing " + JSON.stringify(q));
  }

  // One request once typing stops, none while the best match stays the same.
  type("");
  calls.length = 0;
  for (const q of ["polyst", "polystyr", "polystyrene"]) type(q);
  assert.deepStrictEqual(calls, [], "a keystroke asked for papers");
  assert.strictEqual(stop(), "Polystyrene");
  type("polystyren");
  assert.strictEqual(timer, null, "the same polymer was asked for twice");
  assert.deepStrictEqual(calls, ["Polystyrene"]);
  assert(moved > 1, "the list must be put back under its card");

  // A polymer that a filter takes off the screen loses its papers, and gets them back.
  const wanted = c.pubWanted;
  cards = [];
  c.suggestPubs(wanted);
  assert.strictEqual(stop(), null);
  assert.strictEqual(c.pubWanted, wanted);
}

const entry = (name) => window.POLYMER_DB.find((p) => p.name === name) || assert.fail("library has no " + name);
const search = (name, from) => ctx.newPubSearch(entry(name), from || "");
const crossref = (rows) => ({ body: { message: { items: rows.map(([title, DOI, journal]) => ({ title: [title], DOI, "container-title": [journal || "J"] })) } } });
const europe = (rows, hitCount, nextCursorMark) => ({ body: { hitCount, nextCursorMark, resultList: { result: rows.map(([title, doi], i) => ({ id: "" + i, source: "MED", title, doi })) } } });
const isCrossref = (url) => url.startsWith("https://api.crossref.org/");
const titles = (s) => Array.from(s.papers, (p) => p.title);
const text = (s) => ctx.pubSummary(s, entry("Polystyrene"), range);
const tick = () => new Promise((go) => setImmediate(go));
// Start a load that puts papers "on screen" on each arrival, as the page does.
function start(s) {
  ctx.loadPubs(s, () => { s.shown = ctx.pubReady(s); return true; });
}
async function load(s) {
  start(s);
  while (s.crossref.pending || s.europe.pending) await tick();
}
const range = { days: 0, label: "Anytime" };

(async () => {
  checkNamePick();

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
  // polymers are dropped.
  reply = (url) => isCrossref(url)
    ? crossref([["Polystyrene <i>foams</i>", "10.1/A"], ["Styrene kinetics", "10.1/x"], ["Polystyrene glass", "10.1/b", "Macromolecules"]])
    : europe([["Nanoplastics in rivers.", "10.1/n"], ["Polystyrene foams, again.", "10.1/a"], ["Polystyrene Glass.", ""],
      ["Correction: polystyrene foams", "10.1/c"], ["Polystyrene sulfonate resin", "10.1/s"]], 4424, "*");
  let s = search("Polystyrene");
  await load(s);
  assert.deepStrictEqual(titles(s).map((t) => t.toLowerCase().split(",")[0]).sort(), ["nanoplastics in rivers", "polystyrene foams", "polystyrene glass"]);
  assert.strictEqual(text(s), "4,424 papers in Europe PMC name it in the title or abstract. 3 found so far, showing 3.");

  // The link beside the Results heading: a number only when every counted paper names the polymer.
  assert.strictEqual(ctx.pubJumpText(s, entry("Polystyrene"), range), "4,424 papers on Polystyrene");
  assert.strictEqual(ctx.pubJumpText(s, entry("Polystyrene"), { days: 7, label: "Last week" }), "4,424 papers on Polystyrene in the last week");
  const broad = search("4-arm PEG-thiol, 10 kDa");
  broad.europe.total = 50;
  assert.strictEqual(ctx.pubJumpText(broad, entry("4-arm PEG-thiol, 10 kDa"), range), "Papers on 4-arm PEG-thiol, 10 kDa");

  // Polymer and chemistry journals come before the rest, and a pollution or
  // medical title does not ride on its journal. Then a title match wins.
  s = search("Polystyrene");
  ctx.addPubs(s, [
    { title: "toxicology", named: 1, journal: "Environ Toxicol Pharmacol" },
    { title: "Polystyrene nanoplastics in mice", named: 1, journal: "Macromolecules" },
    { title: "abstract only", named: 0, journal: "Nature" },
    { title: "polymer journal", named: 1, journal: "Eur Polym J" },
    { title: "flagship", named: 1, journal: "Macromolecules" }
  ]);
  assert.deepStrictEqual(titles(s), ["flagship", "polymer journal", "abstract only", "toxicology", "Polystyrene nanoplastics in mice"]);
  assert.deepStrictEqual(Array.from(s.papers, (p) => p.core), [true, true, false, false, false]);
  ["Polymer (Guildf)", "Polymers (Basel)", "J Appl Polym Sci", "Macromol Chem Phys", "Angew Chem Int Ed Engl", "Chem Mater", "Soft Matter",
    "Journal of Applied Polymer Science", "European Polymer Journal", "Die Makromolekulare Chemie"].forEach((j) => assert(ctx.journalWeight(j) > 0, j));
  ["Front Immunol", "Int J Biol Macromol", "Environ Toxicol Pharmacol", ""].forEach((j) => assert.strictEqual(ctx.journalWeight(j), 0, j));

  // Later pages add to the list without moving what is already on screen.
  let page = 0;
  reply = (url) => isCrossref(url)
    ? crossref(Array.from({ length: 100 }, (_, i) => ["Polystyrene study " + (page++), "10.2/" + page]))
    : europe([], 0);
  s = search("Polystyrene");
  await load(s);
  assert.strictEqual(s.papers.length, 100);
  s.shown = 90;
  const before = titles(s).slice(0, 90);
  s.aim = 110;
  await load(s);
  assert.strictEqual(s.papers.length, 200);
  assert.deepStrictEqual(titles(s).slice(0, 90), before);
  assert(asked.some((u) => /&offset=100&/.test(u)));

  // One service down: the other still fills the list, and the text says which.
  for (const down of ["Crossref", "Europe PMC"]) {
    reply = (url) => isCrossref(url) === (down === "Crossref") ? null
      : isCrossref(url) ? crossref([["Polystyrene A", "10.3/a"]]) : europe([["Polystyrene A", "10.3/a"]], 1);
    s = search("Polystyrene");
    await load(s);
    assert.deepStrictEqual(titles(s), ["Polystyrene A"]);
    assert(text(s).endsWith(down + " did not answer, so some papers may be missing."));
  }
  reply = () => null;
  s = search("Polystyrene");
  await load(s);
  assert(/^Neither Crossref nor Europe PMC answered/.test(text(s)));

  // Throttled once: one retry, then a normal list.
  let calls = 0;
  reply = (url) => isCrossref(url) ? (calls++ ? crossref([["Polystyrene rheology", "10.4/b"]]) : { status: 429 }) : europe([], 0);
  s = search("Polystyrene");
  await load(s);
  assert.deepStrictEqual(titles(s), ["Polystyrene rheology"]);

  // Arrival order. Europe PMC alone puts up five at most, from the core journals
  // only; Crossref's answer or failure fills the ten below them. Later papers
  // join those waiting, and what is on screen never moves. A late failure is named and costs nothing.
  const rows = (who, n) => Array.from({ length: n }, (_, i) => ["Polystyrene " + who + " " + i, "10.5/" + who + i, "Macromolecules"]);
  const europeCore = (count) => { const e = europe(rows("europe", count), 500); e.body.resultList.result.forEach((p, i) => { p.journalTitle = i % 2 ? "Front Immunol" : "Macromolecules"; }); return e; };
  for (const [first, n] of [["Europe PMC", 100], ["Europe PMC", 4], ["Crossref", 100], ["Crossref", 4]]) {
    for (const lateFails of [false, true]) {
      const late = first === "Crossref" ? "Europe PMC" : "Crossref";
      const answer = (who, count) => who === "Crossref" ? crossref(rows("crossref", count)) : europeCore(count);
      const waiting = [];
      let open = false;
      reply = (url) => (isCrossref(url) ? "Crossref" : "Europe PMC") === first ? answer(first, n)
        : new Promise((go) => { const send = () => go(lateFails ? null : answer(late, 50)); if (open) send(); else waiting.push(send); });
      const label = first + " first with " + n + (lateFails ? ", the other fails" : "");
      s = search("Polystyrene");
      start(s);
      assert.strictEqual(text(s), "Finding publications…");
      for (let i = 0; i < 20; i++) await tick();
      const early = titles(s).slice(0, s.shown);
      assert.strictEqual(early.length, first === "Crossref" ? Math.min(n, 10) : Math.min(n / 2, 5), label);
      if (first === "Europe PMC") assert(s.papers.slice(0, s.shown).every((p) => p.core), label);
      assert(text(s).endsWith(n + " found so far, showing " + early.length + ". Still checking " + late + "."), label + ": " + text(s));
      assert.strictEqual(waiting.length, 1, label + ": one request at a time");
      open = true;
      waiting[0]();
      while (s.crossref.pending || s.europe.pending) await tick();
      assert.deepStrictEqual(titles(s).slice(0, early.length), early, label + ": papers on screen moved");
      assert.strictEqual(s.papers.length, lateFails ? n : n + 50, label);
      assert.strictEqual(s.shown, Math.min(10, s.papers.length), label);
      assert.strictEqual(text(s).includes(late + " did not answer"), lateFails, label);
      assert(!/Still checking/.test(text(s)), label);
    }
  }

  // Crossref too slow: the page ends the early stage itself, and the list fills.
  reply = (url) => isCrossref(url) ? new Promise(() => {}) : europeCore(100);
  s = search("Polystyrene");
  start(s);
  for (let i = 0; i < 20; i++) await tick();
  assert.strictEqual(s.shown, 5);
  s.early = false;
  assert.strictEqual(ctx.pubReady(s), 10);

  // The contact address goes to Crossref only.
  assert(asked.filter((u) => /mailto|contact/.test(u)).every(isCrossref));

  console.log("Paper search OK.");
})().catch((e) => { console.error(e); process.exit(1); });
