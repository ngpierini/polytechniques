// Build monomer-data.js from polymer-data.js.
//
// The monomer library is DERIVED, never typed. Every structure in it came out
// of a polymer repeat unit through polymer-graph.js deriveMonomer, which only
// returns a monomer it could put back together into the polymer it came from.
// So a monomer entry cannot disagree with the polymer that produced it: there
// is one source of truth and this file is a projection of it. The one typed
// exception is PRECURSORS below, for polymers no repeat unit can be reversed to.
//
// The names come from the library too. Each polymer already records what it is
// made from in its `monomer` field - "ethylene glycol + terephthalic acid" -
// and those are the names used. Nothing here is invented; where no name can be
// matched with confidence the monomer is emitted unnamed rather than guessed at.
//
// Matching a name to a part is the one real problem. A condensation returns two
// molecules in whatever order the graph traversal found them, and the prose
// lists them in whatever order someone wrote them. Assigning by position gets
// it wrong often enough to matter: poly(ethylene 2,5-furandicarboxylate) had
// one structure answering to both "ethylene glycol" and "2,5-furandicarboxylic
// acid", and MDI-butanediol did the same. So both sides are classified by
// functional group and matched on that.
//
//   node scripts/build-monomer-library.js           write monomer-data.js
//   node scripts/build-monomer-library.js --check   fail if it is out of date

"use strict";

const fs = require("fs");
const path = require("path");
const ROOT = path.join(__dirname, "..");
const OUT = path.join(ROOT, "monomer-data.js");
const PG = require(path.join(ROOT, "polymer-graph.js"));

const MASS = { C: 12.011, H: 1.008, O: 15.999, N: 14.007, S: 32.06, Si: 28.085,
               F: 18.998, Cl: 35.45, Br: 79.904, I: 126.904, P: 30.974, B: 10.81, Sn: 118.71 };
// Normal valence, used for implicit hydrogens. Sulfur is 2 here, not its
// maximum of 6: a thioether carries no hydrogens it has not earned, and using
// the maximum handed four of them to every -S- in the set.
const NORMAL = { C: 4, N: 3, O: 2, S: 2, Si: 4, P: 5, F: 1, Cl: 1, Br: 1, I: 1, B: 3, Sn: 4 };

function loadDb() {
  const code = fs.readFileSync(path.join(ROOT, "polymer-data.js"), "utf8");
  return new Function("window", code + "\nreturn window.POLYMER_DB;")({});
}

function formulaOf(atoms, bonds) {
  const used = new Map();
  atoms.forEach(a => used.set(a.id, 0));
  bonds.forEach(b => {
    used.set(b.a, (used.get(b.a) || 0) + b.order);
    used.set(b.b, (used.get(b.b) || 0) + b.order);
  });
  const counts = {};
  let h = 0;
  atoms.forEach(a => {
    if (a.el === "*") return;
    counts[a.el] = (counts[a.el] || 0) + 1;
    const n = NORMAL[a.el];
    if (n !== undefined) h += Math.max(0, n + (a.charge || 0) - used.get(a.id));
  });
  if (h) counts.H = h;
  let mass = 0;
  Object.keys(counts).forEach(k => { mass += (MASS[k] || 0) * counts[k]; });
  const order = ["C", "H", "B", "Br", "Cl", "F", "I", "N", "O", "P", "S", "Si", "Sn"];
  const rest = Object.keys(counts).filter(k => order.indexOf(k) === -1).sort();
  const seq = order.filter(k => counts[k]).concat(rest);
  return {
    formula: seq.map(k => k + (counts[k] > 1 ? counts[k] : "")).join(""),
    mass: Math.round(mass * 100) / 100
  };
}

// --- functional-group classification -------------------------------------
// Deliberately coarse. It exists to tell a diol from a diacid from a
// diisocyanate so a name can be attached to the right half of a pair, not to
// be a naming system in its own right.
function classify(atoms, bonds) {
  const by = {}, adj = {};
  atoms.forEach(a => { by[a.id] = a.el; adj[a.id] = []; });
  bonds.forEach(b => { if (adj[b.a] && adj[b.b]) { adj[b.a].push(b); adj[b.b].push(b); } });
  const other = (b, id) => (b.a === id ? b.b : b.a);
  let acid = 0, isocyanate = 0, amine = 0, alcohol = 0, alkene = 0, alkyne = 0, epoxide = 0, thiol = 0;
  atoms.forEach(a => {
    const nb = adj[a.id] || [];
    if (a.el === "C") {
      const dblO = nb.filter(b => b.order === 2 && by[other(b, a.id)] === "O");
      const dblN = nb.filter(b => b.order === 2 && by[other(b, a.id)] === "N");
      if (dblO.length && dblN.length) isocyanate++;
      else if (dblO.length) {
        // -OH on the same carbon makes it a carboxylic acid
        const oh = nb.filter(b => b.order === 1 && by[other(b, a.id)] === "O" && adj[other(b, a.id)].length === 1);
        if (oh.length) acid++;
      }
      if (nb.some(b => b.order === 2 && by[other(b, a.id)] === "C")) alkene++;
      if (nb.some(b => b.order === 3 && by[other(b, a.id)] === "C")) alkyne++;
    }
    if (a.el === "N" && nb.length === 1 && nb[0].order === 1) amine++;
    if (a.el === "S" && nb.length === 1 && nb[0].order === 1) thiol++;
    if (a.el === "O" && nb.length === 1 && nb[0].order === 1) {
      const c = other(nb[0], a.id);
      if (!(adj[c] || []).some(b => b.order === 2 && by[other(b, c)] === "O")) alcohol++;
    }
    if (a.el === "O" && nb.length === 2 && PG.inSameRing(atoms, bonds, nb[0]) && PG.inSameRing(atoms, bonds, nb[1])) {
      // three-membered ring containing oxygen
      const c1 = other(nb[0], a.id), c2 = other(nb[1], a.id);
      if ((adj[c1] || []).some(b => other(b, c1) === c2)) epoxide++;
    }
  });
  return { acid, isocyanate, amine, alcohol, alkene, alkyne, epoxide, thiol };
}
function roleOf(c) {
  if (c.isocyanate) return c.isocyanate > 1 ? "diisocyanate" : "isocyanate";
  if (c.acid && c.alcohol) return "hydroxy acid";
  if (c.acid && c.amine) return "amino acid";
  if (c.acid) return c.acid > 1 ? "diacid" : "acid";
  if (c.amine) return c.amine > 1 ? "diamine" : "amine";
  if (c.epoxide) return "epoxide";
  if (c.thiol) return c.thiol > 1 ? "dithiol" : "thiol";
  if (c.alcohol) return c.alcohol > 1 ? "diol" : "alcohol";
  if (c.alkyne) return "alkyne";
  if (c.alkene) return "alkene";
  return "other";
}
// What a written name claims to be, by the words in it.
function roleOfName(s) {
  const n = " " + String(s).toLowerCase() + " ";
  if (/isocyanate/.test(n)) return "isocyanate";
  // an acid chloride or anhydride reverses to the acid, so it counts as one
  if (/acid|chloride|anhydride|carboxyl/.test(n)) return "acid";
  if (/amine|diamin/.test(n)) return "amine";
  if (/glycol|diol|inositol|glycerol|pentaerythritol|[a-z]ol\b/.test(n)) return "alcohol";
  if (/thiol|mercapt/.test(n)) return "thiol";
  if (/oxide|oxirane|epoxide|glycidyl/.test(n)) return "epoxide";
  return "other";
}
// Reduce the structural role to the same vocabulary a name can express.
function coarse(role) {
  if (role === "diisocyanate" || role === "isocyanate") return "isocyanate";
  if (role === "diacid" || role === "acid") return "acid";
  if (role === "diamine" || role === "amine") return "amine";
  if (role === "diol" || role === "alcohol") return "alcohol";
  if (role === "dithiol" || role === "thiol") return "thiol";
  if (role === "epoxide") return "epoxide";
  return "other";
}

// --- names ----------------------------------------------------------------
function splitField(s) {
  return String(s || "").split(/\s+\+\s+/).map(x => x.trim()).filter(Boolean);
}
// Strip the process notes the polymer's monomer field carries. "ethylene oxide
// grown on pentaerythritol" is a route, not a compound, and the compound is
// what belongs in a monomer library.
const PROCESS = /\s*(\(|,\s|\s(?=grown on ))(grown on|[\w-]*capped |from |via |by |usually|with |then |ring-opening|coordination|stereospecific|metallocene|non-stereospecific|free-radical|trans-|cis-|radiation|chemically|catalys|high pressure|peroxide|silane)[^)]*\)?\s*$/i;
function cleanName(s) {
  let n = String(s).trim();
  for (let i = 0; i < 3; i++) {
    const next = n.replace(PROCESS, "").trim().replace(/[,;]$/, "");
    if (next === n) break;
    n = next;
  }
  // a leading capital on a common noun is an artefact of the prose field
  if (/^[A-Z][a-z]/.test(n) && !/^[A-Z]{2,}/.test(n)) n = n[0].toLowerCase() + n.slice(1);
  return n;
}
function nameLooksUsable(n) {
  if (!n || n.length < 2 || n.length > 60) return false;
  if (/\bor\b|\band\b|macromonomer|derivative|hydrolysis|crosslinked/i.test(n)) return false;
  return true;
}

// --- build ----------------------------------------------------------------
function build() {
  const db = loadDb();
  const uniq = new Map();   // hash -> record

  db.forEach(p => {
    if (!p || !Array.isArray(p.atoms) || !p.atoms.length || p.noScheme) return;
    let m = null;
    try { m = PG.deriveMonomer(p.atoms, p.bonds, p.cls); } catch (e) { return; }
    if (!m) return;
    const parts = (m.parts && m.parts.length) ? m.parts : [{ atoms: m.atoms, bonds: m.bonds }];
    const names = splitField(p.monomer);

    // Match names to parts by functional group. Position is not reliable.
    let assign = parts.map(() => null);
    if (names.length === parts.length) {
      if (parts.length === 1) {
        assign = [names[0]];
      } else {
        const partRoles = parts.map(pt => coarse(roleOf(classify(pt.atoms, pt.bonds))));
        const nameRoles = names.map(roleOfName);
        // try every one-to-one assignment; accept only if exactly one fits
        const perms = permutations(names.length);
        const fits = perms.filter(perm => perm.every((ni, pi) =>
          partRoles[pi] === "other" || nameRoles[ni] === "other" || partRoles[pi] === nameRoles[ni]));
        // prefer assignments where every pair agrees on a real (non-other) role
        const strict = fits.filter(perm => perm.every((ni, pi) =>
          partRoles[pi] !== "other" && nameRoles[ni] !== "other" && partRoles[pi] === nameRoles[ni]));
        const chosen = strict.length === 1 ? strict[0] : (fits.length === 1 ? fits[0] : null);
        if (chosen) assign = chosen.map(ni => names[ni]);
      }
    }

    parts.forEach((pt, i) => {
      // Deduplicate Kekule-blind: the same aromatic compound drawn with the
      // alternation started at a different bond is one monomer, not two. It
      // was two - poly(ethylene naphthalate) and poly(butylene naphthalate)
      // each contributed their own 2,6-naphthalenedicarboxylic acid.
      const h = PG.aromaticBlindHash(pt.atoms, pt.bonds);
      if (!uniq.has(h)) {
        const f = formulaOf(pt.atoms, pt.bonds);
        uniq.set(h, {
          hash: h, atoms: pt.atoms, bonds: pt.bonds,
          formula: f.formula, mass: f.mass,
          role: roleOf(classify(pt.atoms, pt.bonds)),
          kinds: new Set(), names: new Map(), polymers: [], paired: new Set()
        });
      }
      const rec = uniq.get(h);
      rec.kinds.add(m.kind);
      rec.polymers.push(p.name);
      if (parts.length > 1) rec.paired.add(p.name);
      const raw = assign[i];
      if (raw) {
        const c = cleanName(raw);
        if (nameLooksUsable(c)) rec.names.set(c, (rec.names.get(c) || 0) + 1);
      }
    });
  });

  // Canonical name: the one the most polymers agree on, shortest as tiebreak.
  const out = [];
  uniq.forEach(rec => {
    const ranked = [...rec.names.entries()].sort((a, b) => b[1] - a[1] || a[0].length - b[0].length);
    out.push({
      name: ranked.length ? ranked[0][0] : null,
      aka: ranked.slice(1).map(x => x[0]),
      formula: rec.formula, mass: rec.mass,
      role: rec.role,
      kind: [...rec.kinds].sort().join("/"),
      polymers: rec.polymers.slice().sort(),
      paired: [...rec.paired].sort(),
      atoms: rec.atoms, bonds: rec.bonds
    });
  });
  out.sort((a, b) => (b.polymers.length - a.polymers.length) || String(a.name).localeCompare(String(b.name)));
  return out;
}

function permutations(n) {
  const idx = [];
  for (let i = 0; i < n; i++) idx.push(i);
  const res = [];
  (function rec(cur, left) {
    if (!left.length) { res.push(cur.slice()); return; }
    for (let i = 0; i < left.length; i++) {
      rec(cur.concat(left[i]), left.slice(0, i).concat(left.slice(i + 1)));
    }
  })([], idx);
  return res;
}

function render(list) {
  const q = s => JSON.stringify(s);
  const body = list.map(m => {
    return "  {\n" +
      "    name: " + q(m.name) + ", aka: " + JSON.stringify(m.aka) + ",\n" +
      "    formula: " + q(m.formula) + ", mass: " + m.mass + ", role: " + q(m.role) + ", kind: " + q(m.kind) + ",\n" +
      "    polymers: " + JSON.stringify(m.polymers) + ",\n" +
      (m.paired.length ? "    paired: " + JSON.stringify(m.paired) + ",\n" : "") +
      "    atoms: " + JSON.stringify(m.atoms) + ",\n" +
      "    bonds: " + JSON.stringify(m.bonds) + "\n" +
      "  }";
  }).join(",\n");
  return "// GENERATED by scripts/build-monomer-library.js - do not edit by hand.\n" +
    "//\n" +
    "// Every structure here was derived from a polymer repeat unit in\n" +
    "// polymer-data.js and verified by rebuilding that polymer from it, so a\n" +
    "// monomer cannot disagree with the polymer it came from. The names come from\n" +
    "// each polymer's own `monomer` field, matched to the right half of a pair by\n" +
    "// functional group rather than by the order they happen to be written in.\n" +
    "// A monomer with name: null is one no polymer named unambiguously.\n" +
    "// The exception is kind: \"precursor\" - the real monomer of a polymer whose\n" +
    "// repeat unit cannot be reversed into it, typed as SMILES in the builder.\n" +
    "// `paired` lists the polymers this monomer makes only with a partner.\n" +
    "window.MONOMER_DB = [\n" + body + "\n];\n";
}

// --- precursors -------------------------------------------------------------
// Some polymers have a real monomer that no repeat unit can be reversed into:
// a 2-oxazoline rearranges, an NCA loses CO2, an SNAr dihalide loses its
// halides, trioxane is three repeat units in one ring. Those polymers carry
// noScheme, so nothing above derives a monomer for them, and drawing maleic
// anhydride answered "not a monomer of any polymer in this library". This is
// the one typed part of the file: names and partners from each polymer's own
// `monomer` field, structures as SMILES converted by the site's own RDKit.
// The build fails if a SMILES does not parse or a named polymer is missing.
const PRECURSORS = [
  ["trioxane", "C1OCOCO1", ["Polyoxymethylene"]],
  ["bisphenol A", "CC(C)(c1ccc(O)cc1)c1ccc(O)cc1", ["Polycarbonate (bisphenol A)", "Polysulfone"]],
  ["phosgene", "O=C(Cl)Cl", ["Polycarbonate (bisphenol A)"]],
  ["diphenyl carbonate", "O=C(Oc1ccccc1)Oc1ccccc1", ["Polycarbonate (bisphenol A)"]],
  ["dimethyl carbonate", "COC(=O)OC", ["Poly(butylene carbonate)", "Poly(hexamethylene carbonate)"]],
  ["p-dichlorobenzene", "Clc1ccc(Cl)cc1", ["Poly(p-phenylene sulfide)"]],
  ["2,6-dimethylphenol", "Cc1cccc(C)c1O", ["Poly(2,6-dimethyl-1,4-phenylene oxide)"]],
  ["2,6-diphenylphenol", "Oc1c(-c2ccccc2)cccc1-c1ccccc1", ["Poly(2,6-diphenyl-1,4-phenylene oxide)"]],
  ["4,4'-difluorobenzophenone", "O=C(c1ccc(F)cc1)c1ccc(F)cc1", ["Poly(ether ether ketone)", "Poly(phenylene ether ketone)"]],
  ["hydroquinone", "Oc1ccc(O)cc1", ["Poly(ether ether ketone)", "Poly(ether sulfone)", "Poly(phenylene ether ketone)"]],
  ["4,4'-dichlorodiphenyl sulfone", "O=S(=O)(c1ccc(Cl)cc1)c1ccc(Cl)cc1", ["Poly(ether sulfone)", "Polysulfone", "Poly(phenylene sulfide sulfone)"]],
  ["4,4'-dichlorobenzophenone", "O=C(c1ccc(Cl)cc1)c1ccc(Cl)cc1", ["Poly(phenylene sulfide ketone)"]],
  ["diallyldimethylammonium", "C=CC[N+](C)(C)CC=C", ["Poly(diallyldimethylammonium chloride)"]],
  ["2-methyl-2-oxazoline", "CC1=NCCO1", ["Poly(2-methyl-2-oxazoline)"]],
  ["2-ethyl-2-oxazoline", "CCC1=NCCO1", ["Poly(2-ethyl-2-oxazoline)"]],
  ["2-propyl-2-oxazoline", "CCCC1=NCCO1", ["Poly(2-propyl-2-oxazoline)"]],
  ["2-isopropyl-2-oxazoline", "CC(C)C1=NCCO1", ["Poly(2-isopropyl-2-oxazoline)"]],
  ["2-butyl-2-oxazoline", "CCCCC1=NCCO1", ["Poly(2-butyl-2-oxazoline)"]],
  ["2-nonyl-2-oxazoline", "CCCCCCCCCC1=NCCO1", ["Poly(2-nonyl-2-oxazoline)"]],
  ["2-phenyl-2-oxazoline", "C1COC(=N1)c1ccccc1", ["Poly(2-phenyl-2-oxazoline)"]],
  ["2-methyl-2-oxazine", "CC1=NCCCO1", ["Poly(2-oxazine)"]],
  ["glycine N-carboxyanhydride", "O=C1CNC(=O)O1", ["Polyglycine"]],
  ["sarcosine N-carboxyanhydride", "CN1CC(=O)OC1=O", ["Poly(sarcosine)", "Poly(sarcosine-b-lactide)"]],
  ["lactide", "CC1OC(=O)C(C)OC1=O", ["Poly(sarcosine-b-lactide)"]],
  ["L-glutamic acid N-carboxyanhydride", "O=C1NC(CCC(=O)O)C(=O)O1", ["Poly(L-glutamic acid)"]],
  ["gamma-benzyl-L-glutamate N-carboxyanhydride", "O=C1NC(CCC(=O)OCc2ccccc2)C(=O)O1", ["Poly(gamma-benzyl-L-glutamate)"]],
  ["L-lysine N-carboxyanhydride", "NCCCCC1NC(=O)OC1=O", ["Poly(L-lysine)"]],
  ["dichlorodimethylsilane", "C[Si](C)(Cl)Cl", ["Polydimethylsilane"]],
  ["hexachlorocyclotriphosphazene", "ClP1(Cl)=NP(Cl)(Cl)=NP(Cl)(Cl)=N1", ["Poly(dichlorophosphazene)"]],
  ["[2.2]paracyclophane", "C1Cc2ccc(cc2)CCc2ccc1cc2", ["Parylene N"]],
  // One Cl per ring; the graph tells apart only "both beside one bridge" and
  // "beside opposite bridges", and the commercial dimer is a mix of isomers.
  ["dichloro[2.2]paracyclophane", "C1Cc2ccc(cc2Cl)CCc2ccc1c(Cl)c2", ["Parylene C"]],
  ["dichloro[2.2]paracyclophane", "C1Cc2ccc(cc2Cl)CCc2c(Cl)cc1cc2", ["Parylene C"]],
  ["L-lysine", "NCCCCC(N)C(=O)O", ["epsilon-Poly-L-lysine"]],
  ["L-aspartic acid", "NC(CC(=O)O)C(=O)O", ["Cyanophycin"]],
  ["L-arginine", "NC(=N)NCCCC(N)C(=O)O", ["Cyanophycin"]],
  ["6-methylmorpholine-2,5-dione", "CC1OC(=O)CNC1=O", ["Poly(depsipeptide)"]],
  ["vinylene carbonate", "O=C1OC=CO1", ["Poly(vinylene carbonate)"]],
  ["maleic anhydride", "O=C1C=CC(=O)O1", ["Poly(maleic anhydride)", "Poly(styrene-alt-maleic anhydride)", "Poly(vinyl methyl ether-alt-maleic anhydride)"]],
  ["N-ethylmaleimide", "CCN1C(=O)C=CC1=O", ["Poly(N-ethylmaleimide)"]],
  ["N-butylmaleimide", "CCCCN1C(=O)C=CC1=O", ["Poly(N-butylmaleimide)"]],
  ["N-hexylmaleimide", "CCCCCCN1C(=O)C=CC1=O", ["Poly(N-hexylmaleimide)"]],
  ["N-octylmaleimide", "CCCCCCCCN1C(=O)C=CC1=O", ["Poly(N-octylmaleimide)"]],
  ["N-cyclohexylmaleimide", "O=C1C=CC(=O)N1C1CCCCC1", ["Poly(N-cyclohexylmaleimide)"]],
  ["N-phenylmaleimide", "O=C1C=CC(=O)N1c1ccccc1", ["Poly(N-phenylmaleimide)"]],
  ["furfuryl alcohol", "OCc1ccco1", ["Poly(furfuryl alcohol)"]],
  ["pyromellitic dianhydride", "O=C1OC(=O)c2cc3C(=O)OC(=O)c3cc12", ["Polyimide (PMDA-ODA)"]],
  ["4,4'-oxydianiline", "Nc1ccc(Oc2ccc(N)cc2)cc1", ["Polyimide (PMDA-ODA)"]],
  ["trimellitic anhydride chloride", "O=C(Cl)c1ccc2C(=O)OC(=O)c2c1", ["Poly(amide-imide)"]],
  ["bisphenol A dianhydride", "CC(C)(c1ccc(Oc2ccc3C(=O)OC(=O)c3c2)cc1)c1ccc(Oc2ccc3C(=O)OC(=O)c3c2)cc1", ["Polyetherimide"]],
  ["m-phenylenediamine", "Nc1cccc(N)c1", ["Polyetherimide"]],
  ["naphthalenetetracarboxylic dianhydride", "O=C1OC(=O)c2ccc3C(=O)OC(=O)c4ccc1c2c34", ["Poly(naphthalene diimide)"]],
  ["hexamethylenediamine", "NCCCCCCN", ["Poly(naphthalene diimide)"]],
  ["carbon dioxide", "O=C=O", ["Poly(ethylene carbonate)", "Poly(limonene carbonate)", "Poly(propylene carbonate)"]],
  ["propylene oxide", "CC1CO1", ["Poly(propylene carbonate)"]],
  ["ethylene oxide", "C1CO1", ["Poly(ethylene carbonate)"]],
  ["limonene oxide", "CC(=C)C1CCC2(C)OC2C1", ["Poly(limonene carbonate)"]],
  ["1,2-ethanedithiol", "SCCS", ["Poly(thiourethane)"]],
  ["hexamethylene diisocyanate", "O=C=NCCCCCCN=C=O", ["Poly(thiourethane)"]],
  ["aziridine", "C1CN1", ["Polyethylenimine"]],
  ["2-piperidinone", "O=C1CCCCN1", ["Nylon 5"]],
  ["3,3'-diaminobenzidine", "Nc1ccc(cc1N)-c1ccc(N)c(N)c1", ["Polybenzimidazole"]],
  ["isophthalic acid", "OC(=O)c1cccc(c1)C(=O)O", ["Polybenzimidazole"]],
  ["4,6-diaminoresorcinol", "Nc1cc(N)c(O)cc1O", ["Poly(benzoxazole)"]],
  ["terephthalic acid", "OC(=O)c1ccc(cc1)C(=O)O", ["Poly(1,3,4-oxadiazole)", "Poly(benzoxazole)", "Poly(ether ketone ketone)"]],
  ["hydrazine", "NN", ["Poly(1,3,4-oxadiazole)"]],
  ["diphenyl ether", "c1ccc(Oc2ccccc2)cc1", ["Poly(ether ketone ketone)"]],
  ["4,4'-biphenol", "Oc1ccc(cc1)-c1ccc(O)cc1", ["Polyphenylsulfone"]],
  ["4,4'-dichlorodiphenyl sulfone", "Clc1ccc(cc1)S(=O)(=O)c1ccc(Cl)cc1", ["Polyphenylsulfone"]],
  ["dichlorodimethylsilane", "C[Si](C)(Cl)Cl", ["Poly(dimethylsiloxane)"]],
  ["dichloromethylphenylsilane", "C[Si](Cl)(Cl)c1ccccc1", ["Poly(methylphenylsiloxane)"]],
  ["dichlorodiethylsilane", "CC[Si](Cl)(Cl)CC", ["Poly(diethylsiloxane)"]],
  ["dichlorodiphenylsilane", "Cl[Si](Cl)(c1ccccc1)c1ccccc1", ["Poly(diphenylsiloxane)"]],
  ["dichloromethylsilane", "C[SiH](Cl)Cl", ["Poly(methylhydrosiloxane)"]],
  ["trichlorophenylsilane", "Cl[Si](Cl)(Cl)c1ccccc1", ["Poly(phenylsilsesquioxane)"]],
  ["methyltriethoxysilane", "CCO[Si](C)(OCC)OCC", ["Poly(methylethoxysiloxane)"]],
  ["benzene", "c1ccccc1", ["Poly(p-phenylene)"]],
  // Stored in parent form, as the library stores ionic structures; the page
  // reads a drawn salt the same way.
  ["sodium 4-styrenesulfonate", "C=Cc1ccc(cc1)S(=O)(=O)O", ["Poly(sodium 4-styrenesulfonate)"]],
  ["3,7-dimethyloctyl methacrylate", "CC(C)CCCC(C)CCOC(=O)C(C)=C", ["Poly(tetrahydrogeranyl methacrylate)"]],
  ["1,4-diethynylbenzene", "C#Cc1ccc(cc1)C#C", ["Poly(phenylene ethynylene)"]],
  ["1,4-diiodobenzene", "Ic1ccc(I)cc1", ["Poly(phenylene ethynylene)"]],
  ["4,7-dibromo-2,1,3-benzothiadiazole", "Brc1ccc(Br)c2nsnc12", ["Poly(benzothiadiazole-alt-thiophene)"]],
  ["2,5-bis(trimethylstannyl)thiophene", "C[Sn](C)(C)c1ccc(s1)[Sn](C)(C)C", ["Poly(benzothiadiazole-alt-thiophene)"]],
  // Dihalides that polymerise on their own by Grignard metathesis or Ni(0)
  // (Yamamoto) coupling, beside the hydrogen-capped cores derived above.
  // Each checked: the repeat unit with Br on both open ends is this molecule.
  ["2,5-dibromothiophene", "Brc1ccc(Br)s1", ["Polythiophene"]],
  ["2,5-dibromo-3-butylthiophene", "CCCCc1cc(Br)sc1Br", ["Poly(3-butylthiophene)"]],
  ["2,5-dibromo-3-hexylthiophene", "CCCCCCc1cc(Br)sc1Br", ["Poly(3-hexylthiophene)"]],
  ["2,5-dibromo-3-octylthiophene", "CCCCCCCCc1cc(Br)sc1Br", ["Poly(3-octylthiophene)"]],
  ["2,5-dibromo-3-dodecylthiophene", "CCCCCCCCCCCCc1cc(Br)sc1Br", ["Poly(3-dodecylthiophene)"]],
  ["1,4-dibromobenzene", "Brc1ccc(Br)cc1", ["Poly(p-phenylene)"]],
  ["2,5-dibromothiazole", "Brc1cnc(Br)s1", ["Poly(thiazole)"]],
  ["1,3-butadiene", "C=CC=C", ["Poly(butadiene) (1,2-vinyl)"]],
  ["cyclopentene", "C1=CCCC1", ["Polypentenamer"]],
  ["N-methyl-5-norbornene-2,3-dicarboximide", "CN1C(=O)C2C3CC(C=C3)C2C1=O", ["Poly(norbornene dicarboximide)"]],
  // Gilch route: the bis(chloromethyl)arene, base-eliminated through a precursor polymer.
  ["alpha,alpha'-dichloro-p-xylene", "ClCc1ccc(CCl)cc1", ["Poly(p-phenylene vinylene)"]],
  ["2,5-bis(chloromethyl)-1-methoxy-4-(2-ethylhexyloxy)benzene", "CCCCC(CC)COc1cc(CCl)c(OC)cc1CCl", ["Poly(2-methoxy-5-(2-ethylhexyloxy)-p-phenylene vinylene)"]],
  ["dibutyltin dihydride", "CCCC[SnH2]CCCC", ["Polystannane"]],
  ["2,7-dibromo-9,9-dioctylfluorene", "CCCCCCCCC1(CCCCCCCC)c2cc(Br)ccc2-c2ccc(Br)cc21", ["Poly(9,9-dioctylfluorene)"]],
  ["2,7-dibromo-9,9-dihexylfluorene", "CCCCCCC1(CCCCCC)c2cc(Br)ccc2-c2ccc(Br)cc21", ["Poly(9,9-dihexylfluorene)"]],
  ["2,7-dibromo-9,9'-spirobifluorene", "Brc1ccc2-c3ccc(Br)cc3C3(c2c1)c1ccccc1-c1ccccc13", ["Poly(spirobifluorene)"]],
  // The library draws the N-alkyl group as methyl.
  ["2,7-dibromo-9-methylcarbazole", "Cn1c2cc(Br)ccc2c2ccc(Br)cc21", ["Poly(2,7-carbazole)"]],
  ["1,2-dichloroethane", "ClCCCl", ["Poly(ethylene disulfide)"]],
  ["bis(2-chloroethyl) formal", "ClCCOCOCCCl", ["Polysulfide rubber"]],
  ["L-leucine N-carboxyanhydride", "CC(C)CC1NC(=O)OC1=O", ["Poly(L-leucine)"]],
  ["L-tyrosine N-carboxyanhydride", "O=C1NC(Cc2ccc(O)cc2)C(=O)O1", ["Poly(L-tyrosine)"]],
  ["L-histidine N-carboxyanhydride", "O=C1NC(Cc2c[nH]cn2)C(=O)O1", ["Poly(L-histidine)"]],
  ["L-proline N-carboxyanhydride", "O=C1OC(=O)C2CCCN12", ["Poly(L-proline)"]],
  ["4-hydroxy-L-proline N-carboxyanhydride", "O=C1OC(=O)C2CC(O)CN12", ["Poly(hydroxyproline)"]],
  ["sebacic acid", "OC(=O)CCCCCCCCC(=O)O", ["Poly(sebacic anhydride)", "Salicylate polyanhydride"]],
  ["salicylic acid", "OC(=O)c1ccccc1O", ["Salicylate polyanhydride"]],
  ["N-vinylformamide", "C=CNC=O", ["Poly(vinylamine)"]],
  ["carbon monoxide", "[C-]#[O+]", ["Aliphatic polyketone"]],
  ["ethylene", "C=C", ["Aliphatic polyketone", "Poly(ethylene-alt-chlorotrifluoroethylene)", "Poly(ethylene-alt-tetrafluoroethylene)"]],
  ["tetrafluoroethylene", "FC(F)=C(F)F", ["Perfluoroalkoxy alkane", "Poly(ethylene-alt-tetrafluoroethylene)", "Poly(tetrafluoroethylene-alt-propylene)"]],
  ["chlorotrifluoroethylene", "FC(F)=C(F)Cl", ["Poly(ethylene-alt-chlorotrifluoroethylene)"]],
  ["perfluoropropyl vinyl ether", "FC(F)=C(F)OC(F)(F)C(F)(F)C(F)(F)F", ["Perfluoroalkoxy alkane"]],
  ["propylene", "CC=C", ["Poly(tetrafluoroethylene-alt-propylene)"]]
];
const Z = { 5: "B", 6: "C", 7: "N", 8: "O", 9: "F", 14: "Si", 15: "P", 16: "S", 17: "Cl", 35: "Br", 50: "Sn", 53: "I" };

function addPrecursors(list, R) {
  const monomerOf = new Map(loadDb().filter(Boolean).map(p => [p.name, p.monomer || ""]));
  const names = new Set(monomerOf.keys());
  const withPartner = n => /\+/.test(monomerOf.get(n));
  const byHash = new Map(list.map(m => [PG.aromaticBlindHash(m.atoms, m.bonds), m]));
  PRECURSORS.forEach(([name, smi, polymers]) => {
    polymers.forEach(n => { if (!names.has(n)) throw new Error("precursor " + name + ": no polymer named " + n); });
    let mol = null;
    try { mol = R.get_mol(smi); } catch (e) {}
    if (!mol || !mol.is_valid()) throw new Error("precursor " + name + ": SMILES does not parse: " + smi);
    const J = JSON.parse(mol.get_json()).molecules[0];
    mol.delete();
    const atoms = J.atoms.map((x, i) => {
      const a = { id: i + 1, el: Z[x.z == null ? 6 : x.z] };
      if (!a.el) throw new Error("precursor " + name + ": element " + x.z + " has no symbol here");
      if (x.chg) a.charge = x.chg;
      return a;
    });
    const bonds = (J.bonds || []).map(b => ({ a: b.atoms[0] + 1, b: b.atoms[1] + 1, order: b.bo == null ? 1 : b.bo }));
    const h = PG.aromaticBlindHash(atoms, bonds);
    const have = byHash.get(h);
    if (have) {
      // Already derived from some other polymer (hydroquinone, bisphenol A):
      // add the polymers it is also the monomer of, keep the derived structure.
      polymers.forEach(n => { if (have.polymers.indexOf(n) < 0 && withPartner(n)) have.paired.push(n); });
      have.paired.sort();
      have.polymers = [...new Set(have.polymers.concat(polymers))].sort();
      if (!have.name) have.name = name;
      return;
    }
    const f = formulaOf(atoms, bonds);
    const rec = { name, aka: [], formula: f.formula, mass: f.mass, role: roleOf(classify(atoms, bonds)),
                  kind: "precursor", polymers: polymers.slice().sort(), paired: polymers.filter(withPartner).sort(), atoms, bonds };
    list.push(rec);
    byHash.set(h, rec);
  });
  list.sort((a, b) => (b.polymers.length - a.polymers.length) || String(a.name).localeCompare(String(b.name)));
}

function main(R) {
  const list = build();
  addPrecursors(list, R);
  const text = render(list);
// A working copy checked out on Windows has CRLF where the committed file has
// LF, so comparing raw strings reports "out of date" for a file that is
// identical once the endings are normalised. CI is Linux and never sees it.
function sameText(a, b) {
  if (a == null || b == null) return a === b;
  return String(a).replace(/\r\n/g, "\n") === String(b).replace(/\r\n/g, "\n");
}
  const check = process.argv.indexOf("--check") !== -1;
  const named = list.filter(m => m.name).length;
  const summary = list.length + " monomers, " + named + " named, " + (list.length - named) + " unnamed";
  if (check) {
    let current = null;
    try { current = fs.readFileSync(OUT, "utf8"); } catch (e) {}
    if (!sameText(current, text)) {
      console.error("monomer-data.js is out of date - run: node scripts/build-monomer-library.js");
      process.exit(1);
    }
    console.log("monomer-data.js is up to date (" + summary + ").");
    return;
  }
  fs.writeFileSync(OUT, text);
  console.log("Wrote monomer-data.js: " + summary + ".");
  const byRole = {};
  list.forEach(m => { byRole[m.role] = (byRole[m.role] || 0) + 1; });
  console.log("  " + Object.entries(byRole).sort((a, b) => b[1] - a[1])
    .map(([k, v]) => k + " " + v).join(", "));
}
require(path.join(ROOT, "vendor", "RDKit_minimal.js"))({ locateFile: () => path.join(ROOT, "vendor", "RDKit_minimal.wasm") })
  .then(main)
  .catch(e => { console.error(e && e.message || e); process.exit(1); });
