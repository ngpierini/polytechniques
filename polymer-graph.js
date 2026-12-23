// Weisfeiler-Leman style structure fingerprint for polymer repeat units.
//
// Single source of truth, shared by three consumers that previously each
// carried their own copy:
//   - the browser (polymer-search.js) for live structure search,
//   - the CI data check (scripts/check-polymer-data.js),
//   - the build-time search-index generator (scripts/build-search-index.js).
//
// It is deliberately DOM-free and dependency-free so the exact same code runs
// in the browser and in Node. Because the algorithm is identical everywhere,
// a hash precomputed at build time is guaranteed to equal the one the browser
// would compute at runtime, which is what lets the index be trusted.
//
// Every atom gets a label seeded by its element (and formal charge, if any),
// then repeatedly refined from its neighbors' labels. After a few rounds the
// sorted label multiset is a fingerprint identical for isomorphic graphs, so
// two repeat units hash the same only if they share connectivity, elements,
// and charges - and, where it is stated, the geometry of a backbone double
// bond. Drawing-level stereo (wedge/hash on a single bond) remains cosmetic;
// what counts is an explicit stereo:"cis"/"trans" on a double bond, which is how
// cis- and trans-1,4-polyisoprene are told apart. See bondKey below.
(function (root, factory) {
  if (typeof module !== "undefined" && module.exports) {
    module.exports = factory();          // Node / CommonJS (CI + build scripts)
  } else {
    root.PolymerGraph = factory();       // browser global
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  function fnv1a(str) {
    var h = 0x811c9dc5;
    for (var i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = (h * 0x01000193) >>> 0;
    }
    return h.toString(16);
  }

  function atomLabel(a) {
    var chargeSuffix = a.charge ? (a.charge > 0 ? "+" : "") + a.charge : "";
    return a.el + chargeSuffix;
  }

  // Backbone double-bond geometry. A bond may carry stereo:"cis" (the chain
  // continues on the SAME side of the double bond) or "trans" (opposite sides).
  //
  // Deliberately NOT CIP E/Z, and labelled in the words the field uses so it
  // cannot be mistaken for it. Polymer names always describe where the BACKBONE
  // goes - cis-1,4-polyisoprene, trans-1,4-polychloroprene - and for chloroprene
  // the two disagree, because chlorine outranks carbon and CIP calls the
  // backbone-cis polymer E. Storing the priority answer under the chain's name
  // would print "trans" on the cis structure.
  //
  // Until this existed the model had no stereochemistry at all, so cis- and
  // trans-1,4-polyisoprene were one graph: natural rubber and gutta-percha,
  // an elastomer and a hard resin, indistinguishable to an exact match. The
  // library worked around it by leaving the trans forms undrawn, which made
  // them unfindable instead of wrong.
  //
  // A bond WITHOUT stereo contributes exactly what it did before, so every
  // hash in the library that does not involve geometry is unchanged.
  function bondKey(b, blind) {
    return (blind || !b.stereo) ? String(b.order) : b.order + "/" + b.stereo;
  }

  // Iterations default to ADAPTIVE, not to a fixed small number.
  //
  // Four was too few, and the failure is the classic one for colour refinement:
  // a label only travels one bond per round, so after four rounds every atom
  // more than four bonds from a nitrogen or a carbonyl looks like every other.
  // Nylon 10,14 and nylon 12,12 are different polymers - a C10 diamine with a
  // C14 diacid against a C12 with a C12 - and they hashed IDENTICALLY, because
  // their long methylene runs are indistinguishable at that range. The exact
  // structure search would have called one the other, and the duplicate check
  // rejected 10,14 as already present.
  //
  // Running to convergence removes the magic number instead of raising it. WL
  // is finished when a round produces no new distinctions, which happens after
  // a handful of rounds for a small unit and later for a long one; the cap is
  // the atom count, which is the standard bound. Repeat units are tens of atoms,
  // so this is cheap - and it can only ever SPLIT groups that a shorter run
  // merged, never merge ones it separated.
  function wlHash(atoms, bonds, iterations, blind) {
    var adaptive = (iterations == null);
    iterations = adaptive ? Math.max(4, atoms.length) : iterations;
    var adj = {};
    atoms.forEach(function (a) { adj[a.id] = []; });
    bonds.forEach(function (b) {
      if (!adj[b.a] || !adj[b.b]) return;
      var k = bondKey(b, blind);
      adj[b.a].push({ nb: b.b, key: k });
      adj[b.b].push({ nb: b.a, key: k });
    });
    var labels = {};
    atoms.forEach(function (a) { labels[a.id] = atomLabel(a); });
    for (var it = 0; it < iterations; it++) {
      var newLabels = {};
      atoms.forEach(function (a) {
        var parts = adj[a.id].map(function (e) { return e.key + ":" + labels[e.nb]; }).sort();
        newLabels[a.id] = fnv1a(labels[a.id] + "|" + parts.join(","));
      });
      // Stop as soon as a round draws no new distinctions. Running on past
      // that point cannot change the answer, only the time taken.
      if (adaptive) {
        var before = {}, after = {}, nb = 0, na = 0;
        atoms.forEach(function (a) {
          if (!before[labels[a.id]]) { before[labels[a.id]] = 1; nb++; }
          if (!after[newLabels[a.id]]) { after[newLabels[a.id]] = 1; na++; }
        });
        labels = newLabels;
        if (na === nb && it > 0) break;
        continue;
      }
      labels = newLabels;
    }
    var finalLabels = atoms.map(function (a) { return labels[a.id]; }).sort();
    return fnv1a(finalLabels.join("|") + "#" + bonds.length);
  }

  // Canonicalize a linear repeat unit by contracting it to its cyclic
  // quotient: delete the two "*" chain ends and bond the atoms they hung off.
  // The closed graph depends only on the polymer, not on where the bracket was
  // drawn, so hashing it makes exact matching framing-invariant - the same
  // polyester cut at the ester or mid-chain hashes identically. When the two
  // attachment atoms are already bonded (every vinyl unit, *-CH2-CH2-*) the
  // closure deliberately ADDS a parallel edge rather than bumping the existing
  // bond's order: wlHash counts bonds, so the doubled edge keeps polyethylene
  // distinct from polyacetylene, while merging into the order would conflate
  // a closure with a pi bond (a cyclohexylene backbone would hash equal to an
  // unsaturated open chain). The closure order is the max of the two stub-bond
  // orders so a cut through a double bond (*=CH-CH=* vs *-CH=CH-*) still lands
  // on the same closed graph. Returns null when the input isn't a well-formed
  // two-ended linear unit; callers then fall back to the open-graph hash.
  function closeRepeatUnit(atoms, bonds) {
    var starIds = {};
    var starCount = 0;
    atoms.forEach(function (a) {
      if (a.el === "*") { starIds[a.id] = 1; starCount++; }
    });
    if (starCount !== 2) return null;
    var kept = [], attach = [];
    for (var i = 0; i < bonds.length; i++) {
      var b = bonds[i], aS = !!starIds[b.a], bS = !!starIds[b.b];
      if (aS && bS) return null;                     // star-star bond: malformed
      if (aS) attach.push({ nb: b.b, order: b.order, stereo: b.stereo });
      else if (bS) attach.push({ nb: b.a, order: b.order, stereo: b.stereo });
      else kept.push({ a: b.a, b: b.b, order: b.order, stereo: b.stereo });
    }
    if (attach.length !== 2) return null;            // floating or over-bonded star
    var outAtoms = [];
    atoms.forEach(function (a) {
      if (!starIds[a.id]) outAtoms.push({ id: a.id, el: a.el, charge: a.charge });
    });
    kept.push({
      a: attach[0].nb,
      b: attach[1].nb,                               // may equal attach[0].nb: self-loop, fine
      order: Math.max(attach[0].order, attach[1].order),
      // A cut straight through a double bond leaves its geometry on the stubs;
      // the closure is that same bond put back, so it has to carry it or the
      // framing would decide whether the polymer looked cis or trans.
      stereo: attach[0].stereo || attach[1].stereo
    });
    return { atoms: outAtoms, bonds: kept };
  }

  // ---- repeat-unit folding -------------------------------------------------
  //
  // Closing the unit makes the hash invariant to WHERE the bracket was drawn,
  // but not to HOW MANY units were enclosed. A chemist may legitimately draw
  // poly(ethylene oxide) as *-CH2CH2O-* or as *-CH2CH2OCH2CH2O-*; both are the
  // same polymer, and before folding they hashed differently, so the second
  // drawing missed a library entry containing the first. Folding reduces a unit
  // to its shortest repeating period before hashing.
  //
  // The period is not trusted on inspection - it is VERIFIED by reconstruction.
  // A candidate period d is accepted only if chaining L/d copies of the
  // extracted fragment reproduces a graph isomorphic to the original. That
  // makes the fold safe on rings, pendants and mixed bond orders without
  // needing to reason about each case: anything that does not rebuild exactly
  // is rejected and the unit is left alone.

  function adjacency(atoms, bonds) {
    var adj = {}, i;
    for (i = 0; i < atoms.length; i++) adj[atoms[i].id] = [];
    for (i = 0; i < bonds.length; i++) {
      var b = bonds[i];
      if (!adj[b.a] || !adj[b.b]) continue;
      adj[b.a].push({ nb: b.b, order: b.order, stereo: b.stereo || null });
      adj[b.b].push({ nb: b.a, order: b.order, stereo: b.stereo || null });
    }
    return adj;
  }

  // The chain of backbone atoms running from one "*" to the other. Shortest
  // path, so a ring in the backbone is traversed the short way round; if that
  // choice is wrong for a periodic unit the reconstruction check rejects it.
  function backbonePath(atoms, bonds) {
    var stars = [], byId = {}, i;
    for (i = 0; i < atoms.length; i++) {
      byId[atoms[i].id] = atoms[i];
      if (atoms[i].el === "*") stars.push(atoms[i].id);
    }
    if (stars.length !== 2) return null;
    var adj = adjacency(atoms, bonds);
    var headBond = adj[stars[0]], tailBond = adj[stars[1]];
    if (!headBond || !tailBond || headBond.length !== 1 || tailBond.length !== 1) return null;
    var start = headBond[0].nb, end = tailBond[0].nb;
    if (byId[start].el === "*" || byId[end].el === "*") return null;

    var prev = {}, seen = {}, queue = [start], qi = 0;
    seen[start] = 1;
    while (qi < queue.length) {
      var cur = queue[qi++];
      if (cur === end) break;
      var nb = adj[cur];
      for (i = 0; i < nb.length; i++) {
        var n = nb[i].nb;
        if (seen[n] || byId[n].el === "*") continue;
        seen[n] = 1; prev[n] = cur; queue.push(n);
      }
    }
    if (!seen[end]) return null;
    var path = [end], walk = end;
    while (walk !== start) { walk = prev[walk]; path.push(walk); }
    path.reverse();
    return {
      path: path, adj: adj, byId: byId,
      headStar: stars[0], tailStar: stars[1],
      headOrder: headBond[0].order, tailOrder: tailBond[0].order,
      // Geometry on a chain-end bond has to survive re-capping, or a reframed
      // or folded copy of a cis polymer hashes as the unspecified one and stops
      // matching the entry it came from.
      headStereo: headBond[0].stereo || null, tailStereo: tailBond[0].stereo || null
    };
  }

  // The set of atoms hanging off one backbone atom: substituents, and rings
  // pendant to the backbone. Returns ATOM IDS only - bonds are collected later
  // from the original bond list, because a traversal records only tree edges
  // and would silently drop the closure bond of any pendant ring (phenyl,
  // pyrrolidone, pyridine), turning a ring into an open chain.
  function pendantIds(rootId, bbSet, byId, adj) {
    var out = [], seen = {}, stack = [rootId];
    seen[rootId] = 1;
    while (stack.length) {
      var cur = stack.pop();
      var nb = adj[cur], i;
      for (i = 0; i < nb.length; i++) {
        var n = nb[i].nb;
        if (byId[n].el === "*") continue;              // never absorb a chain end
        if (n !== rootId && bbSet[n]) continue;        // stop at other backbone atoms
        if (seen[n]) continue;
        seen[n] = 1;
        out.push(n);
        stack.push(n);
      }
    }
    return out;
  }

  // Pull out the first d backbone positions plus their pendants, capped with a
  // "*" at each end, as a candidate shorter repeat unit.
  function extractUnit(info, d, allBonds) {
    var path = info.path, byId = info.byId, adj = info.adj, i, k;
    var bbSet = {};
    for (i = 0; i < path.length; i++) bbSet[path[i]] = 1;

    // 1. atom set: the backbone slice plus everything pendant to it
    var inUnit = {}, outAtoms = [];
    function take(id) {
      if (inUnit[id]) return;
      inUnit[id] = 1;
      outAtoms.push({ id: id, el: byId[id].el, charge: byId[id].charge });
    }
    for (i = 0; i < d; i++) {
      take(path[i]);
      var pend = pendantIds(path[i], bbSet, byId, adj);
      for (k = 0; k < pend.length; k++) take(pend[k]);
    }

    // 2. every original bond with BOTH ends inside the unit. This is what
    //    captures ring-closure bonds that a traversal misses.
    var outBonds = [];
    for (i = 0; i < allBonds.length; i++) {
      var b = allBonds[i];
      if (inUnit[b.a] && inUnit[b.b]) outBonds.push({ a: b.a, b: b.b, order: b.order, stereo: b.stereo });
    }

    // 3. cap: head keeps the original head-star bond; tail takes the order of
    //    the bond that linked this fragment to the next one along the backbone.
    var linkOrder = null, linkStereo = null, nb2 = adj[path[d - 1]], j;
    for (j = 0; j < nb2.length; j++) if (nb2[j].nb === path[d]) { linkOrder = nb2[j].order; linkStereo = nb2[j].stereo || null; break; }
    if (linkOrder == null) return null;
    outAtoms.push({ id: "__h", el: "*" });
    outAtoms.push({ id: "__t", el: "*" });
    outBonds.push({ a: "__h", b: path[0], order: info.headOrder, stereo: info.headStereo });
    outBonds.push({ a: path[d - 1], b: "__t", order: linkOrder, stereo: linkStereo });
    return { atoms: outAtoms, bonds: outBonds, linkOrder: linkOrder };
  }

  // Chain k copies of a unit end to end, re-capping the result. Used only to
  // test a candidate fold against the original.
  function chainCopies(unit, k) {
    var atoms = [], bonds = [], c, i;
    var innerA = unit.atoms.filter(function (a) { return a.el !== "*"; });
    var starIds = {};
    unit.atoms.forEach(function (a) { if (a.el === "*") starIds[a.id] = 1; });
    var headAttach = null, tailAttach = null, headOrd = null, tailOrd = null;
    var headSt = null, tailSt = null;
    unit.bonds.forEach(function (b) {
      if (b.a === "__h") { headAttach = b.b; headOrd = b.order; headSt = b.stereo || null; }
      else if (b.b === "__t") { tailAttach = b.a; tailOrd = b.order; tailSt = b.stereo || null; }
    });
    if (headAttach == null || tailAttach == null) return null;
    var prevTail = null;
    for (c = 0; c < k; c++) {
      var pfx = "c" + c + "_";
      for (i = 0; i < innerA.length; i++) atoms.push({ id: pfx + innerA[i].id, el: innerA[i].el, charge: innerA[i].charge });
      for (i = 0; i < unit.bonds.length; i++) {
        var b = unit.bonds[i];
        if (starIds[b.a] || starIds[b.b]) continue;
        // Geometry has to survive the rebuild. foldRepeatUnit accepts a period
        // only if chaining the extracted unit reproduces the ORIGINAL hash, and
        // that hash now includes double-bond geometry - so dropping stereo here
        // made every stereo-bearing unit fail its own fold check. Drawing two
        // repeat units of cis-polybutadiene folded by 1 instead of 2 and then
        // matched nothing in the library.
        bonds.push({ a: pfx + b.a, b: pfx + b.b, order: b.order, stereo: b.stereo });
      }
      if (prevTail !== null) bonds.push({ a: prevTail, b: pfx + headAttach, order: tailOrd, stereo: tailSt || headSt });
      prevTail = pfx + tailAttach;
    }
    atoms.push({ id: "H", el: "*" }, { id: "T", el: "*" });
    bonds.push({ a: "H", b: "c0_" + headAttach, order: headOrd, stereo: headSt });
    bonds.push({ a: prevTail, b: "T", order: tailOrd, stereo: tailSt });
    return { atoms: atoms, bonds: bonds };
  }

  // Reduce a repeat unit to its shortest repeating period. Returns the original
  // arrays unchanged when no shorter period reconstructs exactly.
  function foldRepeatUnit(atoms, bonds) {
    var info = backbonePath(atoms, bonds);
    if (!info) return { atoms: atoms, bonds: bonds, folded: 1 };
    var L = info.path.length;
    if (L < 2) return { atoms: atoms, bonds: bonds, folded: 1 };
    var target = wlHash(atoms, bonds);
    var d;
    for (d = 1; d < L; d++) {
      if (L % d !== 0) continue;
      var unit = extractUnit(info, d, bonds);
      if (!unit) continue;
      var rebuilt = chainCopies(unit, L / d);
      if (!rebuilt) continue;
      if (wlHash(rebuilt.atoms, rebuilt.bonds) === target) {
        return { atoms: unit.atoms, bonds: unit.bonds, folded: L / d };
      }
    }
    return { atoms: atoms, bonds: bonds, folded: 1 };
  }

  // The framing-invariant exact-match key: fold to the shortest period, then
  // hash the closed graph. Null when the unit can't be closed (callers fall
  // back to wlHash of the open graph, preserving behavior for malformed input).
  // The polymer's identity, independent of where the bracket was drawn, how
  // many units it enclosed - and which Kekule structure the aromatic rings
  // were drawn with. That last one was a real gap: 29 of the library's drawn
  // entries did not match their OWN structure redrawn with the alternation
  // started at a different bond, which is a choice a chemist makes without
  // thinking about it. Poly(ethylene naphthalate), poly(2-vinylpyridine) and
  // poly(vinyl carbazole) were among them.
  //
  // Merging aromatic bond orders is safe here precisely because
  // aromaticRingBonds is strict about what counts as aromatic: it needs every
  // atom of the ring to carry exactly one cyclic double bond, so cyclohexene
  // and cyclohexadiene keep their own identities and neither becomes benzene.
  // Applied across the library it changed no entry's neighbours - 640 distinct
  // closed hashes before and after - so nothing merged that should not have.
  // A polyelectrolyte drawn as its salt is the polymer the library stores in
  // parent form: counter-ions left out, acids neutral, quaternary cations kept
  // (PSS is stored as SO3H, PVBTMAC as N+ with no Cl-). Drawn as SO3- Na+ or
  // COO-, it missed its own entry. This reduces a drawing to that form: keep
  // only what is bonded to a chain end, drop alkali and alkaline-earth metals
  // (the covalent O-Na drawing), then neutralise the leftover charge. Anions
  // bonded to a cation (nitro, N-oxide, azide) and zwitterions are untouched.
  var SALT_METALS = { Li: 1, Na: 1, K: 1, Rb: 1, Cs: 1, Mg: 1, Ca: 1, Sr: 1, Ba: 1 };
  function parentForm(atoms, bonds) {
    var byId = {}, adj = {}, keep = {}, stack = [];
    atoms.forEach(function (a) { byId[a.id] = a; adj[a.id] = []; });
    bonds.forEach(function (b) {
      if (adj[b.a] && adj[b.b]) { adj[b.a].push({ n: b.b, o: b.order || 1 }); adj[b.b].push({ n: b.a, o: b.order || 1 }); }
    });
    atoms.forEach(function (a) { if (a.el === "*") { keep[a.id] = 1; stack.push(a.id); } });
    if (!stack.length) return { atoms: atoms, bonds: bonds, changed: false };
    while (stack.length) {
      adj[stack.pop()].forEach(function (e) {
        if (!keep[e.n] && !SALT_METALS[byId[e.n].el]) { keep[e.n] = 1; stack.push(e.n); }
      });
    }
    var out = atoms.filter(function (a) { return keep[a.id]; })
                   .map(function (a) { return { id: a.id, el: a.el, charge: a.charge }; });
    var changed = out.length !== atoms.length, net = 0, chg = {};
    out.forEach(function (a) { net += a.charge || 0; chg[a.id] = a.charge || 0; });
    out.forEach(function (a) {
      var nbs = adj[a.id].filter(function (e) { return keep[e.n]; });
      var nextToIon = nbs.some(function (e) { return chg[e.n] !== 0; });
      var valence = nbs.reduce(function (s, e) { return s + e.o; }, 0);
      if (net < 0 && a.charge === -1 && /^(O|S|N)$/.test(a.el) && !nextToIon) { a.charge = 0; net++; changed = true; }
      // An ammonium that still carries an H (fewer than four bonds) is a
      // protonated amine; one with four is quaternary and stays charged.
      else if (net > 0 && a.charge === 1 && a.el === "N" && valence < 4 && !nextToIon) { a.charge = 0; net--; changed = true; }
    });
    if (!changed) return { atoms: atoms, bonds: bonds, changed: false };
    return {
      atoms: out,
      bonds: bonds.filter(function (b) { return keep[b.a] && keep[b.b]; }),
      changed: true
    };
  }

  function closedHash(atoms, bonds, blind) {
    var reduced = foldRepeatUnit(atoms, bonds);
    var closed = closeRepeatUnit(reduced.atoms, reduced.bonds);
    return closed ? aromaticBlindHash(closed.atoms, closed.bonds, blind) : null;
  }

  // The same identity with geometry ignored. A drawing that leaves a backbone
  // double bond unspecified is not wrong, it is unspecific: the honest answer
  // is every polymer whose skeleton matches, with a note that geometry would
  // separate them. Matching that needs an identity both forms share.
  function blindHash(atoms, bonds) { return closedHash(atoms, bonds, true); }

  // Does this unit have a backbone double bond whose geometry was never stated?
  // That is the trigger for answering stereo-blind and saying so.
  function hasUnsetStereo(atoms, bonds) {
    var byId = {};
    atoms.forEach(function (a) { byId[a.id] = a; });
    for (var i = 0; i < bonds.length; i++) {
      var b = bonds[i];
      if (b.order !== 2 || b.stereo) continue;
      var x = byId[b.a], y = byId[b.b];
      if (!x || !y || x.el !== "C" || y.el !== "C") continue;
      // A double bond inside a ring cannot be cis/trans in the sense meant
      // here, and an aromatic ring is full of them.
      if (inSameRing(atoms, bonds, b)) continue;
      return true;
    }
    return false;
  }

  function inSameRing(atoms, bonds, bond) {
    // Reachable from a to b without using this bond => the bond closes a ring.
    var adj = {};
    atoms.forEach(function (a) { adj[a.id] = []; });
    bonds.forEach(function (b) {
      if (b === bond) return;
      if (!adj[b.a] || !adj[b.b]) return;
      adj[b.a].push(b.b); adj[b.b].push(b.a);
    });
    var seen = {}, stack = [bond.a];
    seen[bond.a] = 1;
    while (stack.length) {
      var cur = stack.pop();
      if (cur === bond.b) return true;
      (adj[cur] || []).forEach(function (n) { if (!seen[n]) { seen[n] = 1; stack.push(n); } });
    }
    return false;
  }

  // ---- canonical PSMILES support ------------------------------------------
  //
  // PSMILES writes a repeat unit as SMILES with two "*" wildcards marking where
  // the chain continues: [*]CCO[*] is poly(ethylene oxide). One polymer has many
  // valid PSMILES because the bracket can be cut at any backbone bond, so a
  // canonical form is needed before the string can be used as an identity.
  //
  // The published recipe is: fold to the shortest unit, cyclize, canonicalize
  // the ring, then break the closure bond back open. Step 4 is the awkward one -
  // after a canonicalizer reorders atoms, the bond you closed is no longer
  // trivially identifiable, and guessing wrong silently emits a valid-looking
  // string for a different polymer.
  //
  // This sidesteps it. Rather than cut one bond and hope, enumerate EVERY legal
  // framing (there are exactly L, one per backbone bond), hand each to the
  // canonicalizer, and let the caller take the lexicographically smallest
  // string. Any starting frame produces the same set, so the minimum is the same
  // from any drawing - which is the property a canonical form has to have. The
  // cost is L canonicalization calls, and L is a handful for any real unit.
  //
  // Only BACKBONE bonds are cut. Cutting a bond in a pendant ring would move the
  // chain ends onto the phenyl of polystyrene and describe a different polymer
  // entirely, so the rotation is restricted to the backbone cycle.
  function repeatUnitFramings(atoms, bonds) {
    var reduced = foldRepeatUnit(atoms, bonds);
    var info = backbonePath(reduced.atoms, reduced.bonds);
    if (!info) return null;
    var path = info.path, L = path.length, i, j;
    var byId = info.byId;

    // core = everything except the two chain-end stars
    var starSet = {};
    starSet[info.headStar] = 1; starSet[info.tailStar] = 1;
    var coreAtoms = [], coreBonds = [];
    for (i = 0; i < reduced.atoms.length; i++) {
      if (!starSet[reduced.atoms[i].id]) coreAtoms.push(reduced.atoms[i]);
    }
    for (i = 0; i < reduced.bonds.length; i++) {
      var b = reduced.bonds[i];
      if (!starSet[b.a] && !starSet[b.b]) coreBonds.push(b);
    }
    // Close the backbone into a cycle, exactly as closeRepeatUnit does - and
    // note that this can create a PARALLEL edge. In any vinyl unit (*-CH2-CH2-*)
    // the two attachment atoms are already bonded, so the cycle carries two
    // distinct edges between the same pair. Cutting has to target one specific
    // edge, so the cycle is indexed by POSITION in the bond list rather than by
    // endpoints; matching on endpoints removes both and disconnects the unit.
    var cyclic = coreBonds.map(function (b) { return { a: b.a, b: b.b, order: b.order, stereo: b.stereo || null }; });

    // Is edge `skip` a bridge of the core graph? If its two ends stay connected
    // without it, it lies in a ring and must NOT be cut. Restricting to the
    // backbone path is not enough on its own: in PET or polycarbonate the
    // backbone runs THROUGH an aromatic ring, so some backbone bonds are ring
    // bonds, and cutting one tears benzene open and emits a star double-bonded
    // to a carbon - a different compound wearing the right atom count.
    function stillConnected(skip) {
      var u = cyclic[skip].a, v = cyclic[skip].b, adj2 = {}, k;
      for (k = 0; k < coreAtoms.length; k++) adj2[coreAtoms[k].id] = [];
      for (k = 0; k < cyclic.length; k++) {
        if (k === skip) continue;
        if (!adj2[cyclic[k].a] || !adj2[cyclic[k].b]) continue;
        adj2[cyclic[k].a].push(cyclic[k].b);
        adj2[cyclic[k].b].push(cyclic[k].a);
      }
      var seen2 = {}, stack = [u];
      seen2[u] = 1;
      while (stack.length) {
        var cur = stack.pop();
        if (cur === v) return true;
        var nb2 = adj2[cur] || [];
        for (k = 0; k < nb2.length; k++) if (!seen2[nb2[k]]) { seen2[nb2[k]] = 1; stack.push(nb2[k]); }
      }
      return false;
    }

    var ringIdx = [], used = {};
    for (i = 0; i + 1 < L; i++) {
      var found = -1;
      for (j = 0; j < cyclic.length; j++) {
        if (used[j]) continue;
        if ((cyclic[j].a === path[i] && cyclic[j].b === path[i + 1]) ||
            (cyclic[j].a === path[i + 1] && cyclic[j].b === path[i])) { found = j; break; }
      }
      if (found === -1) return null;
      used[found] = 1;
      // Cuttable only if it is a bridge (not a ring bond) AND a single bond.
      // PSMILES attachment points are single bonds by convention, and cutting a
      // backbone C=C emits "[*]=C..." - which is not just unconventional, it
      // WINS the lexicographic minimum, because "=" (0x3D) sorts below "C"
      // (0x43). One double bond in the backbone would otherwise hijack the
      // canonical form of every diene rubber in the library.
      if (cyclic[found].order === 1 && !stillConnected(found)) ringIdx.push(found);
    }
    var closeOrder = Math.max(info.headOrder, info.tailOrder);
    cyclic.push({ a: path[L - 1], b: path[0], order: closeOrder, stereo: info.headStereo || info.tailStereo });
    // The closure is where the unit was actually drawn, so it is always legal -
    // but prefer single-bond framings when any exist.
    if (closeOrder === 1 || !ringIdx.length) ringIdx.push(cyclic.length - 1);

    // one framing per backbone bond: drop that edge, cap both loose ends with "*"
    var out = [];
    for (i = 0; i < ringIdx.length; i++) {
      var cutAt = ringIdx[i], cut = cyclic[cutAt];
      var fAtoms = coreAtoms.map(function (a) { return { id: a.id, el: a.el, charge: a.charge }; });
      var fBonds = [];
      for (j = 0; j < cyclic.length; j++) {
        if (j === cutAt) continue;
        fBonds.push({ a: cyclic[j].a, b: cyclic[j].b, order: cyclic[j].order, stereo: cyclic[j].stereo });
      }
      fAtoms.push({ id: "__s0", el: "*" }, { id: "__s1", el: "*" });
      fBonds.push({ a: "__s0", b: cut.b, order: cut.order, stereo: cut.stereo });
      fBonds.push({ a: cut.a, b: "__s1", order: cut.order, stereo: cut.stereo });
      out.push({ atoms: fAtoms, bonds: fBonds });
    }
    return out;
  }

  // ---- valence ------------------------------------------------------------
  //
  // Generous max valence per element (bond-order sum), with slack for formal
  // charge. The purpose is to catch obvious mistakes - a typo'd bond, a
  // fourth substituent on an oxygen - not to referee real edge-case
  // chemistry, so this errs high. Lives here rather than in the CI checker
  // because the editor needs the same answer while you draw: a structure that
  // would fail the data check should look wrong on the canvas immediately,
  // not at search time with a message that names no atom.
  var MAX_VALENCE = {
    H: 1, C: 4, N: 3, O: 2, F: 1, Cl: 1, Br: 1, I: 1,
    S: 6, P: 5, Si: 4, B: 3, Sn: 4
  };

  // Ids of atoms carrying more bonding than the element allows. Unrecognized
  // labels return no opinion at all: "*" chain ends, and the editor's
  // condensed superatom vertices (NO2, Ph, tBu), are not elements and their
  // valence is not this function's to judge.
  function overValentAtoms(atoms, bonds) {
    var sum = {}, byId = {};
    atoms.forEach(function (a) { sum[a.id] = 0; byId[a.id] = a; });
    bonds.forEach(function (b) {
      if (sum[b.a] === undefined || sum[b.b] === undefined) return;
      sum[b.a] += b.order || 0;
      sum[b.b] += b.order || 0;
    });
    var bad = [];
    atoms.forEach(function (a) {
      if (a.el === "*") return;
      var max = MAX_VALENCE[a.el];
      if (max === undefined) return;
      if ((sum[a.id] || 0) > max + Math.abs(a.charge || 0)) bad.push(a.id);
    });
    return bad;
  }

  // ---- monomer recovery ---------------------------------------------------
  //
  // Addition and ring-opening polymerisation are isomerisations: the repeat
  // unit is the monomer with one bond moved. That move is reversible, but only
  // if you know WHICH move it was - and the entry's mechanism class says. So
  // the rule is chosen by declared class, never inferred from the shape of the
  // graph, and a class with no defined reverse yields nothing at all.
  //
  // Every derived monomer is checked by ROUND TRIP: re-apply the forward
  // transform and require the original hash back. A monomer that does not
  // rebuild its own polymer is not returned. That is what makes this safe to
  // put on a page - the alternative, printing a plausible-looking monomer,
  // would be a chemistry claim nobody verified.
  //
  // Step-growth is absent on purpose: a polyester repeat unit came from a diol
  // AND a diacid, and one unit cannot say which pair. Silicones and
  // polyoxymethylene are refused too - closing their unit gives a two-membered
  // ring, when the real monomers are cyclic oligomers (D4, trioxane).
  function starAttachments(atoms, bonds) {
    var stars = {}, n = 0;
    atoms.forEach(function (a) { if (a.el === "*") { stars[a.id] = 1; n++; } });
    if (n !== 2) return null;
    var attach = [];
    for (var i = 0; i < bonds.length; i++) {
      var b = bonds[i], aS = !!stars[b.a], bS = !!stars[b.b];
      if (aS && bS) return null;
      if (aS) attach.push({ at: b.b, order: b.order });
      else if (bS) attach.push({ at: b.a, order: b.order });
    }
    return attach.length === 2 ? { stars: stars, attach: attach } : null;
  }
  function coreOf(atoms, bonds) {
    var stars = {};
    atoms.forEach(function (a) { if (a.el === "*") stars[a.id] = 1; });
    return {
      atoms: atoms.filter(function (a) { return !stars[a.id]; })
                  .map(function (a) { return { id: a.id, el: a.el, charge: a.charge }; }),
      bonds: bonds.filter(function (b) { return !stars[b.a] && !stars[b.b]; })
                  .map(function (b) { return { a: b.a, b: b.b, order: b.order, stereo: b.stereo }; })
    };
  }
  function findBond(list, x, y) {
    for (var i = 0; i < list.length; i++) {
      if ((list[i].a === x && list[i].b === y) || (list[i].a === y && list[i].b === x)) return list[i];
    }
    return null;
  }
  function pathBetween(graph, from, to) {
    var adj = {};
    graph.atoms.forEach(function (a) { adj[a.id] = []; });
    graph.bonds.forEach(function (b) { if (adj[b.a] && adj[b.b]) { adj[b.a].push(b.b); adj[b.b].push(b.a); } });
    var prev = {}, seen = {}, queue = [from];
    seen[from] = 1;
    while (queue.length) {
      var c = queue.shift();
      for (var i = 0; i < adj[c].length; i++) {
        var nb = adj[c][i];
        if (seen[nb]) continue;
        seen[nb] = 1; prev[nb] = c; queue.push(nb);
      }
    }
    if (!seen[to]) return null;
    var path = [to], w = to;
    while (w !== from) { w = prev[w]; path.push(w); }
    return path.reverse();
  }

  // vinyl / acrylate / methacrylate: the two attachment carbons were the alkene
  function monomerVinyl(atoms, bonds) {
    var info = starAttachments(atoms, bonds);
    if (!info) return null;
    var byId = {};
    atoms.forEach(function (a) { byId[a.id] = a; });
    var p = info.attach[0], q = info.attach[1];
    if (!byId[p.at] || !byId[q.at] || byId[p.at].el !== "C" || byId[q.at].el !== "C") return null;
    var link = findBond(bonds, p.at, q.at);
    if (!link || link.order !== 1) return null;
    // The alkene of a vinyl monomer is never a RING bond, so if the chain
    // attaches at two atoms that are already in a ring together, this was not
    // vinyl addition. Poly(anthracene) is filed under "Addition (vinyl)" and
    // is really made by oxidative coupling: turning its ring bond into an
    // alkene produced C14H8, two hydrogens short of anthracene, and drew a
    // monomer that does not exist.
    if (inSameRing(atoms, bonds, link)) return null;
    var m = coreOf(atoms, bonds);
    var lb = findBond(m.bonds, p.at, q.at);
    if (!lb) return null;
    lb.order = 2;
    // The reaction centre: the bond that differs between monomer and polymer.
    // It was already known here - the whole rule is "change this bond" - and
    // was simply being thrown away.
    m.centre = [[p.at, q.at]];
    return m;
  }
  // conjugated diene, 1,4-addition: *-CH2-CH=CH-CH2-* came from CH2=CH-CH=CH2
  function monomerDiene(atoms, bonds) {
    var info = starAttachments(atoms, bonds);
    if (!info) return null;
    var p = info.attach[0], q = info.attach[1];
    if (findBond(bonds, p.at, q.at)) return null;
    var m = coreOf(atoms, bonds);
    var path = pathBetween(m, p.at, q.at);
    if (!path || path.length !== 4) return null;
    var byId = {};
    m.atoms.forEach(function (a) { byId[a.id] = a; });
    for (var i = 0; i < 4; i++) if (!byId[path[i]] || byId[path[i]].el !== "C") return null;
    var b01 = findBond(m.bonds, path[0], path[1]),
        b12 = findBond(m.bonds, path[1], path[2]),
        b23 = findBond(m.bonds, path[2], path[3]);
    if (!b01 || !b12 || !b23 || b12.order !== 2) return null;
    b01.order = 2; b12.order = 1; b23.order = 2;
    m.centre = [[path[0], path[1]], [path[1], path[2]], [path[2], path[3]]];
    // The monomer has no backbone geometry. cis- and trans-1,4-polybutadiene
    // come from the SAME butadiene; which one you get is the catalyst's doing,
    // not the monomer's. So the geometry is dropped here, and the round-trip
    // check for dienes compares stereo-blind for exactly that reason.
    b12.stereo = undefined;
    return m;
  }
  // lactam / lactone / carbonate / epoxide: the ring closes back up.
  //
  // minRing is a floor on the size of the ring that reforms. It exists because
  // closing the unit is only the reverse of the polymerisation when the ring
  // that opens is the ring that closes - and for two whole families it is not:
  //
  //   - N-carboxyanhydrides expel CO2 as they polymerise, so a polypeptide
  //     repeat unit closes to a 3-membered alpha-lactam, not to the 5-membered
  //     NCA that was actually used. Poly(L-leucine) came out as C6H11NO when
  //     leucine NCA is C7H11NO3, a whole CO2 adrift.
  //   - 2-oxazolines rearrange: the 5-ring oxazoline becomes an amide-linked
  //     backbone, which closes to a 3-membered acetylaziridine. Same molecular
  //     formula as the real monomer, so a formula check waves it through -
  //     a different compound entirely.
  //
  // Epoxides legitimately give 3-rings, so the floor is applied per class
  // rather than globally.
  function monomerRingOpen(atoms, bonds, minRing) {
    var closed = closeRepeatUnit(atoms, bonds);
    if (!closed) return null;
    var seen = {};
    for (var i = 0; i < closed.bonds.length; i++) {
      var b = closed.bonds[i];
      if (b.a === b.b) return null;                 // self-loop: not a ring
      var k = [b.a, b.b].sort().join("|");
      if (seen[k]) return null;                     // two-membered ring
      seen[k] = 1;
    }
    if (minRing) {
      // The reformed ring is the shortest path between the two attachment
      // atoms in the open unit, plus the bond that closes it.
      var info = starAttachments(atoms, bonds);
      if (!info) return null;
      var core = coreOf(atoms, bonds);
      var path = pathBetween(core, info.attach[0].at, info.attach[1].at);
      if (!path || path.length < minRing) return null;
    }
    // The bond the ring reforms across is exactly the one that broke on
    // opening - the reaction centre, free of charge.
    var att = starAttachments(atoms, bonds);
    if (att) closed.centre = [[att.attach[0].at, att.attach[1].at]];
    return closed;
  }
  function monomerLactam(atoms, bonds) { return monomerRingOpen(atoms, bonds, 5); }

  // Coupling: the monomer is the repeat unit with its two chain ends capped.
  // Oxidative and cross-coupling polymerisations join ring to ring, losing two
  // hydrogens (FeCl3, oxidative) or two halides (Suzuki, Stille, Yamamoto), so
  // reversing one is simply removing the two attachment points - the implicit
  // hydrogen returns on its own. Thiophene-2,5-diyl becomes thiophene.
  //
  // No reaction centre is reported. For a vinyl polymer the centre is the bond
  // that was the alkene; here the two attachment atoms are not bonded to each
  // other at all, so there is no bond to highlight and claiming one would point
  // at the wrong place.
  function monomerCoupling(atoms, bonds) {
    var info = starAttachments(atoms, bonds);
    if (!info) return null;
    var m = coreOf(atoms, bonds);
    if (!m || !m.atoms.length) return null;
    return { atoms: m.atoms, bonds: m.bonds };
  }

  // Alkyne addition is the vinyl rule one bond order up: the repeat unit's
  // backbone C=C was a C#C in the monomer, just as a vinyl unit's C-C was a
  // C=C. Polyacetylene is -CH=CH- and comes from HC#CH.
  function monomerAlkyne(atoms, bonds) {
    var info = starAttachments(atoms, bonds);
    if (!info) return null;
    var byId = {};
    atoms.forEach(function (a) { byId[a.id] = a; });
    var p = info.attach[0], q = info.attach[1];
    if (!byId[p.at] || !byId[q.at] || byId[p.at].el !== "C" || byId[q.at].el !== "C") return null;
    var link = findBond(bonds, p.at, q.at);
    if (!link || link.order !== 2) return null;
    if (inSameRing(atoms, bonds, link)) return null;
    var m = coreOf(atoms, bonds);
    if (!m) return null;
    var lb = findBond(m.bonds, p.at, q.at);
    if (!lb) return null;
    lb.order = 3;
    lb.stereo = undefined;
    return { atoms: m.atoms, bonds: m.bonds, centre: [[p.at, q.at]] };
  }

  // --- step-growth condensation -------------------------------------------
  // A polyester repeat unit did come from a diol and a diacid, and until now
  // the card said exactly that and then stopped: "one repeat unit cannot say
  // which pair of monomers it came from". That is true of the OPEN unit and
  // false of the closed one. Join the two chain ends and the backbone becomes a
  // ring whose ester linkages are precisely the bonds that formed during
  // polymerisation. Cut them, cap the pieces, and the pair comes back.
  //
  //   PET       -O-CH2CH2-O-CO-C6H4-CO-      -> HOCH2CH2OH + HOOC-C6H4-COOH
  //   nylon 6,6 -NH-(CH2)6-NH-CO-(CH2)4-CO-  -> H2N(CH2)6NH2 + HOOC(CH2)4COOH
  //   an AB polyester, one linkage in the ring, gives one hydroxy acid.
  //
  // A urethane is included because reversing it is the same cut with different
  // caps and no condensate: break the C-O bond, the alcohol gets its hydrogen
  // back and the acyl C=O plus its nitrogen becomes an isocyanate. Poly(ester)
  // loses water; poly(urethane) loses nothing, which the byproduct field says.
  //
  // A urea is deliberately NOT included. -NH-R-NH-CO-NH-R'-NH-CO- is symmetric
  // in its two nitrogens, so nothing in the repeat unit says which of them came
  // from the diamine and which from the diisocyanate. Both answers fit and the
  // rule would be picking one.
  //
  // Three guards keep the rest honest:
  //   - only bonds on the BACKBONE count. A pendant carboxylic acid matches the
  //     ester pattern exactly (poly(aspartic acid) has one), and cutting it
  //     would hand back a fragment that was never a monomer.
  //   - every linkage on that backbone must be the same kind. A unit carrying
  //     both an ester and an amide in the chain has more than one plausible
  //     monomer pair, and choosing between them is a guess.
  //   - the cut has to leave at most two distinct species. More than that means
  //     the unit was not the true period and the "monomers" would be fragments.
  var CONDENSATION_WATER = { ester: 1, amide: 1, urethane: 0 };

  // The set of bonds lying on the chain itself: the shortest route between the
  // two attachment atoms, plus the bond that closes the ring between them.
  function backboneBondSet(atoms, bonds) {
    var info = starAttachments(atoms, bonds);
    if (!info) return null;
    var core = coreOf(atoms, bonds);
    var path = pathBetween(core, info.attach[0].at, info.attach[1].at);
    if (!path) return null;
    var set = {};
    var key = function (x, y) { return [String(x), String(y)].sort().join(" "); };
    for (var i = 0; i + 1 < path.length; i++) set[key(path[i], path[i + 1])] = 1;
    set[key(info.attach[0].at, info.attach[1].at)] = 1;
    return { set: set, key: key };
  }

  function condensationLinkages(closed) {
    var byId = {}, adj = {};
    closed.atoms.forEach(function (a) { byId[a.id] = a; adj[a.id] = []; });
    closed.bonds.forEach(function (b) {
      if (!adj[b.a] || !adj[b.b]) return;
      adj[b.a].push(b); adj[b.b].push(b);
    });
    function other(b, id) { return b.a === id ? b.b : b.a; }
    var links = [];
    closed.atoms.forEach(function (a) {
      if (a.el !== "C") return;
      var nb = adj[a.id];
      var dbl = nb.filter(function (b) { return b.order === 2 && byId[other(b, a.id)].el === "O"; });
      if (dbl.length !== 1) return;                       // not a carbonyl
      var het = nb.filter(function (b) {
        var e = byId[other(b, a.id)].el;
        return b.order === 1 && (e === "O" || e === "N");
      });
      var els = het.map(function (b) { return byId[other(b, a.id)].el; }).sort().join("");
      var pick = null;
      if (els === "O") pick = { kind: "ester", bond: het[0] };
      else if (els === "N") pick = { kind: "amide", bond: het[0] };
      else if (els === "NO") {
        var ob = null, nbd = null;
        het.forEach(function (b) { if (byId[other(b, a.id)].el === "O") ob = b; else nbd = b; });
        pick = { kind: "urethane", bond: ob, nBond: nbd };
      }
      // "OO" is a carbonate and "NN" a urea; both are left alone above.
      if (!pick || !pick.bond) return;
      pick.acyl = a.id;
      pick.hetero = other(pick.bond, a.id);
      if (pick.nBond) pick.nitrogen = other(pick.nBond, a.id);
      links.push(pick);
    });
    return links;
  }

  function componentsOf(graph) {
    var adj = {};
    graph.atoms.forEach(function (a) { adj[a.id] = []; });
    graph.bonds.forEach(function (b) { if (adj[b.a] && adj[b.b]) { adj[b.a].push(b.b); adj[b.b].push(b.a); } });
    var seen = {}, out = [];
    graph.atoms.forEach(function (a) {
      if (seen[a.id]) return;
      var ids = {}, stack = [a.id];
      seen[a.id] = 1; ids[a.id] = 1;
      while (stack.length) {
        var c = stack.pop();
        (adj[c] || []).forEach(function (n) { if (!seen[n]) { seen[n] = 1; ids[n] = 1; stack.push(n); } });
      }
      out.push({
        atoms: graph.atoms.filter(function (x) { return ids[x.id]; }),
        bonds: graph.bonds.filter(function (b) { return ids[b.a] && ids[b.b]; })
      });
    });
    return out;
  }

  function monomerCondensation(atoms, bonds) {
    var closed = closeRepeatUnit(atoms, bonds);
    if (!closed) return null;
    var bb = backboneBondSet(atoms, bonds);
    if (!bb) return null;
    var links = condensationLinkages(closed).filter(function (l) {
      return bb.set[bb.key(l.bond.a, l.bond.b)];
    });
    if (!links.length) return null;
    var kind = links[0].kind;
    for (var i = 1; i < links.length; i++) if (links[i].kind !== kind) return null;

    // Work on a copy: drop each linkage bond and cap what it leaves behind.
    var outAtoms = closed.atoms.map(function (a) { return { id: a.id, el: a.el, charge: a.charge }; });
    var cutKeys = {};
    links.forEach(function (l) { cutKeys[bb.key(l.bond.a, l.bond.b)] = 1; });
    var outBonds = closed.bonds.filter(function (b) { return !cutKeys[bb.key(b.a, b.b)]; })
                               .map(function (b) { return { a: b.a, b: b.b, order: b.order, stereo: b.stereo }; });
    var capId = 0, cuts = [];
    links.forEach(function (l) {
      if (kind === "urethane") {
        // The acyl carbon keeps its =O; its C-N becomes C=N and the whole group
        // is an isocyanate. The alcohol oxygen simply regains its hydrogen.
        var nb = findBond(outBonds, l.acyl, l.nitrogen);
        if (nb) nb.order = 2;
        cuts.push({ acyl: l.acyl, hetero: l.hetero, nitrogen: l.nitrogen, cap: null });
      } else {
        // Ester and amide both give a carboxylic acid on the acyl side; the
        // oxygen or nitrogen on the other side regains a hydrogen implicitly.
        var oid = "__cap" + (capId++);
        outAtoms.push({ id: oid, el: "O" });
        outBonds.push({ a: l.acyl, b: oid, order: 1 });
        cuts.push({ acyl: l.acyl, hetero: l.hetero, cap: oid });
      }
    });

    var parts = componentsOf({ atoms: outAtoms, bonds: outBonds });
    if (!parts.length) return null;
    // Collapse duplicates - a unit written as two periods yields each monomer
    // twice - and refuse anything that leaves more than a pair behind.
    var seenHash = {}, distinct = [];
    for (i = 0; i < parts.length; i++) {
      if (parts[i].atoms.length < 2) return null;         // a lone capping atom
      var h = wlHash(parts[i].atoms, parts[i].bonds);
      if (seenHash[h]) continue;
      seenHash[h] = 1; distinct.push(parts[i]);
    }
    if (distinct.length > 2) return null;

    var merged = { atoms: [], bonds: [] };
    distinct.forEach(function (p) {
      merged.atoms = merged.atoms.concat(p.atoms);
      merged.bonds = merged.bonds.concat(p.bonds);
    });
    merged.parts = distinct;
    merged.linkage = kind;
    merged.byproduct = CONDENSATION_WATER[kind] ? "H2O" : null;
    merged.cuts = cuts;
    merged.centre = [];              // the bonds that form do not exist yet
    return merged;
  }

  // Reverse the cut: take the caps back off, restore each linkage, then reopen
  // the ring where the original was cut. This is what makes the derivation a
  // round trip rather than an assertion - a mis-capped fragment cannot be put
  // back into the unit it came from.
  function forwardCondensation(m, info) {
    if (!m.cuts) return null;
    var capIds = {};
    m.cuts.forEach(function (c) { if (c.cap) capIds[c.cap] = 1; });
    var atoms = m.atoms.filter(function (a) { return !capIds[a.id]; })
                       .map(function (a) { return { id: a.id, el: a.el, charge: a.charge }; });
    var bonds = m.bonds.filter(function (b) { return !capIds[b.a] && !capIds[b.b]; })
                       .map(function (b) { return { a: b.a, b: b.b, order: b.order, stereo: b.stereo }; });
    m.cuts.forEach(function (c) {
      if (c.nitrogen != null) {
        var nb = findBond(bonds, c.acyl, c.nitrogen);
        if (nb) nb.order = 1;                            // isocyanate back to amide
      }
      bonds.push({ a: c.acyl, b: c.hetero, order: 1 });
    });
    // Reopen at the same two atoms the stored unit was cut between.
    var p = info.attach[0], q = info.attach[1];
    var link = findBond(bonds, p.at, q.at);
    if (!link) return null;
    bonds = bonds.filter(function (b) { return b !== link; });
    atoms.push({ id: "__m0", el: "*" }, { id: "__m1", el: "*" });
    bonds.push({ a: "__m0", b: p.at, order: p.order });
    bonds.push({ a: q.at, b: "__m1", order: q.order });
    return { atoms: atoms, bonds: bonds };
  }

  var MONOMER_RULES = {
    "Addition (vinyl)": { back: monomerVinyl, kind: "vinyl" },
    "Addition (acrylate)": { back: monomerVinyl, kind: "vinyl" },
    "Addition (methacrylate)": { back: monomerVinyl, kind: "vinyl" },
    "Addition (diene)": { back: monomerDiene, kind: "diene" },
    "Ring-opening": { back: monomerRingOpen, kind: "ring" },
    "Ring-opening (polyamide)": { back: monomerLactam, kind: "ring" },
    "Ring-opening (silicone)": { back: monomerRingOpen, kind: "ring" },
    "Step-growth (coupling)": { back: monomerCoupling, kind: "coupling" },
    "Step-growth (polyester)": { back: monomerCondensation, kind: "condensation" },
    "Step-growth (polyamide)": { back: monomerCondensation, kind: "condensation" },
    "Step-growth (polyurethane)": { back: monomerCondensation, kind: "condensation" },
    "Addition (alkyne)": { back: monomerAlkyne, kind: "alkyne" }
  };

  // Forward transforms, used only to verify the reverse.
  function forwardAlkyne(m, info) {
    var p = info.attach[0], q = info.attach[1];
    var out = { atoms: m.atoms.slice(), bonds: m.bonds.map(function (b) { return { a: b.a, b: b.b, order: b.order, stereo: b.stereo }; }) };
    var lb = findBond(out.bonds, p.at, q.at);
    if (!lb || lb.order !== 3) return null;
    lb.order = 2;
    out.atoms = out.atoms.concat([{ id: "__m0", el: "*" }, { id: "__m1", el: "*" }]);
    out.bonds.push({ a: "__m0", b: p.at, order: p.order }, { a: q.at, b: "__m1", order: q.order });
    return out;
  }
  function forwardCoupling(m, info) {
    var p = info.attach[0], q = info.attach[1];
    var out = { atoms: m.atoms.slice(), bonds: m.bonds.map(function (b) { return { a: b.a, b: b.b, order: b.order, stereo: b.stereo }; }) };
    out.atoms = out.atoms.concat([{ id: "__m0", el: "*" }, { id: "__m1", el: "*" }]);
    out.bonds.push({ a: "__m0", b: p.at, order: p.order }, { a: q.at, b: "__m1", order: q.order });
    return out;
  }
  function forwardVinyl(m, info) {
    var p = info.attach[0], q = info.attach[1];
    var out = { atoms: m.atoms.slice(), bonds: m.bonds.map(function (b) { return { a: b.a, b: b.b, order: b.order, stereo: b.stereo }; }) };
    var lb = findBond(out.bonds, p.at, q.at);
    if (!lb) return null;
    lb.order = 1;
    out.atoms = out.atoms.concat([{ id: "__m0", el: "*" }, { id: "__m1", el: "*" }]);
    out.bonds.push({ a: "__m0", b: p.at, order: p.order }, { a: q.at, b: "__m1", order: q.order });
    return out;
  }
  function forwardDiene(m, info) {
    var p = info.attach[0], q = info.attach[1];
    var out = { atoms: m.atoms.slice(), bonds: m.bonds.map(function (b) { return { a: b.a, b: b.b, order: b.order, stereo: b.stereo }; }) };
    var path = pathBetween(m, p.at, q.at);
    if (!path || path.length !== 4) return null;
    var b01 = findBond(out.bonds, path[0], path[1]),
        b12 = findBond(out.bonds, path[1], path[2]),
        b23 = findBond(out.bonds, path[2], path[3]);
    if (!b01 || !b12 || !b23) return null;
    b01.order = 1; b12.order = 2; b23.order = 1;
    out.atoms = out.atoms.concat([{ id: "__m0", el: "*" }, { id: "__m1", el: "*" }]);
    out.bonds.push({ a: "__m0", b: p.at, order: p.order }, { a: q.at, b: "__m1", order: q.order });
    return out;
  }
  function forwardRingOpen(m, info) {
    var p = info.attach[0], q = info.attach[1];
    var out = {
      atoms: m.atoms.concat([{ id: "__m0", el: "*" }, { id: "__m1", el: "*" }]),
      bonds: m.bonds.filter(function (b) {
        return !((b.a === p.at && b.b === q.at) || (b.a === q.at && b.b === p.at));
      }).map(function (b) { return { a: b.a, b: b.b, order: b.order, stereo: b.stereo }; })
    };
    out.bonds.push({ a: "__m0", b: p.at, order: p.order }, { a: q.at, b: "__m1", order: q.order });
    return out;
  }
  var MONOMER_FORWARD = { vinyl: forwardVinyl, diene: forwardDiene, ring: forwardRingOpen, coupling: forwardCoupling, alkyne: forwardAlkyne, condensation: forwardCondensation };

  // Returns { atoms, bonds, kind } for the monomer, or null when the class has
  // no defined reverse, the pattern does not match, or the round trip fails.
  function deriveMonomer(atoms, bonds, cls) {
    var rule = MONOMER_RULES[cls];
    if (!rule) return null;
    var info = starAttachments(atoms, bonds);
    if (!info) return null;
    var m;
    try { m = rule.back(atoms, bonds); } catch (e) { return null; }
    if (!m) return null;
    var fwd = MONOMER_FORWARD[rule.kind];
    var rebuilt;
    try { rebuilt = fwd(m, info); } catch (e2) { return null; }
    if (!rebuilt) return null;
    // Dienes compare stereo-blind: the geometry is the catalyst's, not the
    // monomer's, so a correct monomer cannot reproduce it.
    var blind = rule.kind === "diene";
    var h1 = blind ? blindHash(atoms, bonds) : closedHash(atoms, bonds);
    var h2 = blind ? blindHash(rebuilt.atoms, rebuilt.bonds) : closedHash(rebuilt.atoms, rebuilt.bonds);
    if (h1 == null || h1 !== h2) return null;
    // A condensation returns two molecules rather than one, plus what was lost
    // between them. Those have to travel with the result or the card can only
    // draw two shapes and leave the reader to work out which reaction it is.
    return { atoms: m.atoms, bonds: m.bonds, kind: rule.kind, centre: m.centre || [],
             parts: m.parts || null, linkage: m.linkage || null, byproduct: m.byproduct || null,
             bondsFormed: m.cuts ? m.cuts.length : 0 };
  }

  function elementProfile(atoms) {
    var p = {};
    atoms.forEach(function (a) { if (a.el !== "*") p[a.el] = (p[a.el] || 0) + 1; });
    return p;
  }

  function profileDistance(p1, p2) {
    var keys = {};
    Object.keys(p1).forEach(function (k) { keys[k] = 1; });
    Object.keys(p2).forEach(function (k) { keys[k] = 1; });
    var d = 0;
    Object.keys(keys).forEach(function (k) { d += Math.abs((p1[k] || 0) - (p2[k] || 0)); });
    return d;
  }


  // ---- aromatic rings, and why the hash has to know about them ------------
  //
  // A Kekule structure is a choice, not a fact. 2,6-naphthalenedicarboxylic
  // acid drawn for poly(ethylene naphthalate) and the same acid drawn for
  // poly(butylene naphthalate) are the same compound with the alternation
  // started at a different bond - identical formula, identical mass, identical
  // bond-order counts, and two different hashes. They did not match each other,
  // and neither would match a chemist who drew the ring the third way.
  //
  // Benzene hides this: its two Kekule forms are related by a symmetry of the
  // ring, so they hash alike by luck. Anything less symmetric - naphthalene,
  // a substituted ring, a fused system - does not.
  //
  // The fix is to find the rings that are genuinely aromatic and hash their
  // bonds without their alternation. "Genuinely" is doing real work here: a
  // rule that flattened any ring double bond would make cyclohexene equal to
  // cyclohexane. A ring qualifies only when EVERY one of its atoms carries
  // exactly one double bond and that bond lies inside the same ring, which is
  // true of benzene and naphthalene and false of cyclohexene, where four of the
  // six carbons carry none.

  // The smallest ring through a given bond, or null if the bond is not cyclic.
  function smallestRingThrough(atoms, bonds, bond) {
    var adj = {};
    atoms.forEach(function (a) { adj[a.id] = []; });
    bonds.forEach(function (b) {
      if (b === bond || !adj[b.a] || !adj[b.b]) return;
      adj[b.a].push(b.b); adj[b.b].push(b.a);
    });
    // shortest path from one end back to the other, without using this bond
    var prev = {}, seen = {}, queue = [bond.a];
    seen[bond.a] = 1;
    while (queue.length) {
      var cur = queue.shift();
      if (cur === bond.b) break;
      for (var i = 0; i < adj[cur].length; i++) {
        var nb = adj[cur][i];
        if (seen[nb]) continue;
        seen[nb] = 1; prev[nb] = cur; queue.push(nb);
      }
    }
    if (!seen[bond.b]) return null;
    var ring = [bond.b], w = bond.b;
    while (w !== bond.a) { w = prev[w]; ring.push(w); }
    return ring;
  }

  // Every bond belonging to a ring in which all atoms are part of the
  // alternation. Returned as a Set-like map keyed by "a|b".
  function aromaticRingBonds(atoms, bonds) {
    var key = function (x, y) { return [String(x), String(y)].sort().join("|"); };
    var byId = {}, adj = {};
    atoms.forEach(function (a) { byId[a.id] = a; adj[a.id] = []; });
    bonds.forEach(function (b) { if (adj[b.a] && adj[b.b]) { adj[b.a].push(b); adj[b.b].push(b); } });
    var ringBondMemo = {};
    function isRingBond(b) {
      var k = key(b.a, b.b) + "#" + b.order;
      if (!(k in ringBondMemo)) ringBondMemo[k] = inSameRing(atoms, bonds, b);
      return ringBondMemo[k];
    }
    var out = {};
    for (var i = 0; i < bonds.length; i++) {
      var b = bonds[i];
      if (b.order !== 2) continue;
      var ring = smallestRingThrough(atoms, bonds, b);
      if (!ring || ring.length < 5 || ring.length > 7) continue;
      // Every atom of the ring must carry exactly one double bond, and that
      // bond must itself be cyclic - but NOT necessarily a bond of this ring.
      // In naphthalene drawn with the central bond single, the two fusion
      // carbons take their double bonds from the ring next door, so requiring
      // the partner to be in this ring left half of naphthalene unrecognised
      // and the two Kekule drawings still did not match.
      var ok = ring.every(function (id) {
        var dbl = adj[id].filter(function (x) { return x.order === 2; });
        if (dbl.length !== 1) return false;
        return isRingBond(dbl[0]);
      });
      if (!ok) continue;
      for (var j = 0; j < ring.length; j++) {
        var p = ring[j], q = ring[(j + 1) % ring.length];
        out[key(p, q)] = 1;
      }
    }
    return out;
  }

  // wlHash with aromatic alternation removed, so one compound has one hash
  // however its Kekule structure was drawn.
  function aromaticBlindHash(atoms, bonds, blind) {
    var ar = aromaticRingBonds(atoms, bonds);
    var key = function (x, y) { return [String(x), String(y)].sort().join("|"); };
    return wlHash(atoms, bonds.map(function (b) {
      if (!ar[key(b.a, b.b)]) return b;
      // one shared label for every bond of an aromatic ring
      return { a: b.a, b: b.b, order: 4, stereo: undefined };
    }), null, blind);   // null = run colour refinement to convergence
  }


  // ---- what the backbone is made of --------------------------------------
  //
  // The distinction a tag cannot make: polyacrylamide and nylon 6,6 both carry
  // an amide, and in one of them it hangs off the chain while in the other it
  // IS the chain. "Polymers with an amide in the backbone" is a question the
  // tag list is structurally unable to answer, and it is the question a
  // polymer chemist actually asks.
  //
  // The backbone is the shortest route between the two attachment atoms in the
  // OPEN unit, plus the bond that closes it. Walking the CLOSED unit instead
  // looks equivalent and is not: the closure bond joins the two attachment
  // atoms directly, so the shortest path becomes that single bond and the
  // whole chain between them is skipped. Poly(ethylene oxide) came out
  // "all-carbon" that way.
  function backboneLinkages(atoms, bonds) {
    var info = starAttachments(atoms, bonds);
    if (!info) return null;
    var core = coreOf(atoms, bonds);
    var path = pathBetween(core, info.attach[0].at, info.attach[1].at);
    if (!path) return null;
    var onPath = {};
    path.forEach(function (id) { onPath[id] = 1; });
    onPath[info.attach[0].at] = 1;
    onPath[info.attach[1].at] = 1;

    // Adjacency comes from the CLOSED unit, membership from the open one.
    // A repeat unit is cut somewhere, and whatever is cut loses a neighbour:
    // PET's second ester carbonyl sits at the cut with its oxygen on the far
    // side, so on the open unit it looks like a carbonyl with no heteroatom -
    // a ketone - and PET classified as an aromatic polyester AND a polyketone.
    // Poly(ethylene oxide) had the mirror problem: its only oxygen is an
    // attachment atom, with one neighbour instead of two, so the ether went
    // unseen and PEO read as all-carbon. Closing the ring restores both.
    var closed = closeRepeatUnit(atoms, bonds);
    if (!closed) return null;
    var byId = {}, adj = {};
    closed.atoms.forEach(function (a) { byId[a.id] = a.el; adj[a.id] = []; });
    closed.bonds.forEach(function (b) {
      if (!adj[b.a] || !adj[b.b]) return;
      adj[b.a].push(b); adj[b.b].push(b);
    });
    var other = function (b, id) { return b.a === id ? b.b : b.a; };
    var found = {};

    // Carbonyl-based linkages, counted only where the carbonyl carbon itself
    // sits on the chain and its heteroatom does too.
    // Iterate the path ARRAY, not Object.keys(onPath): keys come back as
    // strings, and other() compares with === against numeric bond endpoints,
    // so every lookup silently returned the wrong end of the bond. Nylon 6,6
    // classified as "amine" and PET as "ether" - the amide and the ester were
    // never seen at all.
    var pathIds = path.concat([info.attach[0].at, info.attach[1].at])
      .filter(function (v, i, arr) { return arr.indexOf(v) === i; });
    pathIds.forEach(function (id) {
      if (byId[id] !== "C") return;
      var nb = adj[id] || [];
      if (nb.filter(function (b) { return b.order === 2 && byId[other(b, id)] === "O"; }).length !== 1) return;
      var het = nb.filter(function (b) {
        var e = byId[other(b, id)];
        return b.order === 1 && onPath[other(b, id)] && (e === "O" || e === "N");
      });
      var k = het.map(function (b) { return byId[other(b, id)]; }).sort().join("");
      if (k === "O") found.ester = 1;
      else if (k === "N") found.amide = 1;
      else if (k === "NO") found.urethane = 1;
      else if (k === "NN") found.urea = 1;
      else if (k === "OO") found.carbonate = 1;
      else if (k === "") found.ketone = 1;
    });

    // Heteroatoms sitting in the chain, and rings welded into it.
    pathIds.forEach(function (id) {
      var el = byId[id];
      var nb = (adj[id] || []).filter(function (b) { return onPath[other(b, id)]; });
      if (el === "Si") found.siloxane = 1;
      if (el === "P") found.phosphorus = 1;
      if (el === "S" && nb.length === 2 && nb.every(function (b) { return b.order === 1; })) found.sulfide = 1;
      var nextToCarbonyl = function () {
        return nb.some(function (b) {
          var o = other(b, id);
          return (adj[o] || []).some(function (x) { return x.order === 2 && byId[other(x, o)] === "O"; });
        });
      };
      // A siloxane oxygen is not an ether, whatever its connectivity looks
      // like - PDMS was coming back as both.
      if (el === "O" && nb.length === 2 && nb.every(function (b) { return b.order === 1 && byId[other(b, id)] === "C"; }) && !nextToCarbonyl()) found.ether = 1;
      if (el === "N" && nb.length >= 2 && !nextToCarbonyl()) found.amine = 1;
    });
    var aromatic = pathIds.filter(function (id) {
      return byId[id] === "C" && (adj[id] || []).some(function (b) { return b.order === 2 && byId[other(b, id)] === "C"; });
    });
    if (aromatic.length >= 2) found.aromatic = 1;

    var out = Object.keys(found).sort();
    return out.length ? out : ["all-carbon"];
  }

  // ---- can this polymer be tactic? ---------------------------------------
  //
  // Tacticity is the one identity the repeat unit cannot draw - it lives in the
  // relationship between successive units, which is why the library declares it
  // in a field and the search explains graph collisions with it. But WHETHER a
  // polymer can have tacticity at all is a property of the single unit, and so
  // it can be computed instead of declared.
  //
  // A backbone atom is a configurational stereocentre when its two non-backbone
  // substituents differ. -CH2-CH(CH3)- has one, because a methyl is not a
  // hydrogen, so polypropylene comes in three tacticities. -CH2-C(CH3)2- has
  // none: swapping two identical methyls changes nothing, so polyisobutylene
  // has no tacticity to have, and neither do polyethylene, PTFE or PVDF.
  //
  // Two details decide whether this is right or merely plausible. Adjacency
  // comes from the CLOSED unit for the same reason backboneLinkages needs it:
  // an atom sitting at the cut has lost a neighbour in the open drawing, and
  // would be credited with an extra implicit hydrogen it does not have. And
  // substituents are compared by hashing each branch rather than by comparing
  // element labels, because "different" has to mean different all the way out -
  // an ethyl and a methyl differ at the second atom, and a stereocentre test
  // that stops at the first would miss poly(1-butene) entirely.
  //
  // Returns null when the unit cannot be judged (not two attachment points, no
  // path between them, no closure). That is a third answer, not a "no": 175
  // entries in the library are copolymers or blends drawn without a single
  // two-ended repeat unit, and calling those "cannot be tactic" would be a
  // claim the drawing does not support.
  function stereocentres(atoms, bonds) {
    var info = starAttachments(atoms, bonds);
    if (!info) return null;
    var core = coreOf(atoms, bonds);
    var path = pathBetween(core, info.attach[0].at, info.attach[1].at);
    if (!path) return null;
    var closed = closeRepeatUnit(atoms, bonds);
    if (!closed) return null;

    var onPath = {};
    path.forEach(function (id) { onPath[id] = 1; });

    var byId = {}, adj = {};
    closed.atoms.forEach(function (a) { byId[a.id] = a; adj[a.id] = []; });
    closed.bonds.forEach(function (b) {
      if (!adj[b.a] || !adj[b.b]) return;
      adj[b.a].push(b); adj[b.b].push(b);
    });
    var other = function (b, id) { return b.a === id ? b.b : b.a; };

    // Everything reachable from "start" without passing back through "root",
    // hashed. Returns null if the branch loops back onto the backbone, which
    // means the atom sits in a ring the chain runs through - a real case
    // (polynorbornene, sugars) but not one this rule is entitled to judge.
    function branchKey(root, start, order) {
      var seen = {}, stack = [start], members = [], fused = false;
      seen[root] = 1; seen[start] = 1;
      while (stack.length) {
        var cur = stack.pop();
        members.push(cur);
        var nb = adj[cur] || [];
        for (var i = 0; i < nb.length; i++) {
          var n = other(nb[i], cur);
          if (n === root) continue;
          if (onPath[n]) { fused = true; continue; }
          if (seen[n]) continue;
          seen[n] = 1; stack.push(n);
        }
      }
      if (fused) return null;
      var inSet = {};
      members.forEach(function (id) { inSet[id] = 1; });
      var subAtoms = members.map(function (id) {
        return { id: id, el: byId[id].el, charge: byId[id].charge };
      });
      var subBonds = closed.bonds.filter(function (b) { return inSet[b.a] && inSet[b.b]; });
      return String(order || 1) + ":" + wlHash(subAtoms, subBonds, null, false);
    }

    var centres = [], unsure = false;
    for (var p = 0; p < path.length; p++) {
      var id = path[p], a = byId[id];
      if (!a || a.el === "*") continue;
      var max = MAX_VALENCE[a.el];
      if (!max) { unsure = true; continue; }
      var bondsAt = adj[id] || [], used = 0, subs = [], bad = false, sp3 = true;
      for (var i = 0; i < bondsAt.length; i++) {
        if ((bondsAt[i].order || 1) > 1) sp3 = false;
      }
      for (i = 0; i < bondsAt.length; i++) {
        var b = bondsAt[i];
        used += (b.order || 1);
        var nb = other(b, id);
        if (onPath[nb]) continue;
        var k = branchKey(id, nb, b.order);
        if (k === null) { bad = true; break; }
        subs.push(k);
      }
      // A branch that loops back onto the chain is a ring the backbone runs
      // through. On an sp3 atom that is a real configurational question this
      // rule cannot answer, so the entry is left unjudged. On an sp2 or
      // aromatic atom it is not a question at all - a trigonal carbon has no
      // pair of substituents to swap - so a para-phenylene in the chain is no
      // reason to doubt the whole polymer. Without this, every aromatic
      // polyester and polycarbonate came back "unknown" rather than "no".
      if (bad) { if (sp3) unsure = true; continue; }
      var h = max - used;
      if (h < 0) { unsure = true; continue; }
      for (var j = 0; j < h; j++) subs.push("1:H");
      // Exactly two substituents is the sp3 backbone carbon this rule is about.
      // Anything else - a carbonyl carbon, an ether oxygen, a ring atom - is
      // not a configurational centre of the kind tacticity describes.
      if (subs.length !== 2) continue;
      if (subs[0] !== subs[1]) centres.push(id);
    }
    return { centres: centres, unsure: unsure };
  }


  // ---- Substructure matching ------------------------------------------------
  // Backtracking subgraph isomorphism, in the VF2 style but without the full
  // machinery: at this size (a query of two to eight atoms against a repeat
  // unit of under fifty) the win from VF2's cutting rules is not worth the
  // code, and a plain ordered backtrack is something you can read and trust.
  //
  // A query atom matches a host atom when the element agrees, and a query bond
  // matches when its order agrees. Star atoms are the join to the next repeat
  // unit rather than real chemistry, so they are excluded from both sides:
  // a fragment is asked for WITHIN one unit. Hydrogens are implicit in the
  // stored graphs and so play no part.
  //
  // Query atoms may set el:"*" to mean "any heavy atom", and a bond may set
  // order:0 to mean "any order". Both are useful for asking about a skeleton
  // without committing to its saturation.
  function subAdjacency(atoms, bonds) {
    var ids = {}, adj = {};
    atoms.forEach(function (a) { ids[a.id] = a; adj[a.id] = []; });
    bonds.forEach(function (b) {
      if (!(b.a in ids) || !(b.b in ids)) return;
      var o = b.order || 1;
      adj[b.a].push({ to: b.b, order: o, notAromatic: !!b.notAromatic });
      adj[b.b].push({ to: b.a, order: o, notAromatic: !!b.notAromatic });
    });
    return { ids: ids, adj: adj };
  }

  function heavyOnly(atoms, bonds) {
    var keep = atoms.filter(function (a) { return a.el !== "*"; });
    var set = {};
    keep.forEach(function (a) { set[a.id] = true; });
    return {
      atoms: keep,
      bonds: bonds.filter(function (b) { return set[b.a] && set[b.b]; })
    };
  }

  function elMatches(q, h) { return q === "*" || q === h; }
  function orderMatches(q, h) { return !q || q === h; }

  // Returns the first mapping found as {queryId: hostId}, or null.
  // The host is matched on its CLOSED repeat unit by default. A polymer is a
  // chain, so a main-chain group that straddles the drawn bracket is really
  // there: poly(ethylene oxide) is an ether and bisphenol-A polycarbonate is a
  // carbonate, but neither fragment fits inside the unit as it is drawn, and
  // matching the open graph misses both. Closing the unit is the same trick
  // the hashing uses to be framing-invariant. Pass openOnly to defeat it.
  // A necessary-condition screen before the backtrack: the host cannot contain
  // the query unless it has at least as many of every element the query names.
  // A polymer with no fluorine is not going to contain a CF2 however long you
  // search it. This cannot change an answer, only reach it sooner, which is
  // why the fragment hit counts are identical with and without it.
  function elementScreen(hostAtoms, queryAtoms) {
    var need = {}, i, el;
    for (i = 0; i < queryAtoms.length; i++) {
      el = queryAtoms[i].el;
      if (el === "*") continue;
      need[el] = (need[el] || 0) + 1;
    }
    var have = {};
    for (i = 0; i < hostAtoms.length; i++) {
      el = hostAtoms[i].el;
      if (el === "*") continue;
      have[el] = (have[el] || 0) + 1;
    }
    for (el in need) {
      if (!Object.prototype.hasOwnProperty.call(need, el)) continue;
      if ((have[el] || 0) < need[el]) return false;
    }
    return true;
  }

  function substructureMatch(hostAtoms, hostBonds, queryAtoms, queryBonds, openOnly) {
    if (!queryAtoms || !queryAtoms.length) return null;
    if (!elementScreen(hostAtoms || [], queryAtoms)) return null;
    var closed = openOnly ? null : closeRepeatUnit(hostAtoms || [], hostBonds || []);
    if (closed) { hostAtoms = closed.atoms; hostBonds = closed.bonds; }
    var H = heavyOnly(hostAtoms || [], hostBonds || []);
    var Q = heavyOnly(queryAtoms, queryBonds || []);
    if (!Q.atoms.length || Q.atoms.length > H.atoms.length) return null;

    var hg = subAdjacency(H.atoms, H.bonds);
    var qg = subAdjacency(Q.atoms, Q.bonds);
    // Only pay for ring perception when a query actually asks about it.
    var wantsAromatic = (Q.bonds || []).some(function (b) { return b.notAromatic; });
    var aromaticMap = null;
    if (wantsAromatic) {
      try { aromaticMap = aromaticRingBonds(H.atoms, H.bonds) || {}; } catch (e) { aromaticMap = {}; }
    }
    function aromaticKey(x, y) { return [String(x), String(y)].sort().join("|"); }

    // Order the query so each atom after the first is adjacent to one already
    // placed. That keeps the search connected and prunes early; a disconnected
    // query still works, it just restarts from an unconstrained atom.
    var order = [], placed = {};
    while (order.length < Q.atoms.length) {
      var next = null;
      for (var i = 0; i < Q.atoms.length; i++) {
        var id = Q.atoms[i].id;
        if (placed[id]) continue;
        if (!order.length) { next = id; break; }
        var touches = qg.adj[id].some(function (e) { return placed[e.to]; });
        if (touches) { next = id; break; }
        if (next === null) next = id;
      }
      placed[next] = true;
      order.push(next);
    }

    var map = {}, used = {};
    function fits(qid, hid) {
      if (used[hid]) return false;
      if (!elMatches(qg.ids[qid].el, hg.ids[hid].el)) return false;
      // An exact heavy-atom degree, which is how a terminal oxygen (hydroxyl,
      // acid) is told from a bridging one (ether, ester).
      var wantDeg = qg.ids[qid].deg;
      if (wantDeg !== undefined && hg.adj[hid].length !== wantDeg) return false;
      // Every query bond to an already-placed atom must exist in the host,
      // with a compatible order.
      var ok = true;
      qg.adj[qid].forEach(function (qe) {
        if (!ok) return;
        var partner = map[qe.to];
        if (partner === undefined) return;
        var found = hg.adj[hid].some(function (he) {
          if (he.to !== partner || !orderMatches(qe.order, he.order)) return false;
          if (qe.notAromatic && aromaticMap && aromaticMap[aromaticKey(hid, partner)]) return false;
          return true;
        });
        if (!found) ok = false;
      });
      return ok;
    }
    function step(k) {
      if (k === order.length) return true;
      var qid = order[k];
      for (var i = 0; i < H.atoms.length; i++) {
        var hid = H.atoms[i].id;
        if (!fits(qid, hid)) continue;
        map[qid] = hid; used[hid] = true;
        if (step(k + 1)) return true;
        delete map[qid]; delete used[hid];
      }
      return false;
    }
    return step(0) ? map : null;
  }

  function hasSubstructure(hostAtoms, hostBonds, queryAtoms, queryBonds, openOnly) {
    return substructureMatch(hostAtoms, hostBonds, queryAtoms, queryBonds, openOnly) !== null;
  }

  // A small library of fragments, written in the same shape the polymers are.
  // These are structural definitions, not claims about any polymer, so they
  // need no source; what they find is checkable by looking at the hit list.
  // openOnly marks a fragment that must NOT be matched on the closed unit,
  // because closing a short repeat unit manufactures a ring that is not in
  // the polymer. Every ring fragment sets it.
  function frag(atoms, bonds, openOnly) {
    return { atoms: atoms, bonds: bonds, openOnly: !!openOnly };
  }
  var FRAGMENTS = {
    "ester": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "O" }, { id: 3, el: "O" }],
      [{ a: 1, b: 2, order: 2 }, { a: 1, b: 3, order: 1 }]),
    "amide": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "O" }, { id: 3, el: "N" }],
      [{ a: 1, b: 2, order: 2 }, { a: 1, b: 3, order: 1 }]),
    "ether": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "O" }, { id: 3, el: "C" }],
      [{ a: 1, b: 2, order: 1 }, { a: 2, b: 3, order: 1 }]),
    "carbonate": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "O" }, { id: 3, el: "O" }, { id: 4, el: "O" }],
      [{ a: 1, b: 2, order: 2 }, { a: 1, b: 3, order: 1 }, { a: 1, b: 4, order: 1 }]),
    "urethane": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "O" }, { id: 3, el: "O" }, { id: 4, el: "N" }],
      [{ a: 1, b: 2, order: 2 }, { a: 1, b: 3, order: 1 }, { a: 1, b: 4, order: 1 }]),
    "urea": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "O" }, { id: 3, el: "N" }, { id: 4, el: "N" }],
      [{ a: 1, b: 2, order: 2 }, { a: 1, b: 3, order: 1 }, { a: 1, b: 4, order: 1 }]),
    "nitrile": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "N" }],
      [{ a: 1, b: 2, order: 3 }]),
    "siloxane": frag(
      [{ id: 1, el: "Si" }, { id: 2, el: "O" }],
      [{ a: 1, b: 2, order: 1 }]),
    "sulfone": frag(
      [{ id: 1, el: "S" }, { id: 2, el: "O" }, { id: 3, el: "O" }],
      [{ a: 1, b: 2, order: 2 }, { a: 1, b: 3, order: 2 }]),
    "sulfide": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "S" }, { id: 3, el: "C" }],
      [{ a: 1, b: 2, order: 1 }, { a: 2, b: 3, order: 1 }]),
    "ketone": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "O" }, { id: 3, el: "C" }, { id: 4, el: "C" }],
      [{ a: 1, b: 2, order: 2 }, { a: 1, b: 3, order: 1 }, { a: 1, b: 4, order: 1 }]),
    "benzene ring": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "C" }, { id: 3, el: "C" },
       { id: 4, el: "C" }, { id: 5, el: "C" }, { id: 6, el: "C" }],
      [{ a: 1, b: 2, order: 2 }, { a: 2, b: 3, order: 1 }, { a: 3, b: 4, order: 2 },
       { a: 4, b: 5, order: 1 }, { a: 5, b: 6, order: 2 }, { a: 6, b: 1, order: 1 }], true),
    "difluoromethylene": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "F" }, { id: 3, el: "F" }],
      [{ a: 1, b: 2, order: 1 }, { a: 1, b: 3, order: 1 }]),
    // notAromatic, or every benzene ring in the library answers to this.
    "aliphatic alkene": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "C" }],
      [{ a: 1, b: 2, order: 2, notAromatic: true }]),
    // The pairs that only a degree constraint can separate.
    "hydroxyl": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "O", deg: 1 }],
      [{ a: 1, b: 2, order: 1 }]),
    "carboxylic acid": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "O" }, { id: 3, el: "O", deg: 1 }],
      [{ a: 1, b: 2, order: 2 }, { a: 1, b: 3, order: 1 }]),
    "primary amine": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "N", deg: 1 }],
      [{ a: 1, b: 2, order: 1 }]),
    // Two carbonyls on one nitrogen: the imide of a polyimide.
    "imide": frag(
      [{ id: 1, el: "N" }, { id: 2, el: "C" }, { id: 3, el: "O" },
       { id: 4, el: "C" }, { id: 5, el: "O" }],
      [{ a: 1, b: 2, order: 1 }, { a: 2, b: 3, order: 2 },
       { a: 1, b: 4, order: 1 }, { a: 4, b: 5, order: 2 }]),
    "anhydride": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "O" }, { id: 3, el: "O" },
       { id: 4, el: "C" }, { id: 5, el: "O" }],
      [{ a: 1, b: 2, order: 2 }, { a: 1, b: 3, order: 1 },
       { a: 3, b: 4, order: 1 }, { a: 4, b: 5, order: 2 }]),
    // A three-membered C-O-C ring. The ring is the whole point: an epoxide
    // is strained, an ether is not.
    "epoxide": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "C" }, { id: 3, el: "O" }],
      [{ a: 1, b: 2, order: 1 }, { a: 2, b: 3, order: 1 }, { a: 3, b: 1, order: 1 }], true),
    "thiophene ring": frag(
      [{ id: 1, el: "S" }, { id: 2, el: "C" }, { id: 3, el: "C" },
       { id: 4, el: "C" }, { id: 5, el: "C" }],
      [{ a: 1, b: 2, order: 1 }, { a: 2, b: 3, order: 2 }, { a: 3, b: 4, order: 1 },
       { a: 4, b: 5, order: 2 }, { a: 5, b: 1, order: 1 }], true),
    "pyridine ring": frag(
      [{ id: 1, el: "N" }, { id: 2, el: "C" }, { id: 3, el: "C" },
       { id: 4, el: "C" }, { id: 5, el: "C" }, { id: 6, el: "C" }],
      [{ a: 1, b: 2, order: 2 }, { a: 2, b: 3, order: 1 }, { a: 3, b: 4, order: 2 },
       { a: 4, b: 5, order: 1 }, { a: 5, b: 6, order: 2 }, { a: 6, b: 1, order: 1 }], true),
    "quaternary carbon": frag(
      [{ id: 1, el: "C" }, { id: 2, el: "C" }, { id: 3, el: "C" },
       { id: 4, el: "C" }, { id: 5, el: "C" }],
      [{ a: 1, b: 2, order: 1 }, { a: 1, b: 3, order: 1 },
       { a: 1, b: 4, order: 1 }, { a: 1, b: 5, order: 1 }])
  };

  return { wlHash: wlHash, closeRepeatUnit: closeRepeatUnit, closedHash: closedHash, blindHash: blindHash, parentForm: parentForm, hasUnsetStereo: hasUnsetStereo, inSameRing: inSameRing, foldRepeatUnit: foldRepeatUnit, chainCopies: chainCopies, MAX_VALENCE: MAX_VALENCE, overValentAtoms: overValentAtoms, deriveMonomer: deriveMonomer, repeatUnitFramings: repeatUnitFramings, elementProfile: elementProfile, profileDistance: profileDistance, aromaticRingBonds: aromaticRingBonds, aromaticBlindHash: aromaticBlindHash, backboneLinkages: backboneLinkages, stereocentres: stereocentres,
    substructureMatch: substructureMatch,
    hasSubstructure: hasSubstructure,
    FRAGMENTS: FRAGMENTS
  };
});
