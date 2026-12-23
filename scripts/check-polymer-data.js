// CI data-integrity check for polymer-data.js.
//
// Runs on every PR that touches polymer-data.js (both human-authored and
// automated-discovery PRs) and fails the build if an entry is malformed in
// a way that would silently break search or slip bad chemistry into the
// reference database. This is a structural/heuristic check, not a full
// valence engine - it is deliberately generous about edge cases (expanded
// octets, formal charges) so it only fails on genuine mistakes.

"use strict";

const fs = require("fs");
const path = require("path");

const DATA_FILE = path.join(__dirname, "..", "polymer-data.js");

function loadDb() {
  const code = fs.readFileSync(DATA_FILE, "utf8");
  const fn = new Function("window", code + "\nreturn window.POLYMER_DB;");
  return fn({});
}

// WL-hash now comes from the shared, DOM-free polymer-graph.js module (the
// same code the browser and the search-index build use) instead of a copy
// kept in sync here by hand.
const { wlHash, closedHash, inSameRing, deriveMonomer, stereocentres,
        hasSubstructure, FRAGMENTS, backboneLinkages } = require("../polymer-graph.js");

// The declared stereo-sequence values. Anything outside this list is a typo,
// not a new kind of polymer.
const TACTICITIES = ["isotactic", "syndiotactic", "atactic"];

// Properties a single repeat unit is structurally incapable of showing, so two
// entries may legitimately share one graph when they declare different values.
// Tacticity is a relationship between successive units; "form" is branching,
// molar mass or how the solid was made - the whole difference between HDPE,
// LDPE and UHMWPE, which are one molecule and three materials.
const VARIANT_FIELDS = ["tacticity", "form"];

// End groups a repeat unit cannot show either. HTPB and polybutadiene share a
// repeat unit; what differs is what terminates the chain, how many ends there
// are, and the equivalent weight you actually weigh out. Grade matters too -
// JEFFAMINE D-230, D-400 and D-2000 are one molecule at three chain lengths -
// so the equivalent weight is part of the signature, exactly as "form" is what
// separates HDPE from LDPE.
const END_GROUPS = [
  "hydroxyl", "amine", "carboxyl", "epoxy", "isocyanate",
  "vinyl", "methacrylate", "acrylate", "thiol", "silanol", "anhydride",
  "maleimide", "succinimidyl", "azide", "alkyne", "norbornene",
];
// Recompute the equivalent weight from the figure quoted in `spec`, using the
// relation that applies to that kind of figure. equivalentWeight and spec are
// transcribed from different places in the same document, so a slip in either
// one is invisible until they are made to agree:
//   hydroxyl value / OH number (mg KOH/g) -> 56100 / value
//   AHEW (amine)                          -> 2 x value, two N-H per primary amine
//   weight per epoxide / EEW (g/eq)       -> the value itself
//   % NCO (isocyanate)                    -> 4201.7 / value, NCO weighing 42.017
//   eq/kg (a titrated end-group content)  -> 1000 / value
// Returns null when the spec quotes something else (a functionality range, say),
// which is not an error - it just cannot be cross-checked this way.
function specImpliedEW(spec) {
  if (typeof spec !== "string") return null;
  const range = function (re) {
    const m = spec.match(re);
    if (!m) return null;
    return m[2] ? (parseFloat(m[1]) + parseFloat(m[2])) / 2 : parseFloat(m[1]);
  };
  const ahew = range(/AHEW\D{0,12}([\d.]+)(?:\s*-\s*([\d.]+))?/i);
  if (ahew) return 2 * ahew;
  const eqkg = range(/([\d.]+)(?:\s*-\s*([\d.]+))?\s*eq\s*\/\s*kg/i);
  if (eqkg) return 1000 / eqkg;
  const nco = range(/([\d.]+)(?:\s*-\s*([\d.]+))?\s*%?\s*NCO/i);
  if (nco) return 4201.7 / nco;
  const oh = range(/([\d.]+)(?:\s*-\s*([\d.]+))?\s*mg\s*KOH/i);
  if (oh) return 56100 / oh;
  const eew = range(/(?:epoxide|EEW)\D{0,12}([\d.]+)(?:\s*-\s*([\d.]+))?/i);
  if (eew) return eew;
  return null;
}

function telechelicKey(entry) {
  const t = entry.telechelic;
  if (!t) return "-";
  // The core belongs in the signature too. JenKem sells an 8-arm PEG-OH at
  // 20 kDa on hexaglycerol AND on tripentaerythritol - same arm count, same
  // arm mass, same end group - and says the second is the purer one, with a
  // polydispersity of 1.08 against 1.12. Without the core here they collide as
  // one entry listed twice, which is what the duplicate check reported.
  return t.endGroup + "/f" + t.functionality + "/ew" + t.equivalentWeight + "/" + (t.core || "-");
}
// A declared side-chain repeat is another thing one drawn unit cannot show.
// Poly(oligo(ethylene glycol) methyl ether methacrylate) is drawn with a single
// ethylene oxide unit plus a "repeats" entry saying that unit recurs n times.
// Strip that annotation and what is left IS poly(2-methoxyethyl methacrylate):
// same graph, different polymer. Without this the two collide as a duplicate.
function repeatsKey(entry) {
  if (!Array.isArray(entry.repeats) || !entry.repeats.length) return "-";
  return entry.repeats.map(function (r) {
    return (r && r.role ? r.role : "?") + ":" + (r && r.label ? r.label : "?");
  }).sort().join(",");
}
function variantKey(entry) {
  return VARIANT_FIELDS.map(function (f) { return entry[f] || "-"; })
    .concat(telechelicKey(entry)).concat(repeatsKey(entry)).join("|");
}

// Generous max valence per element (bond-order sum), with slack for formal
// charge. Purpose is to catch obvious mistakes (typo'd bonds, duplicate
// entries), not to referee real edge-case chemistry, so this errs high.
// Moved into polymer-graph.js so the EDITOR enforces the same limits while you
// draw. A structure that would fail this check should look wrong on the canvas
// immediately, not pass silently and fail in CI later.
const MAX_VALENCE = require("../polymer-graph.js").MAX_VALENCE;

const VALID_CLASSES = new Set([
  "Addition (vinyl)", "Addition (acrylate)", "Addition (methacrylate)",
  "Addition (diene)", "Ring-opening", "Ring-opening (silicone)",
  "Ring-opening (polyamide)", "Step-growth (polyamide)", "Step-growth (polyester)",
  // Conjugated polymers are joined ring-to-ring by oxidative or cross-coupling
  // polymerisation, not by adding across a vinyl double bond; alkynes add across
  // a triple bond and are a genuine chain-growth addition. Both were previously
  // filed as "Addition (vinyl)", which told a reader the wrong chemistry.
  "Step-growth (coupling)", "Addition (alkyne)",
  "Step-growth (polyurethane)", "Step-growth (aromatic ether or sulfide)",
  "Step-growth (thermoset resin)", "Step-growth (polysulfide)", "Step-growth (polyketal)",
  "Step-growth (inorganic)", "Step-growth (polyimide)", "Step-growth (aromatic heterocycle)",
  "Step-growth (imine or enamine)", "Step-growth (polyamine)", "Addition (p-xylylene)",
  "Copolymer (addition)", "Copolymer (addition, diene)", "Copolymer (ring-opening, polyester)",
  "Terpolymer (addition)", "Block copolymer (amphiphilic)", "Block copolymer (amphiphilic, degradable)",
  "Block copolymer (thermoplastic elastomer)", "Bottlebrush copolymer",
  "Bottlebrush copolymer (nucleic acid hybrid)", "Bottlebrush copolymer (ROMP grafting-through)",
  "Bottlebrush copolymer (RAFT grafting-through)", "Bottlebrush copolymer (ATRP grafting-from)",
  "Bottlebrush copolymer (grafting-onto)",
  "Polysaccharide", "Nucleic acid", "Natural aromatic polymer"
]);
// About a hundred entries were once filed as polyesters or polyamides that are
// neither, so a search for polyesters returned cellulose, polysulfone and DNA.
// A drawn entry is judged by its backbone (below); these words cover the rest.
const POLYESTER_OR_AMIDE = /^(Step-growth|Ring-opening) \((polyester|polyamide)\)$/;
const MISFILED = [
  [/glycosidic|glucan|fructan|sacchari|cellulos|chitin|chitosan|gluco|fructos|galacto|mannos|xylos|fucos|agarobios|maltotrios|uronic|neuraminic|alginate|curdlan/i, "Polysaccharide"],
  [/urethane|isocyanate|polyurea/i, "Step-growth (polyurethane)"],
  [/sulfone|ether.ketone|\bPEEK\b|phenylene (oxide|ether|sulfide)|ether nitrile|intrinsic microporosity/i, "Step-growth (aromatic ether or sulfide)"],
  [/epoxy|formaldehyde|furfuryl|cyanate ester/i, "Step-growth (thermoset resin)"],
  [/polysulfide|polydisulfide/i, "Step-growth (polysulfide)"],
  [/polyketal/i, "Step-growth (polyketal)"],
  [/orthophosphate|silicic|alumin(i)?um/i, "Step-growth (inorganic)"],
  [/ribonucle|duplex DNA/i, "Nucleic acid"],
  [/lignin|tannin|humic|sporopollenin/i, "Natural aromatic polymer"],
  [/polyimide|etherimide|(naphthalene|perylene) diimide/i, "Step-growth (polyimide)"],
  [/benzimidazo|benzoxazol|oxadiazole|triazole|pyrrone|benzoxazinone/i, "Step-growth (aromatic heterocycle)"],
  [/azomethine|ketoenamine/i, "Step-growth (imine or enamine)"],
  [/propylenimine/i, "Step-growth (polyamine)"],
  [/2-oxazoline|2-oxazine/i, "Ring-opening"],
  [/lactide|glycolide/i, "Copolymer (ring-opening, polyester)"]
];
// The same mistake in the addition, diene and silicone classes: [class, words, right class].
const MISFILED_ELSEWHERE = [
  [/^Addition \((acrylate|methacrylate)\)$/, /acrylamide|acryloylmorpholine|acrylamido/i, "Addition (vinyl)"],
  [/^Addition \(vinyl\)$/, /cyanoacrylate/i, "Addition (acrylate)"],
  [/^Addition \(vinyl\)$/, /azulene|indenofluorene|dopamine/i, "Step-growth (coupling)"],
  [/^Addition \(vinyl\)$/, /melanin/i, "Natural aromatic polymer"],
  [/^Addition \(vinyl\)$/, /nitride/i, "Ring-opening"],
  [/^Addition \(diene\)$/, /hydrogenated|butyl rubber|ethylene \+/i, "a copolymer class: the chain is saturated or nearly so"],
  [/^Addition \(diene\)$/, /co-|\+ acrylonitrile/i, "a copolymer class"],
  [/^Addition \(diene\)$/, /cyclopentene/i, "Ring-opening"],
  [/^Ring-opening \(silicone\)$/, /silazane/i, "Step-growth (inorganic)"],
  [/^Ring-opening \(silicone\)$/, /ferrocen/i, "Ring-opening"]
];
// A comb is grafted too loosely to be a bottlebrush, POEGMA is filed by its methacrylate
// backbone and the natural ones by their protein backbone.
const BRUSH_BY_BACKBONE = new Set(["Comb polymer", "Poly(oligo(ethylene glycol) methyl ether methacrylate)",
  "Aggrecan", "Mucin", "Neurofilament", "Lubricin"]);
// Its backbone ester is of phosphoric acid, which backboneLinkages reads as phosphorus.
const PHOSPHATE_POLYESTERS = new Set(["Teichoic acid"]);

// --- CAS sanity -----------------------------------------------------------
// The "cas" field must be the CAS RN of the POLYMER, never of the monomer it
// is made from. Twenty-seven auto-generated entries once carried the monomer's
// number instead - poly(caprolactone) had 502-44-3, epsilon-caprolactone,
// rather than 24980-41-4, "2-Oxepanone, homopolymer" - which is a quiet but
// serious error on a page people copy CAS numbers out of. Two independent
// guards below, because either one alone has a blind spot.

// Guard 1: the exact monomer numbers that were previously mis-filed here, each
// confirmed against EPA's Substance Registry Services as a discrete small
// molecule (a bare molecular formula, no "homopolymer" in the CAS index name).
// scripts/discover-polymers.js seeds new entries from monomer data, so these
// are the values most likely to come back.
const KNOWN_MONOMER_CAS = {
  "141-32-2": "n-butyl acrylate", "103-11-7": "2-ethylhexyl acrylate",
  "1663-39-4": "tert-butyl acrylate", "97-88-1": "n-butyl methacrylate",
  "585-07-9": "tert-butyl methacrylate", "2495-37-6": "benzyl methacrylate",
  "106-91-2": "glycidyl methacrylate", "2867-47-2": "2-(dimethylamino)ethyl methacrylate",
  "98-83-9": "alpha-methylstyrene", "622-97-9": "4-methylstyrene",
  "1746-23-2": "4-tert-butylstyrene", "79-38-9": "chlorotrifluoroethylene",
  "2235-00-9": "N-vinylcaprolactam", "105-38-4": "vinyl propionate",
  "107-25-5": "methyl vinyl ether", "109-92-2": "ethyl vinyl ether",
  "13162-05-5": "N-vinylformamide", "513-81-5": "2,3-dimethyl-1,3-butadiene",
  "502-44-3": "epsilon-caprolactone", "502-97-6": "glycolide",
  "95-96-5": "lactide", "542-28-9": "delta-valerolactone",
  "57-57-8": "beta-propiolactone", "2453-03-4": "trimethylene carbonate",
  "106-89-8": "epichlorohydrin", "106-88-7": "1,2-butylene oxide",
  "96-09-3": "styrene oxide",
  // Monomers of entries that were already correct, listed so a future
  // regression on those is caught too.
  "100-42-5": "styrene", "80-62-6": "methyl methacrylate", "74-85-1": "ethylene",
  "115-07-1": "propylene", "75-01-4": "vinyl chloride", "107-13-1": "acrylonitrile",
  "108-05-4": "vinyl acetate", "79-06-1": "acrylamide", "79-10-7": "acrylic acid",
  "88-12-0": "N-vinylpyrrolidone", "126-99-8": "chloroprene", "78-79-5": "isoprene",
  "106-99-0": "1,3-butadiene", "75-21-8": "ethylene oxide", "75-56-9": "propylene oxide",
  "96-33-3": "methyl acrylate", "140-88-5": "ethyl acrylate", "97-63-2": "ethyl methacrylate",
};

// Guard 2: structural. CAS put polymers and other substances of indefinite
// composition in the 9000-9099 block, and everything registered from 1965 on
// is 24000-00-0 or higher, which is where the post-1965 polymers land
// (24980-41-4, 26680-10-4, ...). The gap between, 9100-23999, is early-registry
// small molecules. So a polymer RN outside {9000-9099} U {>=24000} is almost
// certainly a monomer. This catches monomers the table above does not list,
// including ones numbered above 9000 such as N-vinylformamide's 13162-05-5,
// which a naive "monomers are low numbers" rule would wave through.
function casLooksLikeMonomer(cas) {
  const first = parseInt(String(cas).split("-")[0], 10);
  if (!isFinite(first)) return false;
  if (first >= 9000 && first <= 9099) return false; // classic polymer block
  if (first >= 24000) return false;                 // modern registry
  return true;
}


// --- Thermal provenance ----------------------------------------------------
// A Tg or Tm added from here on must say where it came from, in "tgSource" or
// "tmSource": a book with an edition and a table or page, a DOI, or a CAS/
// supplier datasheet. Not "literature", not a bare author name.
//
// Why this rule exists: seven commodity polymers were found to disagree with
// Odian's Table 1-3 by 10 K or more - poly(vinyl fluoride) by 61 K - and not
// one of them recorded a source, so the disagreement could be described but
// not settled. Values without provenance are not cheaper than no values; they
// are more expensive, because someone has to re-derive them before they can be
// trusted or corrected.
//
// The names below already carried a value when the rule landed. They are
// exempt so the rule can bite on new work immediately rather than waiting for
// a hundred citations to be reconstructed. Removing a name from this list as
// its source is found is the intended direction of travel, and the length of
// the list is a fair measure of how much of the library's thermal data is
// still unattributed.
const THERMAL_NO_SOURCE_LEGACY = new Set([
  "Poly(3-hydroxybutyrate)",
  "Poly(3-hydroxyvalerate)",
  "Poly(butylene succinate)",
  "Poly(butylene terephthalate)",
  "Poly(dioxanone)",
  "Poly(ethylene adipate)",
  "Poly(ethylene disulfide)",
  "Poly(ethylene naphthalate)",
  "Poly(ethylene oxide)",
  "Poly(ethylene succinate)",
  "Poly(ethylene terephthalate)",
  "Poly(methacrylonitrile)",
  "Poly(tetrahydrofuran)",
  "Poly(trimethylene terephthalate)",
  "Poly(vinyl alcohol)",
  "Poly(vinylidene chloride)",
  "Poly(vinylidene fluoride)",
  "Polychloroprene",
  "Polyethylene",
]);

// --- No duplicate function declarations in polymer-graph.js ------------------
// Adding substructure matching introduced a second function named adjacency(),
// which hoisted over the one already there and silently changed the CLOSED
// hash for 13 polymers. Nothing threw; it surfaced only because search-index
// .json is generated and checked. A function name used twice in that file is
// always a bug, so it is now always caught.
function checkNoDuplicateGraphFns(errors) {
  const src = fs.readFileSync(path.join(__dirname, "..", "polymer-graph.js"), "utf8");
  const seen = {};
  const re = /function\s+([A-Za-z_$][\w$]*)\s*\(/g;
  let m;
  while ((m = re.exec(src)) !== null) seen[m[1]] = (seen[m[1]] || 0) + 1;
  Object.keys(seen).forEach(function (name) {
    if (seen[name] > 1) {
      errors.push("polymer-graph.js declares function " + name + "() " + seen[name] +
        " times. Declarations hoist, so the last one silently replaces the others.");
    }
  });
}

// --- Substructure matching --------------------------------------------------
// hasSubstructure answers "does this repeat unit contain this group". The
// library is searchable by it, so a regression here silently mis-files
// hundreds of polymers rather than throwing.
const SUBSTRUCTURE_CASES = [
  // [polymer, fragment, should it match]
  ["Poly(ethylene terephthalate)", "ester", true],
  ["Poly(ethylene terephthalate)", "benzene ring", true],
  ["Poly(ethylene terephthalate)", "amide", false],
  ["Nylon 6,6", "amide", true],
  ["Nylon 6,6", "ester", false],
  ["Polyethylene", "ester", false],
  ["Polyethylene", "ether", false],
  ["Polyethylene", "aliphatic alkene", false],
  ["Polyethylene", "difluoromethylene", false],
  ["Polystyrene", "benzene ring", true],
  ["Polystyrene", "ester", false],
  ["Polytetrafluoroethylene", "difluoromethylene", true],
  ["Poly(vinylidene fluoride)", "difluoromethylene", true],
  ["Polyacrylonitrile", "nitrile", true],
  ["Poly(dimethylsiloxane)", "siloxane", true],
  ["Poly(ether sulfone)", "sulfone", true],
  ["Poly(methyl methacrylate)", "ester", true],
  ["Polybutadiene (cis-1,4)", "aliphatic alkene", true],
  // A bare C=C matches the alternating bonds of a benzene ring, so these two
  // are what stops the unsaturation fragment from returning every aromatic.
  ["Polystyrene", "aliphatic alkene", false],
  ["Poly(ethylene terephthalate)", "aliphatic alkene", false],
  ["Polychloroprene", "aliphatic alkene", true],
  // Degree constraints: a hydroxyl is a C-O whose oxygen goes nowhere else,
  // an ether is the same two atoms where it does. Without the constraint
  // every polyester answers to hydroxyl.
  ["Poly(vinyl alcohol)", "hydroxyl", true],
  ["Poly(ethylene oxide)", "hydroxyl", false],
  ["Poly(methyl methacrylate)", "hydroxyl", false],
  ["Poly(acrylic acid)", "carboxylic acid", true],
  ["Poly(methyl methacrylate)", "carboxylic acid", false],
  ["Poly(vinyl alcohol)", "carboxylic acid", false],
  // Ring fragments match the OPEN unit. Closing a short unit manufactures a
  // ring: poly(ethylene oxide) closed is a three-membered C-C-O, which read
  // as an epoxide, and poly(p-phenylene sulfide) closed read as a thiophene.
  // Both are the polymer LEFT AFTER that ring opened, not a polymer
  // containing one.
  ["Poly(ethylene oxide)", "epoxide", false],
  ["Poly(propylene oxide)", "epoxide", false],
  ["Poly(glycidyl methacrylate)", "epoxide", true],
  ["Poly(p-phenylene sulfide)", "thiophene ring", false],
  ["Polythiophene", "thiophene ring", true],
  ["Poly(4-vinylpyridine)", "pyridine ring", true],
  ["Polystyrene", "pyridine ring", false],
  ["Poly(vinyl alcohol)", "ether", false],
  // These two only match on the CLOSED repeat unit. They are the regression
  // test for the bug that matching the open graph misses every main-chain
  // linkage that happens to sit where the bracket was drawn.
  ["Poly(ethylene oxide)", "ether", true],
  ["Polycarbonate (bisphenol A)", "carbonate", true],
];

// --- A salt drawing finds its parent-form entry ------------------------------
// The library stores polyelectrolytes as the acid or the bare cation. A query
// drawn as the sodium salt has to reduce to the same closed hash, and a
// zwitterion or a nitro group must come through parentForm unchanged.
function checkParentForm(entries, errors) {
  const { parentForm } = require("../polymer-graph.js");
  if (!parentForm) { errors.push("polymer-graph.js no longer exports parentForm"); return; }
  const byName = {};
  entries.forEach((e) => { if (e && e.name) byName[e.name] = e; });
  const pss = byName["Poly(sodium 4-styrenesulfonate)"];
  if (!pss || !pss.atoms.length) { errors.push("parentForm: PSS entry has no structure"); return; }
  // The salt form: the entry plus a sodium on one sulfonate oxygen, drawn both ways.
  const oxy = pss.bonds.filter((b) => b.order === 1).map((b) => [b.a, b.b])
    .flat().find((id) => pss.atoms.find((a) => a.id === id).el === "O");
  const ionic = { atoms: pss.atoms.map((a) => (a.id === oxy ? { ...a, charge: -1 } : a)).concat([{ id: "Na", el: "Na", charge: 1 }]), bonds: pss.bonds };
  const covalent = { atoms: pss.atoms.concat([{ id: "Na", el: "Na" }]), bonds: pss.bonds.concat([{ a: oxy, b: "Na", order: 1 }]) };
  const want = closedHash(pss.atoms, pss.bonds);
  [["ionic", ionic], ["covalent", covalent]].forEach(([how, q]) => {
    const p = parentForm(q.atoms, q.bonds);
    if (closedHash(p.atoms, p.bonds) !== want) errors.push("parentForm: " + how + " sodium salt of PSS no longer matches its entry");
  });
  ["Poly(sulfobetaine methacrylate)", "Poly(4-vinylpyridine N-oxide)", "Poly(vinylbenzyl trimethylammonium chloride)"].forEach((n) => {
    const e = byName[n];
    if (e && parentForm(e.atoms, e.bonds).changed) errors.push("parentForm: changed " + n + ", which is already in parent form");
  });
}

function checkSubstructures(entries, errors) {
  if (!hasSubstructure || !FRAGMENTS) {
    errors.push("polymer-graph.js no longer exports hasSubstructure/FRAGMENTS, " +
      "which the structural search depends on.");
    return;
  }
  const byName = {};
  entries.forEach((e) => { if (e && e.name) byName[e.name] = e; });
  SUBSTRUCTURE_CASES.forEach(([name, fragName, want]) => {
    const e = byName[name];
    const q = FRAGMENTS[fragName];
    if (!q) { errors.push('substructure: no fragment named "' + fragName + '"'); return; }
    if (!e || !e.atoms || !e.bonds) {
      errors.push('substructure: "' + name + '" has no structure to match against');
      return;
    }
    const got = hasSubstructure(e.atoms, e.bonds, q.atoms, q.bonds, q.openOnly);
    if (got !== want) {
      errors.push('substructure: "' + name + '" ' + (want ? "should" : "should NOT") +
        ' contain ' + fragName + ", but hasSubstructure returned " + got + ".");
    }
  });

  // Structural containment: a fragment built by adding atoms to another can
  // never match more polymers than the one it contains.
  const hits = {};
  Object.keys(FRAGMENTS).forEach((k) => {
    const q = FRAGMENTS[k];
    hits[k] = new Set(entries.filter((e) => e && e.atoms && e.bonds &&
      hasSubstructure(e.atoms, e.bonds, q.atoms, q.bonds, q.openOnly)).map((e) => e.name));
  });
  [["carbonate", "ester"], ["urethane", "ester"], ["urea", "amide"]].forEach(([inner, outer]) => {
    const stray = [...hits[inner]].filter((n) => !hits[outer].has(n));
    if (stray.length) {
      errors.push("substructure: every " + inner + " contains a " + outer +
        " skeleton, but " + stray.length + " matched the first and not the second (" +
        stray.slice(0, 3).join(", ") + ").");
    }
  });

  // An empty query must not match everything, which is the classic way a
  // matcher like this fails open.
  if (hasSubstructure([{ id: 1, el: "C" }], [], [], [])) {
    errors.push("substructure: an empty query matched, which would make every filter return the whole library.");
  }
}

function checkThermalProvenance(entry, where, errors) {
  if (!entry.tg && !entry.tm) return;
  if (THERMAL_NO_SOURCE_LEGACY.has(entry.name)) return;
  if (entry.tg && !entry.tgSource) {
    errors.push(where + ': has a "tg" but no "tgSource". A thermal value added now must cite ' +
      'a book with an edition and table/page, a DOI, or a datasheet.');
  }
  if (entry.tm && !entry.tmSource) {
    errors.push(where + ': has a "tm" but no "tmSource". A thermal value added now must cite ' +
      'a book with an edition and table/page, a DOI, or a datasheet.');
  }
}


// --- Tacticity capability, computed from the structure ----------------------
// PG.stereocentres() decides whether a repeat unit has a configurational
// stereocentre, which is what makes tacticity a question for that polymer at
// all. The search shows it on every card, so it has to be right.
const TACTICITY_KNOWN = {
  // Has a stereocentre in every repeat unit.
  "Polypropylene": true,
  "Polystyrene": true,
  "Poly(methyl methacrylate)": true,
  "Poly(vinyl chloride)": true,
  "Poly(vinyl alcohol)": true,
  "Poly(vinyl acetate)": true,
  "Polyacrylonitrile": true,
  "Poly(1-butene)": true,
  "Poly(4-methyl-1-pentene)": true,
  "Isotactic polypropylene": true,
  "Syndiotactic polypropylene": true,
  "Atactic polypropylene": true,
  // No stereocentre: the backbone atom carries two identical substituents, or
  // none at all.
  "Polyethylene": false,
  "Polytetrafluoroethylene": false,
  "Polyisobutylene": false,
  "Poly(vinylidene fluoride)": false,
  "Poly(vinylidene chloride)": false,
  "Polyoxymethylene": false,
  "Poly(dimethylsiloxane)": false,
  "Poly(ethylene oxide)": false,
  // Aromatic and amide backbones: "no", and specifically not "unknown".
  "Poly(ethylene terephthalate)": false,
  "Polycarbonate (bisphenol A)": false,
  "Poly(ether ether ketone)": false,
  "Nylon 6,6": false,
};

function checkTacticityRule(db, errors) {
  if (typeof stereocentres !== "function") {
    errors.push("polymer-graph.js no longer exports stereocentres(), which the search uses on every result card");
    return;
  }
  Object.keys(TACTICITY_KNOWN).forEach(function (name) {
    const e = db.find(function (x) { return x.name === name; });
    if (!e) {
      errors.push('tacticity check: "' + name + '" is no longer in the library, so the rule is being checked against less than it claims');
      return;
    }
    const r = (e.atoms && e.bonds) ? stereocentres(e.atoms, e.bonds) : null;
    if (!r) {
      errors.push('tacticity check: "' + name + '" can no longer be judged at all (no structure, or not a two-ended repeat unit)');
      return;
    }
    const state = r.centres.length ? "capable" : (r.unsure ? "unknown" : "no");
    const want = TACTICITY_KNOWN[name] ? "capable" : "no";
    if (state !== want) {
      errors.push('tacticity check: "' + name + '" computes as "' + state + '", expected "' + want + '"');
    }
  });

  // An entry that declares a tacticity had better have somewhere to put one.
  db.forEach(function (e) {
    if (!e.tacticity || !e.atoms || !e.bonds) return;
    const r = stereocentres(e.atoms, e.bonds);
    if (r && !r.centres.length && !r.unsure) {
      errors.push('"' + e.name + '" declares tacticity "' + e.tacticity +
        '" but its repeat unit has no stereocentre, so one of the two is wrong');
    }
  });
}

function checkEntry(entry, idx, errors) {
  const where = "entry #" + idx + (entry && entry.name ? " (" + entry.name + ")" : "");

  if (!entry || typeof entry !== "object") {
    errors.push(where + ": not an object");
    return;
  }
  if (typeof entry.name !== "string" || !entry.name.trim()) {
    errors.push(where + ": missing or empty \"name\"");
  }
  if (entry.aka !== undefined && !Array.isArray(entry.aka)) {
    errors.push(where + ": \"aka\" must be an array if present");
  }
  if (entry.tags !== undefined && !Array.isArray(entry.tags)) {
    errors.push(where + ": \"tags\" must be an array if present");
  }
  // Tacticity is the one property the repeat unit is structurally incapable of
  // carrying, so it is declared instead - and the search relies on it to
  // explain a graph collision rather than pretend one is not there. A
  // misspelled value would silently become a fourth distinct "tacticity" and
  // the collision check would wave it through.
  if (entry.tacticity !== undefined && TACTICITIES.indexOf(entry.tacticity) === -1) {
    errors.push(where + ": \"tacticity\" must be one of " + TACTICITIES.join(", ") + " (got " + JSON.stringify(entry.tacticity) + ")");
  }
  // Reaction conditions are the one field on this site that states how a real
  // procedure is run, and the only safeguard against it drifting into
  // plausible-sounding invention is that every entry names where it came from.
  // A condition without a citation is not allowed to exist.
  if (entry.conditions !== undefined) {
    const c = entry.conditions;
    if (!c || typeof c !== "object") {
      errors.push(where + ": \"conditions\" must be an object");
    } else {
      ["summary", "process", "detail", "source"].forEach(function (k) {
        if (typeof c[k] !== "string" || !c[k].trim()) {
          errors.push(where + ": conditions." + k + " must be a non-empty string");
        }
      });
      if (typeof c.source === "string" && !/§|\bp\.\s*\d|\bch\b|\bdoi\b|\d{4}/i.test(c.source)) {
        errors.push(where + ": conditions.source must point somewhere specific - a section, page, year or DOI - not just a book title");
      }
      if (typeof c.detail === "string" && c.detail.trim().length < 60) {
        errors.push(where + ": conditions.detail is too short to be a real procedure note");
      }
      if (typeof c.summary === "string" && c.summary.length > 60) {
        errors.push(where + ": conditions.summary is what sits over the arrow; keep it under 60 characters");
      }
    }
  }
  // A telechelic is a commercial grade, so the numbers here are the ones someone
  // weighs out. equivalentWeight is defined as grams per END GROUP (Mn / f), not
  // whatever the trade literature happens to quote - AHEW counts N-H hydrogens
  // and is half the amine equivalent weight, an epoxy EEW counts oxirane rings.
  // The quoted figure goes in "spec" verbatim so both are available and neither
  // is silently converted into the other.
  if (entry.telechelic !== undefined) {
    const t = entry.telechelic;
    const w = where + ": telechelic";
    if (!t || typeof t !== "object" || Array.isArray(t)) {
      errors.push(w + " must be an object");
    } else {
      if (END_GROUPS.indexOf(t.endGroup) === -1) {
        errors.push(w + ".endGroup must be one of " + END_GROUPS.join(", ") + " (got " + JSON.stringify(t.endGroup) + ")");
      }
      if (typeof t.functionality !== "number" || !(t.functionality > 1) || t.functionality > 10) {
        errors.push(w + ".functionality must be a number above 1 and at most 10 (got " + JSON.stringify(t.functionality) + ")");
      }
      if (typeof t.equivalentWeight !== "number" || !(t.equivalentWeight > 20)) {
        errors.push(w + ".equivalentWeight must be a number above 20, in grams per end group");
      }
      if (typeof t.spec !== "string" || !/\d/.test(t.spec)) {
        errors.push(w + ".spec must quote the figure the supplier actually publishes, with its number");
      }
      // A star has to name what it was grown on. Four arms off pentaerythritol
      // and four off two linked glycerols are different molecules with the same
      // arm count, and the core is what a reader needs to tell them apart - it
      // also sets the arm count in the first place.
      if (entry.arch === "star" && (typeof t.core !== "string" || !t.core.trim())) {
        errors.push(w + ".core must name the initiator the arms were grown on (pentaerythritol, hexaglycerol, ...) for a star");
      }
      if (t.core !== undefined && (typeof t.core !== "string" || !t.core.trim())) {
        errors.push(w + ".core must be a non-empty string when present");
      }
      if (entry.arch === "star" && typeof t.functionality === "number" && t.functionality < 3) {
        errors.push(w + ": a star needs 3 or more arms; " + t.functionality + " is a linear telechelic");
      }
      // Grade numbers are nominal - Huntsman calls D-400 "about 400" - so this
      // tolerance is deliberately loose. It is here to catch a typo or a decimal
      // slip, not to referee marketing rounding.
      if (typeof t.mn === "number" && typeof t.equivalentWeight === "number" && typeof t.functionality === "number") {
        const implied = t.functionality * t.equivalentWeight;
        if (Math.abs(t.mn - implied) / t.mn > 0.25) {
          errors.push(w + ".mn " + t.mn + " disagrees with functionality x equivalentWeight (" +
            Math.round(implied) + ") by more than 25% - one of the three is wrong");
        }
      }
      if (typeof t.source !== "string" || !/\d{4}|data sheet|datasheet|technical bulletin|\bdoi\b|§/i.test(t.source)) {
        errors.push(w + ".source must name a specific document - a technical bulletin, data sheet, year or DOI");
      }
      const implied = specImpliedEW(t.spec);
      if (implied != null && typeof t.equivalentWeight === "number") {
        const off = Math.abs(implied - t.equivalentWeight) / t.equivalentWeight;
        if (off > 0.03) {
          errors.push(w + ".equivalentWeight " + t.equivalentWeight + " does not follow from the quoted spec (" +
            t.spec + "), which implies " + Math.round(implied) + " g/eq - check which of the two was transcribed wrong");
        }
      }
    }
  }
  // queryTerms replaces the entry's name when searching Crossref, for grades
  // whose name is full of molar mass and supplier codes that no paper title
  // uses. Every one here was chosen by measuring it against the live API, so
  // the rule is only that it be usable: real phrases, and not a copy of the
  // name it exists to replace.
  if (entry.queryTerms !== undefined) {
    const qw = where + ": queryTerms";
    if (!Array.isArray(entry.queryTerms) || !entry.queryTerms.length) {
      errors.push(qw + " must be a non-empty array of search phrases");
    } else {
      entry.queryTerms.forEach(function (t) {
        if (typeof t !== "string" || t.trim().length < 4) errors.push(qw + ": each term must be a real phrase (got " + JSON.stringify(t) + ")");
        else if (t.trim().toLowerCase() === String(entry.name).trim().toLowerCase()) {
          errors.push(qw + ": one term is just the entry name, which is what queryTerms exists to replace");
        }
      });
    }
  }
  if (entry.noScheme !== undefined && (typeof entry.noScheme !== "string" || entry.noScheme.trim().length < 20)) {
    errors.push(where + ": \"noScheme\" must be a sentence explaining why the monomer cannot be derived, not a bare flag");
  }
  if (entry.form !== undefined && (typeof entry.form !== "string" || !entry.form.trim() || entry.form.length > 40)) {
    errors.push(where + ": \"form\" must be a short non-empty label (got " + JSON.stringify(entry.form) + ")");
  }
  VARIANT_FIELDS.forEach(function (f) {
    if (entry[f] !== undefined && (!Array.isArray(entry.atoms) || !entry.atoms.length)) {
      errors.push(where + ": declares \"" + f + "\" but has no structure; these fields exist only to disambiguate entries that share one");
    }
  });
  // The same alias twice in one entry is always a slip - it cannot make the
  // entry more findable, and it did hide in "PHEMA"/"pHEMA" for a long time
  // because the two differ only in case. Compared case-insensitively for that
  // reason. Two ENTRIES sharing an alias is a different matter and allowed:
  // PPO really does mean both poly(propylene oxide) and poly(phenylene oxide).
  if (Array.isArray(entry.aka)) {
    const seenAka = Object.create(null);
    entry.aka.forEach(function (a) {
      if (typeof a !== "string") { errors.push(where + ": alias entries must be strings"); return; }
      const k = a.trim().toLowerCase();
      if (seenAka[k]) errors.push(where + ": alias \"" + a + "\" duplicates \"" + seenAka[k] + "\" in the same entry");
      else seenAka[k] = a;
    });
  }
  // Copolymer entries have no single repeat unit: they carry a components list
  // of library homopolymer names instead of atoms/bonds. Validate the list and
  // skip the structure/class checks (referential integrity is checked in main).
  if (/grafting-through/.test(entry.cls) && /backbone grafted/i.test(entry.monomer)) {
    errors.push(where + ": filed as grafting-through but its monomer describes a finished backbone being grafted");
  }
  if (entry.type === "copolymer") {
    if (!Array.isArray(entry.components) || entry.components.length < 2) {
      errors.push(where + ": copolymer must list 2 or more \"components\"");
    }
    return;
  }
  checkThermalProvenance(entry, where, errors);
  if (entry.cls !== undefined && !VALID_CLASSES.has(entry.cls)) {
    errors.push(where + ": unrecognized \"cls\" value \"" + entry.cls + "\"");
  }
  if (!entry.cls) errors.push(where + ": no \"cls\" - it would appear under no category and on no family page");
  if (POLYESTER_OR_AMIDE.test(entry.cls)) {
    const words = [entry.name, entry.monomer, entry.noScheme].concat(entry.aka || []).join(" ");
    MISFILED.forEach(function (m) {
      const hit = words.match(m[0]);
      if (hit) errors.push(where + ": filed as \"" + entry.cls + "\" but \"" + hit[0] + "\" says otherwise - use cls \"" + m[1] + "\"");
    });
    const links = entry.atoms && entry.atoms.length ? backboneLinkages(entry.atoms, entry.bonds) || [] : null;
    if (links && entry.cls === "Step-growth (polyester)" && !PHOSPHATE_POLYESTERS.has(entry.name) &&
        links.indexOf("ester") === -1 && links.indexOf("carbonate") === -1) {
      errors.push(where + ": filed as a polyester but its backbone has no ester or carbonate (" + (links.join(", ") || "no linkage found") + ")");
    }
    if (links && links.indexOf("amide") === -1 && (links.indexOf("urethane") !== -1 || links.indexOf("urea") !== -1)) {
      errors.push(where + ": its backbone is a urethane or urea - use cls \"Step-growth (polyurethane)\"");
    }
  }
  const names = [entry.name, entry.monomer].concat(entry.aka || []).join(" ");
  MISFILED_ELSEWHERE.forEach(function (m) {
    const hit = m[0].test(entry.cls) && names.match(m[1]);
    if (hit) errors.push(where + ": filed as \"" + entry.cls + "\" but \"" + hit[0] + "\" says otherwise - use " + m[2]);
  });
  if (/-b-/.test(entry.name) && !/block/i.test(entry.cls)) {
    errors.push(where + ": the name says block copolymer but the class is \"" + entry.cls + "\"");
  }
  if (entry.arch === "bottlebrush" && !/^Bottlebrush/.test(entry.cls) && !BRUSH_BY_BACKBONE.has(entry.name)) {
    errors.push(where + ": a bottlebrush filed as \"" + entry.cls + "\" - use a \"Bottlebrush\" class");
  }
  if (entry.atoms && entry.atoms.length) {
    const drawn = (backboneLinkages(entry.atoms, entry.bonds) || []).join(", ");
    if (/^Addition \((vinyl|acrylate|methacrylate)\)$/.test(entry.cls) && drawn !== "all-carbon") {
      errors.push(where + ": filed as \"" + entry.cls + "\" but its backbone is " + drawn + ", not saturated carbon");
    }
    if (/\(polyamide\)$/.test(entry.cls) && drawn.indexOf("amide") === -1) {
      errors.push(where + ": filed as a polyamide but its backbone has no amide (" + drawn + ")");
    }
  }
  if (!Array.isArray(entry.atoms) || !Array.isArray(entry.bonds)) {
    errors.push(where + ": \"atoms\" and \"bonds\" must both be arrays");
    return;
  }

  if (entry.needsStructure) {
    if (entry.atoms.length || entry.bonds.length) {
      errors.push(where + ": flagged needsStructure but already has atoms/bonds - remove the flag or clear the structure");
    }
    return; // metadata-only placeholder, nothing more to validate
  }

  if (entry.atoms.length === 0) {
    errors.push(where + ": no atoms (add a structure, or mark needsStructure: true)");
    return;
  }

  const ids = new Set();
  const starIds = [];
  entry.atoms.forEach(function (a, i) {
    const awhere = where + ", atom #" + i;
    if (a.id === undefined || a.id === null) errors.push(awhere + ": missing id");
    if (!a.el || typeof a.el !== "string") errors.push(awhere + ": missing element");
    if (ids.has(a.id)) errors.push(awhere + ": duplicate atom id \"" + a.id + "\"");
    ids.add(a.id);
    if (a.el === "*") starIds.push(a.id);
    if ((a.id === "S0" || a.id === "S1") && a.el !== "*") {
      errors.push(awhere + ": " + a.id + " must have el \"*\"");
    }
  });

  // Every structure has exactly one main chain, drawn open at S0 and S1. That
  // stays true for a bottlebrush: the pendant chain is not a second open chain,
  // it hangs off the backbone and is drawn attached, with its own bracket
  // around only the part that repeats.
  const s0 = entry.atoms.filter(function (a) { return a.id === "S0"; }).length;
  const s1 = entry.atoms.filter(function (a) { return a.id === "S1"; }).length;
  const otherStar = starIds.filter(function (id) { return id !== "S0" && id !== "S1"; }).length;
  if (s0 !== 1 || s1 !== 1) {
    errors.push(where + ": must have exactly one S0 and one S1 open-chain-end pseudo-atom (found S0x" + s0 + ", S1x" + s1 + ")");
  }
  if (otherStar > 0) {
    errors.push(where + ": found " + otherStar + " extra \"*\" atom(s) outside S0/S1");
  }

  // A bottlebrush side chain is a polymer in its own right, so the drawing needs
  // a second bracket with its own subscript (backbone m, pendant chain n).
  // Rather than a second pair of open ends, a side-chain repeat names the atoms
  // inside its bracket and the two bonds that bracket cuts. Each cut must be a
  // real bond with exactly one end inside the unit, otherwise the bracket would
  // be drawn across something that is not a chain.
  if (entry.repeats !== undefined) {
    if (!Array.isArray(entry.repeats) || entry.repeats.length < 2) {
      errors.push(where + ": \"repeats\" must be an array of 2 or more declared repeat units (omit it for a single repeat)");
    } else {
      const labels = new Set();
      const claimed = new Set();
      let backbones = 0;
      entry.repeats.forEach(function (r, ri) {
        const rw = where + ", repeats[" + ri + "]";
        if (!r || typeof r !== "object") { errors.push(rw + ": not an object"); return; }

        if (typeof r.label !== "string" || !r.label.trim()) errors.push(rw + ": \"label\" is the subscript drawn on the bracket, e.g. \"m\" or \"n\"");
        else if (labels.has(r.label)) errors.push(rw + ": duplicate label \"" + r.label + "\" - each repeat needs its own subscript");
        else labels.add(r.label);

        if (r.role === "backbone") {
          backbones++;
          if (!Array.isArray(r.ends) || r.ends[0] !== "S0" || r.ends[1] !== "S1") {
            errors.push(rw + ": the backbone repeat must declare ends [\"S0\", \"S1\"], so a reader that ignores \"repeats\" still finds the main chain");
          }
          if (r.unit !== undefined || r.cuts !== undefined) errors.push(rw + ": the backbone is bounded by S0/S1, not by \"unit\"/\"cuts\"");
          return;
        }
        if (r.role !== "sidechain") { errors.push(rw + ": \"role\" must be \"backbone\" or \"sidechain\""); return; }

        if (!Array.isArray(r.unit) || r.unit.length === 0) {
          errors.push(rw + ": \"unit\" must list the atom ids inside this bracket");
          return;
        }
        const inUnit = new Set(r.unit);
        r.unit.forEach(function (u) {
          if (!ids.has(u)) errors.push(rw + ": unit atom \"" + u + "\" is not an atom in this entry");
          if (claimed.has(u)) errors.push(rw + ": atom \"" + u + "\" is inside more than one repeat bracket");
          claimed.add(u);
          if (u === "S0" || u === "S1") errors.push(rw + ": the main-chain ends cannot sit inside a side-chain bracket");
        });
        if (!Array.isArray(r.cuts) || r.cuts.length !== 2) {
          errors.push(rw + ": \"cuts\" must name the two bonds the bracket crosses");
          return;
        }
        r.cuts.forEach(function (c, ci) {
          const cw = rw + ", cuts[" + ci + "]";
          if (!Array.isArray(c) || c.length !== 2) { errors.push(cw + ": must be a pair of atom ids"); return; }
          const real = entry.bonds.some(function (b) {
            return (b.a === c[0] && b.b === c[1]) || (b.a === c[1] && b.b === c[0]);
          });
          if (!real) errors.push(cw + ": no bond between \"" + c[0] + "\" and \"" + c[1] + "\"");
          else if (inUnit.has(c[0]) === inUnit.has(c[1])) {
            errors.push(cw + ": a bracket cut must have exactly one end inside the unit (both ends are " + (inUnit.has(c[0]) ? "inside" : "outside") + ")");
          }
        });
      });
      if (backbones !== 1) errors.push(where + ": exactly one repeat must have role \"backbone\" (found " + backbones + ")");
    }
  }

  // A star has no open chain ends, so it cannot be written as atoms/bonds at
  // all: this file requires exactly one S0 and one S1. That is not a gap to
  // route around - a 4-arm PEG genuinely is a finite molecule, not a repeat
  // unit. "depiction" is the whole molecule, drawn for display only, with a
  // bracket per arm so the arms can be shown at their real (unwritable) length.
  // The searchable atoms/bonds stay whatever repeat unit the entry matches on.
  if (entry.depiction !== undefined) {
    const d = entry.depiction, dw = where + ": depiction";
    if (!d || typeof d !== "object" || !Array.isArray(d.atoms) || !Array.isArray(d.bonds)) {
      errors.push(dw + " must be an object with atoms and bonds arrays");
    } else {
      const dids = new Set();
      d.atoms.forEach(function (a, ai) {
        if (!a || a.id === undefined) { errors.push(dw + ", atom #" + ai + ": missing id"); return; }
        if (dids.has(a.id)) errors.push(dw + ": duplicate atom id \"" + a.id + "\"");
        dids.add(a.id);
        if (a.el === "*") errors.push(dw + ": a depiction is a complete molecule and must not carry \"*\" chain ends");
      });
      const dval = {};
      d.atoms.forEach(function (a) { dval[a.id] = 0; });
      d.bonds.forEach(function (b, bi) {
        if (!dids.has(b.a) || !dids.has(b.b)) { errors.push(dw + ", bond #" + bi + ": unknown atom id"); return; }
        if (![1, 2, 3].includes(b.order)) errors.push(dw + ", bond #" + bi + ": bond order must be 1, 2 or 3");
        dval[b.a] += b.order; dval[b.b] += b.order;
      });
      d.atoms.forEach(function (a) {
        const max = MAX_VALENCE[a.el];
        if (max !== undefined && dval[a.id] > max + Math.abs(a.charge || 0)) {
          errors.push(dw + ": atom \"" + a.id + "\" (" + a.el + ") has bond-order sum " + dval[a.id] + ", exceeds max valence " + max);
        }
      });
      // One bracket per arm, each cutting the chain in exactly two places, so
      // the drawing says "n of these" rather than implying a fixed short arm.
      if (!Array.isArray(d.repeats) || !d.repeats.length) {
        errors.push(dw + ": must declare at least one bracketed repeat, or the arms are drawn as a fixed handful of units");
      } else {
        const dclaimed = new Set();
        d.repeats.forEach(function (r, ri) {
          const rw = dw + ", repeats[" + ri + "]";
          if (!r || !Array.isArray(r.unit) || !r.unit.length) { errors.push(rw + ": \"unit\" must list the atom ids inside the bracket"); return; }
          if (typeof r.label !== "string" || !r.label.trim()) errors.push(rw + ": \"label\" is the subscript drawn on the bracket");
          const inUnit = new Set(r.unit);
          r.unit.forEach(function (u) {
            if (!dids.has(u)) errors.push(rw + ": unit atom \"" + u + "\" is not in the depiction");
            if (dclaimed.has(u)) errors.push(rw + ": atom \"" + u + "\" is inside more than one bracket");
            dclaimed.add(u);
          });
          if (!Array.isArray(r.cuts) || r.cuts.length !== 2) { errors.push(rw + ": \"cuts\" must name the two bonds the bracket crosses"); return; }
          r.cuts.forEach(function (c, ci) {
            const cw = rw + ", cuts[" + ci + "]";
            if (!Array.isArray(c) || c.length !== 2) { errors.push(cw + ": must be a pair of atom ids"); return; }
            const real = d.bonds.some(function (b) {
              return (b.a === c[0] && b.b === c[1]) || (b.a === c[1] && b.b === c[0]);
            });
            if (!real) errors.push(cw + ": no bond between \"" + c[0] + "\" and \"" + c[1] + "\"");
            else if (inUnit.has(c[0]) === inUnit.has(c[1])) errors.push(cw + ": a bracket cut must have exactly one end inside the unit");
          });
        });
      }
      // On a STAR the arm count is the point of the drawing, so one bracket per
      // arm or the picture contradicts the specification. A linear telechelic is
      // one chain with a cap at each end and therefore exactly one bracket,
      // however many end groups it has - so the rule is scoped to stars.
      if (entry.arch === "star" && entry.telechelic &&
          typeof entry.telechelic.functionality === "number" &&
          Array.isArray(d.repeats) && d.repeats.length !== entry.telechelic.functionality) {
        errors.push(dw + ": has " + d.repeats.length + " bracketed arm(s) but the entry declares " +
          entry.telechelic.functionality + " arms - the drawing would contradict the specification");
      }
      if (entry.arch !== "star" && Array.isArray(d.repeats) && d.repeats.length !== 1) {
        errors.push(dw + ": a linear telechelic is one chain and takes exactly one bracket (got " + d.repeats.length + ")");
      }
      // chainEnds names the two ends of the chain so the drawing can be laid out
      // as a zigzag along them. It has to be stated rather than inferred: the
      // longest path through JEFFAMINE D-230 is a tie between amine-to-amine and
      // methyl-to-methyl, and guessing it wrong lays the methyls along the
      // backbone and hangs the amines off the side.
      if (d.chainEnds !== undefined) {
        const degree = {};
        d.bonds.forEach(function (b) { degree[b.a] = (degree[b.a] || 0) + 1; degree[b.b] = (degree[b.b] || 0) + 1; });
        if (!Array.isArray(d.chainEnds) || d.chainEnds.length !== 2 || d.chainEnds[0] === d.chainEnds[1]) {
          errors.push(dw + ".chainEnds must name two different atoms");
        } else {
          d.chainEnds.forEach(function (id) {
            const a = d.atoms.filter(function (x) { return x.id === id; })[0];
            if (!a) errors.push(dw + ".chainEnds names atom " + id + ", which is not in the depiction");
            else if (degree[id] !== 1) {
              errors.push(dw + ".chainEnds atom " + id + " has " + degree[id] +
                " bonds - a chain end has exactly one, or it is not an end");
            }
          });
        }
      }
    }
  }

  const valence = {};
  entry.atoms.forEach(function (a) { valence[a.id] = 0; });
  const endpointBondCount = { S0: 0, S1: 0 };
  entry.bonds.forEach(function (b, i) {
    const bwhere = where + ", bond #" + i;
    if (!ids.has(b.a) || !ids.has(b.b)) {
      errors.push(bwhere + ": references an atom id not in this entry's atoms (" + b.a + " - " + b.b + ")");
      return;
    }
    if (b.a === b.b) errors.push(bwhere + ": self-bond on atom \"" + b.a + "\"");
    if (![1, 2, 3].includes(b.order)) errors.push(bwhere + ": bond order must be 1, 2, or 3 (got " + b.order + ")");
    // Double-bond geometry participates in the identity hash, so a typo here
    // silently forks a polymer into a second one that matches nothing. It is
    // also meaningless anywhere but on a non-ring double bond.
    if (b.stereo !== undefined) {
      if (b.stereo !== "cis" && b.stereo !== "trans") {
        errors.push(bwhere + ": stereo must be \"cis\" or \"trans\" (got " + JSON.stringify(b.stereo) + ")");
      } else if (b.order !== 2) {
        errors.push(bwhere + ": stereo is set on an order-" + b.order + " bond; only double bonds have geometry");
      } else if (inSameRing(entry.atoms, entry.bonds, b)) {
        errors.push(bwhere + ": stereo is set on a ring double bond, whose geometry is fixed by the ring");
      }
    }
    valence[b.a] = (valence[b.a] || 0) + (b.order || 0);
    valence[b.b] = (valence[b.b] || 0) + (b.order || 0);
    if (b.a === "S0" || b.a === "S1") endpointBondCount[b.a]++;
    if (b.b === "S0" || b.b === "S1") endpointBondCount[b.b]++;
  });
  if (endpointBondCount.S0 !== 1) errors.push(where + ": S0 must connect via exactly one bond (found " + endpointBondCount.S0 + ")");
  if (endpointBondCount.S1 !== 1) errors.push(where + ": S1 must connect via exactly one bond (found " + endpointBondCount.S1 + ")");

  entry.atoms.forEach(function (a) {
    if (a.el === "*") return;
    const max = MAX_VALENCE[a.el];
    if (max === undefined) return; // unrecognized/exotic element - not our call to referee
    const slack = Math.abs(a.charge || 0);
    if ((valence[a.id] || 0) > max + slack) {
      errors.push(where + ": atom \"" + a.id + "\" (" + a.el + ") has bond-order sum " + valence[a.id] + ", exceeds max valence " + max + (slack ? " + charge slack " + slack : ""));
    }
  });
}

// A hole in the array - an elision from a stray comma - is invisible to every
// other check in this file, because Array.prototype.forEach SKIPS elisions
// rather than visiting them as undefined. One got in behind an emit script
// that wrote a section header and then an empty list of entries, leaving a
// lone comma; the file parsed, `db.length` counted 926, the per-entry loop
// visited 925 and reported no issues, and the library quietly had a gap in it.
// Checked with an index loop, which does see them.
function checkNoHoles(db, errors) {
  for (let i = 0; i < db.length; i++) {
    if (db[i] === undefined || db[i] === null) {
      errors.push("entry #" + i + ": empty array slot - a stray comma has left a hole in POLYMER_DB. " +
        "forEach skips these, so nothing else in this check would see it.");
    }
  }
}

// One entry's NAME must not be another entry's alias.
//
// Deliberately narrow. Abbreviations genuinely collide in the literature - PEA
// is both poly(ethyl acrylate) and poly(ethylene adipate), PPO is both a
// propylene oxide polymer and a phenylene oxide one - and flagging every shared
// alias would be flagging real chemistry. But when one entry's full NAME turns
// up as another's alias, one material has almost always been entered twice.
//
// It found three: Pebax under both "Polyether block amide" and "Poly(ether
// block amide)", where only one carried the CAS and the real monomers; SIS
// under both its block name and "Styrene-isoprene-styrene", where its SBS
// sibling exists exactly once; and "lignosulfonate" listed as an alias of
// lignin while also being its own entry, which it should be - it is a
// sulfonated derivative with different solubility and different uses.
function checkNameNotAlias(db, errors) {
  const aliasOwners = new Map();
  db.forEach(function (p) {
    if (!p || !Array.isArray(p.aka)) return;
    p.aka.forEach(function (a) {
      const k = String(a).toLowerCase().trim();
      if (!k) return;
      if (!aliasOwners.has(k)) aliasOwners.set(k, []);
      aliasOwners.get(k).push(p.name);
    });
  });
  db.forEach(function (p, idx) {
    if (!p || !p.name) return;
    const owners = (aliasOwners.get(p.name.toLowerCase().trim()) || [])
      .filter(function (n) { return n !== p.name; });
    if (owners.length) {
      errors.push("entry #" + idx + " (" + p.name + "): its name is also listed as an alias of " +
        owners.join(", ") + " - either they are the same material entered twice, or the alias names the wrong polymer.");
    }
  });
}

// A CAS registry number ends in a check digit, so a transcription slip is
// arithmetically detectable. Two were wrong here and neither looked it:
// poly(trimethylene terephthalate) carried 25009-14-3 and poly(dioxanone)
// 25656-01-1.
//
// Worth saying what this check does NOT do: repairing the check digit is not
// the fix. Both of those "repair" to valid numbers - 25009-14-7 and
// 25656-01-3 - which are valid registry numbers for something else entirely.
// The real numbers turned out to be 26590-75-0 and 31621-87-1, nowhere near.
// A failure here means look the substance up, not adjust the last digit.
function checkCasChecksum(db, errors) {
  db.forEach(function (p, idx) {
    if (!p || typeof p.cas !== "string") return;
    const m = p.cas.match(/^(\d{2,7})-(\d{2})-(\d)$/);
    if (!m) {
      errors.push("entry #" + idx + " (" + p.name + "): \"" + p.cas + "\" is not shaped like a CAS registry number");
      return;
    }
    const digits = (m[1] + m[2]).split("").reverse();
    let sum = 0;
    digits.forEach(function (d, i) { sum += (i + 1) * parseInt(d, 10); });
    if (sum % 10 !== parseInt(m[3], 10)) {
      errors.push("entry #" + idx + " (" + p.name + "): CAS \"" + p.cas + "\" fails its own check digit. " +
        "Look the substance up rather than correcting the last digit - the corrected number will be valid and will belong to something else.");
    }
  });
}

function main() {
  let db;
  try {
    db = loadDb();
  } catch (e) {
    console.error("Failed to load polymer-data.js:", e.message);
    process.exit(1);
  }
  if (!Array.isArray(db)) {
    console.error("polymer-data.js did not export an array via window.POLYMER_DB");
    process.exit(1);
  }

  const errors = [];
  checkNoHoles(db, errors);
  checkNameNotAlias(db, errors);
  checkCasChecksum(db, errors);
  checkTacticityRule(db, errors);
  const namesSeen = new Map();
  const casSeen = new Map();
  const hashSeen = new Map();
  const chashSeen = new Map();

  db.forEach(function (entry, idx) {
    checkEntry(entry, idx, errors);

    if (entry && typeof entry.name === "string" && entry.name.trim()) {
      const key = entry.name.trim().toLowerCase();
      if (namesSeen.has(key)) {
        errors.push("entry #" + idx + " (" + entry.name + "): duplicate name, already used by entry #" + namesSeen.get(key));
      } else {
        namesSeen.set(key, idx);
      }
    }

    if (entry && entry.cas && typeof entry.cas === "string") {
      const key = entry.cas.trim().toLowerCase();
      if (key && key !== "n/a" && key !== "not assigned") {
        if (KNOWN_MONOMER_CAS[key]) {
          errors.push("entry #" + idx + " (" + entry.name + "): \"cas\" " + entry.cas +
            " is the CAS number of " + KNOWN_MONOMER_CAS[key] + ", the monomer - " +
            "this field must hold the POLYMER registry number (set it to null if none can be substantiated)");
        } else if (casLooksLikeMonomer(key)) {
          errors.push("entry #" + idx + " (" + entry.name + "): \"cas\" " + entry.cas +
            " is outside the ranges CAS uses for polymers (9000-9099, or 24000-00-0 and up), " +
            "so it looks like a monomer number - verify it names the polymer, not the monomer");
        }
        if (casSeen.has(key)) {
          errors.push("entry #" + idx + " (" + entry.name + "): duplicate CAS \"" + entry.cas + "\", already used by entry #" + casSeen.get(key));
        } else {
          casSeen.set(key, idx);
        }
      }
    }

    if (entry && !entry.needsStructure && Array.isArray(entry.atoms) && entry.atoms.length && Array.isArray(entry.bonds)) {
      // Two entries may legitimately share a graph when they say, in the data,
      // what the graph cannot show. Tacticity is the case that exists: a
      // repeat unit is one unit, and tacticity is a relationship between
      // successive units, so the four polypropylenes are one drawing. That is
      // allowed exactly once per declared value - two entries with the same
      // graph AND the same (or no) tacticity are still a duplicate.
      const tact = variantKey(entry);
      const h = wlHash(entry.atoms, entry.bonds) + "|" + tact;
      if (hashSeen.has(h)) {
        errors.push("entry #" + idx + " (" + entry.name + "): structure is identical (WL-hash match) to entry #" + hashSeen.get(h) + " - same repeat unit listed twice" + (tact === "-|-" ? "" : " with the same declared variant (" + tact + ")"));
      } else {
        hashSeen.set(h, idx);
      }
      // The framing-invariant key must also be unique: a collision here means
      // two entries are the same polymer cut at different points, which the
      // open hash above cannot see.
      const chRaw = closedHash(entry.atoms, entry.bonds);
      const ch = chRaw == null ? null : chRaw + "|" + tact;
      if (chRaw == null) {
        errors.push("entry #" + idx + " (" + entry.name + "): repeat unit could not be closed (closedHash returned null) - malformed chain ends");
      } else if (chashSeen.has(ch)) {
        errors.push("entry #" + idx + " (" + entry.name + "): same polymer as entry #" + chashSeen.get(ch) + " cut at a different point (closed-graph hash match)");
      } else {
        chashSeen.set(ch, idx);
      }
    }
  });

  // Monomer recovery is shown on the site as a reaction scheme, so it must not
  // quietly stop working. deriveMonomer verifies each result by round trip and
  // returns null rather than guessing, which means a regression shows up as a
  // silent DROP in coverage, not as an error. Hence a floor.
  //
  // The floor is deliberately below the current count: entries legitimately
  // come and go, and the point is to catch a transform breaking, not to freeze
  // the number. Raise it if coverage climbs a lot.
  const MONOMER_FLOOR = 200;
  let monomersDerived = 0;
  db.forEach(function (entry) {
    if (!entry || entry.type === "copolymer") return;
    if (!Array.isArray(entry.atoms) || !entry.atoms.length) return;
    if (entry.noScheme) return;
    if (deriveMonomer(entry.atoms, entry.bonds, entry.cls)) monomersDerived++;
  });
  if (monomersDerived < MONOMER_FLOOR) {
    errors.push("monomer recovery fell to " + monomersDerived + " entries (floor " + MONOMER_FLOOR +
      "); a reverse transform in polymer-graph.js is probably broken, since deriveMonomer fails silently by design");
  }

  // Referential integrity: every copolymer component must name a real entry.
  db.forEach(function (entry, idx) {
    if (entry && entry.type === "copolymer" && Array.isArray(entry.components)) {
      entry.components.forEach(function (c) {
        if (!namesSeen.has(String(c).trim().toLowerCase())) {
          errors.push("entry #" + idx + " (" + entry.name + "): component \"" + c + "\" is not a library polymer name");
        }
      });
    }
  });

  // Tag consistency. The Explore filter narrows (every selected tag must
  // apply), so a tag applied to only some of the entries that qualify reads as
  // "the library only has these two" rather than "the tagging is incomplete".
  // "methacrylate" was on 2 of 11 methacrylates before this check existed.
  // "methacrylate" means "this polymer IS a methacrylate", so it is a rule about
  // homopolymers only. A block copolymer whose NAME contains "methacrylate"
  // (Polystyrene-b-poly(methyl methacrylate)) has a methacrylate block, which is
  // a different claim, and forcing the tag on it would silently redefine it.
  const TAG_RULES = [
    { tag: "methacrylate", homopolymerOnly: true, when: function (e) { return /methacrylate/i.test(e.name || ""); } },
    { tag: "block", when: function (e) { return e.arch === "block"; } },
    { tag: "bottlebrush", when: function (e) { return e.arch === "bottlebrush"; } },
    { tag: "star", when: function (e) { return e.arch === "star"; } }
  ];
  db.forEach(function (entry, idx) {
    if (!entry || !entry.name) return;
    const tags = entry.tags || [];
    TAG_RULES.forEach(function (rule) {
      if (rule.homopolymerOnly && entry.type === "copolymer") return;
      const qualifies = rule.when(entry);
      if (qualifies && tags.indexOf(rule.tag) === -1) {
        errors.push("entry #" + idx + " (" + entry.name + "): qualifies for the \"" + rule.tag + "\" tag but does not carry it");
      }
      if (!qualifies && tags.indexOf(rule.tag) !== -1) {
        errors.push("entry #" + idx + " (" + entry.name + "): carries the \"" + rule.tag + "\" tag but does not qualify");
      }
    });

    // A bottlebrush drawn without declaring its side chain would render one
    // bracket around the backbone and show the pendant chain as a single fixed
    // group - claiming a lone oxyethylene where a whole PEG chain belongs. If
    // it is drawn at all, it has to say where the side-chain bracket goes.
    if (entry.arch === "bottlebrush" && entry.atoms && entry.atoms.length) {
      const side = (entry.repeats || []).filter(function (r) { return r && r.role === "sidechain"; });
      if (!side.length) {
        errors.push("entry #" + idx + " (" + entry.name + "): a drawn bottlebrush must declare its side chain in \"repeats\", or the pendant chain is drawn as a single group");
      }
    }

    // Every drawn entry must either derive its monomer or say why it cannot.
    //
    // A card with a structure and no reaction used to render nothing at all in
    // that panel, which reads as "nothing is known about how this is made"
    // when the truth is "this particular derivation does not apply, and here
    // is why". 246 of the 701 drawn entries were silent that way. They are not
    // now, and this is what stops the next batch from putting them back:
    // adding a structure whose class has no rule is fine, but it has to come
    // with the sentence that explains it.
    if (entry.atoms && entry.atoms.length && entry.bonds && !entry.noScheme) {
      var derived = null;
      try { derived = deriveMonomer(entry.atoms, entry.bonds, entry.cls); } catch (e) { derived = null; }
      if (!derived) {
        errors.push("entry #" + idx + " (" + entry.name + "): has a structure but derives no monomer and carries no \"noScheme\" - " +
          "the reaction panel would render nothing at all. Either the class is wrong, or it needs a sentence saying why the monomer cannot be recovered.");
      }
    }
  });

  // Whole-library checks, after the per-entry pass.
  checkNoDuplicateGraphFns(errors);
  checkSubstructures(db, errors);
  checkParentForm(db, errors);

  if (errors.length) {
    console.error("polymer-data.js failed integrity check (" + errors.length + " issue" + (errors.length === 1 ? "" : "s") + "):\n");
    errors.forEach(function (e) { console.error("  - " + e); });
    process.exit(1);
  }

  console.log("polymer-data.js OK - " + db.length + " entries, no integrity issues found.");
}

main();
