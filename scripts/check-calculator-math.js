// Lock down the arithmetic the worked examples publish.
//
// This repo has strong data-integrity CI - structures, valences, CAS numbers,
// thermal libraries, cross-references - and had nothing at all on the maths the
// calculators do. That is the half a visitor actually weighs reagents against.
//
// Every case below is a number already printed on a page as a worked example,
// so a failure here means the site is telling someone something the code no
// longer does. Two of them were additionally checked against the live page's
// own calculator during the session that wrote them: the crosslink-density
// example returns Mc = 6,040 g/mol by the swelling route and 6,011 by the
// modulus route, and both are reproduced here to the digit.
//
// The formulas are re-implemented here rather than imported. app.js and the
// per-page scripts are browser code built around the DOM, and dragging that
// into Node would test the harness more than the maths. The point of a
// regression test on a published figure is that two independent expressions
// agree; if this file and the page drift apart, one of them is wrong and the
// failure says which number stopped matching.
"use strict";

const fs = require("fs");
const path = require("path");

const cases = [];
let failed = 0;

const calHtml = fs.readFileSync(path.join(__dirname, "..", "gpc-calibration.html"), "utf8");

function check(name, actual, expected, tol, unit) {
  const ok = Math.abs(actual - expected) <= tol;
  if (!ok) failed++;
  cases.push({
    ok,
    name,
    actual: Number(actual.toPrecision(6)),
    expected,
    tol,
    unit: unit || "",
  });
}

// ---- Fox equation: tg-predictor.html, "A worked example" -------------------
// 70:30 styrene / ethyl acrylate. Polystyrene 100 C, poly(ethyl acrylate) -24 C.
// The page prints 51.5 C, and prints 62.8 C for the rule of mixtures it is
// contrasted against - the gap is the point of the example, so both are pinned.
function foxC(pairs) {
  const inv = pairs.reduce((a, [w, tgC]) => a + w / (tgC + 273.15), 0);
  return 1 / inv - 273.15;
}
function linearC(pairs) {
  return pairs.reduce((a, [w, tgC]) => a + w * tgC, 0);
}
const foxPair = [[0.70, 100], [0.30, -24]];
check("Fox, 70:30 styrene / ethyl acrylate", foxC(foxPair), 51.5, 0.05, "C");
check("rule of mixtures, same feed", linearC(foxPair), 62.8, 0.05, "C");
check("Fox vs linear gap", linearC(foxPair) - foxC(foxPair), 11.3, 0.05, "C");
// The low-molecular-weight note: Fox-Flory for polystyrene, Tg = Tg_inf - K/Mn, K = 1.0e5 K g/mol.
[[100000, 1], [20000, 5], [5000, 20]].forEach(([Mn, dT]) => check("Fox-Flory PS depression at Mn " + Mn, 1.0e5 / Mn, dT, 1e-9, "K"));
// The page's Gordon-Taylor note: k = Tg1/Tg2 in kelvin reproduces Fox, and k = 1 is linear mixing.
function gordonTaylorC([[w1, t1], [w2, t2]], k) {
  const T1 = t1 + 273.15, T2 = t2 + 273.15;
  return (w1 * T1 + k * w2 * T2) / (w1 + k * w2) - 273.15;
}
check("Gordon-Taylor, k = Tg1/Tg2 equals Fox", gordonTaylorC(foxPair, 373.15 / 249.15), foxC(foxPair), 1e-9, "C");
check("Gordon-Taylor, k = 1 equals linear", gordonTaylorC(foxPair, 1), linearC(foxPair), 1e-9, "C");

// The predictor's clickable reference list must quote the library's sourced Tg, by the
// library's name; it had drifted on three polymers (PEA -22 vs -24, PVAc 32 vs 30, cis-PB -95 vs -100).
{
  const win = {};
  new Function("window", fs.readFileSync(path.join(__dirname, "..", "polymer-data.js"), "utf8"))(win);
  const tgHtml = fs.readFileSync(path.join(__dirname, "..", "tg-predictor.html"), "utf8");
  const refBlock = tgHtml.match(/var REF = \[([\s\S]*?)\];/);
  if (!refBlock) throw new Error("tg-predictor.html: var REF not found");
  for (const m of refBlock[1].matchAll(/name: "([^"]+)", tg: (-?[\d.]+)/g)) {
    const p = win.POLYMER_DB.find((q) => q.name === m[1]);
    const lib = p && parseFloat(String(p.tg).replace("\u2212", "-"));
    check("Tg predictor reference: " + m[1] + (p ? "" : " (not in library)"), parseFloat(m[2]), p ? lib : NaN, 0, "C");
  }
}

// ---- Solubility-parameter chi: flory-huggins.html ----------------------------
// The page says a 1 MPa^1/2 gap with Vref = 100 cm3/mol at room temperature gives chi ~ 0.04,
// so chi*N ~ 40 for N = 1000, twenty times the symmetric critical value of 2.
check("chi from delta gap 1 MPa^1/2, Vref 100, 298.15 K", 100 * 1 / (8.314462618 * 298.15), 0.0403, 0.0005, "");
check("chi*N for N = 1000, as multiple of chiN_c = 2", 1000 * 100 / (8.314462618 * 298.15) / 2, 20.2, 0.1, "");

// ---- Affine vs phantom: crosslink-density.html, "What to distrust" -----------
// Phantom strands carry (1 - 2/f) of the affine force, so the same data imply more of them:
// 2x from the modulus at f = 4, and ~1.7x from swelling at v2 = 0.2.
check("phantom/affine nu from modulus, f = 4", 1 / (1 - 2 / 4), 2, 1e-12, "");
check("phantom/affine nu from swelling, f = 4, v2 = 0.2", (Math.cbrt(0.2) - 0.2 / 2) / ((1 - 2 / 4) * Math.cbrt(0.2)), 1.7, 0.05, "");

// ---- Mayo-Lewis drift: copolymer-composition.html --------------------------
// MMA / n-butyl acrylate, r1 = 2.2, r2 = 0.37. The page prints a table of
// instantaneous and cumulative composition against conversion; every row of it
// is checked, because the argument the page makes is the SHAPE of that drift.
function F1(f1, r1, r2) {
  const f2 = 1 - f1;
  return (r1 * f1 * f1 + f1 * f2) / (r1 * f1 * f1 + 2 * f1 * f2 + r2 * f2 * f2);
}
function drift(r1, r2, f0, marks) {
  const dx = 1e-5;
  let f1 = f0, N = 1, n1 = f0, consumed = 0, cum = 0, mi = 0;
  const out = [];
  while (consumed < 0.95 && mi < marks.length) {
    const inst = F1(f1, r1, r2);
    n1 -= inst * dx; N -= dx; consumed += dx; cum += inst * dx;
    f1 = n1 / N;
    if (consumed >= marks[mi]) {
      out.push({ conv: marks[mi], feed: f1, inst: F1(f1, r1, r2), cum: cum / consumed });
      mi++;
    }
  }
  return out;
}
check("Mayo-Lewis F1 at f1 = 0.50 (MMA / nBA)", F1(0.5, 2.2, 0.37), 0.700, 0.001, "mole fraction");
const rows = drift(2.2, 0.37, 0.5, [0.10, 0.25, 0.50, 0.75, 0.90]);
const published = [
  { conv: 0.10, feed: 0.479, inst: 0.683, cum: 0.692 },
  { conv: 0.25, feed: 0.441, inst: 0.651, cum: 0.677 },
  { conv: 0.50, feed: 0.355, inst: 0.569, cum: 0.645 },
  { conv: 0.75, feed: 0.212, inst: 0.401, cum: 0.596 },
  { conv: 0.90, feed: 0.077, inst: 0.178, cum: 0.547 },
];
published.forEach((p, i) => {
  const r = rows[i];
  check(`drift at ${Math.round(p.conv * 100)}% conversion, feed f1`, r.feed, p.feed, 0.002);
  check(`drift at ${Math.round(p.conv * 100)}% conversion, instantaneous F1`, r.inst, p.inst, 0.002);
  check(`drift at ${Math.round(p.conv * 100)}% conversion, cumulative F1`, r.cum, p.cum, 0.002);
});
// The table's Tg column: Fox Tg of the chains forming now, from the printed F1, with the
// library's PMMA 105 C and PnBA -54 C and molar masses 100.12 (MMA) and 128.17 (nBA).
[[0.700, 28], [0.683, 25], [0.651, 19], [0.569, 5], [0.401, -17], [0.178, -40]].forEach(([F, tg]) => {
  const w1 = F * 100.12 / (F * 100.12 + (1 - F) * 128.17);
  check(`Fox Tg of instantaneous MMA/nBA chains, F1 = ${F}`, foxC([[w1, 105], [1 - w1, -54]]), tg, 0.5, "C");
});
// Styrene / MMA has an azeotrope; MMA / nBA does not, and the page says so.
const azeo = (r1, r2) => (1 - r2) / (2 - r1 - r2);
check("styrene / MMA azeotrope", azeo(0.52, 0.46), 0.529, 0.001, "f1");
check("F1 at that azeotrope equals the feed", F1(azeo(0.52, 0.46), 0.52, 0.46), 0.529, 0.001, "F1");
if (azeo(2.2, 0.37) >= 0) {
  failed++;
  cases.push({ ok: false, name: "MMA / nBA has no azeotrope (formula must go negative)", actual: azeo(2.2, 0.37), expected: "< 0", tol: 0, unit: "" });
} else {
  cases.push({ ok: true, name: "MMA / nBA has no azeotrope (formula goes negative)", actual: Number(azeo(2.2, 0.37).toPrecision(4)), expected: "< 0", tol: 0, unit: "" });
}

// ---- Flory-Rehner and rubber elasticity: crosslink-density.html ------------
// PDMS in toluene, v2 = 0.25. Both routes are published, and both were checked
// against the page's own calculator: 6,040 from swelling, 6,011 from modulus.
function mcFromSwelling(v2, V1, chi, rho) {
  const lhs = -(Math.log(1 - v2) + v2 + chi * v2 * v2);
  const rhs = V1 * (Math.pow(v2, 1 / 3) - v2 / 2);
  return rho / (lhs / rhs);           // g/mol
}
// rho in kg/m3 and R in J/(mol K) give Mc in kg/mol, so this converts. Getting
// that wrong is what the first run of this file caught - it reported 6.008
// against an expected 6011, which is the same number in the wrong unit.
function mcFromModulus(G_Pa, rho_gcm3, T_K) {
  return ((rho_gcm3 * 1000) * 8.314 * T_K / G_Pa) * 1000;   // g/mol
}
check("Flory-Rehner Mc, PDMS/toluene v2 = 0.25", mcFromSwelling(0.25, 106.3, 0.465, 0.97), 6040, 10, "g/mol");
check("modulus route Mc at G = 0.40 MPa", mcFromModulus(0.40e6, 0.97, 298.15), 6011, 5, "g/mol");
// The calculator opens on that example, so its defaults must reproduce it.
{
  const xlHtml = fs.readFileSync(path.join(__dirname, "..", "crosslink-density.html"), "utf8");
  const dv = (id) => { const m = xlHtml.match(new RegExp("id=\"" + id + "\"[^>]*value=\"([^\"]+)\"")); return m ? parseFloat(m[1]) : NaN; };
  const md = dv("xl-mdry"), ms = dv("xl-mswell"), rp = dv("xl-rhop"), rs = dv("xl-rhos");
  const v2d = (md / rp) / (md / rp + (ms - md) / rs);
  check("crosslink-density defaults: swelling route Mc", mcFromSwelling(v2d, dv("xl-v1"), dv("xl-chi"), rp), 6040, 2, "g/mol");
  check("crosslink-density defaults: modulus route Mc (E/3, 25 C)", mcFromModulus(dv("xl-mod") * 1e6 / 3, dv("xl-rhop2"), dv("xl-temp") + 273.15), 6011, 2, "g/mol");
}
// The chi sensitivity is the argument that page makes; pin both ends of it.
check("Mc at chi = 0.415", mcFromSwelling(0.25, 106.3, 0.415, 0.97), 4430, 15, "g/mol");
check("Mc at chi = 0.515", mcFromSwelling(0.25, 106.3, 0.515, 0.97), 9480, 20, "g/mol");

// ---- Free-radical kinetics: radical-kinetics.html --------------------------
// The calculator opens on the worked example, so its defaults must match it.
{
  const rkHtml = fs.readFileSync(path.join(__dirname, "..", "radical-kinetics.html"), "utf8");
  for (const [id, v] of [["rk-kp", 341], ["rk-kt", 6.0e7], ["rk-kd", 9.6e-6], ["rk-f", 0.6], ["rk-i", 0.01], ["rk-m", 8.7]]) {
    const m = rkHtml.match(new RegExp("id=\"" + id + "\"[^>]*value=\"([^\"]+)\""));
    check("radical-kinetics default " + id + " matches the worked example", m ? parseFloat(m[1]) : NaN, v, 1e-12, "");
  }
}
// Styrene with AIBN at 60 C. The published claim is not only the numbers but
// the square-root law: 4x initiator gives exactly 2x rate and half the Mn.
function frp(I, { kp = 341, kt = 6.0e7, kd = 9.63e-6, f = 0.6, M = 8.7, M0 = 104.15 } = {}) {
  const radical = Math.sqrt(f * kd * I / kt);
  const Rp = kp * M * radical;
  const nu = Rp / (2 * f * kd * I);
  const DP = 2 * nu;                       // styrene terminates by combination
  return { radical, Rp, nu, DP, Mn: DP * M0, tTo10pct: -Math.log(0.9) / (Rp / M) };
}
const a = frp(0.01), b = frp(0.04);
check("styrene/AIBN radical concentration", a.radical * 1e9, 31.0, 0.5, "nM");
check("styrene/AIBN Rp at [I] = 0.01 M", a.Rp * 1e5, 9.21, 0.05, "1e-5 mol/L/s");
check("styrene/AIBN kinetic chain length", a.nu, 797, 2, "");
check("styrene/AIBN Mn at [I] = 0.01 M", a.Mn / 1000, 166, 1, "kg/mol");
check("styrene/AIBN time to 10% conversion", a.tTo10pct / 3600, 2.77, 0.02, "h");
check("4x initiator multiplies rate by sqrt(4)", b.Rp / a.Rp, 2.00, 0.005, "x");
check("4x initiator halves Mn", b.Mn / a.Mn, 0.50, 0.005, "x");

// ---- Universal calibration: gpc-calibration.html ---------------------------
// PMMA against polystyrene standards in THF. The page prints a table of true
// vs apparent molecular weight, and argues the correction is NOT a constant.
function trueMw(Mapp, Ks, as, Kp, ap) {
  return Math.pow((Ks / Kp) * Math.pow(Mapp, 1 + as), 1 / (1 + ap));
}
const gpc = (M) => trueMw(M, 1.14e-4, 0.716, 1.28e-4, 0.69);

// The rows are read out of the page rather than restated here. A figure copied
// into this file can drift from the one on the page without either side
// complaining, which is how the 137,300 in this test outlived the 137,000 that
// replaced it on the page.
const gpcRows = [...calHtml.matchAll(
  /<tr><td class="num">([\d,]+)<\/td><td class="num">([\d,]+)<\/td><td class="num">([\d.]+)<\/td><\/tr>/g
)].map((m) => m.slice(1).map((v) => Number(v.replace(/,/g, ""))));

if (gpcRows.length !== 5) {
  failed++;
  cases.push({ ok: false, name: "GPC worked-example table has 5 rows to check", actual: gpcRows.length, expected: 5, tol: 0, unit: "rows" });
}

// The page shows three significant figures because the result is not worth
// more - shifting each alpha by 0.02 opens a band of roughly -22% to +29%.
// So the published figure must BE the 3-sf rounding of the maths, exactly.
const sf3 = (n) => Number(n.toPrecision(3));

gpcRows.forEach(([app, published, ratio]) => {
  const exact = gpc(app);
  if (sf3(exact) !== published) {
    failed++;
    cases.push({ ok: false, name: `GPC row ${app.toLocaleString()}: page prints ${published.toLocaleString()}`,
      actual: published, expected: sf3(exact), tol: 0, unit: "g/mol (3 s.f. of " + Math.round(exact) + ")" });
  }
  check(`GPC ratio published for PS-equivalent ${app}`, exact / app, ratio, 0.005, "x");
});
const lowRatio = gpc(10000) / 10000, highRatio = gpc(250000) / 250000;
check("correction ratio at 10 kg/mol", lowRatio, 1.08, 0.01, "x");
check("correction ratio at 250 kg/mol", highRatio, 1.13, 0.01, "x");
if (!(highRatio > lowRatio)) {
  failed++;
  cases.push({ ok: false, name: "correction must drift upward with molecular weight", actual: highRatio - lowRatio, expected: "> 0", tol: 0, unit: "" });
}

// ---- Slice summation: gpc-trace.html ---------------------------------------
// The trace analyser ships a demo chromatogram generated from an EXACT
// log-normal, which is the whole point of it: the right answer is known before
// the page computes anything, so the worked example can state the gap between
// the right answer and the reported one as a measurement.
//
// That only holds while the published table and the page agree. The table is
// therefore recomputed here from the same generator and the same summation,
// and compared against the figures the page prints - which are read out of the
// page, not restated, for the reason the GPC rows above were.
//
// For lnM ~ N(mu, s2): Mn = exp(mu + s2/2) and Mw/Mn = exp(s2). The WEIGHT
// distribution in lnM is Gaussian with the same s2 centred at mu + s2, and an
// RI detector reads dW/dV, so with a log-linear calibration the chromatogram
// IS that Gaussian. The first assertion below is that identity: integrate the
// untruncated trace and the summation must return the generator's own numbers.
const traceHtml = fs.readFileSync(path.join(__dirname, "..", "gpc-trace.html"), "utf8");

const TR_MN = 20000, TR_D = 1.30;
const trS2 = Math.log(TR_D);
const trMuW = Math.log(TR_MN) - trS2 / 2 + trS2;
const trM = (V) => Math.pow(10, 10.5 - 0.70 * V);

const trRows = [];
for (let V = 6.5; V <= 11.0 + 1e-9; V += 0.025) {
  const x = Math.log(trM(V));
  const g = Math.exp(-Math.pow(x - trMuW, 2) / (2 * trS2));
  trRows.push([Number(V.toFixed(3)), Number((g + 0.002 + 0.0015 * (V - 6.5)).toFixed(5))]);
}

function trBaseline(rows) {
  const k = Math.max(3, Math.round(rows.length * 0.1));
  const pts = rows.slice(0, k).concat(rows.slice(rows.length - k));
  let sx = 0, sy = 0, sxx = 0, sxy = 0;
  pts.forEach(([x, y]) => { sx += x; sy += y; sxx += x * x; sxy += x * y; });
  const m = pts.length, b = (m * sxy - sx * sy) / (m * sxx - sx * sx), a = (sy - b * sx) / m;
  return (V) => a + b * V;
}
function trAnalyse(rows, lo, hi, base) {
  let s0 = 0, sInv = 0, sM = 0;
  for (let i = lo; i <= hi; i++) {
    const V = rows[i][0], h = rows[i][1] - base(V);
    if (h <= 0) continue;
    const wLo = i === lo ? 0 : rows[i][0] - rows[i - 1][0];
    const wHi = i === hi ? 0 : rows[i + 1][0] - rows[i][0];
    const w = h * (wLo + wHi) / 2, M = trM(V);
    s0 += w; sInv += w / M; sM += w * M;
  }
  return { Mn: s0 / sInv, Mw: sM / s0, D: (sM / s0) / (s0 / sInv) };
}
function trLimits(rows, base, frac) {
  let best = -Infinity, pk = 0;
  rows.forEach((r, i) => { const h = r[1] - base(r[0]); if (h > best) { best = h; pk = i; } });
  const thr = best * frac;
  let lo = pk, hi = pk;
  while (lo > 0 && rows[lo][1] - base(rows[lo][0]) > thr) lo--;
  while (hi < rows.length - 1 && rows[hi][1] - base(rows[hi][0]) > thr) hi++;
  return [lo, hi];
}

// Read the page's own generator constants back, so CI's copy cannot drift
// from the page's without a failure. See the note above on why it is a copy.
const trConst = {
  moments: /var Mn = (\d+), D = ([\d.]+)/.exec(traceHtml),
  calibration: /Math\.pow\(10, ([\d.]+) - ([\d.]+) \* V\)/.exec(traceHtml),
  sampling: /for \(var V = ([\d.]+); V <= ([\d.]+) \+ 1e-9; V \+= ([\d.]+)\)/.exec(traceHtml),
  baseline: /\+ ([\d.]+) \+ ([\d.]+) \* \(V - ([\d.]+)\)\)\.toFixed/.exec(traceHtml),
};
const trExpect = {
  moments: ["20000", "1.30"],
  calibration: ["10.5", "0.70"],
  sampling: ["6.5", "11.0", "0.025"],
  baseline: ["0.002", "0.0015", "6.5"],
};
Object.keys(trExpect).forEach((k) => {
  const m = trConst[k];
  const got = m ? m.slice(1) : null;
  if (!got || got.join(",") !== trExpect[k].join(",")) {
    failed++;
    cases.push({
      ok: false,
      name: 'gpc-trace demo generator "' + k + '" differs from the one the published table was computed from',
      actual: got ? got.join(",") : "not found",
      expected: trExpect[k].join(","),
      tol: 0, unit: "",
    });
  }
});

const trBase = trBaseline(trRows);
const trFull = trAnalyse(trRows, 0, trRows.length - 1, trBase);

// The generator's own numbers must come back out. If this fails, either the
// summation is wrong or the demo trace no longer is what the page says it is.
check("trace analyser recovers the generator's Mn", trFull.Mn, TR_MN, 1, "g/mol");
check("trace analyser recovers the generator's Mw", trFull.Mw, TR_MN * TR_D, 1, "g/mol");
check("trace analyser recovers the generator's Đ", trFull.D, TR_D, 0.0001, "");

// Now the published table. Clipping can only ever narrow a distribution, so
// the direction of each error is itself an assertion: Mn high, Đ low, always.
const trPublished = [...traceHtml.matchAll(
  /<tr><td>[^<]*<\/td><td class="num">([\d,]+)<\/td><td class="num">([\d,]+)<\/td><td class="num">(1\.\d{4})<\/td>/g
)].map((m) => [Number(m[1].replace(/,/g, "")), Number(m[2].replace(/,/g, "")), Number(m[3])]);

if (trPublished.length !== 6) {
  failed++;
  cases.push({ ok: false, name: "gpc-trace.html worked example has 6 rows to check", actual: trPublished.length, expected: 6, tol: 0, unit: "rows" });
}

const trThresholds = [0.10, 0.05, 0.02, 0.01, 0.005];
trThresholds.forEach((f, i) => {
  const [lo, hi] = trLimits(trRows, trBase, f);
  const r = trAnalyse(trRows, lo, hi, trBase);
  const pub = trPublished[i];
  if (!pub) return;
  if (sf3(r.Mn) !== pub[0] || sf3(r.Mw) !== pub[1]) {
    failed++;
    cases.push({ ok: false, name: "gpc-trace row " + (f * 100) + "%: page prints Mn " + pub[0] + ", Mw " + pub[1],
      actual: pub[0] + "/" + pub[1], expected: sf3(r.Mn) + "/" + sf3(r.Mw), tol: 0, unit: "g/mol" });
  }
  check("gpc-trace Đ published at " + (f * 100) + "%", r.D, pub[2], 0.00005, "");
  // Direction, not just magnitude.
  if (!(r.Mn > TR_MN && r.D < TR_D)) {
    failed++;
    cases.push({ ok: false, name: "clipping at " + (f * 100) + "% must raise Mn and lower Đ",
      actual: "Mn " + Math.round(r.Mn) + ", Đ " + r.D.toFixed(4), expected: "Mn > 20000, Đ < 1.3", tol: 0, unit: "" });
  }
});

// And the claim the page argues from: Đ takes roughly twice the hit Mn does.
const tr2 = trAnalyse(trRows, ...trLimits(trRows, trBase, 0.10), trBase);
const ratio = Math.abs(tr2.D / TR_D - 1) / Math.abs(tr2.Mn / TR_MN - 1);
check("Đ error is about twice the Mn error at 10%", ratio, 1.95, 0.25, "x");

// ---- Converted dispersity: gpc-calibration.html ----------------------------
// Both moments go through the same transform, so the ratio between them has a
// closed form containing no K: D_true = D_app^((1+a_std)/(1+a_sample)). The page
// prints that expression and reasons from it that an error in either K shifts
// every molecular weight while leaving dispersity exactly alone. If the
// conversion ever stopped obeying it, the page would be arguing from an
// identity that no longer holds.
const dispClosed = (Dapp, as, ap) => Math.pow(Dapp, (1 + as) / (1 + ap));
const dispConverted = (Mn, Mw, Ks, as, Kp, ap) =>
  trueMw(Mw, Ks, as, Kp, ap) / trueMw(Mn, Ks, as, Kp, ap);

check("converted Đ matches the closed form",
  dispConverted(35000, 45500, 1.14e-4, 0.716, 1.28e-4, 0.69),
  dispClosed(45500 / 35000, 0.716, 0.69), 1e-9, "");
check("page's worked example: Đ 1.30 converts to 1.305",
  dispConverted(35000, 45500, 1.14e-4, 0.716, 1.28e-4, 0.69), 1.305, 0.0005, "");
check("page's broad-sample case: Đ 5.0 at alpha 0.60 converts to 5.6",
  dispClosed(5.0, 0.716, 0.60), 5.62, 0.01, "");

// K independence, stated on the page as the reason Đ is the one number here a
// reader can take at face value. Two wildly different K pairs, same Đ.
check("Đ is untouched by K",
  dispConverted(35000, 45500, 9.9e-4, 0.716, 0.13e-4, 0.69) -
  dispConverted(35000, 45500, 1.14e-4, 0.716, 1.28e-4, 0.69), 0, 1e-12, "");

// And the sensitivity claim the band is built on: alpha beats K by more than 2x.
const mBase = trueMw(35000, 1.14e-4, 0.716, 1.28e-4, 0.69);
const dAlpha = Math.abs(trueMw(35000, 1.14e-4, 0.716, 1.28e-4, 0.71) / mBase - 1);
const dK = Math.abs(trueMw(35000, 1.14e-4, 0.716, 1.408e-4, 0.69) / mBase - 1);
check("0.02 in alpha moves M by", 100 * dAlpha, 11.6, 0.2, "%");
check("10% in K moves M by", 100 * dK, 5.5, 0.2, "%");
if (!(dAlpha > 2 * dK)) {
  failed++;
  cases.push({ ok: false, name: "alpha must dominate K, which is why the band perturbs only alpha",
    actual: (dAlpha / dK).toFixed(2), expected: "> 2", tol: 0, unit: "x" });
}

// ---- Glossary: Beaman-Boyer statistics from the library -------------------
// The glossary quotes the Tg/Tm (K) ratio across polymer-data.js; recompute it
// so the sentence cannot go stale the way a hand-typed count did (PR #445).
{
  const g = fs.readFileSync(path.join(__dirname, "..", "glossary.html"), "utf8");
  const w = {};
  new Function("window", fs.readFileSync(path.join(__dirname, "..", "polymer-data.js"), "utf8"))(w);
  const r2 = (x) => Math.round(x * 100) / 100;   // the sentence quotes two decimals
  const num = (v) => { const m = /(-?\d+(?:\.\d+)?)/.exec(String(v == null ? "" : v).replace(/\u2212/g, "-")); return m ? +m[1] : null; };
  const q = w.POLYMER_DB.map((p) => [num(p.tg), num(p.tm)]).filter(([a, b]) => a != null && b != null && b > a)
    .map(([a, b]) => (a + 273.15) / (b + 273.15)).sort((x, y) => x - y);
  const m = /The (\d+) polymers in this site&rsquo;s library that carry both values give ratios from ([\d.]+) to ([\d.]+), median ([\d.]+)/.exec(g);
  check("Beaman-Boyer: polymers with both Tg and Tm", q.length, m ? +m[1] : NaN, 0, "");
  check("Beaman-Boyer: lowest Tg/Tm (2 dp, as quoted)", r2(q[0]), m ? +m[2] : NaN, 0, "");
  check("Beaman-Boyer: highest Tg/Tm (2 dp, as quoted)", r2(q[q.length - 1]), m ? +m[3] : NaN, 0, "");
  check("Beaman-Boyer: median Tg/Tm (2 dp, as quoted)", r2(q[Math.floor(q.length / 2)]), m ? +m[4] : NaN, 0, "");
}

// ---- Distribution simulator: mwd-simulator.html ----------------------------
const mwdHtml = fs.readFileSync(path.join(__dirname, "..", "mwd-simulator.html"), "utf8");

function lnGammaC(z) {
  const L = [0.99999999999980993, 676.5203681218851, -1259.1392167224028,
    771.32342877765313, -176.61502916214059, 12.507343278686905,
    -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7];
  if (z < 0.5) return Math.log(Math.PI / Math.sin(Math.PI * z)) - lnGammaC(1 - z);
  z -= 1;
  let x = L[0];
  for (let i = 1; i < 9; i++) x += L[i] / (z + i);
  const t = z + 7.5;
  return 0.5 * Math.log(2 * Math.PI) + (z + 0.5) * Math.log(t) - t + Math.log(x);
}
// Weight fraction per unit ln M, the form the page plots and integrates.
function szW(M, Mn, k) {
  if (!(M > 0)) return 0;
  const y = k * M / Mn;
  if (y > 700) return 0;
  const lnw = (k + 1) * Math.log(y) - y - lnGammaC(k + 1);
  return lnw < -700 ? 0 : Math.exp(lnw);
}

const MWD_DL = 0.01;
const MWD_GRID = [];
for (let l = Math.log(10); l <= Math.log(2e8); l += MWD_DL) MWD_GRID.push(Math.exp(l));

function mwdMoments(w) {
  let s0 = 0, sInv = 0, sM = 0, sM2 = 0;
  for (let i = 0; i < MWD_GRID.length; i++) {
    if (!(w[i] > 0)) continue;
    const M = MWD_GRID[i], m = w[i] * MWD_DL;
    s0 += m; sInv += m / M; sM += m * M; sM2 += m * M * M;
  }
  return { Mn: s0 / sInv, Mw: sM / s0, Mz: sM2 / sM, D: (sM / s0) / (s0 / sInv) };
}

// 1. k = 1/(D-1) must give back D. Three decades of dispersity.
[1.02, 1.05, 1.30, 1.50].forEach((D) => {
  const m = mwdMoments(MWD_GRID.map((M) => szW(M, 20024, 1 / (D - 1))));
  check("Schulz-Zimm with k = 1/(D-1) returns D = " + D, m.D, D, 0.0005, "");
});
// k = 1 is the Flory most-probable distribution: D = 2 and Mz/Mw = 3/2 exactly.
{
  const m = mwdMoments(MWD_GRID.map((M) => szW(M, 20024, 1)));
  check("Flory most-probable (k=1) has D = 2", m.D, 2, 0.001, "");
  check("Flory most-probable (k=1) has Mz/Mw = 1.5", m.Mz / m.Mw, 1.5, 0.001, "");
}
// The prose pairs two routes to the same D: a lower C_ex, or 20% dead chains at
// C_ex = 20 (the page computes 1.242 for the latter at its defaults, DP 200,
// p 0.90). It said "about 4", which gives 1.311; the C_ex it quotes must land
// within 0.02 of 1.242 under the page's own living-chain equation.
{
  const mm = /once by dropping C<sub>ex<\/sub> to about (\d+(?:\.\d+)?)/.exec(mwdHtml);
  const cex = mm ? parseFloat(mm[1]) : NaN, dpn = 200 * 0.9, p = 0.9;
  check("MWD prose: the quoted C_ex reproduces D ~ 1.24", 1 + 1 / dpn + (2 - p) / (p * cex), 1.242, 0.02, "");
}

// 2. Band broadening multiplies dispersity by exp(sigma^2), independent of the
//    sample. That independence is the claim the page's table rests on, so it is
//    checked ACROSS samples rather than at one.
function mwdBroaden(w, sigma) {
  const half = Math.ceil(4 * sigma / MWD_DL), kern = [];
  let ks = 0;
  for (let i = -half; i <= half; i++) {
    const v = Math.exp(-(i * MWD_DL) * (i * MWD_DL) / (2 * sigma * sigma));
    kern.push(v); ks += v;
  }
  return w.map((_, i) => {
    let acc = 0;
    for (let j = -half; j <= half; j++) {
      const ix = i + j;
      if (ix >= 0 && ix < w.length) acc += w[ix] * kern[j + half];
    }
    return acc / ks;
  });
}
function logNormalW(D) {
  const s2 = Math.log(D), muW = Math.log(20024) + s2 / 2;
  return MWD_GRID.map((M) => Math.exp(-Math.pow(Math.log(M) - muW, 2) / (2 * s2)));
}
[0.10, 0.20].forEach((sig) => {
  [1.02, 1.30, 2.00].forEach((Dt) => {
    const m = mwdMoments(mwdBroaden(logNormalW(Dt), sig));
    check("broadening sigma " + sig + " on D " + Dt + " gives D*exp(s^2)",
      m.D / Dt, Math.exp(sig * sig), 0.002, "x");
  });
});

// The published table, read out of the page rather than restated here.
const mwdTable = [...mwdHtml.matchAll(
  /<tr><td>(1\.\d\d|2\.00)<\/td><td class="num">(\d\.\d{3})<\/td><td class="num">[\d.]+<\/td><td class="num">[\d.]+<\/td><td class="num">(\d+)%<\/td><\/tr>/g
)].map((m) => [Number(m[1]), Number(m[2]), Number(m[3])]);
if (mwdTable.length !== 5) {
  failed++;
  cases.push({ ok: false, name: "mwd-simulator broadening table has 5 rows", actual: mwdTable.length, expected: 5, tol: 0, unit: "rows" });
}
const MWD_SIGMA = 0.20, MWD_FACTOR = Math.exp(MWD_SIGMA * MWD_SIGMA);
mwdTable.forEach(([Dtrue, Dobs, infl]) => {
  check("published D_obs for true D " + Dtrue, Dtrue * MWD_FACTOR, Dobs, 0.0006, "");
  check("published excess inflation for true D " + Dtrue,
    ((Dtrue * MWD_FACTOR - 1) / (Dtrue - 1) - 1) * 100, infl, 0.6, "%");
});

// 3. The dead-chain figures quoted in prose. The sweep is floored at one
//    monomer unit; without that floor the number-average of the dead population
//    diverges logarithmically and the answer moves with the grid, which is how
//    the prose and the page disagreed the first time.
function mwdWithDead(Dliving, fDead, dpn, M0, NX) {
  const k = 1 / (Dliving - 1), Mn = M0 * dpn;
  const live = MWD_GRID.map((M) => szW(M, Mn, k));
  const dead = new Array(MWD_GRID.length).fill(0);
  const xFloor = Math.min(0.5, 1 / dpn);
  for (let j = 0; j < NX; j++) {
    const x = xFloor + (1 - xFloor) * (j + 0.5) / NX;
    for (let i = 0; i < MWD_GRID.length; i++) dead[i] += szW(MWD_GRID[i], Mn * x, k) / NX;
  }
  const num = (w) => {
    const n = w.map((v, i) => v / MWD_GRID[i]);
    let t = 0;
    for (let i = 0; i < n.length; i++) t += n[i] * MWD_DL;
    return n.map((v) => v / t);
  };
  const nl = num(live), nd = num(dead);
  return {
    live: mwdMoments(live),
    total: mwdMoments(MWD_GRID.map((M, i) => ((1 - fDead) * nl[i] + fDead * nd[i]) * M)),
  };
}
{
  const r = mwdWithDead(1.05, 0.10, 200, 100.12, 120);
  check("10% dead chains takes D from 1.05 to", r.total.D, 1.131, 0.001, "");
  check("10% dead chains drops Mn by", (1 - r.total.Mn / r.live.Mn) * 100, 8.1, 0.15, "%");
  check("10% dead chains barely touches Mw", (1 - r.total.Mw / r.live.Mw) * 100, 1.0, 0.15, "%");
  // The floor is what makes that stable. Re-run with 4x the conversion slices:
  // the answer must not move, or the model is reporting its own discretisation.
  const fine = mwdWithDead(1.05, 0.10, 200, 100.12, 480);
  check("dead-chain result is converged in NX", fine.total.D, r.total.D, 0.002, "");
}

// 4. The living-chain dispersity must still be the dispersity predictor's
//    equation. Two pages describing one reaction have to describe it the same
//    way; if they ever diverge, nobody can tell which is wrong from the outside.
const dispHtml = fs.readFileSync(path.join(__dirname, "..", "dispersity-predictor.html"), "utf8");
const sharedTerm = "C * (2 / p - 1)";
if (dispHtml.indexOf(sharedTerm) === -1) {
  failed++;
  cases.push({ ok: false, name: "dispersity-predictor.html no longer contains the shared exchange term",
    actual: "not found", expected: sharedTerm, tol: 0, unit: "" });
}
if (mwdHtml.indexOf("1 + 1 / dpn + C * (2 / p - 1)") === -1) {
  failed++;
  cases.push({ ok: false, name: "mwd-simulator.html no longer uses the predictor's dispersity equation",
    actual: "not found", expected: "1 + 1 / dpn + C * (2 / p - 1)", tol: 0, unit: "" });
}
// The floor itself has to still be in the page. CI re-implements the sweep, so
// deleting the floor there would leave these checks passing against a model the
// page no longer runs - and the symptom would be a dispersity that quietly
// depends on the grid again.
if (mwdHtml.indexOf("var xFloor = Math.min(0.5, 1 / dpn);") === -1) {
  failed++;
  cases.push({ ok: false, name: "mwd-simulator.html lost the one-monomer floor on the dead-chain sweep",
    actual: "not found", expected: "var xFloor = Math.min(0.5, 1 / dpn);", tol: 0, unit: "" });
}

// And numerically, at the page's own defaults.
check("living D at DP 200, p 0.9, Cex 20", 1 + 1 / 180 + (1 / 20) * (2 / 0.9 - 1), 1.0667, 0.0002, "");

// ---- Flory-Huggins: flory-huggins.html -------------------------------------
const fhHtml = fs.readFileSync(path.join(__dirname, "..", "flory-huggins.html"), "utf8");

const fhF = (p, N1, N2, x) => (p / N1) * Math.log(p) + ((1 - p) / N2) * Math.log(1 - p) + x * p * (1 - p);
const fhMu1 = (p, N1, N2, x) => Math.log(p) + (1 - N1 / N2) * (1 - p) + x * N1 * (1 - p) * (1 - p);
const fhMu2 = (p, N1, N2, x) => Math.log(1 - p) + (1 - N2 / N1) * p + x * N2 * p * p;
const fhChiSp = (p, N1, N2) => 0.5 * (1 / (N1 * p) + 1 / (N2 * (1 - p)));
const fhChiC = (N1, N2) => 0.5 * Math.pow(1 / Math.sqrt(N1) + 1 / Math.sqrt(N2), 2);
const fhPhiC = (N1, N2) => Math.sqrt(N2) / (Math.sqrt(N1) + Math.sqrt(N2));

// The three textbook limits of one expression.
check("chi_c for two small molecules (N=1)", fhChiC(1, 1), 2, 1e-12, "");
check("phi_c for two small molecules", fhPhiC(1, 1), 0.5, 1e-12, "");
check("chi_c for a symmetric blend is 2/N", fhChiC(1000, 1000), 2 / 1000, 1e-15, "");
check("chi_c for a long polymer in solvent tends to 1/2", fhChiC(1, 1e8), 0.5, 1e-3, "");

// The closed form must BE the minimum of the spinodal curve. Independent route.
[[1, 1], [1, 500], [100, 400], [1000, 1000], [50, 5000]].forEach(([N1, N2]) => {
  let best = Infinity, at = 0;
  for (let i = 1; i < 200000; i++) {
    const p = i / 200000;
    const c = fhChiSp(p, N1, N2);
    if (c < best) { best = c; at = p; }
  }
  check("spinodal minimum = chi_c for N " + N1 + "/" + N2, best, fhChiC(N1, N2), 1e-7, "");
  check("spinodal minimum sits at phi_c for N " + N1 + "/" + N2, at, fhPhiC(N1, N2), 1e-4, "");
});

// The binodal, by the page's own method: lower convex hull then Newton polish.
function fhGrid(n) {
  const g = [];
  for (let i = 1; i < n; i++) g.push(1 / (1 + Math.exp(-(-18 + 36 * i / n))));
  return g;
}
const FH_GRID = fhGrid(3000);
function fhBinodal(N1, N2, chi) {
  if (!(chi > fhChiC(N1, N2))) return null;
  const F = FH_GRID.map((p) => fhF(p, N1, N2, chi));
  const hull = [];
  for (let i = 0; i < FH_GRID.length; i++) {
    while (hull.length >= 2) {
      const p1 = hull[hull.length - 2], p2 = hull[hull.length - 1];
      if ((p2[1] - p1[1]) * (FH_GRID[i] - p1[0]) - (F[i] - p1[1]) * (p2[0] - p1[0]) >= 0) hull.pop();
      else break;
    }
    hull.push([FH_GRID[i], F[i], i]);
  }
  let best = null, width = 0;
  for (let i = 0; i + 1 < hull.length; i++) {
    if (hull[i + 1][2] - hull[i][2] > 1 && hull[i + 1][0] - hull[i][0] > width) {
      width = hull[i + 1][0] - hull[i][0];
      best = [hull[i][0], hull[i + 1][0]];
    }
  }
  if (!best) return null;
  let a = best[0], b = best[1];
  const G = (x, y) => [fhMu1(x, N1, N2, chi) - fhMu1(y, N1, N2, chi), fhMu2(x, N1, N2, chi) - fhMu2(y, N1, N2, chi)];
  for (let it = 0; it < 80; it++) {
    const f0 = G(a, b);
    if (!isFinite(f0[0]) || !isFinite(f0[1])) break;
    if (Math.abs(f0[0]) < 1e-14 && Math.abs(f0[1]) < 1e-14) break;
    const ha = Math.max(1e-13, a * 1e-7), hb = Math.max(1e-13, (1 - b) * 1e-7);
    const fa = G(a + ha, b), fb = G(a, b + hb);
    const J00 = (fa[0] - f0[0]) / ha, J01 = (fb[0] - f0[0]) / hb;
    const J10 = (fa[1] - f0[1]) / ha, J11 = (fb[1] - f0[1]) / hb;
    const det = J00 * J11 - J01 * J10;
    if (!isFinite(det) || det === 0) break;
    const da = -(f0[0] * J11 - f0[1] * J01) / det;
    const db = -(-f0[0] * J10 + f0[1] * J00) / det;
    let t = 1;
    while (t > 1e-12 && (a + t * da <= 0 || b + t * db >= 1 || a + t * da >= b + t * db)) t /= 2;
    if (t <= 1e-12) break;
    a += t * da; b += t * db;
  }
  return a < b ? [a, b] : null;
}

// A symmetric pair must coexist at compositions summing to exactly 1. This is
// the check that catches a solver sitting on the trivial a = b root, which
// would also "sum to 1" - so the separation is asserted too.
[1.05, 1.5, 3, 8].forEach((mult) => {
  const N = 1000, chi = fhChiC(N, N) * mult;
  const b = fhBinodal(N, N, chi);
  if (!b) {
    failed++;
    cases.push({ ok: false, name: "symmetric binodal at chi/chi_c " + mult, actual: "none", expected: "a pair", tol: 0, unit: "" });
    return;
  }
  check("symmetric binodal pair sums to 1 at chi/chi_c " + mult, b[0] + b[1], 1, 1e-12, "");
  if (!(b[1] - b[0] > 0.01)) {
    failed++;
    cases.push({ ok: false, name: "binodal at chi/chi_c " + mult + " collapsed onto the critical point",
      actual: (b[1] - b[0]).toExponential(2), expected: "> 0.01 apart", tol: 0, unit: "" });
  }
});

// Binodal outside spinodal, across the cases that broke the earlier solvers.
function fhSpinRoots(N1, N2, chi) {
  const pc = fhPhiC(N1, N2);
  let lo = 1e-300, hi = pc, i, m;
  for (i = 0; i < 400; i++) {
    m = Math.exp((Math.log(lo) + Math.log(hi)) / 2);
    if (fhChiSp(m, N1, N2) > chi) lo = m; else hi = m;
  }
  const left = hi;
  lo = pc; hi = 1 - 1e-15;
  for (i = 0; i < 400; i++) {
    m = (lo + hi) / 2;
    if (fhChiSp(m, N1, N2) < chi) lo = m; else hi = m;
  }
  return [left, lo];
}
[[200, 800], [100, 1000], [1, 500], [1, 10000], [50, 5000]].forEach(([N1, N2]) => {
  [1.05, 1.5, 3].forEach((mult) => {
    const chi = fhChiC(N1, N2) * mult;
    const b = fhBinodal(N1, N2, chi), sp = fhSpinRoots(N1, N2, chi);
    if (!b) {
      failed++;
      cases.push({ ok: false, name: "binodal for N " + N1 + "/" + N2 + " at chi/chi_c " + mult, actual: "none", expected: "a pair", tol: 0, unit: "" });
      return;
    }
    if (!(b[0] < sp[0] && b[1] > sp[1])) {
      failed++;
      cases.push({ ok: false, name: "binodal must lie outside the spinodal, N " + N1 + "/" + N2 + " at chi/chi_c " + mult,
        actual: b[0].toExponential(2) + "/" + b[1].toFixed(6), expected: "outside " + sp[0].toExponential(2) + "/" + sp[1].toFixed(6), tol: 0, unit: "" });
    }
  });
});

// And below chi_c there must be no tie-line at all.
[[1000, 1000], [1, 500], [200, 800]].forEach(([N1, N2]) => {
  if (fhBinodal(N1, N2, fhChiC(N1, N2) * 0.9)) {
    failed++;
    cases.push({ ok: false, name: "no phase separation below chi_c for N " + N1 + "/" + N2,
      actual: "found a tie-line", expected: "none", tol: 0, unit: "" });
  }
});

// CI runs its own copy of the binodal solver, so the page could switch back to
// a naive Newton solve - which converges on the trivial a = b root and silently
// reports every mixture as miscible - without any of this failing. Require the
// page to still carry the hull construction that makes that impossible.
["function binodal(", "lower convex hull", "hull.pop()"].forEach((needle) => {
  if (fhHtml.indexOf(needle) === -1) {
    failed++;
    cases.push({ ok: false, name: "flory-huggins.html lost its convex-hull binodal (missing: " + needle + ")",
      actual: "not found", expected: needle, tol: 0, unit: "" });
  }
});

// The published 2/N table, read out of the page.
const fhTable = [...fhHtml.matchAll(/<tr><td>([\d,]+)<\/td><td class="num">([\d.]+)<\/td>/g)]
  .map((m) => [Number(m[1].replace(/,/g, "")), Number(m[2])]);
if (fhTable.length !== 4) {
  failed++;
  cases.push({ ok: false, name: "flory-huggins 2/N table has 4 rows", actual: fhTable.length, expected: 4, tol: 0, unit: "rows" });
}
fhTable.forEach(([N, chic]) => check("published chi_c for symmetric N = " + N, fhChiC(N, N), chic, 1e-9, ""));

// The diblock contrast the page argues from: a blend of two N/2 homopolymers
// demixes at chi*N = 4, the diblock orders at 10.495, so the diblock needs
// 2.62x more. If either number moves the sentence stops being true.
check("blend of two N/2 chains demixes at chi*N", fhChiC(500, 500) * 1000, 4, 1e-12, "");
check("diblock needs this much more than the blend", 10.495 / 4, 2.62, 0.005, "x");
if (fhHtml.indexOf("10.495") === -1) {
  failed++;
  cases.push({ ok: false, name: "flory-huggins.html no longer states the ODT value", actual: "not found", expected: "10.495", tol: 0, unit: "" });
}

// ---- Time-temperature superposition: tts-master-curve.html -----------------
const ttsHtml = fs.readFileSync(path.join(__dirname, "..", "tts-master-curve.html"), "utf8");

const TTS_C1 = 12.5, TTS_C2 = 65.0, TTS_TREF = 373.15;
const ttsLogA = (T) => -TTS_C1 * (T - TTS_TREF) / (TTS_C2 + (T - TTS_TREF));

// The same generator the page ships, at the same settings.
const ttsSets = [];
for (let T = TTS_TREF - 15; T <= TTS_TREF + 60.001; T += 5) {
  const la = ttsLogA(T), pts = [];
  for (let lw = -2; lw <= 2.0001; lw += 0.2) {
    pts.push([lw, 5.5 + 2.6 / (1 + Math.exp(-((lw + la) + 1.5) / 2.2))]);
  }
  ttsSets.push({ T: Number(T.toFixed(2)), pts: pts });
}

function ttsResid(A, B, sh) {
  const xs = A.map((p) => p[0]), ys = A.map((p) => p[1]);
  let n = 0, acc = 0;
  for (const p of B) {
    const x = p[0] + sh;
    if (x < xs[0] || x > xs[xs.length - 1]) continue;
    let lo = 0, hi = xs.length - 1;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (xs[mid] <= x) lo = mid; else hi = mid; }
    const i = lo;
    const d = xs[i + 1] - xs[i];
    const t = d === 0 ? 0 : (x - xs[i]) / d;
    acc += Math.pow(p[1] - (ys[i] + t * (ys[i + 1] - ys[i])), 2);
    n++;
  }
  const need = Math.max(5, Math.floor(Math.min(A.length, B.length) * 0.5));
  return n < need ? Infinity : acc / n;
}
function ttsPairShift(A, B) {
  const lo = A[0][0] - B[B.length - 1][0], hi = A[A.length - 1][0] - B[0][0];
  let best = null, bv = Infinity;
  // Mirrors the page: a 400-step coarse pass, then ternary refinement.
  const STEPS = 400;
  for (let i = 0; i <= STEPS; i++) {
    const sh = lo + (hi - lo) * i / STEPS;
    const v = ttsResid(A, B, sh);
    if (v < bv) { bv = v; best = sh; }
  }
  if (best === null || !isFinite(bv)) return null;
  let a = best - (hi - lo) / STEPS, b = best + (hi - lo) / STEPS;
  for (let i = 0; i < 200; i++) {
    const m1 = a + (b - a) / 3, m2 = b - (b - a) / 3;
    if (ttsResid(A, B, m1) < ttsResid(A, B, m2)) b = m2; else a = m1;
  }
  return (a + b) / 2;
}
function ttsFit(iRef) {
  const shifts = new Array(ttsSets.length).fill(null);
  shifts[iRef] = 0;
  let i;
  for (i = iRef - 1; i >= 0; i--) {
    const d = ttsPairShift(ttsSets[i + 1].pts, ttsSets[i].pts);
    if (d === null) break;
    shifts[i] = shifts[i + 1] + d;
  }
  for (i = iRef + 1; i < ttsSets.length; i++) {
    const d = ttsPairShift(ttsSets[i - 1].pts, ttsSets[i].pts);
    if (d === null) break;
    shifts[i] = shifts[i - 1] + d;
  }
  const Tref = ttsSets[iRef].T;
  let sx = 0, sy = 0, sxx = 0, sxy = 0, n = 0;
  ttsSets.forEach((S, ix) => {
    const dT = S.T - Tref;
    if (Math.abs(dT) < 1e-9 || shifts[ix] === null) return;
    const x = 1 / dT, y = 1 / shifts[ix];
    sx += x; sy += y; sxx += x * x; sxy += x * y; n++;
  });
  const slope = (n * sxy - sx * sy) / (n * sxx - sx * sx);
  const icpt = (sy - slope * sx) / n;
  return { C1: -1 / icpt, C2: slope / icpt, shifts: shifts, Tref: Tref, unshifted: shifts.filter((v) => v === null).length };
}

// Every sweep must shift. A version of this that silently dropped the ones it
// could not align would still fit a plausible-looking WLF to what remained.
{
  const iGen = ttsSets.findIndex((S) => Math.abs(S.T - TTS_TREF) < 1e-9);
  const r = ttsFit(iGen);
  check("every demo sweep shifts", r.unshifted, 0, 0, "unshifted");
  check("TTS recovers the generating C1", r.C1, TTS_C1, 0.02, "");
  check("TTS recovers the generating C2", r.C2, TTS_C2, 0.15, "K");
  // And every individual shift factor, not just the fitted summary - a fit can
  // absorb a lot of per-point error.
  let worst = 0;
  ttsSets.forEach((S, ix) => {
    if (r.shifts[ix] === null) return;
    worst = Math.max(worst, Math.abs(r.shifts[ix] - ttsLogA(S.T)));
  });
  check("worst individual shift factor error", worst, 0, 0.01, "decades");
}

// The reference conversion the page argues from, exactly, and the published
// table of it.
const ttsConv = (d) => ({ C1: TTS_C1 * TTS_C2 / (TTS_C2 + d), C2: TTS_C2 + d });
[0, 10, 25].forEach((d) => {
  const iRef = ttsSets.findIndex((S) => Math.abs(S.T - (TTS_TREF + d)) < 1e-9);
  if (iRef < 0) return;
  const r = ttsFit(iRef), e = ttsConv(d);
  check("TTS C1 at reference +" + d + " K", r.C1, e.C1, Math.max(0.08, e.C1 * 0.012), "");
  check("TTS C2 at reference +" + d + " K", r.C2, e.C2, Math.max(0.3, e.C2 * 0.012), "K");
});
// C1*C2 is invariant under a change of reference. This is the content-bearing
// part of the identity, so it is asserted directly rather than inferred.
[0, 10, 25, -10].forEach((d) => {
  const e = ttsConv(d);
  check("C1*C2 is invariant at reference shift " + d, e.C1 * e.C2, TTS_C1 * TTS_C2, 1e-9, "");
});

// The published reference table.
const ttsTable = [...ttsHtml.matchAll(
  /<tr><td>([\d.]+) K[^<]*<\/td><td class="num">([\d.]+)<\/td><td class="num">([\d.]+)<\/td><td class="num">([\d.]+)<\/td><td class="num">([\d.]+)<\/td><\/tr>/g
)].map((m) => m.slice(1).map(Number));
if (ttsTable.length !== 3) {
  failed++;
  cases.push({ ok: false, name: "tts-master-curve reference table has 3 rows", actual: ttsTable.length, expected: 3, tol: 0, unit: "rows" });
}
ttsTable.forEach(([T, , , c1ex, c2ex]) => {
  const e = ttsConv(T - TTS_TREF);
  check("published exact C1 at " + T + " K", e.C1, c1ex, 0.006, "");
  check("published exact C2 at " + T + " K", e.C2, c2ex, 0.06, "K");
});

// The apparent activation energy the page quotes for the universal constants.
// Ea = 2.303 R C1 C2 T^2 / (C2 + dT)^2.
{
  const R = 8.314, uC1 = 17.44, uC2 = 51.6, Tg = 373;
  const Ea = (dT) => 2.303 * R * uC1 * uC2 * (Tg + dT) * (Tg + dT) / Math.pow(uC2 + dT, 2) / 1000;
  check("apparent Ea at Tg with universal constants", Ea(0), 900, 12, "kJ/mol");
  check("apparent Ea at Tg+50", Ea(50), 300, 12, "kJ/mol");
  // The page's claim is the RATIO - a threefold fall over 50 K.
  check("Ea falls threefold over 50 K", Ea(0) / Ea(50), 3.0, 0.15, "x");
}

// The coarse pass was 3000 steps with a linear-scan interpolation, which cost
// 569 ms per keystroke on a desktop. 400 steps with a binary search is 8 ms and
// returns the same constants to the published precision. Require both halves
// to stay, since either one alone would bring most of the lag back.
if (ttsHtml.indexOf("var STEPS = 400;") === -1 || ttsHtml.indexOf("var mid = (lo + hi) >> 1;") === -1) {
  failed++;
  cases.push({ ok: false, name: "tts-master-curve.html lost the fast shift search (400-step pass + binary interpolation)",
    actual: "not found", expected: "STEPS = 400 and binary search", tol: 0, unit: "" });
}

// CI runs its own copy of the shifting algorithm, so require the page to still
// shift onto the NEIGHBOUR. Shifting onto the accumulated master curve is the
// bug this replaced, and it produced shift factors sitting on the search bound.
if (ttsHtml.indexOf("pairShift(work[i + 1].pts, work[i].pts)") === -1 ||
    ttsHtml.indexOf("pairShift(work[i - 1].pts, work[i].pts)") === -1) {
  failed++;
  cases.push({ ok: false, name: "tts-master-curve.html no longer shifts onto the adjacent sweep",
    actual: "not found", expected: "pairwise shifting", tol: 0, unit: "" });
}

// ---- Network formation: network-formation.html -----------------------------
const nfHtml = fs.readFileSync(path.join(__dirname, "..", "network-formation.html"), "utf8");

// E[f-1] averaged over GROUPS, not molecules - the recursion arrives through a
// group, so a trifunctional monomer gets three chances to be entered.
const nfExpected = (list) => {
  const tot = list.reduce((a, c) => a + c.groups, 0);
  return list.reduce((a, c) => a + (c.groups / tot) * (c.f - 1), 0);
};
const nfComp = (f, n) => ({ f: f, n: n, groups: f * n, M: 100 });

function nfSolve(A, B, pA, pB) {
  const aTot = A.reduce((a, c) => a + c.groups, 0);
  const bTot = B.reduce((a, c) => a + c.groups, 0);
  let PA = 0, PB = 0;
  for (let i = 0; i < 20000; i++) {
    const nA = (1 - pA) + pA * B.reduce((a, c) => a + (c.groups / bTot) * Math.pow(PB, c.f - 1), 0);
    const nB = (1 - pB) + pB * A.reduce((a, c) => a + (c.groups / aTot) * Math.pow(PA, c.f - 1), 0);
    if (Math.abs(nA - PA) < 1e-15 && Math.abs(nB - PB) < 1e-15) { PA = nA; PB = nB; break; }
    PA = nA; PB = nB;
  }
  return { PA: Math.min(1, PA), PB: Math.min(1, PB) };
}

// 1. Reduction to Flory-Stockmayer, balanced stoichiometry.
[[3, 2], [4, 2], [5, 2], [3, 3], [4, 4], [6, 2]].forEach(([f, g]) => {
  const A = [nfComp(f, 1)], B = [nfComp(g, f / g)];
  const prod = nfExpected(A) * nfExpected(B);
  const pc = Math.sqrt(1 / prod);
  check("A" + f + "+B" + g + " gels at the Flory-Stockmayer point", pc, 1 / Math.sqrt((f - 1) * (g - 1)), 1e-12, "");
});
// A2 + B2 has a branching product of exactly 1: no gel at any conversion.
{
  const A = [nfComp(2, 1)], B = [nfComp(2, 1)];
  check("A2+B2 branching product is exactly 1", nfExpected(A) * nfExpected(B), 1, 1e-15, "");
}

// 2. A MIXTURE of functionalities, which is the reason this page exists. Group
//    weighting is what makes it right; molecule weighting would give a
//    different and wrong answer, so both are computed and required to differ.
{
  // Two-thirds triol, one-third diol, by moles, cured with a diisocyanate.
  const A = [nfComp(3, 2), nfComp(2, 1)];
  const B = [nfComp(2, 4)];   // 8 A groups, 8 B groups
  const byGroup = nfExpected(A);
  const molTot = A.reduce((a, c) => a + c.n, 0);
  const byMolecule = A.reduce((a, c) => a + (c.n / molTot) * (c.f - 1), 0);
  // 6 of 8 A groups are on the triol: E[f-1] = 6/8*2 + 2/8*1 = 1.75
  check("mixed functionality E[f-1] weighted by groups", byGroup, 1.75, 1e-12, "");
  check("weighting by molecules instead would give", byMolecule, 5 / 3, 1e-12, "");
  if (Math.abs(byGroup - byMolecule) < 1e-6) {
    failed++;
    cases.push({ ok: false, name: "the group/molecule weighting distinction collapsed - the test is not testing anything",
      actual: byGroup, expected: "different from " + byMolecule, tol: 0, unit: "" });
  }
  check("mixed triol/diol network gels at", Math.sqrt(1 / (byGroup * nfExpected(B))), 0.7559, 0.0002, "");
}

// 3. Off-stoichiometry. A3 + B2 at a group ratio of 0.5 gels EXACTLY at full
//    conversion, which is the boundary the page publishes a table around.
[[1.0, 0.70711], [0.9, 0.74536], [0.8, 0.79057], [0.7, 0.84515], [0.6, 0.91287], [0.5, 1.0]].forEach(([r, expect]) => {
  const A = [nfComp(3, r)], B = [nfComp(2, 1.5)];
  const prod = nfExpected(A) * nfExpected(B);
  // pB = pA * r, so pA^2 * r * prod = 1.
  check("A3+B2 gel point at group ratio " + r, Math.sqrt(1 / (prod * r)), expect, 0.00002, "");
});

// The published off-stoichiometry table, read out of the page.
const nfTable = [...nfHtml.matchAll(/<tr><td>(\d\.\d\d)[^<]*<\/td><td class="num">(\d\.\d{4})/g)]
  .map((m) => [Number(m[1]), Number(m[2])]);
if (nfTable.length !== 6) {
  failed++;
  cases.push({ ok: false, name: "network-formation stoichiometry table has 6 rows", actual: nfTable.length, expected: 6, tol: 0, unit: "rows" });
}
nfTable.forEach(([r, pub]) => {
  const A = [nfComp(3, r)], B = [nfComp(2, 1.5)];
  check("published gel point at group ratio " + r, Math.sqrt(1 / (nfExpected(A) * nfExpected(B) * r)), pub, 0.00006, "");
});

// 4. Sol fraction: exactly 1 at and below the gel point, monotonically falling
//    past it. The published figures for the balanced triol system are checked
//    against the recursion.
{
  const A = [nfComp(3, 1)], B = [nfComp(2, 1.5)];
  const pc = Math.sqrt(1 / (nfExpected(A) * nfExpected(B)));
  const solAt = (p) => {
    const r = nfSolve(A, B, p, p);
    const mass = 100 * 1 + 100 * 1.5;
    return (100 * 1 * Math.pow(r.PA, 3) + 100 * 1.5 * Math.pow(r.PB, 2)) / mass;
  };
  check("sol fraction is 1 below the gel point", solAt(pc * 0.9), 1, 1e-9, "");
  check("sol fraction 1% past the gel point", solAt(pc * 1.01), 0.890, 0.004, "");
  check("sol fraction 5% past the gel point", solAt(pc * 1.05), 0.553, 0.004, "");
  check("sol fraction 20% past the gel point", solAt(pc * 1.20), 0.070, 0.004, "");
  let prev = 1.0000001;
  for (let m = 1.0; m <= 1.4; m += 0.02) {
    const v = solAt(Math.min(1, pc * m));
    if (v > prev + 1e-9) {
      failed++;
      cases.push({ ok: false, name: "sol fraction must fall monotonically past the gel point",
        actual: v.toFixed(6) + " after " + prev.toFixed(6), expected: "non-increasing", tol: 0, unit: "" });
      break;
    }
    prev = v;
  }
}

// 5. The page must still distinguish "cannot gel" from "gels at full
//    conversion". A2+B2 returns p = 1 from the formula and is NOT a gel; the
//    headline said 1.0000 while the note beneath said it could not gel.
if (nfHtml.indexOf("var canGel = prod > 1 && pGelLim <= 1;") === -1) {
  failed++;
  cases.push({ ok: false, name: "network-formation.html lost the branching test that separates 'never gels' from 'gels at p=1'",
    actual: "not found", expected: "canGel = prod > 1 && pGelLim <= 1", tol: 0, unit: "" });
}

// ---- Instrument-export parsing: gpc-trace.html and tts-master-curve.html ---
// Measured before the fix: a European-locale export ("6,500;0,00200") was read
// as x = 6, y = 500 and the trace analyzer reported Mn 3,160 and D 1.000 - a
// confident wrong answer - and +/-0.08 K of oven jitter turned 16 rheometer
// sweeps into 272.
function extractBetween(html, begin, end, label) {
  const a = html.indexOf(begin), b = html.indexOf(end);
  if (a === -1 || b === -1 || b < a) {
    failed++;
    cases.push({ ok: false, name: label + ": markers not found", actual: "missing", expected: begin, tol: 0, unit: "" });
    return null;
  }
  return html.slice(a, b + end.length);
}
const traceSplit = extractBetween(traceHtml, "// ---- splitFields: begin", "// ---- splitFields: end", "gpc-trace splitFields");
const ttsSplit = extractBetween(ttsHtml, "// ---- splitFields: begin", "// ---- splitFields: end", "tts splitFields");

// Two copies of one parser must be one parser.
if (traceSplit && ttsSplit && traceSplit !== ttsSplit) {
  failed++;
  cases.push({ ok: false, name: "the two copies of splitFields have drifted apart", actual: "different", expected: "byte-identical", tol: 0, unit: "" });
}

if (traceSplit) {
  const splitFields = new Function(traceSplit + "\nreturn splitFields;")();
  const nums = (line) => splitFields(line).fields.slice(0, 3).map(Number);
  const same = (name, line, want) => {
    const got = nums(line).slice(0, want.length);
    const ok = want.every((v, i) => Math.abs(got[i] - v) < 1e-12);
    if (!ok) { failed++; }
    cases.push({ ok: ok, name: "parse " + name, actual: got.join(" | "), expected: want.join(" | "), tol: 0, unit: "" });
  };
  same("semicolon, decimal commas", "6,500;0,00200", [6.5, 0.002]);
  same("tab, decimal commas", "6,500\t0,00200\t1,5", [6.5, 0.002, 1.5]);
  same("spaces, decimal commas", "6,500   0,00200", [6.5, 0.002]);
  same("English CSV", "6.5,0.002", [6.5, 0.002]);
  same("English CSV with spaces", "6.5, 0.002, 7", [6.5, 0.002, 7]);
  same("whitespace, decimal points", "6.5  0.002", [6.5, 0.002]);
  same("scientific notation with decimal comma", "1,5E+03;2,25e-4", [1500, 0.000225]);
  same("thousands separator is dropped", "1,234.5;6", [1234.5, 6]);
  same("comma-separated integers stay separate", "6,500,7", [6, 500, 7]);
  if (!splitFields("6,500;0,002").decimalComma || splitFields("6.5,0.002").decimalComma) {
    failed++;
    cases.push({ ok: false, name: "decimalComma flag must report what was detected", actual: "wrong", expected: "true / false", tol: 0, unit: "" });
  }
}

// The sweep clustering, run from the page's own code on the page's own demo
// data with deterministic jitter.
const ttsParseSrc = extractBetween(ttsHtml, "// ---- parseSweeps: begin", "// ---- parseSweeps: end", "tts parseSweeps");
const gapMatch = /var SWEEP_GAP = ([\d.]+);/.exec(ttsHtml);
if (ttsSplit && ttsParseSrc && gapMatch) {
  const parse = new Function(ttsSplit + "\nvar SWEEP_GAP = " + gapMatch[1] + ";\n" + ttsParseSrc + "\nreturn parse;")();
  const lines = [];
  let k = 0;
  for (let T = TTS_TREF - 15; T <= TTS_TREF + 60.001; T += 5) {
    const la = ttsLogA(T);
    for (let lw = -2; lw <= 2.0001; lw += 0.2) {
      k++;
      const jitter = ((k * 7919) % 17 - 8) / 100;          // -0.08 .. +0.08 K
      const G = 5.5 + 2.6 / (1 + Math.exp(-((lw + la) + 1.5) / 2.2));
      // The worst realistic export: frequency first, decimal commas, semicolons,
      // temperature jitter, and an extra column the user did not ask for.
      lines.push([Math.pow(10, lw).toExponential(4), (T + jitter).toFixed(2), Math.pow(10, G).toExponential(5), "0.5"]
        .map((x) => x.replace(".", ",")).join(";"));
    }
  }
  const r = parse(lines.join("\n"), "K", { T: 1, w: 0, G: 2 });
  check("jittered sweeps cluster back into 16", r.sets.length, 16, 0, "sweeps");
  check("every jittered point is kept", r.n, 16 * 21, 0, "points");
  check("widest within-sweep spread is the injected jitter", r.maxSpread, 0.16, 0.001, "K");
  check("cluster temperature is the mean reading", r.sets[3].T, TTS_TREF, 0.02, "K");
  if (!r.decimalComma) {
    failed++;
    cases.push({ ok: false, name: "tts parser did not report decimal commas", actual: false, expected: true, tol: 0, unit: "" });
  }
}

// ---- End-group analysis: end-group-analysis.html ---------------------------
const egHtml = fs.readFileSync(path.join(__dirname, "..", "end-group-analysis.html"), "utf8");

// DP = (Ibb/Hb) / (Ieg/He); Mn = DP*M0 + Mend.
const egDP = (Ibb, Hb, Ieg, He) => (Ibb / Hb) / (Ieg / He);
// The end group's share of the proton signal, which is what shrinks with DP.
const egShare = (He, Hb, DP) => He / (He + DP * Hb);
// A baseline error costing fraction d of the TOTAL integral costs d/share of
// the end-group peak, and that lands on DP and so on the non-end-group part
// of Mn.
const egErr = (d, He, Hb, DP, M0, Mend) => (d / egShare(He, Hb, DP)) * (DP * M0) / (DP * M0 + Mend);

// The page's own worked defaults: PMMA from ethyl 2-bromoisobutyrate.
const EG_M0 = 100.12, EG_MEND = 195.05, EG_HB = 3, EG_HE = 6;
check("end-group DP from the page's default integrals", egDP(300, 3, 6, 6), 100, 1e-9, "");
check("end-group Mn at DP 100", egDP(300, 3, 6, 6) * EG_M0 + EG_MEND, 10207, 1, "g/mol");

// The published ceiling table, read out of the page rather than restated.
const egRows = [...egHtml.matchAll(
  /<tr><td>(\d+)<\/td><td class="num">([\d,]+)<\/td><td class="num">([\d.]+)%<\/td><td class="num">(\d+)%<\/td><td class="num">(\d+)%<\/td><td class="num">(\d+)%<\/td><\/tr>/g
)].map((m) => m.slice(1).map((v) => Number(String(v).replace(/,/g, ""))));

if (egRows.length !== 6) {
  failed++;
  cases.push({ ok: false, name: "end-group ceiling table has 6 rows", actual: egRows.length, expected: 6, tol: 0, unit: "rows" });
}
egRows.forEach(([DP, mnPub, sharePub, e1, e2, e5]) => {
  const Mn = DP * EG_M0 + EG_MEND;
  // Mn is published rounded to 3 significant figures.
  check("end-group table Mn at DP " + DP, Number(Mn.toPrecision(3)), mnPub, 0.5, "g/mol");
  check("end-group table share at DP " + DP, egShare(EG_HE, EG_HB, DP) * 100, sharePub, 0.006, "%");
  [[0.001, e1], [0.002, e2], [0.005, e5]].forEach(([d, pub]) => {
    check("end-group error at DP " + DP + ", d=" + (d * 100) + "%", egErr(d, EG_HE, EG_HB, DP, EG_M0, EG_MEND) * 100, pub, 0.6, "%");
  });
});

// The claim the whole section rests on: the share falls as 1/DP, so doubling
// the chain length doubles the error. If that stopped holding, the argument
// for a ceiling would go with it.
{
  const a = egErr(0.002, EG_HE, EG_HB, 200, EG_M0, EG_MEND);
  const b = egErr(0.002, EG_HE, EG_HB, 400, EG_M0, EG_MEND);
  check("doubling DP doubles the end-group Mn error", b / a, 2, 0.05, "x");
}

// Titration conversions are definitional, and getting either constant wrong
// would silently rescale every molecular weight the page reports.
check("hydroxyl value 56.1 gives EW 1000 g/eq", 56106 / 56.1, 1000, 1, "g/eq");
check("a 2000 g/mol diol has hydroxyl value", 56106 / (2000 / 2), 56.1, 0.1, "mg KOH/g");
check("%NCO 8.4 gives EW 500 g/eq", 4202 / 8.4, 500, 1, "g/eq");
if (egHtml.indexOf("56106") === -1 || egHtml.indexOf("4202") === -1) {
  failed++;
  cases.push({ ok: false, name: "end-group page lost a titration constant (56106 mg/mol KOH, 4202 for %NCO)",
    actual: "not found", expected: "both present", tol: 0, unit: "" });
}

// Degree of substitution is a ratio of normalised integrals, and 100% has to
// mean every unit modified.
check("degree of substitution, page defaults", ((42 / 2) / (100 / 1)) * 100, 21, 1e-9, "%");
check("DS is 100% when both normalised integrals match", ((50 / 1) / (50 / 1)) * 100, 100, 1e-9, "%");

// ---- Column series and band broadening: gpc-trace.html --------------------
const gtHtml = fs.readFileSync(path.join(__dirname, "..", "gpc-trace.html"), "utf8");

// sigma_V = V_R/sqrt(N); the calibration slope turns it into a width in ln M.
const gtSigma = (N, B, Vr) => Math.LN10 * B * Vr / Math.sqrt(N);
// A Gaussian of width sigma in ln M multiplies dispersity by exp(sigma^2).
const gtFactor = (sigma) => Math.exp(sigma * sigma);

// The specifications are Agilent's, and the page is the only place they are
// written down, so read them back rather than keeping a second copy.
const gtCols = [...gtHtml.matchAll(
  /\{ id: "(mixed-[a-e])", name: "([^"]+)", lo: (\d+|null), hi: (\d+), pm: (\d+) \}/g
)].map((m) => ({ id: m[1], name: m[2], lo: m[3] === "null" ? null : Number(m[3]), hi: Number(m[4]), pm: Number(m[5]) }));

if (gtCols.length !== 5) {
  failed++;
  cases.push({ ok: false, name: "gpc-trace carries all five PLgel MIXED grades", actual: gtCols.length, expected: 5, tol: 0, unit: "rows" });
}
const gtExpect = {
  "mixed-a": { lo: 2000, hi: 40000000, pm: 18000 },
  "mixed-b": { lo: 500, hi: 10000000, pm: 35000 },
  "mixed-c": { lo: 200, hi: 2000000, pm: 50000 },
  "mixed-d": { lo: 200, hi: 400000, pm: 50000 },
  "mixed-e": { lo: null, hi: 30000, pm: 80000 },
};
gtCols.forEach((c) => {
  const e = gtExpect[c.id];
  if (!e) {
    failed++;
    cases.push({ ok: false, name: "unknown column series " + c.id, actual: c.id, expected: "a PLgel MIXED grade", tol: 0, unit: "" });
    return;
  }
  check("column spec " + c.id + " upper range", c.hi, e.hi, 0, "g/mol");
  check("column spec " + c.id + " efficiency", c.pm, e.pm, 0, "p/m");
  if (e.lo === null) {
    if (c.lo !== null) {
      failed++;
      cases.push({ ok: false, name: "column spec " + c.id + " must not invent a lower bound", actual: c.lo, expected: "null", tol: 0, unit: "" });
    }
  } else {
    check("column spec " + c.id + " lower range", c.lo, e.lo, 0, "g/mol");
  }
});

// The page's own defaults: 2 x 300 mm PLgel 5 um MIXED-C, the demo trace's
// log-linear calibration, and the peak where that trace puts it.
const GT_B = 0.70, GT_VR = 8.775, GT_L = 0.6;
const gtN = (pm) => pm * GT_L;
check("MIXED-C bank plate count", gtN(50000), 30000, 0, "plates");
check("MIXED-C sigma on the demo trace", gtSigma(gtN(50000), GT_B, GT_VR), 0.0816, 5e-4, "in ln M");
check("MIXED-C dispersity inflation", gtFactor(gtSigma(gtN(50000), GT_B, GT_VR)), 1.00668, 5e-5, "x");

// Wider range, same geometry: the slope scales with the decades the series has
// to cover. This is the whole argument of the section, so it gets checked at
// the numbers the page prints.
const gtDecades = (c) => Math.log10(c.hi / c.lo);
const gtRow = (id) => {
  const c = gtCols.find((x) => x.id === id);
  const ref = gtCols.find((x) => x.id === "mixed-c");
  const B = GT_B * gtDecades(c) / gtDecades(ref);
  return gtSigma(gtN(c.pm), B, GT_VR);
};
check("MIXED-A and MIXED-B span the same decades", gtDecades(gtCols.find((c) => c.id === "mixed-a")) - gtDecades(gtCols.find((c) => c.id === "mixed-b")), 0, 1e-12, "decades");
check("MIXED-A sigma, same bank", gtRow("mixed-a"), 0.1463, 5e-4, "in ln M");
check("MIXED-B sigma, same bank", gtRow("mixed-b"), 0.1049, 5e-4, "in ln M");
check("MIXED-D sigma, same bank", gtRow("mixed-d"), 0.0674, 5e-4, "in ln M");

// The claims made in prose, as claims.
check("a wider bed costs dispersity: MIXED-A over MIXED-D", gtRow("mixed-a") / gtRow("mixed-d"), 2.17, 0.02, "x");
{
  // Doubling the bank: N doubles, V_R doubles, and the same range now spreads
  // over twice the volume so B halves. Net, sigma falls by root two.
  const one = gtSigma(50000 * 0.3, GT_B, GT_VR);
  const two = gtSigma(50000 * 0.6, GT_B / 2, GT_VR * 2);
  check("doubling the bank cuts sigma by root two", one / two, Math.SQRT2, 1e-9, "x");
  check("doubling the bank halves the excess the columns add", (one * one) / (two * two), 2, 1e-9, "x");
}

// The worked caveat: correcting the demo trace with the default MIXED-C bank
// moves D from 1.284 to 1.276, which is AWAY from the 1.300 it was generated
// from, because a synthetic trace carries no broadening to remove. The page
// says so in as many words, and both figures are checked here.
{
  const gtReported = 1.2844;   // the 2%-of-peak row of the page's own table
  const corrected = gtReported / gtFactor(gtSigma(gtN(50000), GT_B, GT_VR));
  check("demo trace corrected for the default bank", corrected, 1.276, 5e-4, "D");
  check("the correction moves away from the generated 1.300",
    Math.abs(corrected - 1.3) > Math.abs(gtReported - 1.3) ? 1 : 0, 1, 0, "");
  ["1.284 down to 1.276", "1.300"].forEach((frag) => {
    if (gtHtml.indexOf(frag) === -1) {
      failed++;
      cases.push({ ok: false, name: "gpc-trace caveat still quotes " + frag, actual: "not found", expected: "present", tol: 0, unit: "" });
    }
  });
}

// The two formulae the page states have to be the two the page runs.
["Math.LN10 * B * Vr / Math.sqrt(N)", "Math.exp(sigma * sigma)"].forEach((frag) => {
  if (gtHtml.indexOf(frag) === -1) {
    failed++;
    cases.push({ ok: false, name: "gpc-trace still computes " + frag, actual: "not found", expected: "present", tol: 0, unit: "" });
  }
});

// ---- The end-group spectrum figure ----------------------------------------
// The figure uses the 2H ester quartet; the table below it uses the 6H signal.
const EGF_HE = 2, EGF_D = 0.002;
const egfShare = (DP, He) => He / (He + DP * EG_HB);
const egfMn = (DP) => DP * EG_M0 + EG_MEND;
const egfErr = (DP, He) => (EGF_D / egfShare(DP, He)) * (DP * EG_M0) / egfMn(DP);

// Each panel writes "DP n", then its Mn, then its uncertainty, in that order.
const egfPanels = [...egHtml.matchAll(
  /DP (\d+)<\/text><text[^>]*>M\u2099 ([\d,]+)<\/text><text[^>]*>&plusmn;([\d.]+)%<\/text>/g
)].map((m) => ({ DP: Number(m[1]), Mn: Number(m[2].replace(/,/g, "")), err: Number(m[3]) }));

if (egfPanels.length !== 3) {
  failed++;
  cases.push({ ok: false, name: "the end-group spectrum figure still has three panels", actual: egfPanels.length, expected: 3, tol: 0, unit: "panels" });
}
[25, 100, 400].forEach((DP, i) => {
  const p = egfPanels[i];
  if (!p) return;
  check("spectrum panel " + (i + 1) + " is DP " + DP, p.DP, DP, 0, "");
  check("spectrum figure Mn at DP " + DP, p.Mn, Math.round(egfMn(DP)), 0.5, "g/mol");
  const want = egfErr(DP, EGF_HE) * 100;
  check("spectrum figure uncertainty at DP " + DP, p.err, Number(want.toFixed(want < 100 ? 1 : 0)), 0.05, "%");
});

// The prose under the figure quotes the end group's share of that window.
[[25, "2.6%", 1], [100, "0.66%", 2], [400, "0.17%", 2]].forEach(([DP, quoted, dp]) => {
  const want = egfShare(DP, EGF_HE) * 100;
  check("spectrum share at DP " + DP + " rounds to " + quoted, Number(want.toFixed(dp)), parseFloat(quoted), 0, "%");
  if (egHtml.indexOf(quoted + " of this window") === -1 && egHtml.indexOf(quoted + " at DP " + DP) === -1) {
    failed++;
    cases.push({ ok: false, name: "the figure prose still quotes " + quoted + " at DP " + DP, actual: "not found", expected: "present", tol: 0, unit: "" });
  }
});

// "about 20 kg/mol on the 6H signal, about 7 kg/mol on the 2H one" is a
// derived claim: the Mn at which a 0.2% baseline error becomes a 20% error.
{
  const ceiling = (He) => {
    let lo = 200, hi = 400000;
    for (let i = 0; i < 80; i++) {
      const mid = (lo + hi) / 2;
      const DP = (mid - EG_MEND) / EG_M0;
      if (egfErr(DP, He) < 0.2) lo = mid; else hi = mid;
    }
    return lo;
  };
  check("end-group ceiling on a 6H signal", ceiling(6) / 1000, 20, 1, "kg/mol");
  check("end-group ceiling on a 2H signal", ceiling(2) / 1000, 7, 1, "kg/mol");
  // Not exactly threefold: share is He/(He + Hb*DP), so it only tracks He
  // once Hb*DP dominates, and Mn carries Mend on top. Pin what it is.
  check("a 6H signal buys most of a threefold ceiling, not all of it", ceiling(6) / ceiling(2), 2.89, 0.03, "x");
}

// ---- The technique grid ---------------------------------------------------
// It replaced a table, and a card that loses its verdict pill loses the one
// thing the grid is scanned for.
{
  const cards = [...egHtml.matchAll(/<div class="tech-card tech-card--(yes|part|no)">/g)].map((m) => m[1]);
  const pills = (egHtml.match(/<span class="tech-verdict">/g) || []).length;
  check("the technique grid still carries eight techniques", cards.length, 8, 0, "cards");
  check("every technique card carries a verdict", pills, cards.length, 0, "pills");
  check("exactly one technique gives no molecular weight at all", cards.filter((c) => c === "no").length, 1, 0, "cards");
  check("two techniques give an absolute Mn on their own", cards.filter((c) => c === "yes").length, 2, 0, "cards");
}

// ---- The MALDI figure -----------------------------------------------------
const MALDI_NA = 22.99, MALDI_BR = 79.904, MALDI_H = 1.008, MALDI_N = 22;

// The worked peak, built from the page's own constants rather than restated.
const maldiPeak = MALDI_N * EG_M0 + EG_MEND + MALDI_NA;
check("MALDI worked peak m/z", maldiPeak, 2420.7, 0.05, "m/z");
// The step the prose asks the reader to do: strip the repeat units and what
// is left has to be the ends plus the cation.
check("stripping 22 repeat units leaves the ends plus sodium",
  maldiPeak - MALDI_N * EG_M0, 218.0, 0.05, "Da");
check("...which is Mend plus Na", EG_MEND + MALDI_NA, 218.04, 0.01, "Da");

// The second series is one bromine down, traded for a hydrogen.
check("the minor series offset is a bromine for a hydrogen", MALDI_BR - MALDI_H, 78.9, 0.01, "Da");

// The spacing IS the repeat unit; if these ever diverge the figure is lying.
check("MALDI comb spacing is the repeat unit", EG_M0, 100.12, 0.005, "Da");

// The figure and the prose both print these, so a drift in either shows up.
[["2420.7", "the worked peak"], ["100.12", "the repeat unit"], ["195.05", "the end groups"],
 ["22.99", "sodium"], ["78.9", "the bromine offset"], ["218.0", "the stripped remainder"]].forEach(([frag, what]) => {
  if (egHtml.indexOf(frag) === -1) {
    failed++;
    cases.push({ ok: false, name: "the MALDI section still quotes " + frag + " for " + what,
      actual: "not found", expected: "present", tol: 0, unit: "" });
  }
});

// Both combs have to be drawn where the arithmetic puts them. The figure is
// a line per peak, so read the x of one peak from each series and check the
// gap against the mass offset through the figure's own x scale.
{
  const mFig = egHtml.match(/viewBox="0 0 700 288"[\s\S]*?<\/svg>/);
  if (!mFig) {
    failed++;
    cases.push({ ok: false, name: "the MALDI figure is still on the page", actual: "not found", expected: "present", tol: 0, unit: "" });
  } else {
    const lines = [...mFig[0].matchAll(/<line x1="([\d.]+)" y1="230" x2="[\d.]+" y2="([\d.]+)" stroke="var\(--(primary|danger)[^"]*"/g)]
      .map((m) => ({ x: Number(m[1]), col: m[3] }));
    const br = lines.filter((l) => l.col === "primary").map((l) => l.x).sort((a, b) => a - b);
    const h = lines.filter((l) => l.col === "danger").map((l) => l.x).sort((a, b) => a - b);
    check("the main comb has seven peaks in the window", br.length, 7, 0, "peaks");
    check("the minor comb has seven peaks in the window", h.length, 7, 0, "peaks");
    // x = 70 + (m - 1990) * 605/710
    const perDa = 605 / 710;
    if (br.length > 1) {
      check("drawn comb spacing equals the repeat unit", (br[1] - br[0]) / perDa, EG_M0, 0.2, "Da");
    }
    if (br.length === 7 && h.length === 7) {
      // Series B at n is 78.9 below series A at the same n; both combs start
      // at a different n in this window, so compare the highest peak of each.
      const gap = (br[br.length - 1] - h[h.length - 1]) / perDa;
      check("the two combs are offset by one bromine, or one repeat unit less",
        Math.min(Math.abs(gap - (MALDI_BR - MALDI_H)), Math.abs(gap + EG_M0 - (MALDI_BR - MALDI_H))), 0, 0.3, "Da");
    }
  }
}

// ---- The functionality fan ------------------------------------------------
// Mn = f x EW, and the figure draws f blocks of one EW. Both halves of that
// are worth pinning, because the whole card is about getting f wrong.
{
  const EW_OH = 56106 / 56.1;
  check("the fan's default block is one equivalent weight", EW_OH, 1000, 1, "g/eq");
  [1, 2, 3, 4, 6].forEach((f) => {
    check("Mn at f = " + f + " is f blocks of EW", f * EW_OH, f * 1000, f, "g/mol");
  });
  // "Read a diol as a triol and Mn goes ... which is 50% high".
  check("a diol read as a triol reports Mn high by", (3 - 2) / 2 * 100, 50, 0.001, "%");
  if (egHtml.indexOf("which is 50% high") === -1) {
    failed++;
    cases.push({ ok: false, name: "the fan prose still quotes the 50% diol/triol error",
      actual: "not found", expected: "present", tol: 0, unit: "" });
  }
  // The fan is drawn from these two, and the rest of the card from the same
  // pair, so a drift in either silently rescales every bar.
  check("hydroxyl constant still gives EW from a hydroxyl value", 56106 / 112.2, 500, 1, "g/eq");
  check("isocyanate constant still gives EW from %NCO", 4202 / 8.4, 500, 1, "g/eq");
  // The blocks are whole because functionality is a count; a fractional f is
  // drawn as a part block, so the renderer has to keep both paths.
  ["var whole = Math.floor(f + 1e-9), frac = f - whole;", "stroke-dasharray=\"3 2\""].forEach((frag) => {
    if (egHtml.indexOf(frag) === -1) {
      failed++;
      cases.push({ ok: false, name: "the fan still draws whole and part blocks (" + frag.slice(0, 30) + ")",
        actual: "not found", expected: "present", tol: 0, unit: "" });
    }
  });
}

// ---- Hydrogel mesh size: hydrogel-mesh-size.html --------------------------
const hgHtml = fs.readFileSync(path.join(__dirname, "..", "hydrogel-mesh-size.html"), "utf8");
const HG_V1 = 18.05;

// Swelling -> polymer volume fraction.
const hgV2s = (md, ms, rhoP, rhoS) => (md / rhoP) / (md / rhoP + (ms - md) / rhoS);
// Peppas-Merrill. v2r = 1 is Flory-Rehner.
function hgMc(v2s, v2r, chi, rhoP, Mn) {
  const vbar = 1 / rhoP;
  const mix = Math.log(1 - v2s) + v2s + chi * v2s * v2s;
  const r = v2s / v2r;
  const elastic = v2r * (Math.pow(r, 1 / 3) - 0.5 * r);
  const ends = Mn > 0 ? 2 / Mn : 0;
  return 1 / (ends - (vbar / HG_V1) * mix / elastic);
}
// Canal-Peppas.
const hgXi = (Mc, v2s, perRepeat, M0, bond, cInf) =>
  Math.pow(v2s, -1 / 3) * bond * Math.sqrt(cInf * (perRepeat * Mc / M0));

// The page's defaults: PEG crosslinked at 10% polymer, 0.100 g dry to 1.000 g
// swollen, and the poly(ethylene oxide) geometry out of chain-data.js. Density and chi
// are the PEG hydrogel convention (0.893 cm3/g amorphous, chi 0.426; Nguyen et al.,
// Biomaterials 33 (2012) 6682), and the page's defaults must stay equal to these.
const HG = { md: 0.100, ms: 1.000, rhoP: 1.12, rhoS: 0.997, v2r: 0.10, chi: 0.426, Mn: 50000 };
for (const [id, v] of [["hg-rhop", HG.rhoP], ["hg-chi", HG.chi], ["hg-v2r", HG.v2r], ["hg-mn", HG.Mn]]) {
  const m = hgHtml.match(new RegExp('id="' + id + '" value="([^"]+)"'));
  check("hydrogel page default " + id, m ? parseFloat(m[1]) : NaN, v, 1e-12, "");
}
const PEO = { perRepeat: 3, M0: 44.05, bond: 0.147, cInf: 4 };
{
  const v2s = hgV2s(HG.md, HG.ms, HG.rhoP, HG.rhoS);
  const Mc = hgMc(v2s, HG.v2r, HG.chi, HG.rhoP, HG.Mn);
  const xi = hgXi(Mc, v2s, PEO.perRepeat, PEO.M0, PEO.bond, PEO.cInf);
  check("hydrogel default v2s", v2s, 0.0900, 5e-4, "");
  check("hydrogel default swelling ratio Q", 1 / v2s, 11.1, 0.05, "x");
  check("hydrogel default Mc", Mc, 1155, 5, "g/mol");
  check("hydrogel default mesh size", xi, 5.82, 0.02, "nm");
  check("hydrogel default strand length", PEO.perRepeat * Mc / PEO.M0, 79, 1, "bonds");
  // The page's chi warning: 0.426 -> 0.48 roughly doubles Mc, and 0.55 has no solution.
  check("hydrogel Mc(chi 0.48) / Mc(chi 0.426)", hgMc(v2s, HG.v2r, 0.48, HG.rhoP, HG.Mn) / Mc, 1.94, 0.02, "x");
  check("hydrogel chi 0.55 has no positive Mc", hgMc(v2s, HG.v2r, 0.55, HG.rhoP, HG.Mn) < 0 ? 1 : 0, 1, 0, "");

  // Lustig-Peppas: obstruction times free volume, with Y = 1.
  const rs = 1.8;
  const obstruction = 1 - rs / xi;
  const freeVol = Math.exp(-1 * v2s / (1 - v2s));
  check("hydrogel default solute hindrance", obstruction * freeVol, 0.626, 2e-3, "Dgel/Dwater");
  check("...and it is strictly the product of the two terms",
    obstruction * freeVol - (1 - rs / xi) * Math.exp(-v2s / (1 - v2s)), 0, 1e-12, "");
}

// The claim that Peppas-Merrill collapses onto Flory-Rehner at v2r = 1.
{
  const v2s = 0.2, chi = 0.45, rhoP = 1.2;
  const pm = hgMc(v2s, 1, chi, rhoP, 0);
  // Flory-Rehner written out independently, with no v2r anywhere in it.
  const mix = Math.log(1 - v2s) + v2s + chi * v2s * v2s;
  const fr = 1 / (-(1 / rhoP / HG_V1) * mix / (Math.pow(v2s, 1 / 3) - 0.5 * v2s));
  check("Peppas-Merrill at v2r = 1 is Flory-Rehner", pm / fr, 1, 1e-12, "x");
  // And that it does NOT collapse when the gel was made in solution.
  const solution = hgMc(v2s, 0.1, chi, rhoP, 0);
  if (!(solution < fr * 0.9)) {
    failed++;
    cases.push({ ok: false, name: "a solution-crosslinked gel must give a smaller Mc than Flory-Rehner",
      actual: solution, expected: "< " + (fr * 0.9).toFixed(0), tol: 0, unit: "g/mol" });
  }
}

// Mesh size has to scale the way the page says: as the square root of Mc, and
// with swelling through v2s^(-1/3).
{
  const v2s = 0.0845;
  const a = hgXi(2000, v2s, PEO.perRepeat, PEO.M0, PEO.bond, PEO.cInf);
  const b = hgXi(8000, v2s, PEO.perRepeat, PEO.M0, PEO.bond, PEO.cInf);
  check("quadrupling Mc doubles the mesh size", b / a, 2, 1e-9, "x");
  const c = hgXi(2000, v2s / 8, PEO.perRepeat, PEO.M0, PEO.bond, PEO.cInf);
  check("an eightfold more dilute gel has twice the mesh", c / a, 2, 1e-9, "x");
}

// The geometry must come from chain-data.js, not be hard-coded on the page.
// If someone pastes a literal C-infinity in, this fails.
{
  const cd = fs.readFileSync(path.join(__dirname, "..", "chain-data.js"), "utf8");
  const w = {};
  new Function("window", cd)(w);
  const peo = (w.CHAIN_DATA || []).find((e) => /ethylene oxide/i.test(e.name));
  if (!peo) {
    failed++;
    cases.push({ ok: false, name: "chain-data.js still carries poly(ethylene oxide)", actual: "missing", expected: "present", tol: 0, unit: "" });
  } else {
    check("chain-data PEO bonds per repeat", peo.geom.perRepeat, PEO.perRepeat, 0, "");
    check("chain-data PEO bond length", peo.geom.bond, PEO.bond, 1e-9, "nm");
    check("chain-data PEO characteristic ratio", peo.cInf, PEO.cInf, 1e-9, "");
    check("chain-data PEO repeat mass", peo.M0, PEO.M0, 1e-9, "g/mol");
  }
  if (hgHtml.indexOf("window.CHAIN_DATA") === -1) {
    failed++;
    cases.push({ ok: false, name: "the hydrogel page still reads its geometry from chain-data.js",
      actual: "not found", expected: "present", tol: 0, unit: "" });
  }
}

// ---- The hydrogel mesh figure ---------------------------------------------
{
  // One mesh opening is S px on screen whatever xi is, so a solute of radius
  // rs nm must be drawn at rs * S / xi px. That single line is the figure's
  // entire claim to being to scale.
  const S = 88;
  const meshPx = (rs, xi) => rs * (S / xi);
  check("a 1.8 nm solute in a 7.49 nm mesh draws at", meshPx(1.8, 7.49), 21.2, 0.1, "px");
  check("a solute exactly the mesh size draws one opening wide", meshPx(7.49, 7.49), S, 1e-9, "px");
  check("doubling the solute doubles the circle", meshPx(3.6, 7.49) / meshPx(1.8, 7.49), 2, 1e-12, "x");
  // And a tighter gel must draw the same solute bigger, because the opening
  // it is drawn against is the thing being held constant.
  if (!(meshPx(1.8, 4) > meshPx(1.8, 7.49))) {
    failed++;
    cases.push({ ok: false, name: "the same solute draws larger in a tighter mesh",
      actual: meshPx(1.8, 4), expected: "> " + meshPx(1.8, 7.49).toFixed(1), tol: 0, unit: "px" });
  }

  // Determinism: a figure that reshuffles on every keystroke reads as noise,
  // and nothing about it could be checked. Math.random here would be a bug.
  if (hgHtml.indexOf("var seed = 20260927;") === -1) {
    failed++;
    cases.push({ ok: false, name: "the mesh figure still uses a fixed seed", actual: "not found", expected: "present", tol: 0, unit: "" });
  }
  const meshFn = hgHtml.slice(hgHtml.indexOf("function meshFigure"), hgHtml.indexOf("function recalc"));
  if (meshFn.indexOf("Math.random") !== -1) {
    failed++;
    cases.push({ ok: false, name: "the mesh figure must not use Math.random", actual: "found", expected: "absent", tol: 0, unit: "" });
  }
  // The scale bar has to be exactly one opening, or the figure lies about
  // its own units.
  if (meshFn.indexOf('x2="\' + (bx + S) + \'"') === -1) {
    failed++;
    cases.push({ ok: false, name: "the scale bar is still exactly one mesh opening wide",
      actual: "not found", expected: "present", tol: 0, unit: "" });
  }
  // A solute too large to fit must still be able to say so: the label falls
  // back to a pinned position instead of being drawn off the bottom.
  ["var ly = cy + pr + 16, tethered =", "larger than the mesh"].forEach((frag) => {
    if (meshFn.indexOf(frag) === -1) {
      failed++;
      cases.push({ ok: false, name: "the mesh figure keeps its unclippable solute label (" + frag.slice(0, 26) + ")",
        actual: "not found", expected: "present", tol: 0, unit: "" });
    }
  });
}

// ---- The converter's reference table has to stay checkable -----------------
// gpc-calibration.html refuses to convert between two polymers characterised in
// different eluents, because universal calibration equates hydrodynamic volume
// between chains in the same liquid and has nothing to say across two. That
// refusal reads a structured "eluent" key. Before it existed the solvent was
// free text, and a polystyrene-in-THF standard would convert against a
// PEG-in-water sample and print a 0.652x factor without a word of complaint.
//
// An entry added with only the old free-text "solvent" would reintroduce that
// silently: its eluent would be undefined, undefined matches nothing in ELUENT,
// and the comparison stops meaning anything. So every row must carry an eluent
// that ELUENT actually names, plus the temperature bounds the softer caution
// reads.

const eluentBlock = calHtml.match(/var ELUENT = \{([\s\S]*?)\};/);
const refBlock = calHtml.match(/var REF = \[([\s\S]*?)\n  \];/);
if (!eluentBlock || !refBlock) {
  failed++;
  cases.push({ ok: false, name: "gpc-calibration.html still declares ELUENT and REF", actual: "not found", expected: "both present", tol: 0, unit: "" });
} else {
  const known = new Set([...eluentBlock[1].matchAll(/^\s*(\w+):/gm)].map((m) => m[1]));
  const rows = refBlock[1].split("\n").map((l) => l.trim()).filter((l) => l.startsWith("{"));

  // Without this, a regex that stopped matching would sail through: zero rows
  // to inspect reads exactly like zero problems found.
  if (!rows.length) {
    failed++;
    cases.push({ ok: false, name: "REF parsed to zero entries - the check is not looking at anything", actual: 0, expected: "> 0", tol: 0, unit: "entries" });
  }

  rows.forEach((row) => {
    const name = (row.match(/name:\s*"([^"]+)"/) || [])[1] || row.slice(0, 40);
    const eluent = (row.match(/eluent:\s*"([^"]+)"/) || [])[1];
    const tLo = Number((row.match(/tLo:\s*(-?[\d.]+)/) || [])[1]);
    const tHi = Number((row.match(/tHi:\s*(-?[\d.]+)/) || [])[1]);
    let problem = null;
    if (!eluent) problem = 'no "eluent" key, so the cross-solvent guard cannot see it';
    else if (!known.has(eluent)) problem = 'eluent "' + eluent + '" is not declared in ELUENT';
    else if (!Number.isFinite(tLo) || !Number.isFinite(tHi)) problem = "missing tLo/tHi temperature bounds";
    else if (tHi < tLo) problem = "tHi is below tLo";
    if (problem) {
      failed++;
      cases.push({ ok: false, name: "REF entry " + name + ": " + problem, actual: "invalid", expected: "eluent in ELUENT, tLo <= tHi", tol: 0, unit: "" });
    }
  });
}

// ---- Controlled polymerisation targets: calculator.html --------------------
// The relation behind every tab, and the end-group term the page argues is only
// safe to drop when the chains are long.
const mnFrom = (dp, M0, Mend) => dp * M0 + Mend;
check("DP 200 MMA from EBiB", mnFrom(200, 100.12, 195.05), 20219, 1, "g/mol");
check("DP 20 MMA from EBiB", mnFrom(20, 100.12, 195.05), 2197.5, 1, "g/mol");
check("end group as % of Mn at DP 20", 100 * 195.05 / mnFrom(20, 100.12, 195.05), 8.9, 0.1, "%");
check("end group as % of Mn at DP 500", 100 * 195.05 / mnFrom(500, 100.12, 195.05), 0.39, 0.01, "%");
// The recipe-scaling worked example: ratios must survive scaling exactly.
const scale = (mmolMonomer, mmolInit, factor) => (mmolMonomer * factor) / (mmolInit * factor);
check("DP unchanged by scaling x20", scale(49.94, 0.25, 20), 199.8, 0.1, "");
check("DP unchanged by scaling x0.02", scale(49.94, 0.25, 0.02), 199.8, 0.1, "");

// ---- Isocyanate cure: isocyanate-cure.html, "A worked example" -------------
// A polyether triol of 1000 g/eq at 200 ppm water, cured with a difunctional
// isocyanate of 125 g/eq. Water is the point of the example: it consumes two
// NCO per mole, so it moves the index without anybody mis-weighing anything.
const R_GAS = 8.314462618;
const eqOH = 10.00 / 1000;
const molWater = 10.00 * 200 / 1e6 / 18.015;
const eqOHeff = eqOH + 2 * molWater;
const eqNCO = 1.250 / 125;
const rCure = eqNCO / eqOHeff;
check("cure example: water", molWater, 1.1102e-4, 1e-7, "mol");
check("cure example: index dry", 100 * eqNCO / eqOH, 100.0, 0.05, "");
check("cure example: index wet", 100 * rCure, 97.8, 0.05, "");
// Gel point for a mixture, with functionalities averaged over GROUPS rather
// than molecules. Water enters as a difunctional hydroxyl, which is exactly
// why gw comes out below 3 for what is otherwise a pure triol.
const triolMolecules = eqOH / 3, isoMolecules = eqNCO / 2;
const gOH = 3 * triolMolecules + 2 * molWater, gNCO = 2 * isoMolecules;
const gw = (3 * (3 * triolMolecules) + 2 * (2 * molWater)) / gOH;
const fw = (2 * (2 * isoMolecules)) / gNCO;
check("cure example: fw", fw, 2.000, 1e-6, "");
check("cure example: gw", gw, 2.978, 0.001, "");
check("cure example: alpha_gel", 1 / Math.sqrt(rCure * (fw - 1) * (gw - 1)), 0.7188, 5e-4, "");
check("cure example: alpha_max", Math.min(1, 1 / rCure), 1.0, 1e-9, "");
// Second order for a general ratio, ln[(1-r.a)/(1-a)] = kApp(1-r)t, fitted
// through the origin because nothing has reacted at t = 0. These start from
// the residual exotherms the page ships as its demo data.
const kY = (a, r) => (Math.abs(1 - r) < 1e-6 ? a / (1 - a) : Math.log((1 - r * a) / (1 - a)) / (1 - r));
const tToA = (a, k, r) => kY(a, r) / k;
function fitThroughOrigin(pts, r) {
  let sxy = 0, sxx = 0;
  pts.forEach(([t, a]) => { sxy += t * kY(a, r); sxx += t * t; });
  return sxy / sxx;
}
const DH0 = 72.0;
const a60 = [[2, 44.9], [8, 20.8], [24, 8.2], [48, 4.0]].map(([t, h]) => [t, 1 - h / DH0]);
const a70 = [[2, 34.4], [8, 13.0], [24, 4.5]].map(([t, h]) => [t, 1 - h / DH0]);
const k60 = fitThroughOrigin(a60, rCure), k70 = fitThroughOrigin(a70, rCure);
check("cure example: k at 60 C", k60, 0.3005, 2e-3, "1/h");
check("cure example: k at 70 C", k70, 0.5410, 3e-3, "1/h");
const EaCure = R_GAS * Math.log(k70 / k60) / (1 / 333.15 - 1 / 343.15);
check("cure example: Ea", EaCure / 1000, 55.9, 0.4, "kJ/mol");
check("cure example: hours to 0.95 at 60 C", tToA(0.95, k60, rCure), 52.9, 0.4, "h");
check("cure example: hours to 0.95 at 70 C", tToA(0.95, k70, rCure), 29.4, 0.3, "h");
// The second half of the example: 1.250 g of isocyanate becomes 1.342 g, and
// the ceiling drops below the target that was comfortably reachable before.
const rHigh = (1.342 / 125) / eqOHeff;
check("cure example: index at 1.342 g", 100 * rHigh, 105.0, 0.1, "");
check("cure example: alpha_max at index 105", Math.min(1, 1 / rHigh), 0.9521, 5e-4, "");
// Rubber elasticity on the strand count the page reports at the target.
check("cure example: E-prime from nu_e 289.9", 3 * 289.9 * R_GAS * 298.15 / 1e6, 2.16, 0.01, "MPa");
check("cure example: Mc from nu_e 289.9", 1.01e6 / 289.9, 3483, 2, "g/mol");

// ---- report ---------------------------------------------------------------
cases.forEach((c) => {
  const mark = c.ok ? "  ok  " : "  FAIL";
  const exp = typeof c.expected === "number" ? c.expected : c.expected;
  console.log(`${mark} ${c.name}: ${c.actual} ${c.unit}`.trimEnd() +
    (c.ok ? "" : `   expected ${exp} +/- ${c.tol}`));
});
console.log("");
if (failed) {
  console.error(`${failed} of ${cases.length} calculator checks FAILED.`);
  console.error("A failure here means a worked example on the site no longer matches the maths.");
  process.exit(1);
}
console.log(`All ${cases.length} calculator checks pass.`);
