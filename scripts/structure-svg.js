// A repeat unit as a small static SVG, for the family pages.
//
// The layout is the structure search's own: layoutBest and its helpers are
// lifted out of polymer-search.js and run unchanged (as check-monomer-search.js
// does), so a family page draws polystyrene with the same level backbone and
// hanging phenyl as the search does, not RDKit's default diagonal. The drawing
// itself is written here: one path for every bond and a text element per
// heteroatom, all in currentColor, so it costs about a kilobyte and follows
// the page's light or dark theme with no image request.
"use strict";

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ROOT = path.join(__dirname, "..");
const SRC = fs.readFileSync(path.join(ROOT, "polymer-search.js"), "utf8");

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

const FUNCS = ["padCol", "molblockFrom", "molFrom", "normalizeDummy", "parseMolblockToEditor",
  "layoutBest", "layoutCrowding", "orientRepeatUnit", "layoutRepeatUnit"];
const BOND_LEN_SRC = /\n    var BOND_LEN = [^\n]*;/.exec(SRC);
if (!BOND_LEN_SRC) throw new Error("polymer-search.js has no one-line var BOND_LEN");

const L = 20;          // drawn bond length, px
const FONT = 12.5;     // atom label size, px
const VALENCE = { B: [3], C: [4], N: [3], O: [2], F: [1], Si: [4], P: [3, 5], S: [2, 4, 6], Cl: [1], Br: [1], I: [1], Se: [2], Sn: [4] };

const r1 = (v) => Math.round(v * 10) / 10;

function implicitH(el, used, charge) {
  const vals = VALENCE[el];
  if (!vals) return 0;
  // A cation of N, O, S or P carries one more bond, an anion one fewer; boron
  // is the other way round, and a charged carbon has three either way.
  const shift = el === "C" ? -Math.abs(charge) : el === "B" ? -charge : charge;
  for (const v of vals) if (v + shift >= used) return v + shift - used;
  return 0;
}

// Returns draw(record) -> svg string, or "" when the record has no clean
// two-ended repeat unit to draw.
function makeDrawer(RDKit) {
  const ctx = { BOND_LEN: 40, atoms: [], bonds: [] };
  vm.createContext(ctx);
  vm.runInContext(BOND_LEN_SRC[0] + "\n" + FUNCS.map(grab).join("\n"), ctx);

  return function draw(rec, label) {
    if (!rec.atoms || !rec.atoms.length) return "";
    const stars = rec.atoms.filter((a) => a.el === "*");
    if (stars.length !== 2) return "";
    const mol = ctx.molFrom(RDKit, ctx.molblockFrom(rec.atoms, rec.bonds));
    if (!mol) return "";
    let mb = null;
    try { mb = mol.get_new_coords(); } catch (e) { mb = null; }
    mol.delete();
    const P = mb && ctx.parseMolblockToEditor(mb);
    if (!P || P.atoms.length !== rec.atoms.length) return "";
    ctx.layoutBest(P);

    // Scale to the median bond, flip y (molblock y points up).
    const lens = P.bonds.map((b) => Math.hypot(P.atoms[b.a - 1].x - P.atoms[b.b - 1].x, P.atoms[b.a - 1].y - P.atoms[b.b - 1].y))
      .filter((v) => v > 0.01).sort((a, b) => a - b);
    const k = L / (lens[Math.floor(lens.length / 2)] || 1.5);
    const A = P.atoms.map((a, i) => ({ x: a.x * k, y: -a.y * k, el: a.el, q: P.charges[i + 1] || rec.atoms[i].charge || 0, nb: [], used: 0 }));
    P.bonds.forEach((b) => {
      const p = A[b.a - 1], q = A[b.b - 1];
      p.nb.push(q); q.nb.push(p);
      if (p.el !== "*") p.used += b.order; if (q.el !== "*") q.used += b.order;
    });
    const labelled = (a) => a.el !== "C" && a.el !== "*" || a.q !== 0;

    const ew = (el) => FONT * (el.length > 1 ? 1.05 : 0.66);
    const seg = [];
    const line = (x1, y1, x2, y2) => seg.push("M" + r1(x1) + " " + r1(y1) + "L" + r1(x2) + " " + r1(y2));
    P.bonds.forEach((b) => {
      const p = A[b.a - 1], q = A[b.b - 1];
      let x1 = p.x, y1 = p.y, x2 = q.x, y2 = q.y;
      const len = Math.hypot(x2 - x1, y2 - y1) || 1, ux = (x2 - x1) / len, uy = (y2 - y1) / len;
      // Stop short of a label by its half-width along the bond's run and its
      // half-height across it, plus a hair, so "Si" clears as well as "O".
      const cut = (a) => labelled(a) ? Math.abs(ux) * ew(a.el) / 2 + Math.abs(uy) * FONT * 0.4 + 2.5 : a.el === "*" ? 0.12 * L : 0;
      const c1 = cut(p), c2 = cut(q);
      x1 += ux * c1; y1 += uy * c1; x2 -= ux * c2; y2 -= uy * c2;
      const nx = -uy, ny = ux;
      if (b.order === 1 || b.order > 3) { line(x1, y1, x2, y2); return; }
      if (b.order === 3) {
        const o = 0.16 * L;
        line(x1, y1, x2, y2); line(x1 + nx * o, y1 + ny * o, x2 + nx * o, y2 + ny * o); line(x1 - nx * o, y1 - ny * o, x2 - nx * o, y2 - ny * o);
        return;
      }
      // Double: a terminal one (C=O, C=CH2) is drawn as a centred pair; one
      // inside a chain or ring keeps its first line on the bond and puts the
      // second, shortened, on the side its neighbours are.
      const others = p.nb.filter((a) => a !== q).concat(q.nb.filter((a) => a !== p));
      if (p.nb.length === 1 || q.nb.length === 1) {
        const o = 0.09 * L;
        line(x1 + nx * o, y1 + ny * o, x2 + nx * o, y2 + ny * o); line(x1 - nx * o, y1 - ny * o, x2 - nx * o, y2 - ny * o);
        return;
      }
      let side = 0;
      others.forEach((a) => { side += Math.sign((a.x - p.x) * nx + (a.y - p.y) * ny); });
      const s = side < 0 ? -1 : 1, o = 0.2 * L, t = 0.14 * L;
      line(x1, y1, x2, y2);
      line(x1 + nx * o * s + ux * (c1 ? 0 : t), y1 + ny * o * s + uy * (c1 ? 0 : t), x2 + nx * o * s - ux * (c2 ? 0 : t), y2 + ny * o * s - uy * (c2 ? 0 : t));
    });

    // Atom labels, with implicit hydrogens on the side away from the bonds.
    const txt = [], extra = [];
    A.forEach((a) => {
      if (!labelled(a)) return;
      let h = implicitH(a.el, a.used, a.q);
      const qs = a.q ? '<tspan dy="-5" font-size="9">' + (Math.abs(a.q) > 1 ? Math.abs(a.q) : "") + (a.q > 0 ? "+" : "−") + "</tspan>" : "";
      const y = r1(a.y + FONT * 0.35);
      // Bonds on both sides (the NH of a nylon): the H goes above or below,
      // whichever side has fewer bonds, instead of on top of the next bond.
      if (h && a.nb.some((n) => n.x < a.x - 0.3 * L) && a.nb.some((n) => n.x > a.x + 0.3 * L)) {
        const up = a.nb.reduce((s, n) => s + n.y - a.y, 0) > 0;
        txt.push('<text x="' + r1(a.x) + '" y="' + y + '" text-anchor="middle">' + a.el + qs + "</text>");
        extra.push([a.x, a.y + (up ? -1.5 : 1.6) * FONT]);
        txt.push('<text x="' + r1(a.x) + '" y="' + r1(a.y + (up ? -0.65 : 1.35) * FONT) + '" text-anchor="middle">H' + (h > 1 ? '<tspan dy="3" font-size="9">' + h + "</tspan>" : "") + "</text>");
        return;
      }
      const hs = h ? "H" + (h > 1 ? '<tspan dy="3" font-size="9">' + h + '</tspan><tspan dy="-3"></tspan>' : "") : "";
      const mean = a.nb.reduce((s, n) => s + n.x, 0) / (a.nb.length || 1);
      const left = h && a.nb.length && mean > a.x + 0.2 * L;
      if (left) txt.push('<text x="' + r1(a.x + ew(a.el) / 2) + '" y="' + y + '" text-anchor="end">' + hs + a.el + qs + "</text>");
      else txt.push('<text x="' + r1(a.x - ew(a.el) / 2) + '" y="' + y + '">' + a.el + hs + qs + "</text>");
    });

    // The bracket, ticks turned in and n at the foot of the closing bar. A bar sits past the bond's midpoint (further still beside a label, so it
    // clears "Si" or "NH"). Bars on near-level bonds stand upright and share one
    // height, as the search draws them; a steep bond gets its bar across it.
    const ends = A.filter((a) => a.el === "*").map((s) => ({ s, n: s.nb[0] }));
    if (ends.some((e) => !e.n)) return "";
    const cross = ends.map((e) => {
      const f = labelled(e.n) ? 0.66 : 0.56, dx = e.s.x - e.n.x, dy = e.s.y - e.n.y, len = Math.hypot(dx, dy) || 1;
      return { x: e.n.x + dx * f, y: e.n.y + dy * f, ux: dx / len, uy: dy / len };
    }).sort((a, b) => a.x - b.x);
    const level = cross.filter((c) => Math.abs(c.uy) < 0.75);
    const yc = level.length ? level.reduce((s, c) => s + c.y, 0) / level.length : 0;
    const hh = Math.max(0.75 * L, level.length === 2 ? Math.abs(level[0].y - level[1].y) / 2 + 0.5 * L : 0);
    const tick = 0.2 * L, box = extra;
    cross.forEach((c) => {
      let ax, ay, x1, y1, x2, y2;
      if (Math.abs(c.uy) < 0.75) { ax = 0; ay = 1; x1 = x2 = c.x; y1 = yc - hh; y2 = yc + hh; }
      else { ax = -c.uy; ay = c.ux; x1 = c.x - ax * 0.75 * L; y1 = c.y - ay * 0.75 * L; x2 = c.x + ax * 0.75 * L; y2 = c.y + ay * 0.75 * L; }
      // Ticks turn back toward the unit, against the chain-end direction.
      const tx = -c.ux * tick, ty = -c.uy * tick;
      const tsx = Math.abs(c.uy) < 0.75 ? Math.sign(tx) * tick : tx, tsy = Math.abs(c.uy) < 0.75 ? 0 : ty;
      seg.push("M" + r1(x1 + tsx) + " " + r1(y1 + tsy) + "L" + r1(x1) + " " + r1(y1) + "L" + r1(x2) + " " + r1(y2) + "L" + r1(x2 + tsx) + " " + r1(y2 + tsy));
      box.push([x1, y1], [x2, y2]);
    });
    // n at the foot of the bar furthest right.
    const foot = box.reduce((m, p) => (p[0] > m[0] + 0.1 || (Math.abs(p[0] - m[0]) <= 0.1 && p[1] > m[1]) ? p : m));
    txt.push('<text x="' + r1(foot[0] + 3) + '" y="' + r1(foot[1] + 4) + '" font-style="italic" font-size="11">n</text>');
    box.push([foot[0] + 10, foot[1] + 4]);

    const xs = A.map((a) => a.x).concat(box.map((p) => p[0]));
    const ys = A.map((a) => a.y).concat(box.map((p) => p[1]));
    const pad = 8;
    const x0 = Math.min(...xs) - pad - (A.some((a) => labelled(a)) ? FONT : 0), y0 = Math.min(...ys) - pad;
    const w = Math.max(...xs) + pad + FONT - x0, hgt = Math.max(...ys) + pad - y0;
    return '<svg class="fam-svg" viewBox="' + r1(x0) + " " + r1(y0) + " " + r1(w) + " " + r1(hgt) + '" width="' + Math.ceil(w) +
      '" height="' + Math.ceil(hgt) + '" role="img" aria-label="Repeat unit of ' + label + '">' +
      '<path d="' + seg.join("") + '" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round"/>' +
      (txt.length ? '<g fill="currentColor" font-size="' + FONT + '">' + txt.join("") + "</g>" : "") + "</svg>";
  };
}

module.exports = { makeDrawer };
