// Locks down the calculator's chemistry warnings (app.js): which monomer,
// agent, catalyst and block-order combinations get a note, and which do not.
// The functions are lifted out of app.js and run as they are, so this tests
// the shipped rules rather than a copy of them.
"use strict";

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const src = fs.readFileSync(path.join(__dirname, "..", "app.js"), "utf8").replace(/\r\n/g, "\n");

// Source of `function name(...) { ... }`, by brace matching.
function fnSource(name) {
  const start = src.indexOf("function " + name + "(");
  if (start < 0) throw new Error("app.js has no function " + name);
  let i = src.indexOf("{", start), depth = 0;
  for (; i < src.length; i++) {
    if (src[i] === "{") depth++;
    else if (src[i] === "}" && --depth === 0) break;
  }
  return src.slice(start, i + 1);
}
// Source of a one-line `const NAME = ...;` (an arrow function).
function lineSource(name) {
  const m = src.match(new RegExp("const " + name + " = [^\\n]*;"));
  if (!m) throw new Error("app.js has no const " + name);
  return m[0];
}
// Source of `const NAME = [ ... ];`.
function arraySource(name) {
  const m = src.match(new RegExp("const " + name + " = \\[[\\s\\S]*?\\n\\];"));
  if (!m) throw new Error("app.js has no array " + name);
  return m[0];
}

const ctx = {};
vm.createContext(ctx);
vm.runInContext(
  ["VINYL_MONOMERS", "CYCLIC_MONOMERS", "ATRP_INITIATORS", "PET_PHOTOCATALYSTS", "EM_SURFACTANTS", "PU_DIISOS", "PU_EXTENDERS", "RAFT_CTAS", "ATRP_CU_SOURCES", "EM_MONOMERS", "RADICAL_INITIATORS", "ROMP_CATALYSTS", "ATRP_LIGANDS"].map(arraySource).join("\n") + "\n" + lineSource("emKpAt") + "\n" + lineSource("unitAbs") + "\n" + lineSource("glueUnitText") + "\n" + lineSource("safeName") + "\n" +
  ["monomerFamily", "techniqueMonomerNote", "atrpInitiatorNote", "raftAgentNote", "catalystNotes", "blockOrderNotes", "gelPoint", "raftLivingFraction", "initiatorRateNote", "fmtNum", "chooseMassUnit", "chooseMolUnit", "chooseVolUnit", "prose"].map(fnSource).join("\n") +
  "\nthis.api = { PET_PHOTOCATALYSTS, EM_SURFACTANTS, PU_DIISOS, PU_EXTENDERS, CYCLIC_MONOMERS, ATRP_INITIATORS, RADICAL_INITIATORS, ROMP_CATALYSTS, ATRP_LIGANDS, ATRP_CU_SOURCES, EM_MONOMERS, emKpAt, VINYL_MONOMERS, RAFT_CTAS, monomerFamily, techniqueMonomerNote, atrpInitiatorNote, raftAgentNote, catalystNotes, blockOrderNotes, gelPoint, raftLivingFraction, initiatorRateNote, chooseMassUnit, chooseMolUnit, chooseVolUnit, glueUnitText, prose, fmtNum, safeName };",
  ctx);
const A = ctx.api;

// A typed macro-agent name can come from a share link and is written into the recipe as HTML.
const crafted = A.safeName(' <img src=x onerror="alert(1)"> ');
if (/[<>"'`]/.test(crafted)) errors.push("safeName left markup characters: " + JSON.stringify(crafted));
if (A.safeName("PS-b-PMMA macro-CTA (Mn 5,000)") !== "PS-b-PMMA macro-CTA (Mn 5,000)") errors.push("safeName altered an ordinary name");

const errors = [];
const has = (got, frag, what) => { if (!String(got).includes(frag)) errors.push(what + ": expected a note containing \"" + frag + "\", got " + JSON.stringify(String(got).slice(0, 80))); };
const none = (got, what) => { if (got) errors.push(what + ": expected no note, got " + JSON.stringify(String(got).slice(0, 80))); };
const cta = (abbr) => A.RAFT_CTAS.find((c) => c.name.includes(abbr));

// Every listed vinyl monomer belongs to a family; spot-check the ranking.
A.VINYL_MONOMERS.forEach((m) => { if (!A.monomerFamily(m.name)) errors.push("no family for " + m.name); });
const rank = (n) => (A.monomerFamily(n) || {}).rank;
if (rank("Methyl methacrylate (MMA)") !== 3) errors.push("MMA should rank 3");
if (rank("n-Butyl acrylate (BA)") !== 2) errors.push("BA should rank 2");
if (rank("N,N-Dimethylacrylamide (DMA)") !== 2) errors.push("DMA should rank 2 (not a methacrylate)");
if (rank("Vinyl acetate (VAc)") !== 1) errors.push("VAc should rank 1");

// Monomers a method handles badly.
has(A.techniqueMonomerNote("atrp", "Vinyl acetate"), "not polymerized in a controlled way", "ATRP + VAc");
has(A.techniqueMonomerNote("atrp", "Acrylic acid"), "tert-butyl ester", "ATRP + AA");
has(A.techniqueMonomerNote("atrp", "4-Vinylpyridine"), "chloride", "ATRP + 4VP");
has(A.techniqueMonomerNote("romp", "Cyclopentene"), "equilibrium", "ROMP + cyclopentene");
has(A.techniqueMonomerNote("romp", "Dicyclopentadiene"), "crosslink", "ROMP + DCPD");
has(A.techniqueMonomerNote("romp", "1,5-Cyclooctadiene"), "secondary metathesis", "ROMP + COD");
none(A.techniqueMonomerNote("atrp", "Styrene"), "ATRP + styrene");
none(A.techniqueMonomerNote("romp", "Norbornene"), "ROMP + norbornene");
none(A.techniqueMonomerNote("frp", "Vinyl acetate"), "FRP + VAc");
has(A.techniqueMonomerNote("atrp", "N-Isopropylacrylamide (NIPAM)"), "binds the copper", "ATRP + NIPAM");

// ATRP initiator vs the dormant chain end it makes.
none(A.atrpInitiatorNote("Methyl methacrylate", "Ethyl 2-bromoisobutyrate"), "ATRP MMA + EBiB");
has(A.atrpInitiatorNote("Methyl methacrylate", "Methyl 2-bromopropionate"), "secondary halide", "ATRP MMA + MBrP");
has(A.atrpInitiatorNote("n-Butyl methacrylate", "1-Phenylethyl bromide"), "tertiary methacrylate", "ATRP BMA + PEBr");
has(A.atrpInitiatorNote("Methyl methacrylate", "Benzyl bromide"), "primary halide", "ATRP MMA + BzBr");
has(A.atrpInitiatorNote("Styrene", "Benzyl bromide"), "1-Phenylethyl bromide matches styrene", "ATRP St + BzBr");
none(A.atrpInitiatorNote("Styrene", "1-Phenylethyl bromide"), "ATRP St + PEBr");
none(A.atrpInitiatorNote("n-Butyl acrylate", "Methyl 2-bromopropionate"), "ATRP BA + MBrP");

// RAFT agent match.
has(A.raftAgentNote("Vinyl acetate", cta("CPADB")), "inhibits", "RAFT VAc + CPADB");
has(A.raftAgentNote("Methyl methacrylate", cta("DDMAT")), "partial control", "RAFT MMA + DDMAT");
has(A.raftAgentNote("n-Butyl acrylate", cta("CPADB")), "retard", "RAFT BA + CPADB");
none(A.raftAgentNote("Styrene", cta("CPADB")), "RAFT St + CPADB");
none(A.raftAgentNote("Methyl methacrylate", cta("CPDB")), "RAFT MMA + CPDB");
none(A.raftAgentNote("Vinyl acetate", cta("Rhodixan")), "RAFT VAc + xanthate");
has(A.raftAgentNote("Styrene", cta("Rhodixan")), "barely controls", "RAFT St + xanthate");
has(A.raftAgentNote("Methyl methacrylate", cta("Rhodixan")), "barely controls", "RAFT MMA + xanthate");
has(A.raftAgentNote("Vinyl acetate", cta("CPADB")), "Rhodixan A1", "RAFT VAc + CPADB points to the listed xanthate");

// Catalysts.
has(A.catalystNotes("atrp", "CuBr2"), "deactivator", "ATRP CuBr2");
none(A.catalystNotes("atrp", "CuBr"), "ATRP CuBr");
has(A.catalystNotes("romp", null, "Grubbs 2nd Generation"), "initiates more slowly", "ROMP G2");
has(A.catalystNotes("romp", null, "Hoveyda-Grubbs 1st Generation"), "initiates more slowly", "ROMP HG1");
none(A.catalystNotes("romp", null, "Grubbs 1st Generation"), "ROMP G1");
none(A.catalystNotes("romp", null, "Grubbs 3rd Generation (bispyridine)"), "ROMP G3");

// Block order.
const bcp = (tech, names) => A.blockOrderNotes({ cfg: { id: tech, label: tech.toUpperCase() }, blockResults: names.map((name) => ({ name })) });
has(bcp("atrp", ["Styrene", "Methyl methacrylate"]), "Block 2 (methacrylate)", "ATRP St -> MMA");
has(bcp("raft", ["n-Butyl acrylate", "Vinyl acetate"]), "an acrylate", "RAFT BA -> VAc");
none(bcp("atrp", ["Methyl methacrylate", "Styrene"]), "ATRP MMA -> St");
has(bcp("frp", ["Styrene", "Methyl methacrylate"]), "No living chain end", "FRP St -> MMA");
none(bcp("frp", ["Styrene"]), "FRP one block");

// Gel point (Stockmayer), against the cases check-calculator-math.js pins for
// the Network Formation page, plus a triol on the EXCESS side, which gels.
const C = (mol, fn, type) => ({ mol, f: fn, type });
[["A3 + B2 balanced", [C(1, 3, "A"), C(1.5, 2, "B")], 0.70711],
 ["mixed triol/diol + B2", [C(2, 3, "A"), C(1, 2, "A"), C(4, 2, "B")], 0.7559],
 ["A3 + B2 at r = 0.5", [C(1, 3, "A"), C(3, 2, "B")], 1],
 ["glycerol in excess OH", [C(2, 3, "A"), C(2, 2, "B")], 0.86603],
 // HTPB at f = 2.4 with a diisocyanate, balanced: 1/sqrt(1.4) - an average
 // functionality above 2 branches; it was once rounded to 2 and called linear.
 ["HTPB (f 2.4) + diisocyanate", [C(1, 2.4, "A"), C(1.2, 2, "B")], 0.84515]].forEach(([what, comps, want]) => {
  const got = A.gelPoint(comps).pFS;
  if (got == null || Math.abs(got - want) > 1e-4) errors.push("gel point " + what + ": got " + got + ", want " + want);
});
if (A.gelPoint([C(1, 2, "A"), C(1, 2, "B")]).pFS !== null) errors.push("A2 + B2 must not gel");
if (A.gelPoint([C(1, 3, "A"), C(4, 2, "B")]).pFS !== null) errors.push("A3 + B2 at r = 0.375 must not gel");

// RAFT living fraction. Each Ea with its listed ln A (Wako) reproduces the
// 10-hour half-life within 10%; at t10 for 10 h exactly half the initiator is
// spent, so CTA:I = 5 leaves 1/(1 + 0.5/5) = 90.9% living. AIBN at 70 °C for
// 8 h: kd = 3.82e-5 s^-1, 66.7% spent, 88.2% living.
const ini = (n) => A.RADICAL_INITIATORS.find((x) => x.name === n);
[["AIBN", 65, 10, 5, 0.90909], ["V-70", 30, 10, 5, 0.90909], ["AIBN", 70, 8, 5, 0.8823]].forEach(([n, t, h, k, want]) => {
  const got = A.raftLivingFraction(ini(n), t, h, k);
  if (!got || Math.abs(got.living - want) > 5e-4) errors.push("RAFT living " + n + " " + t + " °C " + h + " h: got " + (got && got.living) + ", want " + want);
});
[["AIBN", 132.4, 36.30], ["V-70", 109.2, 32.47], ["V-50", 123.4, 34.23], ["Benzoyl peroxide", 122.35, 31.87]].forEach(([n, ea, lnA]) => {
  const i = ini(n) || A.RADICAL_INITIATORS.find((x) => x.name.startsWith(n));
  const halfH = Math.LN2 / Math.exp(lnA - ea * 1000 / (8.314 * (i.t10 + 273.15))) / 3600;
  if (i.ea !== ea || Math.abs(halfH - 10) > 1) errors.push("initiator " + n + ": Ea " + i.ea + " with ln A " + lnA + " gives t1/2 " + halfH.toFixed(1) + " h at t10");
});
if (A.raftLivingFraction(A.RADICAL_INITIATORS.find((x) => x.name.includes("KPS")), 70, 8, 5) !== null) errors.push("KPS has no rate data: expected no estimate");
// Azo initiators leave MW - N2 on the chain; the others leave their whole MW (no `end`).
A.RADICAL_INITIATORS.forEach((i) => {
  const azo = i.t10 != null && !/peroxide/i.test(i.name);
  if (azo ? Math.abs(i.end - (i.mw - 28.01)) > 0.006 : i.end != null) errors.push("initiator end group " + i.name + ": " + i.end);
});

// Initiator matched to the temperature, or not: V-70 at 70 C is spent in
// minutes, AIBN at 30 C barely moves, and the matched pairs stay quiet.
const rate = (n, t, h) => { const i = ini(n) || A.RADICAL_INITIATORS.find((x) => x.name.startsWith(n)); const L = A.raftLivingFraction(i, t, h, 5); return A.initiatorRateNote(i, n, t, h, L ? L.spent : NaN); };
has(rate("V-70", 70, 8), "spent early", "rate V-70 at 70 C");
has(rate("AIBN", 30, 8), "barely decomposes", "rate AIBN at 30 C");
none(rate("AIBN", 70, 8), "rate AIBN at 70 C");
none(rate("V-70", 30, 8), "rate V-70 at 30 C");
none(A.initiatorRateNote(A.RADICAL_INITIATORS.find((x) => x.name.includes("KPS")), "KPS", 70, 8, 0.5), "rate KPS (no data)");
// BPO (Nouryon: t1/2 1 h at 91 C) is spent early in an 8 h run at 110 C, and matched at 75 C.
has(rate("Benzoyl peroxide", 110, 8), "spent early", "rate BPO at 110 C");
none(rate("Benzoyl peroxide", 75, 8), "rate BPO at 75 C");

// Unit choice survives float round-off: 1 g of norbornene comes back from
// (1/94.15) x 94.15 as 0.9999999999999999 g and must still read "1 g".
[[A.chooseMassUnit((1 / 94.15) * 94.15), "g", 1], [A.chooseMassUnit(0.25), "mg", 250],
 [A.chooseMolUnit((1 / 49) * 49 / 1000), "mmol", 1], [A.chooseVolUnit(999.9999999999999), "L", 1],
 [A.chooseMolUnit(2e-11), "pmol", 20], [A.chooseMolUnit(5e-8), "nmol", 50], [A.chooseMassUnit(5.6e-9), "ng", 5.6], [A.chooseVolUnit(0.05), "µL", 50], [A.chooseVolUnit(0.5), "mL", 0.5], [A.chooseMolUnit(0), "µmol", 0]].forEach(([got, u, v], i) => {
  if (got.u !== u || Math.abs(got.v - v) > 1e-9) errors.push("unit case " + i + ": got " + got.v + " " + got.u + ", want " + v + " " + u);
});

// Emulsion kp from the IUPAC benchmark Arrhenius fits (Hutchinson & Beuermann,
// Pure Appl. Chem. 2019): values at 50 °C, and the 70 °C styrene default.
const emK = (name, t) => A.emKpAt(A.EM_MONOMERS.find((m) => m.name.startsWith(name)), t);
[["Styrene", 50, 238], ["Methyl methacrylate", 50, 639], ["n-Butyl acrylate", 50, 28300], ["Vinyl acetate", 50, 6810], ["Styrene", 70, 482]]
  .forEach(([n, t, want]) => { const got = emK(n, t); if (got !== want) errors.push("kp " + n + " at " + t + " °C: got " + got + ", want " + want); });

// Saturation swelling reproduces Maxwell, Verdurmen & German (Makromol. Chem.
// 1992, 193, 2677) Table 1 within 0.06 mol/L ([M]p = phiSat x density x 1000 / MW; phiSat is
// stored to two decimals, which alone moves [M]p by up to ~0.054 mol/L).
[["Styrene", 5.3], ["Methyl methacrylate", 6.6], ["n-Butyl acrylate", 5.3], ["Vinyl acetate", 7.0]].forEach(([n, cs]) => {
  const m = A.EM_MONOMERS.find((x) => x.name.startsWith(n));
  const mp = m.phiSat * m.density * 1000 / m.mw;
  if (Math.abs(mp - cs) > 0.06) errors.push("phiSat " + n + ": [M]p " + mp.toFixed(2) + " mol/L, Maxwell gives " + cs);
});

// 10-hour half-life temperatures (FUJIFILM Wako catalog).
[["AIBN", 65], ["V-70", 30], ["V-50", 56], ["V-501", 69]].forEach(([n, t]) => {
  const i = A.RADICAL_INITIATORS.find((x) => new RegExp("(^|[^\\w-])" + n + "([^\\w-]|$)").test(x.name)); // "V-50" must not match "V-501"
  if (!i || i.t10 !== t) errors.push("t10 " + n + ": got " + (i && i.t10) + ", want " + t);
});

// Reagent molecular weights match their formulas (IUPAC atomic weights).
const AW = { C: 12.011, H: 1.008, N: 14.007, O: 15.999, S: 32.06, Cl: 35.45, P: 30.974, Ru: 101.07, Br: 79.904, Cu: 63.546, K: 39.098, Na: 22.990, Ir: 192.217, Zn: 65.38 };
const fw = (formula) => [...formula.matchAll(/([A-Z][a-z]?)(\d*)/g)].reduce((t, [, el, n]) => t + (el ? AW[el] * (Number(n) || 1) : 0), 0);
const lists = [A.ROMP_CATALYSTS, A.ATRP_LIGANDS, A.RAFT_CTAS, A.RADICAL_INITIATORS, A.ATRP_CU_SOURCES, A.ATRP_INITIATORS, A.VINYL_MONOMERS, A.CYCLIC_MONOMERS, A.PET_PHOTOCATALYSTS, A.EM_SURFACTANTS];
[["Grubbs 1st", "C43H72Cl2P2Ru"], ["Grubbs 2nd", "C46H65Cl2N2PRu"], ["Grubbs 3rd", "C38H42Cl2N4Ru"],
 ["Hoveyda-Grubbs 1st", "C28H45Cl2OPRu"], ["Hoveyda-Grubbs 2nd", "C31H38Cl2N2ORu"],
 ["Bipyridine", "C10H8N2"], ["PMDETA", "C9H23N3"], ["TPMA", "C18H18N4"], ["Me6TREN", "C12H30N4"], ["dNbpy", "C28H44N2"],
 ["CPADB", "C13H13NO2S2"], ["CPDB", "C11H11NS2"], ["DDMAT", "C17H32O2S3"], ["CDTPA", "C19H33NO2S3"], ["Cumyl dithiobenzoate", "C16H16S2"], ["Rhodixan A1", "C7H12O3S2"],
 ["AIBN", "C8H12N4"], ["V-70", "C16H28N4O2"], ["V-501", "C12H16N4O4"], ["V-50", "C8H20Cl2N6"], ["(BPO)", "C14H10O4"], ["(KPS)", "K2S2O8"], ["(APS)", "H8N2O8S2"],
 ["CuBr", "CuBr"],
 ["(EBiB)", "C6H11BrO2"], ["(MBrP)", "C4H7BrO2"], ["(EBrP)", "C5H9BrO2"], ["(MBriB)", "C5H9BrO2"], ["1-Phenylethyl bromide", "C8H9Br"], ["Benzyl bromide", "C7H7Br"], ["Methyl 2-chloropropionate", "C4H7ClO2"],
 ["Styrene", "C8H8"], ["(MMA)", "C5H8O2"], ["(MA)", "C4H6O2"], ["(EA)", "C5H8O2"], ["(BA)", "C7H12O2"], ["(BMA)", "C8H14O2"], ["(HEMA)", "C6H10O3"], ["(HEA)", "C5H8O3"], ["(GMA)", "C7H10O3"],
 ["(NIPAM)", "C6H11NO"], ["Acrylamide", "C3H5NO"], ["(DMA)", "C5H9NO"], ["(AA)", "C3H4O2"], ["(MAA)", "C4H6O2"], ["(tBA)", "C7H12O2"], ["(tBMA)", "C8H14O2"], ["(VAc)", "C4H6O2"], ["(4VP)", "C7H7N"], ["(AN)", "C3H3N"], ["(DMAEMA)", "C8H15NO2"],
 ["Eosin Y, free acid", "C20H8Br4O5"], ["Eosin Y, disodium salt", "C20H6Br4Na2O5"], ["Fluorescein", "C20H12O5"], ["Ru(bpy)", "C30H36Cl2N6O6Ru"],
 ["fac-Ir(ppy)", "C33H24IrN3"], ["(ZnTPP)", "C44H28N4Zn"], ["SDS (sodium dodecyl sulfate)", "C12H25NaO4S"],
 ["Norbornene", "C7H10"], ["Dicyclopentadiene", "C10H12"], ["1,5-Cyclooctadiene", "C8H12"], ["Cyclopentene", "C5H8"], ["Cyclooctene", "C8H14"]].forEach(([n, formula]) => {
  // Exact name first: "V-50" must not land on "V-501".
  const item = lists.flat().find((x) => x.name === n) || lists.flat().find((x) => x.name.includes(n));
  if (!item) { errors.push("no listed reagent matching " + n); return; }
  const want = fw(formula);
  if (Math.abs(item.mw - want) > 0.05) errors.push("MW " + item.name + ": listed " + item.mw + ", " + formula + " gives " + want.toFixed(2));
});

// Polyurethane equivalent weights: MW from the formula, eq = MW / functionality.
[["MDI", "C15H10N2O2", 2], ["TDI", "C9H6N2O2", 2], ["IPDI", "C12H18N2O2", 2], ["HDI", "C8H12N2O2", 2], ["H12MDI", "C15H22N2O2", 2],
 ["1,4-Butanediol", "C4H10O2", 2], ["Ethylene glycol", "C2H6O2", 2], ["1,6-Hexanediol", "C6H14O2", 2], ["Glycerol", "C3H8O3", 3],
 ["Trimethylolpropane", "C6H14O3", 3], ["MOCA", "C13H12Cl2N2", 2], ["DETDA", "C11H18N2", 2]].forEach(([n, formula, f]) => {
  const item = [...A.PU_DIISOS, ...A.PU_EXTENDERS].find((x) => x.name.startsWith(n));
  if (!item) { errors.push("no PU reagent matching " + n); return; }
  const mw = fw(formula);
  if (Math.abs(item.mw - mw) > 0.05) errors.push("PU MW " + item.name + ": listed " + item.mw + ", " + formula + " gives " + mw.toFixed(2));
  if (Math.abs(item.eq - mw / f) > 0.05) errors.push("PU eq wt " + item.name + ": listed " + item.eq + ", " + formula + "/" + f + " gives " + (mw / f).toFixed(2));
});

// A figure stays glued to its unit (no-break space); words, ranges and formulas are left alone.
const glued = (a, b) => a + String.fromCharCode(160) + b;
[["25.03 g", glued("25.03", "g")], ["80–100 °C under", glued("80–100", "°C under")], ["2–3 h (aliphatic", glued("2–3", "h (aliphatic")],
 ["0.1 mol/L", glued("0.1", "mol/L")], ["162.23 g/mol", glued("162.23", "g/mol")], ["9 % of", glued("9", "% of")], ["15–30 min", glued("15–30", "min")],
 ["f = 0.5, worst", "f" + String.fromCharCode(160) + "=" + String.fromCharCode(160) + "0.5, worst"], [" = 3.000 for A", String.fromCharCode(160) + "=" + String.fromCharCode(160) + "3.000 for A"], ["3.85 × 10⁻⁵ s", "3.85" + String.fromCharCode(160) + "×" + String.fromCharCode(160) + "10⁻⁵ s"], ["3.85 × 10⁻⁵ s⁻¹", "3.85" + String.fromCharCode(160) + "×" + String.fromCharCode(160) + "10⁻⁵" + String.fromCharCode(160) + "s⁻¹"], ["10¹⁸ in the batch", "10¹⁸ in the batch"], ["2 × 18.02", "2 × 18.02"], ["Block 1 charge", "Block 1 charge"], ["roughly 100 equivalents", "roughly 100 equivalents"], ["1 hour", "1 hour"], ["56100 ÷ OH#", "56100 ÷ OH#"]].forEach(([inp, want]) => {
  const got = A.glueUnitText(inp);
  if (got !== want) errors.push("glueUnitText(" + JSON.stringify(inp) + ") gave " + JSON.stringify(got));
});

// Reagent names mid-sentence: common names lower-cased; formulas, abbreviations and eponyms kept.
[["Styrene", "styrene"], ["4-Cyano-4-(phenylcarbonothioylthio)pentanoic acid", "4-cyano-4-(phenylcarbonothioylthio)pentanoic acid"],
 ["Ethyl 2-bromoisobutyrate", "ethyl 2-bromoisobutyrate"], ["CuBr", "CuBr"], ["Me6TREN", "Me6TREN"], ["AIBN", "AIBN"],
 ["Grubbs 3rd Generation (bispyridine)", "Grubbs 3rd Generation (bispyridine)"], ["N-Isopropylacrylamide (NIPAM)", "N-Isopropylacrylamide (NIPAM)"], ["V-70", "V-70"]].forEach(([inp, want]) => {
  if (A.prose(inp) !== want) errors.push("prose(" + inp + ") gave " + A.prose(inp));
});
// Extreme values read as a × 10ⁿ, never computer e-notation.
[[0.000001, "1.000 × 10⁻⁶"], [2.5e10, "2.500 × 10¹⁰"], [0.5, "0.5"], [20000, "20000"]].forEach(([n, want]) => {
  if (A.fmtNum(n) !== want) errors.push("fmtNum(" + n + ") gave " + A.fmtNum(n));
});
// SDS area per molecule on polystyrene latex, no added salt: 47.1 Å² (Piirma & Chen, J. Colloid Interface Sci. 1980, 74, 90).
const sds = A.EM_SURFACTANTS.find((x) => /^SDS/.test(x.name));
if (!sds || sds.area !== 0.47) errors.push("SDS area should be 0.47 nm² (Piirma & Chen 1980, polystyrene latex), got " + (sds && sds.area));
// Same study: 152 Å² on PMMA latex. Only those two are sourced.
["Styrene", 0.47, "Methyl methacrylate", 1.52].forEach((v, i, arr) => { if (i % 2) return; const m = A.EM_MONOMERS.find((x) => x.name === v); if (!m || m.sdsArea !== arr[i + 1]) errors.push("sdsArea for " + v + " should be " + arr[i + 1] + ", got " + (m && m.sdsArea)); });
if (errors.length) {
  console.error("check-calc-advice: " + errors.length + " failure(s)\n  " + errors.join("\n  "));
  process.exit(1);
}
console.log("check-calc-advice: warnings fire where expected; kp, phiSat, initiator t10 and Ea, RAFT livingness, gel points and reagent MWs match their sources.");
