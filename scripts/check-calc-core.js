// Checks the calculator's feed-ratio maths (polymer-calc-core.js) against
// numbers worked by hand, so a change to the shared engine cannot quietly move
// every recipe. Cases are the calculator's own defaults.
"use strict";

const path = require("path");
const { computeCore, planStockSolution } = require(path.join(__dirname, "..", "polymer-calc-core.js"));

const errors = [];
const near = (got, want, tol, what) => {
  if (!(Math.abs(got - want) <= tol)) errors.push(what + ": got " + got + ", want " + want + " (+/- " + tol + ")");
};
const base = { targetMode: "mn", targetValue: 20000, conversionPct: 100, scaleMode: "mass", scaleValue: 1, targetConc: 1 };

// ATRP: styrene (104.15) with ethyl 2-bromoisobutyrate (195.05), which stays on
// the chain whole. DP = (20000 - 195.05) / 104.15.
let r = computeCore(Object.assign({}, base, { mwM: 104.15, mwX: 195.05 }));
near(r.R, (20000 - 195.05) / 104.15, 1e-9, "ATRP DP");
near(r.theoreticalMnFull, 20000, 1e-6, "ATRP Mn at full conversion");

// 80% conversion: Mn = 0.8 x DP x 104.15 + 195.05.
r = computeCore(Object.assign({}, base, { mwM: 104.15, mwX: 195.05, conversionPct: 80 }));
near(r.predictedMn, 0.8 * ((20000 - 195.05) / 104.15) * 104.15 + 195.05, 1e-6, "ATRP Mn at 80%");

// ROMP: norbornene (94.15) with Grubbs 1st generation (822.96). The chain keeps
// only PhCH= and the =CH2 cap (104.15), so DP = (20000 - 104.15) / 94.15, while
// the catalyst is still weighed at its full mass.
r = computeCore(Object.assign({}, base, { mwM: 94.15, mwX: 822.96, endMass: 104.15 }));
near(r.R, (20000 - 104.15) / 94.15, 1e-9, "ROMP DP uses the end-group mass");
near(r.theoreticalMnFull, 20000, 1e-6, "ROMP Mn at full conversion");
near(r.massX_g, (1 / 94.15) / r.R * 822.96, 1e-12, "ROMP catalyst weighed at its own MW");

// No endMass: falls back to the agent's MW (every non-ROMP agent).
r = computeCore(Object.assign({}, base, { mwM: 94.15, mwX: 822.96 }));
near(r.R, (20000 - 822.96) / 94.15, 1e-9, "fallback to agent MW without endMass");

// Conversion outside (0, 100] is rejected rather than extrapolated.
for (const c of [0, 150, NaN]) {
  r = computeCore(Object.assign({}, base, { mwM: 104.15, mwX: 195.05, conversionPct: c }));
  if (!r.error) errors.push("conversion " + c + "% should be rejected");
}

// A component of exactly the weighing threshold is weighed, even when float
// round-off delivers it as 9.999999999999998 mg; just under it gets a stock.
const prefs = { minWeighMg: 10, aliquotUL: 100 };
// A zero batch is rejected rather than drawn as a recipe of zeros.
for (const mode of ["mass", "moles"]) {
  r = computeCore(Object.assign({}, base, { mwM: 104.15, mwX: 195.05, scaleMode: mode, scaleValue: 0 }));
  if (!r.error) errors.push("a " + mode + " of 0 should be rejected");
}
// A zero monomer MW is a molecular-weight error, not a bad target.
r = computeCore(Object.assign({}, base, { mwM: 0, mwX: 195.05 }));
if (!/Molecular weights/.test(r.error || "")) errors.push("monomer MW 0 should report a molecular-weight error, got: " + r.error);
// Each error names the input at fault, so the page can mark it.
if (String(r.fields) !== "mwM") errors.push("monomer MW 0 should name mwM, got: " + r.fields);
// A negative density is rejected (it printed a negative volume); blank (null) is allowed.
r = computeCore(Object.assign({}, base, { mwM: 104.15, mwX: 195.05, densityM: -1 }));
if (String(r.fields) !== "densityM") errors.push("density -1 should be rejected naming densityM, got: " + r.error);
r = computeCore(Object.assign({}, base, { mwM: 104.15, mwX: 195.05, densityM: null }));
if (r.error) errors.push("a blank density should be allowed, got: " + r.error);
// ...but then the monomer volume, and so the solvent volume, is unknown rather than the whole volume.
if (r.volTotalL != null && r.solventVolumeML !== null) errors.push("no density: solvent volume should be null, got " + r.solventVolumeML);
r = computeCore(Object.assign({}, base, { mwM: 104.15, mwX: 195.05, densityM: 0.909 }));
if (r.volTotalL != null) near(r.solventVolumeML, r.volTotalL * 1000 - r.massM_g / 0.909, 1e-9, "solvent volume with a density");
if (planStockSolution((1 / 49) * 49 * 0.01, prefs) !== null) errors.push("10 mg (with round-off) should be weighed, not stocked");
if (planStockSolution(0.0099, prefs) === null) errors.push("9.9 mg should get a stock solution");

if (errors.length) {
  console.error("check-calc-core: " + errors.length + " failure(s)\n  " + errors.join("\n  "));
  process.exit(1);
}
console.log("check-calc-core: feed-ratio maths matches the hand-worked ATRP and ROMP cases.");
