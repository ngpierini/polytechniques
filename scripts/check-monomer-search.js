// Checks what the structure search answers when someone draws monomers.
//
// Why this exists. Drawing a monomer, two step-growth partners, or two or
// three chain-growth comonomers side by side runs a chain of lookups in
// polymer-search.js (monomer index, diacid stand-ins, precursor records,
// cyclosiloxane rings, copolymer components). None of it was covered by any
// check: a change to one lookup could silently stop styrene + butadiene from
// finding SBR, or start offering ABS for it, and every other check would pass.
//
// The functions are lifted out of the shipped source and run unchanged, as
// check-ring-geometry.js does, so a copy here cannot drift from the page.
// Molecules are written as SMILES and converted by the vendored RDKit, the
// same way scripts/build-monomer-library.js converts its precursors.
//
// It also checks that the name box and the Tg/Tm boxes narrow each other.
"use strict";

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ROOT = path.join(__dirname, "..");
const SRC = fs.readFileSync(path.join(ROOT, "polymer-search.js"), "utf8");

// A top-level `function name(` inside the page's IIFE, through its closing brace.
function grab(name) {
  const start = SRC.indexOf("\n    function " + name + "(");
  if (start < 0) throw new Error("polymer-search.js has no function " + name);
  let i = SRC.indexOf("{", start), depth = 0;
  for (; i < SRC.length; i++) {
    const ch = SRC[i];
    if (ch === "'" || ch === '"') { const q = ch; for (i++; SRC[i] !== q; i++) if (SRC[i] === "\\") i++; continue; }
    if (ch === "/" && SRC[i + 1] === "/") { i = SRC.indexOf("\n", i); continue; }
    if (ch === "{") depth++;
    else if (ch === "}" && --depth === 0) return SRC.slice(start, i + 1);
  }
  throw new Error("unbalanced braces in " + name);
}

const FUNCS = ["midSentence", "stripStars", "ringEnds", "ringOf", "schemeCandidate", "monomerRecordFor",
  "cyclosiloxaneFor", "asDiacid", "monomerHits", "withRecordHits", "monomerLabel",
  "partHits", "coversComponents", "searchAsMonomerPair", "searchAsMonomer", "reportMonomer", "monomerParent",
  "bigSmilesToPSmiles", "padCol", "molblockFrom", "molFrom", "chainOf", "expandSideChain", "sideChainIndex",
  "fragmentOf", "fragmentCount", "bondInRing", "openedVinyl", "openedRing", "tgOf"];

// Top-level `var NAME = ...;` (state and constants the functions use).
const VARS = ["monomerByHash", "cyclosiloxaneIdx", "polymerByName", "RING_SIZE", "COUNTER_IONS", "sideChainIdx"];
function grabVar(name) {
  const m = new RegExp("\\n    var " + name + " = [^\\n]*;").exec(SRC);
  if (!m) throw new Error("polymer-search.js has no one-line var " + name);
  return m[0];
}

const window = {};
new Function("window", fs.readFileSync(path.join(ROOT, "polymer-data.js"), "utf8"))(window);
new Function("window", fs.readFileSync(path.join(ROOT, "monomer-data.js"), "utf8"))(window);
const PG = require(path.join(ROOT, "polymer-graph.js"));

const ctx = {
  window, PG, wlHash: PG.wlHash, closedHash: PG.closedHash, inSameRing: PG.inSameRing, atoms: [], bonds: [], rendered: null,
  renderResults(list) { ctx.rendered = list.map((p) => p.name); },
  renderPublications() {},
  expandSuperatoms(a, b) { return { atoms: a, bonds: b }; }
};
vm.createContext(ctx);
vm.runInContext(VARS.map(grabVar).join("\n") + "\n" + FUNCS.map(grab).join("\n"), ctx);

// The name box and the Tg/Tm range, run against a stand-in page.
function checkNameWithRange(errors) {
  const els = {}, el = (id) => els[id] || (els[id] = { value: "", textContent: "", hidden: false });
  let shown = null;
  const c = {
    window, PG, nameInput: el("mol-name-search"), document: { getElementById: el, querySelectorAll: () => [] },
    renderResults(list) { shown = list.map((p) => p.name); },
    renderFacetResults(list, statusEl, msg) { shown = list.map((p) => p.name); statusEl.textContent = msg; },
    renderCopolymer() { shown = ["(copolymer report)"]; },
    renderFacetBar() {}, renderPublications() {}, suggestPubs() {}, specialQuery: () => null, escapeHtml: String,
    setTimeout() {}, clearTimeout() {}
  };
  vm.createContext(c);
  vm.runInContext(["activeFacets", "recentTimer"].map(grabVar).join("\n") +
    ["runNameSearch", "listNameMatches", "runExploreFilter", "propRangeOn", "propInput", "parseTemp", "trueMinus", "facetNorm", "classTerms",
      "facetTermsOf", "tacticityState", "termMatches", "facetQuery", "facetLabel", "canonName", "resolveComponent",
      "parseCopolymerQuery", "rescueNameSearch", "editDistLe2"].map(grab).join("\n"), c);
  const search = (q, tg, tm) => {
    [["mol-tg-min", tg[0]], ["mol-tg-max", tg[1]], ["mol-tm-min", tm[0]], ["mol-tm-max", tm[1]]]
      .forEach(([id, v]) => { el(id).value = v == null ? "" : String(v); });
    el("mol-name-search").value = q;
    c.runExploreFilter();   // what typing in a range box, or Clear, runs
    return shown;
  };
  const byName = {};
  window.POLYMER_DB.forEach((p) => { byName[p.name] = p; });
  const none = [null, null];
  for (const [q, tg, tm] of [["polyester", [100, null], none], ["polyester", none, [200, 260]], ["nylon", [40, 60], [200, null]],
    ["caprolactam", [0, null], none], ["polystyrene", [100, 150], none]]) {
    const label = q + " Tg " + tg + " Tm " + tm;
    const all = search(q, none, none);
    const within = (v, r) => (r[0] == null && r[1] == null) || (v != null && (r[0] == null || v >= r[0]) && (r[1] == null || v <= r[1]));
    const want = all.filter((n) => within(c.parseTemp(byName[n].tg), tg) && within(c.parseTemp(byName[n].tm), tm));
    const got = search(q, tg, tm);
    if (!want.length) errors.push(label + ": the test itself expects nothing");
    if (got.join("|") !== want.join("|")) errors.push(label + ": got " + got.join("; ") + ", want " + want.join("; "));
    if (el("mol-status").textContent.indexOf('"' + q + '"') < 0) errors.push(label + ": status does not name the search");
    if (search(q, none, none).join("|") !== all.join("|")) errors.push(label + ": clearing the range lost the name results");
  }
  if (search("polyester", [900, null], none).length || !/^No polymers match "polyester", Tg ≥ 900/.test(el("mol-status").textContent)) {
    errors.push("polyester with Tg over 900: should match nothing and say so");
  }
  if (search("PS-b-PCL", [0, null], none).length) errors.push("an unlisted copolymer has no Tg, so a range should drop it");
  if (search("", [100, 150], none).length < 20) errors.push("a range with no name should search the whole library");
}

const Z = { 0: "*", 5: "B", 6: "C", 7: "N", 8: "O", 9: "F", 14: "Si", 15: "P", 16: "S", 17: "Cl", 35: "Br", 53: "I" };

// [SMILES, expected]: expected is null when the drawing should not read as a
// monomer at all, else { has: [...], not: [...], says: /status text/ }.
const CASES = [
  ["C=Cc1ccccc1", { has: ["Polystyrene"] }],
  ["OCCO.OC(=O)c1ccc(cc1)C(=O)O", { has: ["Poly(ethylene terephthalate)"], says: /Together they give Poly\(ethylene terephthalate\)/ }],
  ["ClC(=O)c1ccc(cc1)C(=O)Cl", { has: ["Poly(ethylene terephthalate)"], says: /drawn as its acid chloride/ }],
  ["C=Cc1ccccc1.C=CC=C", { has: ["Styrene-butadiene copolymer"], not: ["Acrylonitrile-butadiene-styrene"] }],
  ["C=Cc1ccccc1.C=CC=C.C=CC#N", { has: ["Acrylonitrile-butadiene-styrene"], not: ["Styrene-butadiene copolymer"] }],
  ["C[Si]1(C)O[Si](C)(C)O[Si](C)(C)O1", { has: ["Poly(dimethylsiloxane)"], says: /cyclotrisiloxane/ }],
  ["C=Cc1ccccc1.C[Si]1(C)O[Si](C)(C)O[Si](C)(C)O1", { has: ["Polystyrene-b-poly(dimethylsiloxane)"] }],
  ["C=Cc1ccccc1.OC(=O)CCCCC(=O)O", { has: ["Polystyrene", "Nylon 6,6"], says: /made from both/ }],
  ["O=C1OC(=O)c2cc3C(=O)OC(=O)c3cc12.Nc1ccc(Oc2ccc(N)cc2)cc1", { has: ["Polyimide (PMDA-ODA)"] }],
  ["NC(CC(=O)O)C(=O)O.NC(=N)NCCCC(N)C(=O)O", { has: ["Cyanophycin"] }],
  // Phenylacetylene is the hydrogen-capped PPE unit but polymerises to something else.
  ["C#Cc1ccccc1", { has: ["Poly(phenylacetylene)"], not: ["Poly(phenylene ethynylene)"] }],
  ["C#Cc1ccc(cc1)C#C.Ic1ccc(I)cc1", { has: ["Poly(phenylene ethynylene)"] }],
  ["CCCCCCc1cc(Br)sc1Br", { has: ["Poly(3-hexylthiophene)"] }],
  ["CCCCCCCCC1(CCCCCCCC)c2cc(Br)ccc2-c2ccc(Br)cc21", { has: ["Poly(9,9-dioctylfluorene)"] }],
  // Salts are read in parent form, as repeat units are: the counter-ion is
  // dropped, not reported as a second molecule.
  ["C=Cc1ccc(cc1)S(=O)(=O)[O-].[Na+]", { has: ["Poly(sodium 4-styrenesulfonate)"], says: /^That is [^.]*\. It polymerises/ }],
  ["C=CC(=O)OCC[N+](C)(C)C.[Cl-]", { has: ["Poly(2-(acryloyloxy)ethyl trimethylammonium chloride)"], says: /^That is [^.]*\. It polymerises/ }],
  ["C=CC[N+](C)(C)CC=C.F[B-](F)(F)F", { has: ["Poly(diallyldimethylammonium chloride)"], says: /^That is [^.]*\. It polymerises/ }],
  ["C=Cn1cc[n+](C)c1.FC(F)(F)S(=O)(=O)[N-]S(=O)(=O)C(F)(F)F", { has: ["Poly(vinylimidazolium)"], says: /^That is [^.]*\. It polymerises/ }],
  ["C=CC(=O)OCC[N+](C)(C)C.Cc1ccc(cc1)S(=O)(=O)[O-]", { has: ["Poly(2-(acryloyloxy)ethyl trimethylammonium chloride)"], says: /^That is [^.]*\. It polymerises/ }],
  // A zwitterion (net charge 0) is left as drawn.
  ["C=C(C)C(=O)OCC[N+](C)(C)CCC(=O)[O-]", { has: ["Poly(carboxybetaine methacrylate)"] }],
  ["CC1COC(=O)O1", null],                // cyclic propylene carbonate: a by-product, not PPC's monomer
  // A monomer beside an initiator or solvent is answered for the monomer.
  ["C=Cc1ccccc1.CC(C)(C#N)N=NC(C)(C)C#N", { has: ["Polystyrene"], says: /^That is styrene\. The other molecule is not a monomer/ }],
  ["C=Cc1ccccc1.C=CC=C.C1CCCCC1", { has: ["Styrene-butadiene copolymer"], says: /left out\. Together they give/ }],
  ["C1CCCCC1.Cc1ccccc1", null]           // two non-monomers (cyclohexane, toluene): nothing to answer
];

function toGraph(R, smi) {
  const mol = R.get_mol(smi);
  if (!mol || !mol.is_valid()) throw new Error("SMILES does not parse: " + smi);
  const J = JSON.parse(mol.get_json()).molecules[0];
  mol.delete();
  return {
    atoms: J.atoms.map((x, i) => Object.assign({ id: i + 1, el: Z[x.z == null ? 6 : x.z] }, x.chg ? { charge: x.chg } : {})),
    bonds: (J.bonds || []).map((b) => ({ a: b.atoms[0] + 1, b: b.atoms[1] + 1, order: b.bo == null ? 1 : b.bo }))
  };
}

function run(R) {
  const errors = [];
  for (const [smi, want] of CASES) {
    const g = toGraph(R, smi);
    ctx.atoms = g.atoms; ctx.bonds = g.bonds; ctx.rendered = null;
    const status = { textContent: "" };
    const found = ctx.searchAsMonomer(status);
    const got = ctx.rendered || [];
    if (!want) {
      if (found) errors.push(smi + ": should not read as a monomer, but said \"" + status.textContent + "\"");
      continue;
    }
    if (!found) { errors.push(smi + ": not recognised as a monomer"); continue; }
    (want.has || []).forEach((n) => { if (got.indexOf(n) < 0) errors.push(smi + ": missing " + n + " (got " + got.join("; ") + ")"); });
    (want.not || []).forEach((n) => { if (got.indexOf(n) >= 0) errors.push(smi + ": should not offer " + n); });
    if (want.says && !want.says.test(status.textContent)) errors.push(smi + ": status \"" + status.textContent + "\" does not match " + want.says);
  }
  // Every monomer record, drawn as stored, finds every polymer it lists: a
  // record the search cannot reach is a record the page silently ignores.
  let roundTrips = 0;
  for (const rec of window.MONOMER_DB) {
    ctx.atoms = rec.atoms; ctx.bonds = rec.bonds; ctx.rendered = null;
    const status = { textContent: "" };
    const ok = ctx.searchAsMonomer(status);
    const got = ctx.rendered || [];
    const lost = rec.polymers.filter((n) => got.indexOf(n) < 0);
    if (!ok || lost.length) errors.push("monomer record " + (rec.name || rec.formula) + ": " + (ok ? "does not list " + lost.join("; ") : "not recognised"));
    else roundTrips++;
  }
  // A repeat unit matches however it was cut: every framing of every library
  // repeat unit must close to the same hash as the stored one (186 of 253
  // reframings failed before the closed-graph hash; this keeps it that way).
  let framings = 0;
  for (const p of window.POLYMER_DB) {
    if (!Array.isArray(p.atoms) || !p.atoms.length) continue;
    const h = PG.closedHash(p.atoms, p.bonds);
    for (const g of PG.repeatUnitFramings(p.atoms, p.bonds) || []) {
      framings++;
      if (PG.closedHash(g.atoms, g.bonds) !== h) { errors.push(p.name + ": a reframed repeat unit no longer matches it"); break; }
    }
  }
  // Substructure patterns that cross the link between units are found on a
  // short chain, and the chain invents no ring.
  const CHAIN = [
    ["Poly(dimethylsiloxane)", "[Si]O[Si]", 3, true],
    ["Polyethylene", "CCCC", 4, true],
    ["Polyethylene", "C1CCCCC1", 8, false]
  ];
  for (const [name, smarts, k, want] of CHAIN) {
    const p = window.POLYMER_DB.find((x) => x.name === name);
    const ch = ctx.chainOf(p.atoms, p.bonds, k);
    const mol = ch && ctx.molFrom(R, ctx.molblockFrom(ch.atoms, ch.bonds));
    const q = R.get_qmol(smarts);
    const got = !!mol && Array.isArray(JSON.parse(mol.get_substruct_matches(q)));
    q.delete(); if (mol) mol.delete();
    if (got !== want) errors.push(name + " as " + k + " units " + (want ? "should" : "should not") + " match " + smarts);
  }
  // An unlisted monomer is searched as the repeat unit it opens to (C=C or
  // ring), and the drawings that must not be opened are not.
  const OPEN = [
    ["C=C(C)C(=O)OCCCCCCCCCCCCCCCCCCCCCCCC", "*CC(*)(C)C(=O)OCCCCCCCCCCCCCCCCCCCCCCCC"],
    ["O=C1CCCO1", "*OCCCC(=O)*"],
    ["CC1CCOC(=O)CC1", "*OCCC(C)CCC(=O)*"],
    ["CCCCC1CO1", "*OCC(*)CCCC"],
    ["CC1COC(=O)O1", null],   // a five-membered cyclic carbonate: never opened
    ["C1CCC=CC1", null],      // cyclic olefin
    ["C=CC=CC=C", null]       // more than one C=C
  ];
  for (const [smi, want] of OPEN) {
    const g = toGraph(R, smi);
    ctx.atoms = g.atoms; ctx.bonds = g.bonds;
    const sub = ctx.openedVinyl() || ctx.openedRing();
    if (!want) { if (sub) errors.push(smi + ": should not be opened"); continue; }
    if (!sub) { errors.push(smi + ": not opened"); continue; }
    const w = toGraph(R, want);
    if (PG.closedHash(sub.atoms, sub.bonds) !== PG.closedHash(w.atoms, w.bonds)) errors.push(smi + ": opened to the wrong repeat unit (want " + want + ")");
  }
  // A side chain the library brackets "n" matches when written out in full.
  const SIDE = [
    ["*CC(*)(C)C(=O)OCCOCCOCCOCCOC", "Poly(oligo(ethylene glycol) methyl ether methacrylate)", 4],
    ["*CC(*)(C)C(=O)OCCOCCOCCOCCOCCOCCOCCOCCOC", "Poly(oligo(ethylene glycol) methyl ether methacrylate)", 8]
  ];
  for (const [smi, name, n] of SIDE) {
    const g = toGraph(R, smi);
    const hit = ctx.sideChainIndex()[PG.closedHash(g.atoms, g.bonds)];
    if (!hit || hit.p.name !== name || hit.n !== n) errors.push(smi + ": expected " + name + " with n = " + n + ", got " + (hit ? hit.p.name + " n = " + hit.n : "nothing"));
  }
  // BigSMILES typed into the SMILES box becomes the right repeat unit.
  const BIG = [
    ["{[][$]CC([$])c1ccccc1[]}", "Polystyrene"],
    ["{[][<]OCCO[<],[>]C(=O)c1ccc(cc1)C(=O)[>][]}", "Poly(ethylene terephthalate)"],
    ["C{[$][$]CC[$][$]}C", "Polyethylene"],
    ["{[][$]CC[$],[$]CC(C)[$][]}", 2],     // a copolymer: handed back as its two units
    ["{[][$]CC([$])C[$][]}", null],        // three descriptors, a branch point: refused
    ["{[][$]CC([$])c1ccccc1[$]}{[$][$]CC=CC[$][$]}{[$][$]CC([$])c1ccccc1[]}", 2]   // SBS: three blocks, two distinct units
  ];
  for (const [big, name] of BIG) {
    const r = ctx.bigSmilesToPSmiles(big);
    if (typeof name === "number") { if (!r || !r.units || r.units.length !== name) errors.push(big + ": should give " + name + " units"); continue; }
    if (!name) { if (!r || !r.error) errors.push(big + ": should be refused"); continue; }
    if (!r || !r.smiles) { errors.push(big + ": not converted (" + (r && r.error) + ")"); continue; }
    const g = toGraph(R, r.smiles.replace(/\[\*\]/g, "*"));
    const p = window.POLYMER_DB.find((x) => x.name === name);
    if (PG.closedHash(g.atoms, g.bonds) !== PG.closedHash(p.atoms, p.bonds)) errors.push(big + " -> " + r.smiles + ": is not " + name);
  }
  // tgOf reads a hyphen as a minus only when no digit precedes it, so a range
  // ("170-180 °C") never parses as a negative glass transition.
  for (const [s, want] of [["-110 °C", -110], ["~92 °C", 92], ["185 °C (dry)", 185], ["170-180 °C", 180], ["55 – 65 °C", 65]]) {
    if (ctx.tgOf({ tg: s }) !== want) errors.push("tgOf(" + JSON.stringify(s) + ") gave " + ctx.tgOf({ tg: s }) + ", want " + want);
  }
  checkNameWithRange(errors);
  if (errors.length) {
    console.error("check-monomer-search: " + errors.length + " failure(s)\n  " + errors.join("\n  "));
    process.exit(1);
  }
  console.log("check-monomer-search: " + CASES.length + " drawings answered as expected; all " + roundTrips +
    " monomer records find their polymers; all " + framings + " reframed repeat units match their polymer; name and Tg/Tm searches combine.");
}

require(path.join(ROOT, "vendor", "RDKit_minimal.js"))({ locateFile: () => path.join(ROOT, "vendor", "RDKit_minimal.wasm") })
  .then(run)
  .catch((e) => { console.error("check-monomer-search: " + (e && e.stack || e)); process.exit(1); });
