(function () {
  "use strict";

  // ---------- Graph hashing ----------
  // The Weisfeiler-Leman fingerprint, repeat-unit closure and repeat-unit
  // FOLDING all live in polymer-graph.js, which is loaded before this file and
  // is also require()d by the CI data check and the search-index builder. This
  // file used to carry its own copy of that algorithm, kept in sync by hand and
  // labelled "Mirrors polymer-graph.js" - which is exactly how the browser came
  // to be running a different matcher from the one the index was built with.
  // Binding to the shared module is what makes a precomputed hash trustworthy.
  if (!window.PolymerGraph) throw new Error("polymer-graph.js must load before polymer-search.js");
  var PG = window.PolymerGraph;
  if (!window.BracketGeometry) throw new Error("bracket-geometry.js must load before polymer-search.js");
  var BG = window.BracketGeometry;
  var wlHash = PG.wlHash,
      closeRepeatUnit = PG.closeRepeatUnit,
      closedHash = PG.closedHash,
      blindHash = PG.blindHash,
      hasUnsetStereo = PG.hasUnsetStereo,
      inSameRing = PG.inSameRing,
      foldRepeatUnit = PG.foldRepeatUnit,
      elementProfile = PG.elementProfile,
      profileDistance = PG.profileDistance;

  // ---------- Editor + search UI ----------
  document.addEventListener('DOMContentLoaded', function () {
    var canvas = document.getElementById('mol-canvas');
    if (!canvas) return;
    var ctx = canvas.getContext('2d');

    // First-visit onboarding hint for the structure editor. Shown until
    // dismissed once; the flag lives in localStorage.
    (function () {
      var KEY = 'polytechniques_editor_hint_dismissed';
      var hint = document.getElementById('mol-onboarding');
      var dismiss = document.getElementById('mol-onboarding-dismiss');
      if (!hint || !dismiss) return;
      var seen = false;
      try { seen = localStorage.getItem(KEY) === '1'; } catch (e) {}
      if (!seen) hint.hidden = false;
      dismiss.addEventListener('click', function () {
        hint.hidden = true;
        try { localStorage.setItem(KEY, '1'); } catch (e) {}
      });
    })();

    // Size the canvas to fill its card instead of sitting at a fixed 640px
    // with dead space beside it, keeping the same 16:9 aspect ratio. This
    // has to happen before anything else reads canvas.width/height (ring
    // stamps, worked examples, etc. all center on it).
    // 16:9 on a wide screen; on a phone that left a 255 x 144 strip, too
    // shallow to draw a ring in, so narrow canvases grow toward square.
    function canvasHeightFor(w) { return Math.max(Math.round(w * 9 / 16), Math.min(320, w)); }
    (function fitCanvasToContainer() {
      var box = canvas.parentElement;
      if (!box) return;
      var boxRect = box.getBoundingClientRect();
      var boxStyle = getComputedStyle(box);
      var padLeft = parseFloat(boxStyle.paddingLeft) || 0;
      var padRight = parseFloat(boxStyle.paddingRight) || 0;
      var availableWidth = Math.floor(boxRect.width - padLeft - padRight);
      if (availableWidth > 100) {
        canvas.width = availableWidth;
        canvas.height = canvasHeightFor(availableWidth);
      }
    })();

    // Re-fit the canvas backing store when its box changes size (window
    // resize, and entering/leaving the immersive drawing mode). Atoms keep
    // their absolute pixel coordinates, so shift them by the change in the
    // canvas centre to keep the drawing where it was rather than letting it
    // drift off one edge when the canvas grows or shrinks.
    var refitRaf = 0;
    function refitCanvas() {
      var box = canvas.parentElement;
      if (!box) return;
      var boxRect = box.getBoundingClientRect();
      var cs = getComputedStyle(box);
      var padX = (parseFloat(cs.paddingLeft) || 0) + (parseFloat(cs.paddingRight) || 0);
      var padY = (parseFloat(cs.paddingTop) || 0) + (parseFloat(cs.paddingBottom) || 0);
      var availW = Math.floor(boxRect.width - padX);
      if (availW < 100) return;
      var immersive = document.body.classList.contains('mol-immersive');
      var newW = availW;
      var newH = immersive
        ? Math.max(80, Math.floor(boxRect.height - padY))
        : canvasHeightFor(availW);
      if (newW === canvas.width && newH === canvas.height) return;
      var dx = (newW - canvas.width) / 2;
      var dy = (newH - canvas.height) / 2;
      canvas.width = newW;
      canvas.height = newH;
      for (var i = 0; i < atoms.length; i++) { atoms[i].x += dx; atoms[i].y += dy; }
      // Brackets carry pixel coordinates too, so a canvas resize that shifts
      // atoms has to shift the brackets by the same amount or they drift out
      // of alignment with the atoms they were drawn around. This desync was
      // silently invisible on a load-then-search flow but bit the example
      // buttons: loading polystyrene into a canvas whose size still changed
      // in the same frame left the bracket enclosing only phenyl instead of
      // CH2-CH(phenyl), producing the wrong repeat unit for the search.
      for (var b = 0; b < brackets.length; b++) {
        brackets[b].x1 += dx; brackets[b].x2 += dx;
        brackets[b].y1 += dy; brackets[b].y2 += dy;
        // An angled bracket's bars sit on their own bonds, so they need the same
        // shift; leaving them behind would slide them off the bonds they cut.
        if (brackets[b].bars) brackets[b].bars.forEach(function (bar) { bar.x += dx; bar.y += dy; });
      }
      draw();
    }
    window.addEventListener('resize', function () {
      if (refitRaf) return;
      refitRaf = requestAnimationFrame(function () { refitRaf = 0; refitCanvas(); });
    });

    // Immersive drawing toggle. Fixed-overlay class (works on iOS, where the
    // Fullscreen API does not apply to non-video elements) plus the real API
    // where it exists. refitCanvas runs on each transition so the backing
    // store matches the new box.
    (function () {
      var card = document.getElementById('mol-editor-card');
      var btn = document.getElementById('mol-fs-btn');
      if (!card || !btn) return;
      var label = btn.querySelector('.mol-fs-label');
      var icon = btn.querySelector('.mol-fs-icon');
      function fsElement() { return document.fullscreenElement || document.webkitFullscreenElement || null; }
      function requestFs(el) { var fn = el.requestFullscreen || el.webkitRequestFullscreen; if (fn) { try { fn.call(el); } catch (e) {} } }
      function exitFs() { var fn = document.exitFullscreen || document.webkitExitFullscreen; if (fn && fsElement()) { try { fn.call(document); } catch (e) {} } }
      function setButton(on) {
        if (label) label.textContent = on ? 'Exit' : 'Fullscreen';
        if (icon) icon.innerHTML = on ? '&#10005;' : '&#9974;';
        btn.setAttribute('aria-label', on ? 'Exit fullscreen' : 'Draw fullscreen');
      }
      function enter() { document.body.classList.add('mol-immersive'); setButton(true); requestFs(card); refitCanvas(); }
      function leave() { document.body.classList.remove('mol-immersive'); setButton(false); exitFs(); refitCanvas(); }
      btn.addEventListener('click', function () {
        if (document.body.classList.contains('mol-immersive')) leave(); else enter();
      });
      function onFsChange() { if (!fsElement() && document.body.classList.contains('mol-immersive')) leave(); }
      document.addEventListener('fullscreenchange', onFsChange);
      document.addEventListener('webkitfullscreenchange', onFsChange);
      document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape' && document.body.classList.contains('mol-immersive')) leave();
      });
    })();

    var atoms = [];
    var bonds = [];
    var nextAtomId = 1;
    var nextBondId = 1;
    var selectedAtom = null;   // chain-building anchor (draw / wedge / hash / chain modes)
    var selectedGroup = [];    // multi-atom selection (select / rotate modes)
    var mode = 'draw';
    var chargeDelta = 1;
    var currentEl = 'C';
    var brackets = [];   // repeat-unit brackets; 2+ means a copolymer (one block each)
    // Reaction arrows. Pure annotation: they carry no chemistry and are kept in
    // their own array precisely so they CANNOT reach the structure search - a
    // scheme is a drawing about a reaction, not a molecule. They do render into
    // the PNG/SVG exports, which is the point of having them.
    var arrows = [];
    // Free text on the canvas. A "+" between reactants is just a label whose
    // text is "+", so one object covers both and there is no separate plus
    // primitive to keep in step. Annotation, like arrows: never searched.
    var labels = [];
    var draggingAtom = null;
    var draggingBracketHandle = null;
    var draggingBracketPreview = null;
    var groupDragging = false;
    var groupDragOrig = null;
    var marqueeing = false;
    var marqueeRect = null;
    var rotating = false;
    var rotateCentroid = null;
    var rotateStartAngle = 0;
    var rotateOrig = null;
    var chainAnchor = null;
    var chainPreviewPos = null;
    var bondDragAnchor = null;
    var bondPreviewPos = null;
    var hoverAtom = null;
    var comboKey = null;
    var comboTimer = null;
    var shiftHeld = false;
    var pendingRing = null;
    var ringHoverPos = null;
    var ringRotationSteps = 0;
    var ringHoverKey = null;
    var dragStart = null;
    var moved = false;
    var undoStack = [];

    var ATOM_R = 15;
    var BOND_HIT = 7;
    var BOND_LEN = 42;
    var SNAP_STEP = Math.PI / 6; // 30 degrees, matching standard skeletal-formula bond angles
    // Circumradius of an n-ring drawn with the same bond length as benzene.
    // BOND_LEN * 0.72 is that radius for a hexagon, whose side is therefore
    // 2 * 0.72 * sin(30 deg) = 0.72 * BOND_LEN; hold that side fixed and
    // solve for the rest. Before this, every template shared the hexagon
    // radius, so only the 6-rings were right: a cyclopropane came out with
    // bonds 73% too long and a cyclooctane 23% too short, both plainly
    // visible next to a benzene on the same canvas.
    function ringRadius(n) {
      return (BOND_LEN * 0.72) / (2 * Math.sin(Math.PI / n));
    }

    // Snap a new atom to the nearest 30-degree increment at a fixed bond length
    // from its anchor, so chains come out as proper zigzags (like a real
    // skeletal formula) instead of landing wherever the mouse happened to click.
    function snapFromAnchor(anchor, pos) {
      var dx = pos.x - anchor.x, dy = pos.y - anchor.y;
      var angle = Math.atan2(dy, dx);
      var snapped = Math.round(angle / SNAP_STEP) * SNAP_STEP;
      return { x: anchor.x + BOND_LEN * Math.cos(snapped), y: anchor.y + BOND_LEN * Math.sin(snapped) };
    }

    // Undo/redo. `undoStack` is the past, `future` is what undo took away.
    // Any new edit invalidates the future, which is the standard contract and
    // the one users already expect from every other editor.
    var future = [];
    function editorState() {
      return JSON.stringify({ atoms: atoms, bonds: bonds, brackets: brackets, arrows: arrows, labels: labels, nextAtomId: nextAtomId, nextBondId: nextBondId });
    }
    function restoreState(json) {
      var s = JSON.parse(json);
      atoms = s.atoms; bonds = s.bonds; brackets = s.brackets || (s.bracket ? [s.bracket] : []);
      arrows = s.arrows || []; labels = s.labels || [];
      nextAtomId = s.nextAtomId; nextBondId = s.nextBondId;
      selectedAtom = null; selectedGroup = []; selectedArrow = null; selectedLabel = null;
      syncAnnotationPanel();
      draw();
      syncHistoryButtons();
    }
    function snapshot() {
      undoStack.push(editorState());
      if (undoStack.length > 40) undoStack.shift();
      future.length = 0;
      syncHistoryButtons();
    }
    function undo() {
      if (!undoStack.length) return;
      future.push(editorState());
      restoreState(undoStack.pop());
    }
    function redo() {
      if (!future.length) return;
      undoStack.push(editorState());
      restoreState(future.pop());
    }
    // A disabled button is how the user finds out there is nothing to undo,
    // instead of pressing it and wondering whether the editor is broken.
    function syncHistoryButtons() {
      var u = document.getElementById('mol-undo'), r = document.getElementById('mol-redo');
      if (u) u.disabled = !undoStack.length;
      if (r) r.disabled = !future.length;
    }

    function atomById(id) {
      for (var i = 0; i < atoms.length; i++) if (atoms[i].id === id) return atoms[i];
      return null;
    }
    function normalizeAngle(a) {
      while (a > Math.PI) a -= 2 * Math.PI;
      while (a <= -Math.PI) a += 2 * Math.PI;
      return a;
    }
    // Pick a sensible bond angle for extending off an atom with a single
    // click, so you never have to aim a second click just to get a clean
    // geometry. A bare atom starts the standard -30 degree zigzag. An atom
    // with one existing bond continues the zigzag, alternating the turn
    // direction from whatever turn was taken one atom back (so chains zigzag
    // back and forth instead of curling into an arc). An atom with two or
    // more bonds already (a branch point) points into the largest open gap
    // between its existing bonds, which is where a substituent belongs.
    function defaultExtendAngle(anchor) {
      var nbrIds = [];
      bonds.forEach(function (b) {
        if (b.a === anchor.id) nbrIds.push(b.b);
        else if (b.b === anchor.id) nbrIds.push(b.a);
      });
      var nbrs = nbrIds.map(atomById).filter(Boolean);

      if (nbrs.length === 0) return -SNAP_STEP * 1; // -30 degrees

      if (nbrs.length === 1) {
        var p = nbrs[0];
        var thetaIn = Math.atan2(anchor.y - p.y, anchor.x - p.x); // P -> anchor
        var grandIds = [];
        bonds.forEach(function (b) {
          if (b.a === p.id && b.b !== anchor.id) grandIds.push(b.b);
          else if (b.b === p.id && b.a !== anchor.id) grandIds.push(b.a);
        });
        var grand = grandIds.map(atomById).filter(Boolean)[0];
        var turnSign = 1;
        if (grand) {
          var thetaPrev = Math.atan2(p.y - grand.y, p.x - grand.x); // G -> P
          turnSign = normalizeAngle(thetaIn - thetaPrev) > 0 ? -1 : 1;
        }
        return thetaIn + turnSign * (2 * SNAP_STEP); // +/- 60 degrees
      }

      var angles = nbrs.map(function (n) { return Math.atan2(n.y - anchor.y, n.x - anchor.x); }).sort(function (x, y) { return x - y; });
      var bestGap = -1, bestMid = angles[0] + Math.PI;
      for (var i = 0; i < angles.length; i++) {
        var a1 = angles[i], a2 = angles[(i + 1) % angles.length];
        var gap = a2 - a1;
        if (gap <= 0) gap += 2 * Math.PI;
        if (gap > bestGap) { bestGap = gap; bestMid = a1 + gap / 2; }
      }
      return bestMid;
    }
    // Where a ring should extend off an atom - unlike defaultExtendAngle
    // (used for plain chain zigzag), a ring substituent goes straight off
    // the incoming bond rather than turning 60 degrees, so the bond into
    // the ring reads as a single straight line (the ipso atom's two ring
    // bonds fan out symmetrically around it), matching how rings are drawn
    // in real skeletal formulas. A branch point (2+ bonds already) still
    // uses the largest open gap, same as a plain substituent would.
    function ringExtendAngle(anchor) {
      var nbrIds = [];
      bonds.forEach(function (b) {
        if (b.a === anchor.id) nbrIds.push(b.b);
        else if (b.b === anchor.id) nbrIds.push(b.a);
      });
      var nbrs = nbrIds.map(atomById).filter(Boolean);

      if (nbrs.length === 0) return -SNAP_STEP * 1; // -30 degrees

      if (nbrs.length === 1) {
        var p = nbrs[0];
        return Math.atan2(anchor.y - p.y, anchor.x - p.x); // straight continuation of P -> anchor
      }

      var angles = nbrs.map(function (n) { return Math.atan2(n.y - anchor.y, n.x - anchor.x); }).sort(function (x, y) { return x - y; });
      var bestGap = -1, bestMid = angles[0] + Math.PI;
      for (var i = 0; i < angles.length; i++) {
        var a1 = angles[i], a2 = angles[(i + 1) % angles.length];
        var gap = a2 - a1;
        if (gap <= 0) gap += 2 * Math.PI;
        if (gap > bestGap) { bestGap = gap; bestMid = a1 + gap / 2; }
      }
      return bestMid;
    }
    function findAtomAt(x, y) {
      for (var i = atoms.length - 1; i >= 0; i--) {
        var a = atoms[i];
        if (Math.hypot(a.x - x, a.y - y) <= ATOM_R) return a;
      }
      return null;
    }
    function distToSeg(px, py, x1, y1, x2, y2) {
      var dx = x2 - x1, dy = y2 - y1;
      var len2 = dx * dx + dy * dy;
      var t = len2 ? Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / len2)) : 0;
      var cx = x1 + t * dx, cy = y1 + t * dy;
      return Math.hypot(px - cx, py - cy);
    }
    function findBondAt(x, y) {
      for (var i = bonds.length - 1; i >= 0; i--) {
        var b = bonds[i];
        var a1 = atomById(b.a), a2 = atomById(b.b);
        if (!a1 || !a2) continue;
        if (distToSeg(x, y, a1.x, a1.y, a2.x, a2.y) <= BOND_HIT) return b;
      }
      return null;
    }
    function bondExists(id1, id2) {
      return bonds.some(function (b) { return (b.a === id1 && b.b === id2) || (b.a === id2 && b.b === id1); });
    }
    function addAtom(el, x, y) {
      var a = { id: nextAtomId++, el: el, x: x, y: y };
      atoms.push(a);
      return a;
    }
    function addBond(id1, id2, order, ringCenter) {
      if (bondExists(id1, id2)) return;
      var b = { id: nextBondId++, a: id1, b: id2, order: order || 1 };
      if (ringCenter) b.ringCenter = ringCenter;
      bonds.push(b);
    }
    // Same as addBond but tags the new bond with wedge/hash stereo when the
    // Wedge or Hash tool is active, used only at interactive chain-building
    // sites (ring templates and worked examples always want plain bonds).
    function addChainBond(id1, id2) {
      if (bondExists(id1, id2)) return;
      var b = { id: nextBondId++, a: id1, b: id2, order: 1 };
      if (mode === 'draw-wedge') b.stereo = 'wedge';
      else if (mode === 'draw-hash') b.stereo = 'hash';
      bonds.push(b);
    }
    function removeAtom(id) {
      atoms = atoms.filter(function (a) { return a.id !== id; });
      bonds = bonds.filter(function (b) { return b.a !== id && b.b !== id; });
      selectedGroup = selectedGroup.filter(function (a) { return a.id !== id; });
    }
    function groupCentroid(list) {
      var sx = 0, sy = 0;
      list.forEach(function (a) { sx += a.x; sy += a.y; });
      return { x: sx / list.length, y: sy / list.length };
    }

    // Stamp a freestanding ring centered at a point (empty-canvas click).
    function stampRingAt(center, n, aromatic) {
      snapshot();
      var r = ringRadius(n); // same bond length as every other ring size
      var startAngle = -Math.PI / 2 + ringRotationSteps * SNAP_STEP;
      var ids = [];
      for (var i = 0; i < n; i++) {
        var ang = startAngle + (i * 2 * Math.PI / n);
        ids.push(addAtom('C', center.x + r * Math.cos(ang), center.y + r * Math.sin(ang)).id);
      }
      for (var j = 0; j < n; j++) {
        var order = (aromatic && j % 2 === 0) ? 2 : 1;
        addBond(ids[j], ids[(j + 1) % n], order, center);
      }
      ringRotationSteps = 0;
      draw();
    }
    // Where a ring's n vertices would land if attached to `atom` at a given
    // angle, without actually creating anything (used to test for overlap
    // before committing to a direction, and reused for the final placement
    // so the two can never drift apart). The ring's center sits *beyond* the
    // ipso vertex, so the ring bulges away from the attachment atom instead
    // of folding back over it and crossing the bond leading into it.
    function ringVertexPositions(atom, snappedRad, n) {
      var r = ringRadius(n);
      var ipso = { x: atom.x + BOND_LEN * Math.cos(snappedRad), y: atom.y + BOND_LEN * Math.sin(snappedRad) };
      var center = { x: ipso.x + r * Math.cos(snappedRad), y: ipso.y + r * Math.sin(snappedRad) };
      var ipsoAngleDeg = snappedRad * 180 / Math.PI + 180;
      var positions = [];
      for (var i = 0; i < n; i++) {
        var a = (ipsoAngleDeg + i * (360 / n)) * Math.PI / 180;
        positions.push({ x: center.x + r * Math.cos(a), y: center.y + r * Math.sin(a) });
      }
      return positions;
    }
    function overlapsExisting(positions, excludeIds) {
      var minDist = ATOM_R * 1.7;
      var ex = Array.isArray(excludeIds) ? excludeIds : [excludeIds];
      for (var i = 0; i < positions.length; i++) {
        for (var j = 0; j < atoms.length; j++) {
          if (ex.indexOf(atoms[j].id) !== -1) continue;
          if (Math.hypot(atoms[j].x - positions[i].x, atoms[j].y - positions[i].y) < minDist) return true;
        }
      }
      return false;
    }
    // Where a ring's n vertices land when the clicked atom itself becomes
    // one of them (fused directly onto it, no separate connecting bond),
    // at a given angle. position[0] is always exactly the atom's own
    // position, so it never moves - only the other n-1 vertices are new.
    function spiroRingVertexPositions(atom, snappedRad, n) {
      var r = ringRadius(n);
      var center = { x: atom.x + r * Math.cos(snappedRad), y: atom.y + r * Math.sin(snappedRad) };
      var atomAngleDeg = snappedRad * 180 / Math.PI + 180;
      var positions = [];
      for (var i = 0; i < n; i++) {
        var a = (atomAngleDeg + i * (360 / n)) * Math.PI / 180;
        positions.push({ x: center.x + r * Math.cos(a), y: center.y + r * Math.sin(a) });
      }
      return positions;
    }
    // Pick the angle a ring attached to `atom` should extend at: the default
    // "open gap" direction, fanned outward in 30-degree steps if that
    // collides with existing structure - unless the user has manually
    // rotated the pending ring with the scroll wheel (ringRotationSteps !=
    // 0), in which case their explicit choice always wins.
    function pickRingAngle(atom, n) {
      var baseAngle = ringExtendAngle(atom);
      var baseSnapped = Math.round(baseAngle / SNAP_STEP) * SNAP_STEP;
      if (ringRotationSteps !== 0) return baseSnapped + ringRotationSteps * SNAP_STEP;
      if (!overlapsExisting(spiroRingVertexPositions(atom, baseSnapped, n), atom.id)) return baseSnapped;
      for (var step = 1; step <= 6; step++) {
        var candidates = [baseSnapped + step * SNAP_STEP, baseSnapped - step * SNAP_STEP];
        for (var c = 0; c < candidates.length; c++) {
          if (!overlapsExisting(spiroRingVertexPositions(atom, candidates[c], n), atom.id)) return candidates[c];
        }
      }
      return baseSnapped;
    }
    // Fuse a ring directly onto an existing atom: the atom itself becomes a
    // ring vertex (no extra bond in between) in the same "open gap" default
    // direction used elsewhere. If the rest of the structure is in the way
    // there, fan outward in 30-degree steps on both sides until a direction
    // is found that doesn't land the ring on top of existing bonds.
    function attachRing(atom, n, aromatic) {
      snapshot();
      var chosen = pickRingAngle(atom, n);
      var positions = spiroRingVertexPositions(atom, chosen, n);
      var ringR = ringRadius(n);
      var ringCenter = { x: atom.x + ringR * Math.cos(chosen), y: atom.y + ringR * Math.sin(chosen) };
      var ids = [atom.id];
      for (var i = 1; i < n; i++) ids.push(addAtom('C', positions[i].x, positions[i].y).id);
      for (var j = 0; j < n; j++) {
        var order = (aromatic && j % 2 === 0) ? 2 : 1;
        addBond(ids[j], ids[(j + 1) % n], order, ringCenter);
      }
      selectedAtom = null;
      ringRotationSteps = 0;
      draw();
    }
    function setOrCreateBond(id1, id2, order, ringCenter) {
      var existing = bonds.filter(function (b) { return (b.a === id1 && b.b === id2) || (b.a === id2 && b.b === id1); })[0];
      if (existing) {
        existing.order = order;
        if (ringCenter) existing.ringCenter = ringCenter; else delete existing.ringCenter;
        return;
      }
      addBond(id1, id2, order, ringCenter);
    }
    // Regular n-gon that has [a1, a2] as one exact edge, bulging to
    // whichever side `sideSign` (+1/-1) picks. Vertex order/winding falls
    // out of the actual angle from a1 to a2 around the chosen center, so it
    // always matches that center regardless of which side was picked.
    function fusedRingGeometry(a1, a2, n, sideSign) {
      var dx = a2.x - a1.x, dy = a2.y - a1.y;
      var edgeLen = Math.hypot(dx, dy) || 1;
      var r = edgeLen / (2 * Math.sin(Math.PI / n));
      var apothem = r * Math.cos(Math.PI / n);
      var mx = (a1.x + a2.x) / 2, my = (a1.y + a2.y) / 2;
      var px = -dy / edgeLen, py = dx / edgeLen;
      var center = { x: mx + sideSign * apothem * px, y: my + sideSign * apothem * py };
      var theta1 = Math.atan2(a1.y - center.y, a1.x - center.x);
      var theta2 = Math.atan2(a2.y - center.y, a2.x - center.x);
      var step = normalizeAngle(theta2 - theta1);
      var positions = [{ x: a1.x, y: a1.y }, { x: a2.x, y: a2.y }];
      for (var k = 2; k < n; k++) {
        var ang = theta1 + step * k;
        positions.push({ x: center.x + r * Math.cos(ang), y: center.y + r * Math.sin(ang) });
      }
      return { center: center, positions: positions };
    }
    // Which side of the shared edge the fused ring bulges to: whichever side
    // is clear of existing atoms, unless the user has scrolled to flip sides
    // manually (odd ringRotationSteps), which always wins.
    function pickFusedGeometry(a1, a2, n) {
      var sideA = fusedRingGeometry(a1, a2, n, 1);
      var sideB = fusedRingGeometry(a1, a2, n, -1);
      var aOverlap = overlapsExisting(sideA.positions.slice(2), [a1.id, a2.id]);
      var bOverlap = overlapsExisting(sideB.positions.slice(2), [a1.id, a2.id]);
      if (ringRotationSteps % 2 !== 0) return !bOverlap ? sideB : sideA;
      return !aOverlap ? sideA : sideB;
    }
    // Fuse a ring onto an existing bond (ortho-fusion): the bond's two atoms
    // become a shared edge of the new ring, like naphthalene's central bond.
    function fuseRingOnBond(bond, n, aromatic) {
      var a1 = atomById(bond.a), a2 = atomById(bond.b);
      if (!a1 || !a2) return;
      snapshot();
      var geo = pickFusedGeometry(a1, a2, n);
      var ids = [a1.id, a2.id];
      for (var i = 2; i < n; i++) ids.push(addAtom('C', geo.positions[i].x, geo.positions[i].y).id);
      // Each bridgehead atom may already own a double bond from whichever
      // ring the shared edge was first drawn as part of, and a real Kekule
      // structure gives every atom exactly one. If the shared edge itself
      // is already double, both bridgeheads' one double bond is spent right
      // there, so plain alternation starting double at the shared edge is
      // correct and automatically leaves both of its neighbors single. But
      // if the shared edge is single, each bridgehead got its one double
      // bond from the *other* ring already, so both edges adjacent to the
      // shared edge in this new ring must also stay single before
      // alternation resumes - otherwise a bridgehead ends up with two
      // double bonds at once, breaking the Kekule pattern and overfilling
      // its valence.
      var sharedOrder = aromatic ? (bond.order === 2 ? 2 : 1) : 1;
      for (var j = 0; j < n; j++) {
        var order;
        if (!aromatic) order = 1;
        else if (sharedOrder === 2) order = (j % 2 === 0) ? 2 : 1;
        else order = (j <= 1) ? 1 : (((j - 2) % 2 === 0) ? 2 : 1);
        setOrCreateBond(ids[j], ids[(j + 1) % n], order, geo.center);
      }
      selectedAtom = null;
      ringRotationSteps = 0;
      draw();
    }

    var arrowPreview = null, draggingArrow = null, arrowDragFrom = null, selectedArrow = null;
    var draggingEnd = null, draggingBow = null;           // 1 or 2 while an arrow endpoint is being dragged
    var selectedLabel = null, draggingLabel = null, labelDragFrom = null;
    var ENDPOINT_GRAB = 10;
    // What the NEXT drawn arrow / placed label will be. The "+" button sets
    // pendingLabelText so a plus costs one click and no typing.
    var pendingArrowKind = 'arrow';
    var pendingLabelText = null;

    // A scheme reads as a line, so an arrow dropped a few pixels off the
    // molecules' centre looks like a mistake. Snap to that centre when close,
    // the same way bond angles snap. Returns y unchanged when there is nothing
    // to align to, or when the arrow is deliberately somewhere else.
    var ALIGN_SNAP = 18;
    function structureCentreY() {
      if (!atoms.length) return null;
      var min = Infinity, max = -Infinity;
      atoms.forEach(function (a) { min = Math.min(min, a.y); max = Math.max(max, a.y); });
      return (min + max) / 2;
    }
    function snapToStructureY(y) {
      var c = structureCentreY();
      return (c != null && Math.abs(y - c) <= ALIGN_SNAP) ? c : y;
    }

    // One panel beside the canvas for whichever annotation is selected, rather
    // than typing onto the canvas: the letter keys are already element hotkeys.
    // An arrow wants two strings and a shape; a text label wants one string.
    function syncAnnotationPanel() {
      var wrap = document.getElementById('mol-arrow-labels');
      var ab = document.getElementById('mol-arrow-above');
      var bl = document.getElementById('mol-arrow-below');
      var kindWrap = document.getElementById('mol-arrow-kind');
      var txtWrap = document.getElementById('mol-label-edit');
      var txt = document.getElementById('mol-label-text');
      if (!wrap) return;
      // The shape buttons have to be reachable BEFORE the first arrow exists.
      // They set pendingArrowKind, which is what a newly placed arrow is built
      // from - but this whole panel was hidden until an arrow was already
      // selected, so the only route to an equilibrium was to draw a plain
      // arrow and convert it afterwards. Picking the shape first, then
      // clicking where it goes, was not possible at all.
      var armed = (mode === 'arrow');
      wrap.hidden = !selectedArrow && !selectedLabel && !armed;
      var arrowBits = wrap.querySelectorAll('[data-for="arrow"]');
      for (var i = 0; i < arrowBits.length; i++) {
        // The shape row shows whenever the tool is armed. The two text fields
        // stay tied to an arrow that actually exists - there is nothing to
        // type reagents onto until one is placed.
        arrowBits[i].hidden = (arrowBits[i] === kindWrap) ? !(selectedArrow || armed) : !selectedArrow;
      }
      if (txtWrap) txtWrap.hidden = !selectedLabel;
      if (kindWrap && (selectedArrow || armed)) {
        var shownKind = selectedArrow ? (selectedArrow.kind || 'arrow') : pendingArrowKind;
        var btns = kindWrap.querySelectorAll('button');
        for (var k = 0; k < btns.length; k++) {
          btns[k].classList.toggle('active', btns[k].getAttribute('data-kind') === shownKind);
        }
        syncPressed('.mol-kind-btn');
      }
      if (selectedArrow) {
        if (ab) ab.value = selectedArrow.above || '';
        if (bl) bl.value = selectedArrow.below || '';
      }
      if (selectedLabel && txt) txt.value = selectedLabel.text || '';
    }
    var syncArrowLabels = syncAnnotationPanel;   // older call sites

    // ---------- View transform (zoom + pan) ----------
    //
    // Atom coordinates are WORLD coordinates and never change when the view
    // moves; only draw() and getPos() know about the transform. Keeping it out
    // of the data is what lets the exports, the bounding box and the whole
    // structure-search path stay exactly as they were - they all work in world
    // space and never had a view to begin with.
    var viewScale = 1, viewX = 0, viewY = 0;
    // Floor lowered from 0.25 so zooming out actually buys room: at 0.15 a
    // 590-pixel canvas shows nearly four thousand world units across, which is
    // enough to lay a whole reaction scheme out end to end.
    var VIEW_MIN = 0.15, VIEW_MAX = 6;
    function resetView() { viewScale = 1; viewX = 0; viewY = 0; }
    // Zoom out and centre so the whole drawing shows. The worked examples are
    // laid out for a desktop-width canvas and came out cropped on a phone.
    // A drawing that already fits keeps the 1:1 view.
    function fitViewToDrawing() {
      if (!atoms.length) return;
      var xs = atoms.map(function (a) { return a.x; }), ys = atoms.map(function (a) { return a.y; });
      brackets.forEach(function (r) { xs.push(r.x1, r.x2); ys.push(r.y1, r.y2); });
      var m = 24, x0 = Math.min.apply(null, xs) - m, x1 = Math.max.apply(null, xs) + m;
      var y0 = Math.min.apply(null, ys) - m, y1 = Math.max.apply(null, ys) + m;
      var s = Math.min(1, canvas.width / (x1 - x0), canvas.height / (y1 - y0));
      // Small enough and already inside the canvas: leave the 1:1 view alone.
      if (s >= 1 && x0 >= 0 && y0 >= 0 && x1 <= canvas.width && y1 <= canvas.height) return;
      viewScale = Math.max(VIEW_MIN, s);
      viewX = canvas.width / 2 - (x0 + x1) / 2 * viewScale;
      viewY = canvas.height / 2 - (y0 + y1) / 2 * viewScale;
    }
    // Bring everything drawn into view, centred, without moving anything that
    // is drawn. resetView() above only returns to 1:1, which is no help to a
    // drawing that has grown past the window - the case the arrow-key panning
    // further down names as the thing it solves. This is the direct answer,
    // and it is what View > Fit to Window does in every other editor.
    //
    // Zooming IN is capped. Fitting a two-atom fragment to a 970px canvas
    // would hand it 300px bonds, which stops reading as a chemical drawing.
    var FIT_PAD = 0.86;        // margin, so an element letter is not flush to the edge
    var FIT_MAX_ZOOM = 1.6;
    function contentBounds() {
      var xs = [], ys = [];
      function put(x, y) {
        // Brackets carry extra fields depending on their role, so take only
        // real numbers rather than trusting every entry to be a rectangle.
        if (typeof x === "number" && isFinite(x)) xs.push(x);
        if (typeof y === "number" && isFinite(y)) ys.push(y);
      }
      atoms.forEach(function (a) { put(a.x, a.y); });
      labels.forEach(function (l) { put(l.x, l.y); });
      brackets.concat(arrows).forEach(function (r) { put(r.x1, r.y1); put(r.x2, r.y2); });
      if (!xs.length || !ys.length) return null;
      // An atom is a point, but its element letter and the bond stroke reach
      // past it, so grow the box instead of fitting the bare coordinates.
      var pad = BOND_LEN * 0.45;
      return {
        x1: Math.min.apply(null, xs) - pad, y1: Math.min.apply(null, ys) - pad,
        x2: Math.max.apply(null, xs) + pad, y2: Math.max.apply(null, ys) + pad
      };
    }
    function fitToContent() {
      var b = contentBounds();
      if (!b) { resetView(); return; }
      var bw = Math.max(1, b.x2 - b.x1), bh = Math.max(1, b.y2 - b.y1);
      var s = Math.min(canvas.width / bw, canvas.height / bh) * FIT_PAD;
      s = Math.max(VIEW_MIN, Math.min(Math.min(VIEW_MAX, FIT_MAX_ZOOM), s));
      viewScale = s;
      viewX = canvas.width / 2 - ((b.x1 + b.x2) / 2) * s;
      viewY = canvas.height / 2 - ((b.y1 + b.y2) / 2) * s;
    }
    // canvas pixel -> world
    function toWorld(px, py) { return { x: (px - viewX) / viewScale, y: (py - viewY) / viewScale }; }
    function zoomAbout(px, py, factor) {
      var next = Math.max(VIEW_MIN, Math.min(VIEW_MAX, viewScale * factor));
      if (next === viewScale) return;
      // keep the world point under the cursor pinned to the cursor
      var w = toWorld(px, py);
      viewScale = next;
      viewX = px - w.x * viewScale;
      viewY = py - w.y * viewScale;
      draw();
    }

    function canvasPixel(evt) {
      var rect = canvas.getBoundingClientRect();
      var scaleX = canvas.width / rect.width;
      var scaleY = canvas.height / rect.height;
      var t = (evt.touches && evt.touches[0]) || (evt.changedTouches && evt.changedTouches[0]);
      var clientX = t ? t.clientX : evt.clientX;
      var clientY = t ? t.clientY : evt.clientY;
      return { x: (clientX - rect.left) * scaleX, y: (clientY - rect.top) * scaleY };
    }
    function getPos(evt) {
      var p = canvasPixel(evt);
      return toWorld(p.x, p.y);
    }

    // Is the surface being drawn on a dark one? Answered from the colour the
    // caller passed rather than from data-theme, because an export forces a
    // white background whatever the page theme is, and its labels have to stay
    // readable against that. Falls back to "light" for anything unparseable,
    // which is the safer guess: the light palette is the darker of the two.
    function bgIsDark(colour) {
      var c = String(colour || '').trim();
      var r, g, b, m;
      if ((m = /^#([0-9a-f]{3})$/i.exec(c))) {
        r = parseInt(m[1][0] + m[1][0], 16); g = parseInt(m[1][1] + m[1][1], 16); b = parseInt(m[1][2] + m[1][2], 16);
      } else if ((m = /^#([0-9a-f]{6})$/i.exec(c))) {
        r = parseInt(m[1].slice(0, 2), 16); g = parseInt(m[1].slice(2, 4), 16); b = parseInt(m[1].slice(4, 6), 16);
      } else if ((m = /^rgba?[(]([^)]+)[)]$/i.exec(c))) {
        var n = m[1].split(',').map(function (v) { return parseFloat(v); });
        r = n[0]; g = n[1]; b = n[2];
      } else {
        return false;
      }
      if (!isFinite(r) || !isFinite(g) || !isFinite(b)) return false;
      var f = function (v) { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
      return (0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)) < 0.18;
    }
    // The CPK hues are fixed: a chemist reads O as red and S as yellow, so the
    // HUE never moves. Only its lightness does, and only where the fixed colour
    // failed 4.5:1 on the background in hand. Anything NOT in the table fell
    // back to a hardcoded #111, which on the dark card measures 1.14:1 - so the
    // label was painted and unreadable. Everything reachable from the periodic
    // table but missing here (Sn, Na, Zn, Al, Li, ...) hit that.
    //
    // The fallback is the caller's text colour rather than a constant because
    // drawStructure also renders exports, and those force black-on-white on
    // purpose. So this stays correct in both: the live --text on screen, and
    // EXPORT_TEXT against an export's white background.
    function elColor(el, fallback, dark) {
      // Same hues, same saturation, different lightness: the only entries that
      // move are the ones that failed 4.5:1 on that background. Br and I are
      // untouched on light; S, F/Cl and Si/P/B are untouched on dark.
      var colors = dark
        ? { N: '#4085f6', NO2: '#4085f6', O: '#f04e4e', S: '#eab308', F: '#22c55e', Cl: '#22c55e', Br: '#c37608', I: '#9e6df2', Si: '#f97316', P: '#f97316', B: '#f97316' }
        : { N: '#196cf4', NO2: '#196cf4', O: '#e71414', S: '#916f05', F: '#178640', Cl: '#178640', Br: '#a16207', I: '#7c3aed', Si: '#c25205', P: '#c25205', B: '#c25205' };
      return colors[el] || fallback || '#111';
    }

    // Just the molecule itself - bonds, atom labels, charges, the repeat-unit
    // bracket - with none of the interactive-only overlays (hover/selection
    // rings, drag previews, marquee, ring ghost). Shared by the live canvas
    // draw() and by image export, which reuses this exact code against a
    // swapped-in offscreen or SVG-recording context so the exported file
    // always matches what's on screen pixel-for-pixel (line for line).
    var hideStars = false;   // set only while the reaction scheme draws its bracketed unit
    function drawStructure(textColor, bgColor) {
      // Decided once per draw, not per atom.
      var darkBg = bgIsDark(bgColor);
      var styles = getComputedStyle(document.body);
      var primary = (styles.getPropertyValue('--primary') || '#2563eb').trim() || '#2563eb';
      arrows.forEach(function (ar) { drawArrow(ar, textColor); });
      labels.forEach(function (lb) { drawLabel(lb, textColor); });
      bonds.forEach(function (b) {
        var a1 = atomById(b.a), a2 = atomById(b.b);
        if (!a1 || !a2) return;
        drawBond(a1, a2, b, textColor);
      });
      atoms.forEach(function (a) {
        if (hideStars && a.el === '*') return;
        var hasLabel = a.el !== 'C';
        var labelRight = 6;
        if (hasLabel) {
          // Condensed journal-style labels: heteroatoms carry their implicit
          // hydrogens (OH, NH2, SH...) using the same valence rules as the
          // molecular-weight readout, so the drawing and the math agree.
          var h = 0;
          if (a.el !== '*') {
            var v = effectiveValence(a);
            if (v != null) {
              var used = 0;
              bonds.forEach(function (b) { if (b.a === a.id || b.b === a.id) used += b.order; });
              h = Math.max(0, v - used);
            }
          }
          // A condensed group label (NO2) draws its digits as subscripts; a
          // plain element symbol goes through the same path as one segment.
          var segs = a.el.match(/\d+|\D+/g) || [a.el];
          var segFont = function (s) { return /^\d/.test(s) ? '600 10px Arial, Helvetica, sans-serif' : '600 15px Arial, Helvetica, sans-serif'; };
          var wEl = 0;
          segs.forEach(function (s) { ctx.font = segFont(s); wEl += ctx.measureText(s).width; });
          ctx.font = '600 13px Arial, Helvetica, sans-serif';
          var wH = h > 0 ? ctx.measureText('H').width : 0;
          ctx.font = '600 10px Arial, Helvetica, sans-serif';
          var wSub = h > 1 ? ctx.measureText(String(h)).width : 0;
          ctx.fillStyle = bgColor;
          ctx.fillRect(a.x - wEl / 2 - 3, a.y - 9, wEl + wH + wSub + 6, 18);
          ctx.fillStyle = elColor(a.el, textColor, darkBg);
          ctx.textAlign = 'left';
          ctx.textBaseline = 'middle';
          var lx = a.x - wEl / 2;
          segs.forEach(function (s) {
            ctx.font = segFont(s);
            ctx.fillText(s, lx, a.y + (/^\d/.test(s) ? 5 : 1));
            lx += ctx.measureText(s).width;
          });
          if (h > 0) {
            ctx.font = '600 13px Arial, Helvetica, sans-serif';
            ctx.fillText('H', a.x + wEl / 2 + 0.5, a.y + 1);
            if (h > 1) {
              ctx.font = '600 10px Arial, Helvetica, sans-serif';
              ctx.fillText(String(h), a.x + wEl / 2 + wH + 1, a.y + 5);
            }
          }
          labelRight = wEl / 2 + wH + wSub + 3;
        }
        if (a.charge) {
          var sign = a.charge > 0 ? '+' : '−';
          var mag = Math.abs(a.charge);
          var chargeLabel = (mag > 1 ? mag : '') + sign;
          ctx.font = '700 11px Arial, Helvetica, sans-serif';
          var ccx = a.x + (hasLabel ? labelRight + 1 : 6), ccy = a.y - (hasLabel ? 10 : 8);
          var cw = ctx.measureText(chargeLabel).width;
          ctx.fillStyle = bgColor;
          ctx.fillRect(ccx - 1, ccy - 7, cw + 2, 12);
          ctx.fillStyle = textColor;
          ctx.textAlign = 'left';
          ctx.textBaseline = 'middle';
          ctx.fillText(chargeLabel, ccx, ccy);
        }
      });
      brackets.forEach(function (b, i) { drawBracket(b, primary, brackets.length > 1 ? i : -1); });
    }

    function draw() {
      var w = canvas.width, h = canvas.height;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, w, h);
      // Everything below is drawn in world coordinates; the view transform is
      // applied once here and torn down at the end of the function. drawStructure
      // itself must stay transform-free, because the PNG and SVG exports call it
      // with their own ctx and their own transform already set.
      ctx.setTransform(viewScale, 0, 0, viewScale, viewX, viewY);
      var styles = getComputedStyle(document.body);
      var textColor = (styles.getPropertyValue('--text') || '#111').trim() || '#111';
      var bgColor = (styles.getPropertyValue('--card-bg') || '#fff').trim() || '#fff';
      var primary = (styles.getPropertyValue('--primary') || '#2563eb').trim() || '#2563eb';

      drawStructure(textColor, bgColor);

      // An empty sheet says what it is for, quietly, and steps aside at the
      // first atom. Screen coordinates, so zoom and pan never move it.
      if (!atoms.length && !arrows.length && !labels.length && !brackets.length) {
        var dim = (styles.getPropertyValue('--text-dim') || '#888').trim() || '#888';
        var family = styles.getPropertyValue('font-family') || 'sans-serif';
        ctx.save();
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillStyle = dim;
        ctx.globalAlpha = 0.8;
        ctx.font = '500 15px ' + family;
        ctx.fillText('Draw a repeat unit or a monomer', w / 2, h / 2 - 11);
        ctx.font = '13px ' + family;
        ctx.globalAlpha = 0.6;
        ctx.fillText('or start from an example below', w / 2, h / 2 + 12);
        ctx.restore();
      }

      // Over-valent atoms are marked as you draw them. Before this, a
      // five-bond carbon was accepted silently and only surfaced at search
      // time as "check valences", which named no atom and sent you hunting.
      // Uses the same table the CI data check enforces, so what looks wrong
      // here is exactly what would be rejected there.
      var overValent = PG.overValentAtoms(atoms, bonds);
      if (overValent.length) {
        var badSet = {};
        overValent.forEach(function (id) { badSet[id] = 1; });
        ctx.save();
        atoms.forEach(function (a) {
          if (!badSet[a.id]) return;
          ctx.beginPath();
          ctx.arc(a.x, a.y, ATOM_R + 5, 0, Math.PI * 2);
          ctx.strokeStyle = '#dc2626';
          ctx.lineWidth = 2;
          ctx.stroke();
        });
        ctx.restore();
      }

      atoms.forEach(function (a) {
        if (a === hoverAtom) {
          ctx.save();
          ctx.setLineDash([2, 2]);
          ctx.beginPath();
          ctx.arc(a.x, a.y, ATOM_R + 2, 0, Math.PI * 2);
          ctx.strokeStyle = primary;
          ctx.lineWidth = 1.4;
          ctx.stroke();
          ctx.restore();
        }
        var inGroup = selectedGroup.indexOf(a) !== -1;
        if (a === selectedAtom || inGroup) {
          ctx.beginPath();
          ctx.arc(a.x, a.y, ATOM_R - 3, 0, Math.PI * 2);
          if (inGroup) {
            ctx.globalAlpha = 0.16;
            ctx.fillStyle = primary;
            ctx.fill();
            ctx.globalAlpha = 1;
          }
          ctx.strokeStyle = primary;
          ctx.lineWidth = 2;
          ctx.stroke();
        }
      });
      if (mode === 'bracket' && draggingBracketPreview) drawBracket(draggingBracketPreview, primary);
      if (mode === 'select' && marqueeRect) drawMarquee(marqueeRect, primary);
      if (mode === 'chain' && dragStart && chainPreviewPos) {
        var origin = chainAnchor ? { x: chainAnchor.x, y: chainAnchor.y } : dragStart;
        ctx.save();
        ctx.setLineDash([3, 3]);
        ctx.strokeStyle = primary;
        ctx.lineWidth = 1;
        line(origin.x, origin.y, chainPreviewPos.x, chainPreviewPos.y);
        ctx.restore();
      }
      if ((mode === 'draw' || mode === 'draw-wedge' || mode === 'draw-hash') && bondDragAnchor && bondPreviewPos) {
        var targetAtom = findAtomAt(bondPreviewPos.x, bondPreviewPos.y);
        var previewEnd = targetAtom ? targetAtom : snapFromAnchor(bondDragAnchor, bondPreviewPos);
        ctx.save();
        ctx.setLineDash([3, 3]);
        ctx.strokeStyle = primary;
        ctx.lineWidth = 1.5;
        line(bondDragAnchor.x, bondDragAnchor.y, previewEnd.x, previewEnd.y);
        ctx.restore();
      }
      if (mode === 'arrow' && arrowPreview) {
        ctx.save();
        ctx.globalAlpha = 0.55;
        drawArrow(arrowPreview, primary);
        ctx.restore();
      }
      if (mode === 'arrow' && selectedArrow) {
        ctx.save();
        ctx.setLineDash([3, 3]);
        ctx.strokeStyle = primary;
        ctx.lineWidth = 1;
        var pad = 12;
        ctx.strokeRect(Math.min(selectedArrow.x1, selectedArrow.x2) - pad, Math.min(selectedArrow.y1, selectedArrow.y2) - pad,
                       Math.abs(selectedArrow.x2 - selectedArrow.x1) + pad * 2, Math.abs(selectedArrow.y2 - selectedArrow.y1) + pad * 2);
        ctx.restore();
      }
      if (mode === 'arrow' && selectedArrow) {
        // Endpoint handles, so it is visible that the ends can be grabbed.
        ctx.save();
        ctx.fillStyle = primary;
        var handles = [[selectedArrow.x1, selectedArrow.y1], [selectedArrow.x2, selectedArrow.y2]];
        if (isCurly(selectedArrow)) { var cc = curlyControl(selectedArrow); handles.push([cc.x, cc.y]); }
        handles.forEach(function (p) {
          ctx.beginPath();
          ctx.arc(p[0], p[1], 3.5, 0, Math.PI * 2);
          ctx.fill();
        });
        ctx.restore();
      }
      if (mode === 'text' && selectedLabel) {
        ctx.save();
        ctx.setLineDash([3, 3]);
        ctx.strokeStyle = primary;
        ctx.lineWidth = 1;
        var hw = Math.max(14, labelWidth(selectedLabel)) / 2 + 5;
        ctx.strokeRect(selectedLabel.x - hw, selectedLabel.y - 13, hw * 2, 26);
        ctx.restore();
      }
      if (mode === 'ring' && pendingRing && ringHoverPos) drawRingGhost(primary);
      // Leave the context as we found it, so anything that draws to this canvas
      // without going through draw() is not silently zoomed.
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      drawScrollbars();
      updateMassReadout();
    }

    // ---- scrollbars --------------------------------------------------------
    //
    // The sheet is unbounded and the window onto it is not, which is fine until
    // the drawing grows past the edge - and then there is nothing on screen
    // saying so, or saying which way to go. These are the usual answer: a bar
    // per axis showing where the viewport sits inside everything drawn, and
    // draggable to move it.
    //
    // They are painted onto the canvas rather than being real scrollbars on a
    // wrapper, because the content has no layout size to scroll: atom positions
    // are world coordinates under a zoom, so an element-based scrollbar would
    // need a sized spacer kept in sync with the drawing and the zoom, and would
    // fight the pan it duplicates.
    var SCROLL_W = 8, SCROLL_PAD = 3;
    // World-space box holding everything drawn, or null when the canvas is empty.
    function contentBounds() {
      var xs = [], ys = [];
      atoms.forEach(function (a) { xs.push(a.x); ys.push(a.y); });
      labels.forEach(function (l) { xs.push(l.x); ys.push(l.y); });
      arrows.forEach(function (a) { xs.push(a.x1, a.x2); ys.push(a.y1, a.y2); });
      brackets.forEach(function (b) { xs.push(b.x1, b.x2); ys.push(b.y1, b.y2); });
      if (!xs.length) return null;
      var pad = BOND_LEN;
      return {
        x1: Math.min.apply(null, xs) - pad, x2: Math.max.apply(null, xs) + pad,
        y1: Math.min.apply(null, ys) - pad, y2: Math.max.apply(null, ys) + pad
      };
    }
    // The scrollable extent: everything drawn, unioned with what is on screen,
    // so the thumb never claims the view is somewhere the content is not.
    function scrollExtent() {
      var b = contentBounds();
      var v1 = toWorld(0, 0), v2 = toWorld(canvas.width, canvas.height);
      if (!b) b = { x1: v1.x, x2: v2.x, y1: v1.y, y2: v2.y };
      return {
        x1: Math.min(b.x1, v1.x), x2: Math.max(b.x2, v2.x),
        y1: Math.min(b.y1, v1.y), y2: Math.max(b.y2, v2.y),
        vx1: v1.x, vx2: v2.x, vy1: v1.y, vy2: v2.y
      };
    }
    function scrollGeometry() {
      var e = scrollExtent();
      var totalW = e.x2 - e.x1, totalH = e.y2 - e.y1;
      var viewW = e.vx2 - e.vx1, viewH = e.vy2 - e.vy1;
      var trackW = canvas.width - 2 * SCROLL_PAD - SCROLL_W;
      var trackH = canvas.height - 2 * SCROLL_PAD - SCROLL_W;
      var g = { e: e, trackW: trackW, trackH: trackH, showH: viewW < totalW - 0.5, showV: viewH < totalH - 0.5 };
      if (g.showH) {
        g.hLen = Math.max(24, trackW * (viewW / totalW));
        g.hPos = SCROLL_PAD + (trackW - g.hLen) * ((e.vx1 - e.x1) / (totalW - viewW));
      }
      if (g.showV) {
        g.vLen = Math.max(24, trackH * (viewH / totalH));
        g.vPos = SCROLL_PAD + (trackH - g.vLen) * ((e.vy1 - e.y1) / (totalH - viewH));
      }
      return g;
    }
    function drawScrollbars() {
      var g = scrollGeometry();
      if (!g.showH && !g.showV) return;
      var styles = getComputedStyle(document.body);
      var dim = (styles.getPropertyValue('--text-dim') || '#666').trim() || '#666';
      ctx.save();
      ctx.globalAlpha = draggingScroll ? 0.75 : 0.42;
      ctx.fillStyle = dim;
      if (g.showH) roundRect(ctx, g.hPos, canvas.height - SCROLL_PAD - SCROLL_W, g.hLen, SCROLL_W);
      if (g.showV) roundRect(ctx, canvas.width - SCROLL_PAD - SCROLL_W, g.vPos, SCROLL_W, g.vLen);
      ctx.restore();
    }
    function roundRect(c, x, y, w, h) {
      var r = Math.min(w, h) / 2;
      c.beginPath();
      c.moveTo(x + r, y);
      c.arcTo(x + w, y, x + w, y + h, r);
      c.arcTo(x + w, y + h, x, y + h, r);
      c.arcTo(x, y + h, x, y, r);
      c.arcTo(x, y, x + w, y, r);
      c.closePath();
      c.fill();
    }
    // Which bar, if either, is under this canvas pixel.
    function scrollbarAt(px, py) {
      var g = scrollGeometry();
      if (g.showH && py >= canvas.height - SCROLL_PAD - SCROLL_W - 3 &&
          px >= g.hPos - 3 && px <= g.hPos + g.hLen + 3) return { axis: 'h', g: g };
      if (g.showV && px >= canvas.width - SCROLL_PAD - SCROLL_W - 3 &&
          py >= g.vPos - 3 && py <= g.vPos + g.vLen + 3) return { axis: 'v', g: g };
      return null;
    }
    var draggingScroll = null;

    // ---- Molecular weight readout -----------------------------------------
    // Standard atomic weights (IUPAC 2021, abridged to 5 significant figures);
    // radioactive elements carry the mass number of their most stable isotope.
    // Covers everything the periodic-table picker offers.
    var ATOMIC_MASS = {
      H: 1.008, He: 4.0026, Li: 6.94, Be: 9.0122, B: 10.81, C: 12.011, N: 14.007, O: 15.999, F: 18.998, Ne: 20.180,
      Na: 22.990, Mg: 24.305, Al: 26.982, Si: 28.085, P: 30.974, S: 32.06, Cl: 35.45, Ar: 39.95,
      K: 39.098, Ca: 40.078, Sc: 44.956, Ti: 47.867, V: 50.942, Cr: 51.996, Mn: 54.938, Fe: 55.845, Co: 58.933,
      Ni: 58.693, Cu: 63.546, Zn: 65.38, Ga: 69.723, Ge: 72.630, As: 74.922, Se: 78.971, Br: 79.904, Kr: 83.798,
      Rb: 85.468, Sr: 87.62, Y: 88.906, Zr: 91.224, Nb: 92.906, Mo: 95.95, Tc: 97, Ru: 101.07, Rh: 102.91,
      Pd: 106.42, Ag: 107.87, Cd: 112.41, In: 114.82, Sn: 118.71, Sb: 121.76, Te: 127.60, I: 126.90, Xe: 131.29,
      Cs: 132.91, Ba: 137.33, La: 138.91, Ce: 140.12, Pr: 140.91, Nd: 144.24, Pm: 145, Sm: 150.36, Eu: 151.96,
      Gd: 157.25, Tb: 158.93, Dy: 162.50, Ho: 164.93, Er: 167.26, Tm: 168.93, Yb: 173.05, Lu: 174.97,
      Hf: 178.49, Ta: 180.95, W: 183.84, Re: 186.21, Os: 190.23, Ir: 192.22, Pt: 195.08, Au: 196.97, Hg: 200.59,
      Tl: 204.38, Pb: 207.2, Bi: 208.98, Po: 209, At: 210, Rn: 222, Fr: 223, Ra: 226, Ac: 227, Th: 232.04,
      Pa: 231.04, U: 238.03
    };

    // Elements that get implicit hydrogens in a skeletal drawing, with their
    // neutral valence. Everything else is taken as drawn, explicit bonds only.
    var IMPLICIT_H_VALENCE = { H: 1, B: 3, C: 4, N: 3, O: 2, F: 1, Si: 4, P: 3, S: 2, Cl: 1, Br: 1, I: 1 };

    // Monoisotopic masses (most abundant isotope) for the exact-mass readout.
    // Covers the organic subset; a structure containing anything else simply
    // omits the exact mass rather than reporting a wrong one.
    var MONO_MASS = {
      H: 1.007825, B: 11.009305, C: 12, N: 14.003074, O: 15.994915, F: 18.998403,
      Si: 27.976927, P: 30.973762, S: 31.972071, Cl: 34.968853, Br: 78.918338, I: 126.904473
    };

    // Condensed group labels: one drawn vertex standing for a whole group,
    // structure and charges implicit (Shift+N writes NO2). The composition
    // feeds the formula/mass readout below; expandSuperatoms() rebuilds the
    // real atoms for anything RDKit sees (search, SMILES, clean-up).
    // Element-count lookup for the mass readout. Populated once from the
    // shared superatom dictionary so it never drifts from the atomic
    // expansions above; falls back to hardcoded NO2 only if the module
    // did not load. Aliased keys also resolve so "MeO" reads the same as
    // "OMe" regardless of which one the user typed.
    var SUPERATOM_COUNTS = (function () {
      var out = { NO2: { N: 1, O: 2 } };
      var SA = window.PolymerSuperatoms;
      if (!SA) return out;
      Object.keys(SA.SUPERATOMS).forEach(function (name) {
        var c = SA.elementCount(name);
        if (c) out[name] = c;
        (SA.SUPERATOMS[name].aliases || []).forEach(function (alias) { out[alias] = c; });
      });
      return out;
    })();

    function effectiveValence(a) {
      var v = IMPLICIT_H_VALENCE[a.el];
      if (v == null) return null;
      var q = a.charge || 0;
      if (!q) return v;
      // Carbocations and carbanions both drop one H per unit of charge; for
      // heteroatoms the usual organic convention is valence + charge (N+ makes
      // four bonds, O- makes one).
      if (a.el === 'C') return Math.max(0, v - Math.abs(q));
      return Math.max(0, v + q);
    }

    // Formula and average molecular weight of a set of atoms. Any valence a
    // drawn bond consumes - including bonds that leave the set, or run to a
    // * chain-end marker - never becomes a hydrogen, so highlighting a repeat
    // unit reports the true mass of what sits inside the brackets.
    function fragmentMass(list) {
      var inSet = {};
      list.forEach(function (a) { if (a.el !== '*') inSet[a.id] = true; });
      var counts = {}, mass = 0, hTotal = 0, unknown = null, real = 0;
      var mono = 0, monoOk = true, openOrders = 0;
      list.forEach(function (a) {
        if (a.el === '*') return;
        real++;
        // A condensed group vertex contributes its whole composition and no
        // implicit hydrogens; its bonds still count toward open connections.
        var group = SUPERATOM_COUNTS[a.el];
        if (group) {
          Object.keys(group).forEach(function (el) {
            counts[el] = (counts[el] || 0) + group[el];
            mass += ATOMIC_MASS[el] * group[el];
            mono += MONO_MASS[el] * group[el];
          });
          bonds.forEach(function (b) {
            if (b.a !== a.id && b.b !== a.id) return;
            var other = b.a === a.id ? b.b : b.a;
            if (!inSet[other]) openOrders += b.order;
          });
          return;
        }
        var m = ATOMIC_MASS[a.el];
        if (m == null) { unknown = a.el; return; }
        counts[a.el] = (counts[a.el] || 0) + 1;
        mass += m;
        if (MONO_MASS[a.el] != null) mono += MONO_MASS[a.el]; else monoOk = false;
        var v = effectiveValence(a);
        var used = 0;
        bonds.forEach(function (b) {
          if (b.a !== a.id && b.b !== a.id) return;
          used += b.order;
          // A bond leaving the set (to an unselected atom or a * chain end)
          // stands in for a hydrogen in the ring/double-bond arithmetic below.
          var other = b.a === a.id ? b.b : b.a;
          if (!inSet[other]) openOrders += b.order;
        });
        if (v != null) {
          var h = Math.max(0, v - used);
          hTotal += h;
          mass += h * ATOMIC_MASS.H;
          mono += h * MONO_MASS.H;
        }
      });
      if (hTotal) counts.H = (counts.H || 0) + hTotal;

      // Degree of unsaturation (rings + pi bonds inside the fragment). Open
      // connections count as hydrogens so a repeat unit's two chain-end bonds
      // don't masquerade as a ring. Only computed when every element present
      // has a conventional slot in the formula.
      var TETRA = { C: 1, Si: 1 }, TRI = { N: 1, P: 1, B: 1 }, MONO_V = { F: 1, Cl: 1, Br: 1, I: 1, H: 1 }, DIV = { O: 1, S: 1 };
      var dou = null, douOk = real > 0;
      var c4 = 0, n3 = 0, x1 = 0, hLike = (counts.H || 0) + openOrders;
      Object.keys(counts).forEach(function (el) {
        if (el === 'H') return;
        if (TETRA[el]) c4 += counts[el];
        else if (TRI[el]) n3 += counts[el];
        else if (MONO_V[el]) x1 += counts[el];
        else if (!DIV[el]) douOk = false;
      });
      if (douOk) {
        dou = (2 * c4 + 2 + n3 - hLike - x1) / 2;
        if (dou < 0 || dou !== Math.round(dou)) dou = null;
      }

      return {
        counts: counts, mass: mass, atoms: real, unknown: unknown,
        exact: (monoOk && real > 0) ? mono : null, dou: dou
      };
    }

    // Elemental analysis line: C and H first (the EA convention), then the
    // rest alphabetically, as mass percentages.
    function elementalAnalysis(counts, mass) {
      if (!mass) return '';
      var seq = [];
      if (counts.C) seq.push('C');
      if (counts.H) seq.push('H');
      Object.keys(counts).filter(function (k) { return k !== 'C' && k !== 'H'; }).sort().forEach(function (k) { seq.push(k); });
      return seq.map(function (el) {
        return el + ' ' + (100 * counts[el] * ATOMIC_MASS[el] / mass).toFixed(2) + '%';
      }).join(', ');
    }

    // Hill order: carbon, then hydrogen, then everything else alphabetically.
    function formatFormula(counts) {
      var seq = [];
      if (counts.C) seq.push('C');
      if (counts.H) seq.push('H');
      Object.keys(counts).filter(function (k) { return k !== 'C' && k !== 'H'; }).sort().forEach(function (k) { seq.push(k); });
      return seq.map(function (k) {
        return k + (counts[k] > 1 ? '<sub>' + counts[k] + '</sub>' : '');
      }).join('');
    }

    var massReadout = document.getElementById('mol-mass-readout');
    function updateMassReadout() {
      if (!massReadout) return;
      var sel = selectedGroup.filter(function (a) { return a.el !== '*'; });
      var whole = atoms.filter(function (a) { return a.el !== '*'; });
      var target, label, hint = '';
      var dim = ' style="color:var(--text-dim);font-size:0.85em;"';
      var starCount = atoms.filter(function (a) { return a.el === '*'; }).length;
      // The mass readout describes a single repeat unit; with several blocks
      // bracketed (a copolymer) it reports the most recently drawn one.
      var bracket = brackets.length ? brackets[brackets.length - 1] : null;
      if (sel.length) {
        // A live selection wins: weigh exactly what is highlighted.
        target = sel;
        label = 'Highlighted fragment';
        hint = ' <span' + dim + '>(bonds crossing the selection edge count as connections, not H)</span>';
      } else if (starCount === 2 && whole.length && brackets.some(function (r) { return r.role === 'sidechain' && r.atomIds; })) {
        // A bottlebrush has two repeats, so one mass cannot describe it: the
        // drawn unit is a backbone repeat carrying exactly ONE side-chain unit
        // plus an end group, and quoting that as "the repeat unit" invites it
        // being read as the mass that repeats along the chain. Report the two
        // repeats separately and say what the leftover end group is.
        var sideRect = brackets.filter(function (r) { return r.role === 'sidechain' && r.atomIds; })[0];
        var sideAtoms = whole.filter(function (a) { return sideRect.atomIds[a.id]; });
        // The end group is what hangs beyond the side chain: flood outward from
        // the unit without re-entering it, and keep whatever does not reach the
        // backbone. For mPEO that is the methyl, for a lactide graft the -OH.
        var adjM = {};
        atoms.forEach(function (a) { adjM[a.id] = []; });
        bonds.forEach(function (b) { if (adjM[b.a]) adjM[b.a].push(b.b); if (adjM[b.b]) adjM[b.b].push(b.a); });
        var mainIds = mainChainIds() || {};
        var capIds = {};
        Object.keys(sideRect.atomIds).forEach(function (uid) {
          (adjM[uid] || []).forEach(function (nb) {
            if (sideRect.atomIds[nb] || capIds[nb]) return;
            var stack = [nb], seenF = {}, reachesMain = false, frag = [];
            seenF[nb] = true;
            while (stack.length) {
              var u = stack.pop(); frag.push(u);
              if (mainIds[u]) reachesMain = true;
              (adjM[u] || []).forEach(function (v) {
                if (sideRect.atomIds[v] || seenF[v]) return;
                seenF[v] = true; stack.push(v);
              });
            }
            if (!reachesMain) frag.forEach(function (id) { capIds[id] = true; });
          });
        });
        var backAtoms = whole.filter(function (a) { return !sideRect.atomIds[a.id] && !capIds[a.id]; });
        var capAtoms = whole.filter(function (a) { return capIds[a.id]; });
        var sideRes = fragmentMass(sideAtoms), backRes = fragmentMass(backAtoms);
        if (!sideRes.unknown && !backRes.unknown && sideAtoms.length && backAtoms.length) {
          var capRes = capAtoms.length ? fragmentMass(capAtoms) : null;
          massReadout.hidden = false;
          massReadout.innerHTML =
            'Backbone repeat (m): ' + formatFormula(backRes.counts) + ' &middot; <strong>' + backRes.mass.toFixed(2) + ' g/mol</strong>' +
            ' <span' + dim + '>&middot;</span> ' +
            'side chain (n): ' + formatFormula(sideRes.counts) + ' &middot; <strong>' + sideRes.mass.toFixed(2) + ' g/mol</strong>' +
            (capRes && !capRes.unknown
              ? ' <span' + dim + '>&middot; end group ' + formatFormula(capRes.counts) + ' &middot; ' + capRes.mass.toFixed(2) + ' g/mol</span>'
              : '') +
            ' <span' + dim + '>&middot; a backbone repeat weighs ' + backRes.mass.toFixed(2) + ' + n &times; ' + sideRes.mass.toFixed(2) +
            (capRes && !capRes.unknown ? ' + ' + capRes.mass.toFixed(2) : '') + '</span>';
          return;
        }
        target = whole;
        label = 'Repeat unit';
      } else if (starCount === 2 && whole.length) {
        // Two explicit "*" ends already define the repeat unit, so weigh all of
        // it regardless of the cosmetic bracket's size (the bracket is drawn
        // small, on the backbone bonds, and would otherwise exclude pendants).
        target = whole;
        label = 'Repeat unit';
      } else if (bracket && whole.length) {
        // With a bracket down, report what the search itself would treat as
        // the repeat unit: the atoms inside the bracket, with bonds crossing
        // its edge as chain continuations. The whole sketch rides along in
        // the hint so the neighbor-stub drawing convention doesn't mislead.
        var bx1 = Math.min(bracket.x1, bracket.x2), bx2 = Math.max(bracket.x1, bracket.x2);
        var by1 = Math.min(bracket.y1, bracket.y2), by2 = Math.max(bracket.y1, bracket.y2);
        var interior = whole.filter(function (a) { return a.x >= bx1 && a.x <= bx2 && a.y >= by1 && a.y <= by2; });
        if (interior.length) {
          target = interior;
          label = 'Repeat unit (in bracket)';
          var wholeRes = fragmentMass(whole);
          if (!wholeRes.unknown && whole.length > interior.length) {
            hint = ' <span' + dim + '>whole sketch: ' + formatFormula(wholeRes.counts) + ' &middot; ' + wholeRes.mass.toFixed(2) + ' g/mol</span>';
          }
        } else {
          target = whole;
          label = 'Structure';
        }
      } else if (whole.length) {
        // Explicit * chain-end markers (library-loaded structures) already
        // delimit the repeat unit; otherwise it is just a drawing.
        target = whole;
        label = whole.length !== atoms.length ? 'Repeat unit' : 'Structure';
      } else {
        massReadout.hidden = true;
        return;
      }
      // Separate molecules get separate formulas. Summing them silently is how
      // a canvas holding two pieces reported an impossible one.
      if (label === 'Structure') {
        var pieces = connectedPieces(target);
        if (pieces.length > 1) {
          var parts = pieces.map(fragmentMass);
          if (!parts.some(function (r) { return r.unknown; })) {
            var total = parts.reduce(function (t, r) { return t + r.mass; }, 0);
            massReadout.hidden = false;
            massReadout.innerHTML = pieces.length + ' separate molecules: ' +
              parts.map(function (r) {
                return formatFormula(r.counts) + ' &middot; <strong>' + r.mass.toFixed(2) + '</strong>';
              }).join(' <span' + dim + '>+</span> ') +
              ' <span' + dim + '>&middot; ' + total.toFixed(2) + ' g/mol between them, with no single formula. ' +
              'Search reads monomers drawn side by side as a pair; join the pieces if they are meant to be one structure.</span>';
            return;
          }
        }
      }
      var res = fragmentMass(target);
      massReadout.hidden = false;
      if (res.unknown) {
        massReadout.textContent = label + ': no mass data for element ' + res.unknown + '.';
        return;
      }
      var extra = [];
      if (res.exact != null) extra.push('exact ' + res.exact.toFixed(4));
      if (res.dou != null) extra.push('DoU ' + res.dou);
      var ea = elementalAnalysis(res.counts, res.mass);
      if (ea) extra.push(ea);
      var extraHtml = extra.length
        ? ' <span style="color:var(--text-dim);font-size:0.85em;">&middot; ' + extra.join(' &middot; ') + '</span>'
        : '';
      // Name the problem next to the mass rather than only ringing the atom
      // in red, so it is clear WHAT is wrong and not just where. The formula
      // above is still shown: it is what was drawn, and hiding it would make
      // the mistake harder to reason about.
      var bad = PG.overValentAtoms(atoms, bonds);
      var valenceHtml = '';
      if (bad.length) {
        var els = [];
        bad.forEach(function (id) {
          var a = atomById(id);
          if (a && els.indexOf(a.el) === -1) els.push(a.el);
        });
        valenceHtml = ' <span style="color:#dc2626;font-size:0.85em;">&middot; ' + bad.length +
          (bad.length === 1 ? ' atom has' : ' atoms have') + ' too many bonds (' + els.join(', ') +
          ') &mdash; ringed in red</span>';
      }
      massReadout.innerHTML = label + ': ' + formatFormula(res.counts) +
        ' &middot; <strong>' + res.mass.toFixed(2) + ' g/mol</strong>' + extraHtml + hint + valenceHtml;
    }
    // Dashed preview of where the pending ring will land - atom-fused,
    // edge-fused onto a bond, or freestanding - so the scroll-wheel rotation
    // (or side-flip, for edge fusion) has something live to aim with before
    // the click commits it.
    function drawRingGhost(primary) {
      var n = pendingRing.n;
      var hoverA = findAtomAt(ringHoverPos.x, ringHoverPos.y);
      var hoverB = !hoverA ? findBondAt(ringHoverPos.x, ringHoverPos.y) : null;
      var positions;
      if (hoverA) {
        var chosen = pickRingAngle(hoverA, n);
        positions = spiroRingVertexPositions(hoverA, chosen, n);
      } else if (hoverB) {
        var a1 = atomById(hoverB.a), a2 = atomById(hoverB.b);
        if (!a1 || !a2) return;
        positions = pickFusedGeometry(a1, a2, n).positions;
      } else {
        var startAngle = -Math.PI / 2 + ringRotationSteps * SNAP_STEP;
        positions = [];
        for (var i = 0; i < n; i++) {
          var ang = startAngle + (i * 2 * Math.PI / n);
          positions.push({ x: ringHoverPos.x + ringRadius(n) * Math.cos(ang), y: ringHoverPos.y + ringRadius(n) * Math.sin(ang) });
        }
      }
      ctx.save();
      ctx.globalAlpha = 0.5;
      ctx.strokeStyle = primary;
      ctx.lineWidth = 1.5;
      ctx.setLineDash([4, 3]);
      for (var k = 0; k < n; k++) {
        var p1 = positions[k], p2 = positions[(k + 1) % n];
        line(p1.x, p1.y, p2.x, p2.y);
      }
      ctx.restore();
    }

    function drawBond(a1, a2, bond, color) {
      var order = bond.order, stereo = bond.stereo;
      var dx = a2.x - a1.x, dy = a2.y - a1.y;
      var len = Math.hypot(dx, dy) || 1;
      var ux = dx / len, uy = dy / len;
      var px = -uy, py = ux;
      var startTrim = a1.el !== 'C' ? 11 : 0;
      var endTrim = a2.el !== 'C' ? 11 : 0;
      var x1 = a1.x + ux * startTrim, y1 = a1.y + uy * startTrim;
      var x2 = a2.x - ux * endTrim, y2 = a2.y - uy * endTrim;

      // ACS 1996 document settings: parallel lines of a multiple bond are
      // spaced 18% of the bond length apart, and lines are drawn hairline
      // thin - the two numbers that most define the "ACS look" versus a
      // generic skeletal drawing.
      var acsSpacing = BOND_LEN * 0.09;

      if (stereo === 'wedge') {
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.moveTo(x1, y1);
        ctx.lineTo(x2 + px * 3.4, y2 + py * 3.4);
        ctx.lineTo(x2 - px * 3.4, y2 - py * 3.4);
        ctx.closePath();
        ctx.fill();
        return;
      }
      if (stereo === 'hash') {
        ctx.strokeStyle = color;
        ctx.lineWidth = 1.3;
        var steps = 6;
        for (var i = 1; i <= steps; i++) {
          var t = i / steps;
          var wgt = 3.6 * t;
          var mx = x1 + (x2 - x1) * t, my = y1 + (y2 - y1) * t;
          line(mx + px * wgt, my + py * wgt, mx - px * wgt, my - py * wgt);
        }
        return;
      }

      ctx.strokeStyle = color;
      ctx.lineWidth = 1.5;
      if (order === 1) {
        line(x1, y1, x2, y2);
      } else if (order === 2) {
        if (bond.ringCenter) {
          // Proper Kekule ring double bond: the bond path itself is one
          // line, and a second, shorter line sits inset just inside the
          // ring - never outside it, regardless of which way the ring was
          // drawn, because the side is picked by which way the ring's
          // actual center lies.
          line(x1, y1, x2, y2);
          var mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
          var dot = (bond.ringCenter.x - mx) * px + (bond.ringCenter.y - my) * py;
          var sign = dot >= 0 ? 1 : -1;
          var innerOff = acsSpacing * 1.4 * sign;
          var inset = len * 0.16;
          var iux = ux * inset, iuy = uy * inset;
          line(x1 + iux + px * innerOff, y1 + iuy + py * innerOff, x2 - iux + px * innerOff, y2 - iuy + py * innerOff);
        } else {
          // Chain double bond (not part of a ring): same convention as a
          // real skeletal formula - one line on the true bond path, one
          // shorter line inset toward whichever side the chain's other
          // substituents sit on, so it reads as tucked into the molecule
          // rather than just picking an arbitrary side. Falls back to the
          // old symmetric two-line style only when there's nothing on
          // either end to reference (an isolated double bond in open space).
          var others = [];
          bonds.forEach(function (nb) {
            if (nb === bond) return;
            if (nb.a === a1.id) others.push(atomById(nb.b));
            else if (nb.b === a1.id) others.push(atomById(nb.a));
            else if (nb.a === a2.id) others.push(atomById(nb.b));
            else if (nb.b === a2.id) others.push(atomById(nb.a));
          });
          others = others.filter(Boolean);
          if (others.length) {
            var sx = 0, sy = 0;
            others.forEach(function (o) { sx += o.x; sy += o.y; });
            sx /= others.length; sy /= others.length;
            line(x1, y1, x2, y2);
            var cmx = (x1 + x2) / 2, cmy = (y1 + y2) / 2;
            var cdot = (sx - cmx) * px + (sy - cmy) * py;
            var csign = cdot >= 0 ? 1 : -1;
            var cInnerOff = acsSpacing * 1.4 * csign;
            var cInset = len * 0.16;
            var ciux = ux * cInset, ciuy = uy * cInset;
            line(x1 + ciux + px * cInnerOff, y1 + ciuy + py * cInnerOff, x2 - ciux + px * cInnerOff, y2 - ciuy + py * cInnerOff);
          } else {
            var off = acsSpacing;
            line(x1 + px * off, y1 + py * off, x2 + px * off, y2 + py * off);
            line(x1 - px * off, y1 - py * off, x2 - px * off, y2 - py * off);
          }
        }
      } else {
        var off2 = acsSpacing;
        line(x1, y1, x2, y2);
        line(x1 + px * off2, y1 + py * off2, x2 + px * off2, y2 + py * off2);
        line(x1 - px * off2, y1 - py * off2, x2 - px * off2, y2 - py * off2);
      }

      // Geometry is stated as a label rather than inferred from where the user
      // happened to drop the atoms. Atoms here are placed and dragged freely,
      // so the drawn angles are not a reliable claim about cis or trans - but
      // the search now treats geometry as part of the polymer's identity, so
      // what it will match on has to be visible on the canvas.
      if (bond.geom === 'cis' || bond.geom === 'trans') {
        var lx = (x1 + x2) / 2 - px * 13, ly = (y1 + y2) / 2 - py * 13;
        ctx.save();
        ctx.font = '600 11px system-ui, sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillStyle = color;
        ctx.fillText(bond.geom, lx, ly);
        ctx.restore();
      }
    }
    function line(x1, y1, x2, y2) {
      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x2, y2);
      ctx.stroke();
    }

    // idx < 0: a lone repeat unit, subscript "n". idx >= 0: one block of a
    // copolymer, subscripted m, n, x, y... so each bracketed block reads distinctly.
    var BLOCK_SUBSCRIPTS = ['m', 'n', 'x', 'y', 'z', 'p', 'q'];
    // A reaction arrow, with optional text above and below the shaft - which is
    // where a scheme puts reagents and conditions. The label is whatever the
    // user types: this tool makes no claim about the chemistry, unlike the
    // derived scheme on a search result, which is checked.
    var ARROW_HEAD = 9;
    // Three shapes, because a polymerisation scheme needs more than one kind of
    // arrow. RAFT, ATRP and ROMP - the mechanisms this site actually teaches -
    // are equilibria, and free-radical steps are drawn with single-barbed
    // fishhooks because one electron moves, not two.
    function arrowBarb(x, y, ux, uy, px, py, bothSides) {
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.lineTo(x - ux * ARROW_HEAD + px * 4.6, y - uy * ARROW_HEAD + py * 4.6);
      if (bothSides) {
        ctx.lineTo(x - ux * ARROW_HEAD - px * 4.6, y - uy * ARROW_HEAD - py * 4.6);
        ctx.closePath();
        ctx.fill();
      } else {
        // a fishhook is a stroked half-head, not a filled triangle
        ctx.stroke();
      }
    }
    // Curly (electron-pushing) arrows are a quadratic Bezier. The control point
    // is stored as a perpendicular offset from the chord midpoint rather than
    // as absolute coordinates, so moving or re-aiming the arrow keeps the bow
    // it was given instead of flattening it.
    function curlyControl(ar) {
      var mx = (ar.x1 + ar.x2) / 2, my = (ar.y1 + ar.y2) / 2;
      var dx = ar.x2 - ar.x1, dy = ar.y2 - ar.y1;
      var len = Math.hypot(dx, dy) || 1;
      var px = -dy / len, py = dx / len;
      var bow = ar.bow == null ? 0.45 : ar.bow;
      return { x: mx + px * len * bow, y: my + py * len * bow };
    }
    function bezierAt(ar, t) {
      var c = curlyControl(ar), s = 1 - t;
      return {
        x: s * s * ar.x1 + 2 * s * t * c.x + t * t * ar.x2,
        y: s * s * ar.y1 + 2 * s * t * c.y + t * t * ar.y2
      };
    }
    function drawCurly(ar, color, halfHead) {
      var c = curlyControl(ar);
      ctx.save();
      ctx.strokeStyle = color;
      ctx.fillStyle = color;
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      ctx.moveTo(ar.x1, ar.y1);
      ctx.quadraticCurveTo(c.x, c.y, ar.x2, ar.y2);
      ctx.stroke();
      // head aimed along the curve's tangent at the end, not along the chord
      var near = bezierAt(ar, 0.94);
      var tx = ar.x2 - near.x, ty = ar.y2 - near.y;
      var tl = Math.hypot(tx, ty) || 1;
      var ux = tx / tl, uy = ty / tl;
      arrowBarb(ar.x2, ar.y2, ux, uy, -uy, ux, !halfHead);
      ctx.restore();
    }

    function drawArrow(ar, color) {
      var dx = ar.x2 - ar.x1, dy = ar.y2 - ar.y1;
      var len = Math.hypot(dx, dy);
      if (len < 1) return;
      var ux = dx / len, uy = dy / len;
      var px = -uy, py = ux;
      var kind = ar.kind || 'arrow';
      if (kind === 'curly' || kind === 'curly-half') {
        // A curly arrow shows where electrons go; it carries no reagents, so
        // the above/below text is deliberately not drawn on it.
        drawCurly(ar, color, kind === 'curly-half');
        return;
      }
      ctx.save();
      ctx.strokeStyle = color;
      ctx.fillStyle = color;
      ctx.lineWidth = 1.6;
      if (kind === 'equilibrium') {
        // Two offset half-arrows pointing opposite ways, the way a reversible
        // step is drawn.
        var off = 3;
        line(ar.x1 + px * off, ar.y1 + py * off, ar.x2 + px * off - ux * 2, ar.y2 + py * off - uy * 2);
        arrowBarb(ar.x2 + px * off, ar.y2 + py * off, ux, uy, px, py, false);
        line(ar.x2 - px * off, ar.y2 - py * off, ar.x1 - px * off + ux * 2, ar.y1 - py * off + uy * 2);
        arrowBarb(ar.x1 - px * off, ar.y1 - py * off, -ux, -uy, -px, -py, false);
      } else {
        line(ar.x1, ar.y1, ar.x2 - ux * (ARROW_HEAD - 1), ar.y2 - uy * (ARROW_HEAD - 1));
        arrowBarb(ar.x2, ar.y2, ux, uy, px, py, kind !== 'fishhook');
      }
      var mx = (ar.x1 + ar.x2) / 2, my = (ar.y1 + ar.y2) / 2;
      ctx.textAlign = 'center';
      ctx.font = '12px system-ui, sans-serif';
      // The perpendicular (px,py) points to +y for a left-to-right arrow, and
      // +y is DOWN on a canvas - so "above" has to subtract it. Getting that
      // sign backwards put the reagents under the shaft, the conditions over
      // it, and both on top of each other.
      var TEXT_GAP = 13;
      if (ar.above) fillRuns(ar.above, mx - px * TEXT_GAP, my - py * TEXT_GAP, ARROW_FONT, ARROW_SUB_FONT, 'middle');
      if (ar.below) fillRuns(ar.below, mx + px * TEXT_GAP, my + py * TEXT_GAP, ARROW_FONT, ARROW_SUB_FONT, 'middle');
      ctx.restore();
    }

    // Scheme text is chemistry, so "H2O" has to be able to render as H₂O.
    // Digits following a letter drop to a subscript automatically, which is
    // the convention in every formula anyone will type here; "60 C" keeps its
    // digits because they do not follow a letter. An explicit "_" forces one.
    //
    // Drawn as a run of fillText calls rather than one, which means the SVG
    // export gets it for free - the shim implements fillText and nothing here
    // needs a second code path.
    function textRuns(str) {
      var runs = [], i = 0, buf = '', sub = false;
      function flush() { if (buf) { runs.push({ t: buf, sub: sub }); buf = ''; } }
      while (i < str.length) {
        var ch = str.charAt(i);
        if (ch === '_' && i + 1 < str.length) {
          flush(); sub = true;
          buf = str.charAt(i + 1); flush(); sub = false;
          i += 2;
          continue;
        }
        if (/[0-9]/.test(ch) && i > 0 && /[A-Za-z)\]]/.test(str.charAt(i - 1))) {
          flush(); sub = true;
          while (i < str.length && /[0-9]/.test(str.charAt(i))) { buf += str.charAt(i); i++; }
          flush(); sub = false;
          continue;
        }
        buf += ch; i++;
      }
      flush();
      return runs;
    }
    function measureRuns(runs, baseFont, subFont) {
      var w = 0;
      runs.forEach(function (r) {
        ctx.font = r.sub ? subFont : baseFont;
        w += ctx.measureText(r.t).width;
      });
      return w;
    }
    // Draws centred on (x,y); returns the width used.
    function fillRuns(str, x, y, baseFont, subFont, baseline) {
      var runs = textRuns(str);
      var total = measureRuns(runs, baseFont, subFont);
      var cx = x - total / 2;
      var prevAlign = ctx.textAlign, prevBaseline = ctx.textBaseline;
      ctx.textAlign = 'left';
      ctx.textBaseline = baseline || 'middle';
      runs.forEach(function (r) {
        ctx.font = r.sub ? subFont : baseFont;
        ctx.fillText(r.t, cx, r.sub ? y + 3 : y);
        cx += ctx.measureText(r.t).width;
      });
      ctx.textAlign = prevAlign;
      ctx.textBaseline = prevBaseline;
      return total;
    }

    var LABEL_FONT = '600 15px system-ui, sans-serif';
    var LABEL_SUB_FONT = '600 11px system-ui, sans-serif';
    var ARROW_FONT = '12px system-ui, sans-serif';
    var ARROW_SUB_FONT = '9px system-ui, sans-serif';
    function drawLabel(lb, color) {
      if (!lb.text) return;
      ctx.save();
      ctx.fillStyle = color;
      fillRuns(lb.text, lb.x, lb.y, LABEL_FONT, LABEL_SUB_FONT, 'middle');
      ctx.restore();
    }
    function labelWidth(lb) {
      ctx.save();
      var w = measureRuns(textRuns(lb.text || ''), LABEL_FONT, LABEL_SUB_FONT);
      ctx.restore();
      return w;
    }
    function findLabelAt(x, y) {
      for (var i = labels.length - 1; i >= 0; i--) {
        var lb = labels[i];
        var w = Math.max(14, labelWidth(lb)) / 2 + 4;
        if (Math.abs(x - lb.x) <= w && Math.abs(y - lb.y) <= 12) return lb;
      }
      return null;
    }
    function isCurly(ar) { return ar && (ar.kind === 'curly' || ar.kind === 'curly-half'); }
    function findArrowAt(x, y) {
      for (var i = arrows.length - 1; i >= 0; i--) {
        var ar = arrows[i];
        if (isCurly(ar)) {
          // sample the curve; a straight-line test would miss the bow entirely
          for (var t = 0; t <= 1.0001; t += 0.05) {
            var p = bezierAt(ar, t);
            if (Math.hypot(x - p.x, y - p.y) <= 10) return ar;
          }
          continue;
        }
        var dx = ar.x2 - ar.x1, dy = ar.y2 - ar.y1;
        var len2 = dx * dx + dy * dy;
        if (!len2) continue;
        var tt = Math.max(0, Math.min(1, ((x - ar.x1) * dx + (y - ar.y1) * dy) / len2));
        var cx = ar.x1 + tt * dx, cy = ar.y1 + tt * dy;
        if (Math.hypot(x - cx, y - cy) <= 10) return ar;
      }
      return null;
    }

    function drawBracket(rect, color, idx) {
      var x1 = Math.min(rect.x1, rect.x2), x2 = Math.max(rect.x1, rect.x2);
      var y1 = Math.min(rect.y1, rect.y2), y2 = Math.max(rect.y1, rect.y2);
      var tick = 8;
      ctx.strokeStyle = color;
      ctx.lineWidth = 2;
      if (rect.bars && rect.bars.length === 2) {
        // Every bar is drawn across the bond it cuts, with the ticks turned in
        // toward the unit, and stops short of any bond it does not cut. Both
        // matter: perpendicular keeps the bar across the chain rather than along
        // it, and clipping keeps it from slicing through a side group.
        var want = BOND_LEN * 0.5, ends = [];
        rect.bars.forEach(function (bar) {
          var lim = clipBarHalf(bar, want);
          var ax = bar.x - bar.ax * lim.neg, ay = bar.y - bar.ay * lim.neg;
          var bx = bar.x + bar.ax * lim.pos, by = bar.y + bar.ay * lim.pos;
          ends.push({ ax: ax, ay: ay, bx: bx, by: by });
          // The ticks turn in toward the unit and can meet a bond just as the bar
          // can, so they are cut back the same way. A shortened hook still reads
          // as a bracket; one drawn through a bond does not.
          var tA = clearRun(ax, ay, bar.tx, bar.ty, tick, bar.cutA, bar.cutB);
          var tB = clearRun(bx, by, bar.tx, bar.ty, tick, bar.cutA, bar.cutB);
          // Deliberate test seam. A bar or tick drawn through a bond it does not
          // cut says the bracket cuts that bond, and it is not something the eye
          // reliably catches at normal size - it was found by measurement, twice.
          // The other data checkers run in node; this one needs a live canvas and
          // RDKit, so it hangs off a hook: set window.__barCheck, load every
          // entry, and it reports any bar that crosses something it should not.
          if (window.__barCheck) window.__barCheck(bar, ax, ay, bx, by, tA, tB, atoms, bonds);
          ctx.beginPath();
          ctx.moveTo(ax + bar.tx * tA, ay + bar.ty * tA);
          ctx.lineTo(ax, ay);
          ctx.lineTo(bx, by);
          ctx.lineTo(bx + bar.tx * tB, by + bar.ty * tB);
          ctx.stroke();
        });
        // Label the bar furthest along the chain, just beyond its outer end.
        var fi = rect.bars[0].x + rect.bars[0].y > rect.bars[1].x + rect.bars[1].y ? 0 : 1;
        var far = rect.bars[fi], fe = ends[fi];
        var lo = (fe.ay > fe.by) ? { x: fe.ax, y: fe.ay } : { x: fe.bx, y: fe.by };
        ctx.font = '600 13px Arial, Helvetica, sans-serif';
        ctx.fillStyle = color;
        ctx.textAlign = 'left';
        ctx.textBaseline = 'top';
        ctx.fillText(rect.label || (idx < 0 ? 'n' : (BLOCK_SUBSCRIPTS[idx] || String(idx + 1))),
          lo.x - far.tx * 4 + 2, lo.y - far.ty * 4);
        return;
      }
      ctx.beginPath();
      ctx.moveTo(x1 + tick, y1); ctx.lineTo(x1, y1); ctx.lineTo(x1, y2); ctx.lineTo(x1 + tick, y2);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(x2 - tick, y1); ctx.lineTo(x2, y1); ctx.lineTo(x2, y2); ctx.lineTo(x2 - tick, y2);
      ctx.stroke();
      ctx.font = '600 13px Arial, Helvetica, sans-serif';
      ctx.fillStyle = color;
      ctx.textAlign = 'left';
      ctx.textBaseline = 'top';
      // A bracket may name its own subscript (a bottlebrush declares backbone m
      // and side chain n), which must win over the positional letter: the side
      // chain is not the second block of a chain, and lettering it by array
      // position would be an accident that happened to agree.
      var sub = rect.label || (idx < 0 ? 'n' : (BLOCK_SUBSCRIPTS[idx] || String(idx + 1)));
      ctx.fillText(sub, x2 + 3, y2 - 12);
    }

    function drawMarquee(rect, color) {
      ctx.save();
      ctx.setLineDash([4, 3]);
      ctx.strokeStyle = color;
      ctx.lineWidth = 1;
      var x1 = Math.min(rect.x1, rect.x2), x2 = Math.max(rect.x1, rect.x2);
      var y1 = Math.min(rect.y1, rect.y2), y2 = Math.max(rect.y1, rect.y2);
      ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
      ctx.restore();
    }

    // ---------- Export: PNG / JPEG / SVG ----------
    // Tight bounding box around the actual structure (plus the bracket, if
    // any) so exports crop to the molecule instead of the whole (mostly
    // empty) drawing canvas.
    function structureBBox() {
      if (!atoms.length && !arrows.length && !labels.length) return null;
      var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
      atoms.forEach(function (a) {
        minX = Math.min(minX, a.x); maxX = Math.max(maxX, a.x);
        minY = Math.min(minY, a.y); maxY = Math.max(maxY, a.y);
      });
      var pad = 28;
      if (atoms.length) { minX -= pad; minY -= pad; maxX += pad; maxY += pad; }
      // Arrows sit outside the atoms - that is the whole point of a scheme -
      // so an export framed on atoms alone crops them off, and a canvas holding
      // only an arrow would export nothing at all. Extra vertical room because
      // the reagent and condition text rides above and below the shaft.
      labels.forEach(function (lb) {
        var hw = labelWidth(lb) / 2 + 8;
        minX = Math.min(minX, lb.x - hw); maxX = Math.max(maxX, lb.x + hw);
        minY = Math.min(minY, lb.y - 14); maxY = Math.max(maxY, lb.y + 14);
      });
      arrows.forEach(function (ar) {
        minX = Math.min(minX, ar.x1, ar.x2) - 10;
        maxX = Math.max(maxX, ar.x1, ar.x2) + 10;
        minY = Math.min(minY, ar.y1, ar.y2) - 26;
        maxY = Math.max(maxY, ar.y1, ar.y2) + 26;
      });
      brackets.forEach(function (bracket) {
        minX = Math.min(minX, bracket.x1, bracket.x2) - 4;
        maxX = Math.max(maxX, bracket.x1, bracket.x2) + 22;
        minY = Math.min(minY, bracket.y1, bracket.y2) - 4;
        maxY = Math.max(maxY, bracket.y1, bracket.y2) + 4;
      });
      return { minX: minX, minY: minY, width: maxX - minX, height: maxY - minY };
    }

    // Downloading a PNG is the wrong verb for the common case: a scheme is
    // going into a slide or a manuscript, which wants a paste, not a file in
    // Downloads. Needs a secure context and a browser with async clipboard
    // images, so it reports honestly when it cannot.
    function copyCanvasToClipboard(sourceCanvas, done) {
      if (!navigator.clipboard || !window.ClipboardItem) {
        done('This browser cannot copy images to the clipboard. Use the export menu to save a file instead.');
        return;
      }
      sourceCanvas.toBlob(function (blob) {
        if (!blob) { done('Could not render that image.'); return; }
        var item = {};
        item[blob.type] = blob;
        navigator.clipboard.write([new window.ClipboardItem(item)])
          .then(function () { done(null); })
          .catch(function () {
            done('The browser refused the clipboard write. Use the export menu to save a file instead.');
          });
      }, 'image/png');
    }

    // Render just the drawing (no selection chrome, on an opaque background)
    // into an offscreen canvas at export resolution. Shared by the clipboard
    // copy and anything else that wants a clean bitmap.
    function renderToOffscreen(scale) {
      var bbox = structureBBox();
      if (!bbox) return null;
      scale = scale || 3;
      var off = document.createElement('canvas');
      off.width = Math.max(1, Math.round(bbox.width * scale));
      off.height = Math.max(1, Math.round(bbox.height * scale));
      var offCtx = off.getContext('2d');
      offCtx.scale(scale, scale);
      offCtx.translate(-bbox.minX, -bbox.minY);
      offCtx.fillStyle = EXPORT_BG;
      offCtx.fillRect(bbox.minX, bbox.minY, bbox.width, bbox.height);
      var savedCtx = ctx;
      ctx = offCtx;
      try { drawStructure(EXPORT_TEXT, EXPORT_BG); } finally { ctx = savedCtx; }
      return off;
    }

    function downloadBlob(blob, filename) {
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
    }

    // A stand-in for CanvasRenderingContext2D that records the exact same
    // draw calls drawStructure() already makes (moveTo/lineTo/stroke/fill/
    // fillRect/fillText) as SVG elements instead of pixels. Since `ctx` is a
    // plain swappable variable, running drawStructure() against one of
    // these produces a real vector export using the identical geometry the
    // canvas uses - no separate SVG-drawing logic to keep in sync.
    function SVGRenderContext() {
      this.elements = [];
      this.strokeStyle = '#000';
      this.fillStyle = '#000';
      this.lineWidth = 1;
      this.font = '10px sans-serif';
      this.textAlign = 'start';
      this.textBaseline = 'alphabetic';
      this._path = [];
      this._measureCtx = document.createElement('canvas').getContext('2d');
    }
    // save/restore are part of the contract, not an optional extra. Anything
    // drawStructure calls may bracket its work with them - the cis/trans bond
    // label and the reaction arrow both do - and a shim without them throws
    // "ctx.save is not a function" and silently produces no file at all. Only
    // the style state needs preserving here; this shim has no transform.
    SVGRenderContext.prototype.save = function () {
      (this._stack || (this._stack = [])).push({
        strokeStyle: this.strokeStyle, fillStyle: this.fillStyle, lineWidth: this.lineWidth,
        font: this.font, textAlign: this.textAlign, textBaseline: this.textBaseline
      });
    };
    SVGRenderContext.prototype.restore = function () {
      var s = this._stack && this._stack.pop();
      if (!s) return;
      this.strokeStyle = s.strokeStyle; this.fillStyle = s.fillStyle; this.lineWidth = s.lineWidth;
      this.font = s.font; this.textAlign = s.textAlign; this.textBaseline = s.textBaseline;
    };
    // Dashes are a canvas-only affordance for on-screen previews; the export
    // never draws committed geometry dashed, so accepting and ignoring the call
    // is correct and keeps the shim from throwing.
    SVGRenderContext.prototype.setLineDash = function () {};
    // Curly arrows are quadratic Beziers. Without this the export threw the
    // moment a mechanism arrow was on the canvas - the same failure the missing
    // save/restore caused, so the shim is now checked against everything
    // drawStructure actually calls rather than only what it called at the time.
    SVGRenderContext.prototype.quadraticCurveTo = function (cx, cy, x, y) {
      this._path.push('Q' + this._r(cx) + ' ' + this._r(cy) + ' ' + this._r(x) + ' ' + this._r(y));
    };
    SVGRenderContext.prototype.arc = function (x, y, r, a0, a1) {
      // Only ever used for full circles here (atom halos, ring markers).
      this._path.push('M' + this._r(x + r) + ' ' + this._r(y) +
        'A' + this._r(r) + ' ' + this._r(r) + ' 0 1 1 ' + this._r(x - r) + ' ' + this._r(y) +
        'A' + this._r(r) + ' ' + this._r(r) + ' 0 1 1 ' + this._r(x + r) + ' ' + this._r(y));
    };
    SVGRenderContext.prototype.strokeRect = function (x, y, w, h) {
      this.elements.push('<rect x="' + this._r(x) + '" y="' + this._r(y) + '" width="' + this._r(w) +
        '" height="' + this._r(h) + '" fill="none" stroke="' + this._esc(this.strokeStyle) +
        '" stroke-width="' + this._r(this.lineWidth) + '"/>');
    };
    SVGRenderContext.prototype._r = function (n) { return Math.round(n * 100) / 100; };
    SVGRenderContext.prototype._esc = function (s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); };
    SVGRenderContext.prototype.beginPath = function () { this._path = []; };
    SVGRenderContext.prototype.moveTo = function (x, y) { this._path.push('M' + this._r(x) + ' ' + this._r(y)); };
    SVGRenderContext.prototype.lineTo = function (x, y) { this._path.push('L' + this._r(x) + ' ' + this._r(y)); };
    SVGRenderContext.prototype.closePath = function () { this._path.push('Z'); };
    SVGRenderContext.prototype.stroke = function () {
      if (!this._path.length) return;
      this.elements.push('<path d="' + this._path.join(' ') + '" fill="none" stroke="' + this._esc(this.strokeStyle) + '" stroke-width="' + this._r(this.lineWidth) + '" stroke-linecap="round" stroke-linejoin="round"/>');
    };
    SVGRenderContext.prototype.fill = function () {
      if (!this._path.length) return;
      this.elements.push('<path d="' + this._path.join(' ') + '" fill="' + this._esc(this.fillStyle) + '" stroke="none"/>');
    };
    SVGRenderContext.prototype.fillRect = function (x, y, w, h) {
      this.elements.push('<rect x="' + this._r(x) + '" y="' + this._r(y) + '" width="' + this._r(w) + '" height="' + this._r(h) + '" fill="' + this._esc(this.fillStyle) + '"/>');
    };
    SVGRenderContext.prototype.measureText = function (text) {
      this._measureCtx.font = this.font;
      return this._measureCtx.measureText(text);
    };
    SVGRenderContext.prototype.fillText = function (text, x, y) {
      var anchor = this.textAlign === 'center' ? 'middle' : (this.textAlign === 'right' ? 'end' : 'start');
      var dy = this.textBaseline === 'middle' ? '0.35em' : (this.textBaseline === 'top' ? '0.8em' : '0');
      var m = /^\s*(\d+)\s+([\d.]+)px\s+(.+)$/.exec(this.font);
      var weight = m ? m[1] : '400', size = m ? m[2] : '12', family = m ? m[3] : this.font;
      this.elements.push('<text x="' + this._r(x) + '" y="' + this._r(y) + '" dy="' + dy + '" text-anchor="' + anchor + '" font-family="' + this._esc(family) + '" font-size="' + size + '" font-weight="' + weight + '" fill="' + this._esc(this.fillStyle) + '">' + this._esc(text) + '</text>');
    };

    // Exports always render black-on-white regardless of the app's current
    // light/dark theme - reusing the live --text color would go invisible
    // (light text on a forced-white export background) whenever someone
    // exports while in dark mode.
    var EXPORT_TEXT = '#1a1a1a', EXPORT_BG = '#ffffff';

    function exportRaster(format) {
      var bbox = structureBBox();
      if (!bbox) return;
      var scale = 3; // export at higher resolution than the on-screen canvas
      var off = document.createElement('canvas');
      off.width = Math.round(bbox.width * scale);
      off.height = Math.round(bbox.height * scale);
      var offCtx = off.getContext('2d');
      offCtx.scale(scale, scale);
      offCtx.translate(-bbox.minX, -bbox.minY);
      offCtx.fillStyle = EXPORT_BG;
      offCtx.fillRect(bbox.minX, bbox.minY, bbox.width, bbox.height);
      var savedCtx = ctx;
      ctx = offCtx;
      drawStructure(EXPORT_TEXT, EXPORT_BG);
      ctx = savedCtx;
      off.toBlob(function (blob) {
        if (blob) downloadBlob(blob, 'structure.' + (format === 'jpeg' ? 'jpg' : 'png'));
      }, 'image/' + format, 0.95);
    }

    function exportSVG() {
      var bbox = structureBBox();
      if (!bbox) { smilesNote('Draw something first.'); return; }
      var shim = new SVGRenderContext();
      var savedCtx = ctx;
      ctx = shim;
      // This shim has now silently swallowed an export twice - once for a
      // missing save/restore, once for quadraticCurveTo - because drawStructure
      // grew a call it did not implement and the throw went nowhere. Catch it,
      // name the method, and say so. A loud failure is the point; the next
      // missing method should be a one-line fix, not an afternoon.
      try {
        drawStructure(EXPORT_TEXT, EXPORT_BG);
      } catch (err) {
        ctx = savedCtx;
        var m = /(\w+) is not a function/.exec(String(err && err.message));
        smilesNote('SVG export failed' + (m ? ': the vector exporter has no "' + m[1] + '". ' : '. ') +
          'PNG and JPEG still work — please report this.');
        return;
      }
      ctx = savedCtx;
      var bgRect = '<rect x="' + shim._r(bbox.minX) + '" y="' + shim._r(bbox.minY) + '" width="' + shim._r(bbox.width) + '" height="' + shim._r(bbox.height) + '" fill="' + EXPORT_BG + '"/>';
      var svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="' + shim._r(bbox.minX) + ' ' + shim._r(bbox.minY) + ' ' + shim._r(bbox.width) + ' ' + shim._r(bbox.height) +
        '" width="' + Math.round(bbox.width) + '" height="' + Math.round(bbox.height) + '">' + bgRect + shim.elements.join('') + '</svg>';
      downloadBlob(new Blob([svg], { type: 'image/svg+xml' }), 'structure.svg');
    }

    // ---------- Chain tool: drag to lay down a whole zigzag segment at once ----------
    function buildChain(anchorAtom, startPos, endPos) {
      var origin = anchorAtom ? { x: anchorAtom.x, y: anchorAtom.y } : startPos;
      var dx = endPos.x - origin.x, dy = endPos.y - origin.y;
      var dist = Math.hypot(dx, dy);
      var n = Math.max(1, Math.round(dist / BOND_LEN));
      var baseAngle = Math.round(Math.atan2(dy, dx) / SNAP_STEP) * SNAP_STEP;
      snapshot();
      var prevAtom = anchorAtom || addAtom(currentEl, origin.x, origin.y);
      for (var i = 0; i < n; i++) {
        var stepAngle = baseAngle + (i % 2 === 0 ? -SNAP_STEP : SNAP_STEP);
        var nx = prevAtom.x + BOND_LEN * Math.cos(stepAngle), ny = prevAtom.y + BOND_LEN * Math.sin(stepAngle);
        var newAtom = addAtom(currentEl, nx, ny);
        addChainBond(prevAtom.id, newAtom.id);
        prevAtom = newAtom;
      }
      selectedAtom = prevAtom;
    }

    // ---------- Pointer handling ----------
    function handleDown(pos) {
      dragStart = pos; moved = false;

      if (mode === 'bracket') {
        draggingBracketHandle = 'new';
        draggingBracketPreview = { x1: pos.x, y1: pos.y, x2: pos.x, y2: pos.y };
        return;
      }
      if (mode === 'select') {
        var sa = findAtomAt(pos.x, pos.y);
        if (sa) {
          if (selectedGroup.indexOf(sa) === -1) selectedGroup = [sa];
          snapshot();
          groupDragOrig = selectedGroup.map(function (at) { return { id: at.id, x: at.x, y: at.y }; });
          groupDragging = true;
          draw();
          return;
        }
        marqueeing = true;
        marqueeRect = { x1: pos.x, y1: pos.y, x2: pos.x, y2: pos.y };
        return;
      }
      if (mode === 'rotate') {
        if (!selectedGroup.length) return;
        rotateCentroid = groupCentroid(selectedGroup);
        rotateStartAngle = Math.atan2(pos.y - rotateCentroid.y, pos.x - rotateCentroid.x);
        rotateOrig = selectedGroup.map(function (at) { return { id: at.id, x: at.x, y: at.y }; });
        snapshot();
        rotating = true;
        return;
      }
      if (mode === 'text') {
        var hitLb = findLabelAt(pos.x, pos.y);
        if (hitLb) {
          selectedLabel = hitLb; selectedArrow = null;
          draggingLabel = hitLb; labelDragFrom = pos;
          syncAnnotationPanel(); draw();
          return;
        }
        snapshot();
        selectedLabel = { x: pos.x, y: pos.y, text: pendingLabelText || 'text' };
        pendingLabelText = null;
        selectedArrow = null;
        labels.push(selectedLabel);
        syncAnnotationPanel();
        setStatus('Text placed. Edit it in the box under the canvas, or drag it. Text and arrows are annotation only and never affect a search.');
        draw();
        var tin = document.getElementById('mol-label-text');
        if (tin) { tin.focus(); tin.select(); }
        return;
      }
      if (mode === 'arrow') {
        // An endpoint grab resizes; anywhere else on the shaft moves the whole
        // arrow. Without this an arrow's length and angle were fixed the moment
        // it was drawn, which nothing else in the editor is.
        if (selectedArrow) {
          if (isCurly(selectedArrow)) {
            var ctrl = curlyControl(selectedArrow);
            if (Math.hypot(pos.x - ctrl.x, pos.y - ctrl.y) <= ENDPOINT_GRAB) { snapshot(); draggingBow = true; return; }
          }
          if (Math.hypot(pos.x - selectedArrow.x1, pos.y - selectedArrow.y1) <= ENDPOINT_GRAB) {
            snapshot(); draggingEnd = 1; return;
          }
          if (Math.hypot(pos.x - selectedArrow.x2, pos.y - selectedArrow.y2) <= ENDPOINT_GRAB) {
            snapshot(); draggingEnd = 2; return;
          }
        }
        var hitAr = findArrowAt(pos.x, pos.y);
        if (hitAr) {
          selectedArrow = hitAr; selectedLabel = null;
          draggingArrow = hitAr; arrowDragFrom = pos;
          syncAnnotationPanel(); draw();
          return;
        }
        arrowPreview = { x1: pos.x, y1: pos.y, x2: pos.x, y2: pos.y };
        return;
      }
      if (mode === 'chain') {
        chainAnchor = findAtomAt(pos.x, pos.y) || null;
        return;
      }
      if (mode === 'draw' || mode === 'draw-wedge' || mode === 'draw-hash') {
        bondDragAnchor = findAtomAt(pos.x, pos.y) || null;
        return;
      }
      if (mode === 'ring') return; // click-only; handleClick does the placement
      var a = findAtomAt(pos.x, pos.y);
      if (a) draggingAtom = a;
    }
    function handleMove(pos) {
      if (dragStart && Math.hypot(pos.x - dragStart.x, pos.y - dragStart.y) > 4) moved = true;

      if (mode === 'text' && draggingLabel && labelDragFrom) {
        draggingLabel.x += pos.x - labelDragFrom.x;
        draggingLabel.y += pos.y - labelDragFrom.y;
        labelDragFrom = pos;
        draw();
        return;
      }
      if (mode === 'arrow') {
        if (draggingBow && selectedArrow) {
          var bdx = selectedArrow.x2 - selectedArrow.x1, bdy = selectedArrow.y2 - selectedArrow.y1;
          var blen = Math.hypot(bdx, bdy) || 1;
          var bpx = -bdy / blen, bpy = bdx / blen;
          var bmx = (selectedArrow.x1 + selectedArrow.x2) / 2, bmy = (selectedArrow.y1 + selectedArrow.y2) / 2;
          selectedArrow.bow = ((pos.x - bmx) * bpx + (pos.y - bmy) * bpy) / blen;
          draw();
          return;
        }
        if (draggingEnd && selectedArrow) {
          // near-horizontal still snaps flat, same as when drawing
          var other = draggingEnd === 1 ? { x: selectedArrow.x2, y: selectedArrow.y2 } : { x: selectedArrow.x1, y: selectedArrow.y1 };
          var ny = Math.abs(pos.y - other.y) < 12 ? other.y : pos.y;
          if (draggingEnd === 1) { selectedArrow.x1 = pos.x; selectedArrow.y1 = ny; }
          else { selectedArrow.x2 = pos.x; selectedArrow.y2 = ny; }
          draw();
          return;
        }
        if (draggingArrow && arrowDragFrom) {
          var ddx = pos.x - arrowDragFrom.x, ddy = pos.y - arrowDragFrom.y;
          draggingArrow.x1 += ddx; draggingArrow.x2 += ddx;
          draggingArrow.y1 += ddy; draggingArrow.y2 += ddy;
          if (draggingArrow.y1 === draggingArrow.y2) {
            var sy2 = snapToStructureY(draggingArrow.y1);
            draggingArrow.y1 = sy2; draggingArrow.y2 = sy2;
          }
          arrowDragFrom = pos;
          draw();
          return;
        }
        if (arrowPreview) {
          arrowPreview.x2 = pos.x; arrowPreview.y2 = pos.y;
          draw();
          return;
        }
      }

      var nowHover = findAtomAt(pos.x, pos.y);
      if (nowHover !== hoverAtom) { hoverAtom = nowHover; draw(); }

      if (mode === 'ring') {
        ringHoverPos = pos;
        var hk = nowHover ? ('a' + nowHover.id) : null;
        if (!hk) { var hoverB = findBondAt(pos.x, pos.y); hk = hoverB ? ('b' + hoverB.id) : 'empty'; }
        if (hk !== ringHoverKey) { ringHoverKey = hk; ringRotationSteps = 0; }
        draw();
        return;
      }

      if (mode === 'bracket' && draggingBracketHandle === 'new') {
        draggingBracketPreview.x2 = pos.x; draggingBracketPreview.y2 = pos.y;
        draw();
        return;
      }
      if (mode === 'select' && groupDragging) {
        var dx = pos.x - dragStart.x, dy = pos.y - dragStart.y;
        groupDragOrig.forEach(function (o) {
          var at = atomById(o.id);
          if (at) { at.x = o.x + dx; at.y = o.y + dy; }
        });
        draw();
        return;
      }
      if (mode === 'select' && marqueeing) {
        marqueeRect.x2 = pos.x; marqueeRect.y2 = pos.y;
        draw();
        return;
      }
      if (mode === 'rotate' && rotating) {
        var cur = Math.atan2(pos.y - rotateCentroid.y, pos.x - rotateCentroid.x);
        var delta = Math.round((cur - rotateStartAngle) / (Math.PI / 12)) * (Math.PI / 12);
        rotateOrig.forEach(function (o) {
          var at = atomById(o.id);
          if (!at) return;
          var rx = o.x - rotateCentroid.x, ry = o.y - rotateCentroid.y;
          at.x = rotateCentroid.x + rx * Math.cos(delta) - ry * Math.sin(delta);
          at.y = rotateCentroid.y + rx * Math.sin(delta) + ry * Math.cos(delta);
        });
        draw();
        return;
      }
      if (mode === 'chain') {
        chainPreviewPos = pos;
        draw();
        return;
      }
      if ((mode === 'draw' || mode === 'draw-wedge' || mode === 'draw-hash') && bondDragAnchor) {
        bondPreviewPos = pos;
        draw();
        return;
      }
      if (draggingAtom && moved) {
        draggingAtom.x = pos.x; draggingAtom.y = pos.y;
        draw();
      }
    }
    function handleUp(pos) {
      if (mode === 'text') {
        draggingLabel = null; labelDragFrom = null; dragStart = null; moved = false;
        return;
      }
      if (mode === 'arrow') {
        if (draggingBow) { draggingBow = null; dragStart = null; moved = false; return; }
        if (draggingEnd) { draggingEnd = null; dragStart = null; moved = false; return; }
        if (draggingArrow) { draggingArrow = null; arrowDragFrom = null; dragStart = null; moved = false; return; }
        if (arrowPreview) {
          var len = Math.hypot(pos.x - arrowPreview.x1, pos.y - arrowPreview.y1);
          var pending = arrowPreview;
          arrowPreview = null;
          if (len < 15) {
            // Too short to be a deliberate drag: lay down a default horizontal
            // arrow at the click, which is what a scheme wants nine times in ten.
            snapshot();
            var cy0 = snapToStructureY(pending.y1);
            selectedArrow = { x1: pending.x1 - 45, y1: cy0, x2: pending.x1 + 45, y2: cy0, above: '', below: '', kind: pendingArrowKind };
            arrows.push(selectedArrow);
          } else {
            snapshot();
            // Nearly-horizontal drags snap flat; schemes read left to right and
            // a two-degree tilt looks like a mistake.
            var flat = pendingArrowKind.indexOf('curly') !== 0 && Math.abs(pos.y - pending.y1) < 12;
            var y1s = flat ? snapToStructureY(pending.y1) : pending.y1;
            var y2s = flat ? y1s : pos.y;
            selectedArrow = { x1: pending.x1, y1: y1s, x2: pos.x, y2: y2s, above: '', below: '', kind: pendingArrowKind };
            arrows.push(selectedArrow);
          }
          selectedLabel = null;
          syncAnnotationPanel();
          setStatus('Arrow added. Type above/below it in the two boxes under the canvas — reagents above, conditions below. Arrows are annotation only and never affect a search.');
          draw();
          dragStart = null; moved = false;
          return;
        }
      }
      if (mode === 'bracket' && draggingBracketHandle === 'new') {
        if (moved) {
          snapshot();
          // Each drawn box adds a repeat-unit bracket, snapped tight onto the
          // backbone bonds. One = a homopolymer unit; two or more = a copolymer
          // (one block each). Undo removes the last.
          brackets.push(makeDrawnBracket({ x1: draggingBracketPreview.x1, y1: draggingBracketPreview.y1, x2: pos.x, y2: pos.y }));
          labelDrawnBrackets();
          var statusEl = document.getElementById('mol-status');
          if (statusEl) {
            var sides = brackets.filter(function (r) { return r.role === 'sidechain'; }).length;
            statusEl.textContent = sides
              ? 'Side chain bracketed (n) off the main chain (m) — a bottlebrush. Press Search this structure.'
              : brackets.length >= 2
                ? brackets.length + ' repeat units bracketed. Search identifies each block and reports the copolymer (undo removes the last bracket).'
                : 'Repeat unit bracketed. Add another bracket for a copolymer, or press Search this structure.';
          }
        }
        draggingBracketHandle = null; draggingBracketPreview = null;
        dragStart = null; moved = false;
        draw();
        return;
      }
      if (mode === 'select' && groupDragging) {
        groupDragging = false; groupDragOrig = null;
        dragStart = null; moved = false;
        draw();
        return;
      }
      if (mode === 'select' && marqueeing) {
        marqueeing = false;
        if (moved) {
          var x1 = Math.min(marqueeRect.x1, marqueeRect.x2), x2 = Math.max(marqueeRect.x1, marqueeRect.x2);
          var y1 = Math.min(marqueeRect.y1, marqueeRect.y2), y2 = Math.max(marqueeRect.y1, marqueeRect.y2);
          selectedGroup = atoms.filter(function (a) { return a.x >= x1 && a.x <= x2 && a.y >= y1 && a.y <= y2; });
        } else {
          selectedGroup = [];
        }
        marqueeRect = null;
        dragStart = null; moved = false;
        draw();
        return;
      }
      if (mode === 'rotate' && rotating) {
        rotating = false; rotateOrig = null;
        dragStart = null; moved = false;
        draw();
        return;
      }
      if (mode === 'chain') {
        if (moved) {
          buildChain(chainAnchor, dragStart, pos);
        } else {
          handleClick(pos);
        }
        chainAnchor = null; chainPreviewPos = null;
        dragStart = null; moved = false;
        draw();
        return;
      }
      // Bond / Wedge / Hash: dragging from any atom adds a bond off it - to a
      // brand new, angle-snapped atom if you release over empty space, or to
      // whatever existing atom you release over (e.g. to close a ring).
      // Shift always means "just relabel," even if the click picked up a
      // tiny bit of drag distance, so it never sneaks in an extra bond.
      if ((mode === 'draw' || mode === 'draw-wedge' || mode === 'draw-hash') && bondDragAnchor) {
        if (shiftHeld) {
          snapshot();
          bondDragAnchor.el = currentEl;
          bondDragAnchor = null; bondPreviewPos = null;
          dragStart = null; moved = false;
          draw();
          return;
        }
        if (moved) {
          snapshot();
          var target = findAtomAt(pos.x, pos.y);
          if (target && target !== bondDragAnchor) {
            addChainBond(bondDragAnchor.id, target.id);
            selectedAtom = target;
          } else if (!target) {
            var placePos = snapFromAnchor(bondDragAnchor, pos);
            var newAtom = addAtom(currentEl, placePos.x, placePos.y);
            addChainBond(bondDragAnchor.id, newAtom.id);
            selectedAtom = newAtom;
          }
          bondDragAnchor = null; bondPreviewPos = null;
          dragStart = null; moved = false;
          draw();
          return;
        }
        bondDragAnchor = null; bondPreviewPos = null;
      }
      if (draggingAtom) {
        var wasMoved = moved;
        draggingAtom = null;
        dragStart = null; moved = false;
        if (wasMoved) { draw(); return; }
      }
      handleClick(pos);
      dragStart = null; moved = false;
    }

    function setStatus(msg) {
      var el = document.getElementById('mol-status');
      if (el) el.textContent = msg;
    }

    function bondInRing(bond) { return inSameRing(atoms, bonds, bond); }

    function handleClick(pos) {
      var a = findAtomAt(pos.x, pos.y);
      var b = !a ? findBondAt(pos.x, pos.y) : null;

      // Erase has to reach arrows as well, or a stray one can only be removed
      // by clearing the whole canvas. Atoms and bonds win the hit test, since
      // an arrow drawn across a structure would otherwise shield it.
      if (mode === 'erase' && !a && !b) {
        var deadLabel = findLabelAt(pos.x, pos.y);
        if (deadLabel) {
          snapshot();
          labels = labels.filter(function (x) { return x !== deadLabel; });
          if (selectedLabel === deadLabel) selectedLabel = null;
          syncAnnotationPanel();
          draw();
          return;
        }
        var deadArrow = findArrowAt(pos.x, pos.y);
        if (deadArrow) {
          snapshot();
          arrows = arrows.filter(function (x) { return x !== deadArrow; });
          if (selectedArrow === deadArrow) selectedArrow = null;
          syncAnnotationPanel();
          draw();
          return;
        }
      }

      if (b) {
        if (mode === 'erase') { snapshot(); bonds = bonds.filter(function (x) { return x.id !== b.id; }); draw(); return; }
        if (mode === 'draw-wedge' || mode === 'draw-hash') {
          snapshot(); b.order = 1; b.stereo = (mode === 'draw-wedge') ? 'wedge' : 'hash'; draw(); return;
        }
        if (mode === 'geom') {
          // Only a double bond has geometry to set, and only one outside a
          // ring - a ring double bond's geometry is decided by the ring, so
          // offering a choice there would be offering a lie.
          if (b.order !== 2) { setStatus('Cis/trans applies to a double bond. Click the bond again with the bond tool to make it double first.'); return; }
          if (bondInRing(b)) { setStatus('That double bond is in a ring, where the ring itself fixes its geometry. Cis/trans is for double bonds in the chain.'); return; }
          var cur = geomFromPositions(b);
          if (!cur) { setStatus('That double bond has no cis or trans: one end carries nothing to be on a side of, or two of the same thing.'); return; }
          var want = b.geom === 'cis' ? 'trans' : (b.geom === 'trans' ? null : 'cis');
          snapshot();
          // The label is not allowed to disagree with the picture. Setting the
          // geometry MOVES the far half of the molecule to match, so the
          // drawing, the hash and any SMILES copied out all say the same thing.
          if (want && cur !== want) flipAcrossBond(b);
          b.geom = want;
          setStatus(want === 'cis' ? 'Double bond set to cis: the chain continues on the same side.'
                  : want === 'trans' ? 'Double bond set to trans: the chain continues on opposite sides.'
                  : 'Geometry cleared: a search will now match both isomers, whichever way the bond is drawn.');
          draw(); return;
        }
        if (mode === 'draw' || mode === 'chain') {
          snapshot(); b.stereo = null; b.order = b.order >= 3 ? 1 : b.order + 1;
          if (b.order !== 2) b.geom = null;
          draw(); return;
        }
        if (mode === 'ring') {
          if (!pendingRing) return;
          fuseRingOnBond(b, pendingRing.n, pendingRing.aromatic);
          return;
        }
        return;
      }

      if (mode === 'erase') {
        if (a) { snapshot(); removeAtom(a.id); if (selectedAtom === a) selectedAtom = null; draw(); }
        return;
      }
      if (mode === 'relabel') {
        if (a) { snapshot(); a.el = currentEl; draw(); }
        return;
      }
      if (mode === 'charge') {
        if (a) { snapshot(); a.charge = (a.charge || 0) + chargeDelta; draw(); }
        return;
      }
      if (mode === 'select') {
        selectedGroup = a ? [a] : [];
        draw();
        return;
      }
      if (mode === 'ring') {
        if (!pendingRing) return;
        if (a) attachRing(a, pendingRing.n, pendingRing.aromatic);
        else stampRingAt(pos, pendingRing.n, pendingRing.aromatic);
        return;
      }
      // geom acts on a bond and nothing else; without this it would fall
      // through to the chain-building fallback below and drop a stray carbon
      // on the canvas every time someone missed the double bond.
      if (mode === 'rotate' || mode === 'bracket' || mode === 'geom' || mode === 'arrow' || mode === 'text') return;

      // draw, draw-wedge, draw-hash, chain (plain click fallback): a single
      // click on any atom immediately adds a bond off it at a sensible
      // default angle (no need to aim a second click), and arms the new atom
      // so the next click keeps extending. A click only ever grows from the
      // atom actually under the cursor - it never bonds back to the previously
      // armed atom, which silently closed rings the user didn't ask for. To
      // connect two existing atoms (close a ring on purpose), drag from one
      // and release on the other.
      // Press Escape to release the current chain without adding another bond.
      // Shift+click just relabels the atom to the selected element instead,
      // without adding anything.
      if (a) {
        if (shiftHeld) {
          snapshot();
          a.el = currentEl;
          draw();
          return;
        }
        snapshot();
        var extendAngle = defaultExtendAngle(a);
        var extendSnapped = Math.round(extendAngle / SNAP_STEP) * SNAP_STEP;
        var extendPos = { x: a.x + BOND_LEN * Math.cos(extendSnapped), y: a.y + BOND_LEN * Math.sin(extendSnapped) };
        var extendAtom = addAtom(currentEl, extendPos.x, extendPos.y);
        addChainBond(a.id, extendAtom.id);
        selectedAtom = extendAtom;
        draw();
        return;
      }
      snapshot();
      var placePos = selectedAtom ? snapFromAnchor(selectedAtom, pos) : pos;
      var newAtom = addAtom(currentEl, placePos.x, placePos.y);
      if (selectedAtom) addChainBond(selectedAtom.id, newAtom.id);
      selectedAtom = newAtom;
      draw();
    }

    // The scrollbars sit on top of the drawing surface, so they get first
    // refusal on a press - otherwise dragging one would draw a bond across the
    // structure underneath it.
    canvas.addEventListener('mousedown', function (evt) {
      if (evt.button === 0) {
        var p = canvasPixel(evt);
        var bar = scrollbarAt(p.x, p.y);
        if (bar) {
          evt.preventDefault();
          draggingScroll = { axis: bar.axis, from: p, viewX: viewX, viewY: viewY, g: bar.g };
          draw();
          return;
        }
      }
      shiftHeld = evt.shiftKey; handleDown(getPos(evt));
    });
    canvas.addEventListener('mousemove', function (evt) {
      if (draggingScroll) {
        var p = canvasPixel(evt);
        var g = draggingScroll.g, e = g.e;
        // Thumb travel maps to view travel by the ratio of the two ranges.
        if (draggingScroll.axis === 'h') {
          var totalW = e.x2 - e.x1, viewW = e.vx2 - e.vx1;
          var perPx = (totalW - viewW) / Math.max(1, g.trackW - g.hLen);
          viewX = draggingScroll.viewX - (p.x - draggingScroll.from.x) * perPx * viewScale;
        } else {
          var totalH = e.y2 - e.y1, viewH = e.vy2 - e.vy1;
          var perPy = (totalH - viewH) / Math.max(1, g.trackH - g.vLen);
          viewY = draggingScroll.viewY - (p.y - draggingScroll.from.y) * perPy * viewScale;
        }
        draw();
        return;
      }
      handleMove(getPos(evt));
    });
    canvas.addEventListener('mouseup', function (evt) {
      if (draggingScroll) { draggingScroll = null; draw(); return; }
      shiftHeld = evt.shiftKey; handleUp(getPos(evt));
    });
    window.addEventListener('mouseup', function () { if (draggingScroll) { draggingScroll = null; draw(); } });
    canvas.addEventListener('mouseleave', function () { if (hoverAtom) { hoverAtom = null; draw(); } });
    canvas.addEventListener('wheel', function (evt) {
      // The ring tool keeps the plain wheel, because it rotates the pending
      // ring and has a live preview attached to it - a control you can watch
      // responding is not one to quietly repurpose. Ctrl/Cmd still zooms there.
      if (mode === 'ring' && pendingRing && !evt.ctrlKey && !evt.metaKey) {
        evt.preventDefault();
        ringRotationSteps += evt.deltaY > 0 ? 1 : -1;
        draw();
        return;
      }
      // Everywhere else the wheel zooms about the cursor. This is how you make
      // room to draw: atom positions are WORLD coordinates and never move when
      // the view does, so zooming out enlarges the sheet you are drawing on
      // rather than just shrinking the picture on a fixed one. Zoom was already
      // here and reachable only through Ctrl+wheel and two small buttons, which
      // is why the canvas felt like a fixed-size box.
      evt.preventDefault();
      var p = canvasPixel(evt);
      zoomAbout(p.x, p.y, evt.deltaY > 0 ? 1 / 1.12 : 1.12);
    }, { passive: false });

    // Panning is on the middle button and on space-drag, so it works in every
    // tool without stealing the left button from drawing.
    var panning = false, panFrom = null, spaceHeld = false;
    // Drawing is a strong signal that a structure search is coming, so start
    // warming the engine now rather than when the button is pressed.
    canvas.addEventListener('pointerdown', prefetchRDKit, { once: true });
    canvas.addEventListener('mousedown', function (evt) {
      if (evt.button === 1 || (evt.button === 0 && spaceHeld)) {
        evt.preventDefault();
        panning = true;
        panFrom = canvasPixel(evt);
      }
    });
    window.addEventListener('mousemove', function (evt) {
      if (!panning) return;
      var p = canvasPixel(evt);
      viewX += p.x - panFrom.x;
      viewY += p.y - panFrom.y;
      panFrom = p;
      draw();
    });
    window.addEventListener('mouseup', function () { panning = false; });
    window.addEventListener('keydown', function (evt) {
      if (evt.code === 'Space') {
        var t = document.activeElement;
        if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA')) return;
        spaceHeld = true;
      }
    });
    window.addEventListener('keyup', function (evt) { if (evt.code === 'Space') spaceHeld = false; });

    // The arrow keys did nothing at all. In a drawing tool they have two
    // obvious jobs and there was no reason to leave either unbound: nudge what
    // is selected, or pan the view when nothing is. Shift takes a bigger step.
    //
    // Panning is the answer to a drawing that has grown past the window, and
    // until now it needed the middle mouse button or a held space bar - both
    // discoverable only by reading the tips.
    var ARROW_DELTA = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
    window.addEventListener('keydown', function (evt) {
      var d = ARROW_DELTA[evt.key];
      if (!d) return;
      var t = document.activeElement;
      if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable)) return;
      if (!editorInView()) return;
      evt.preventDefault();
      var step = evt.shiftKey ? BOND_LEN : Math.max(2, Math.round(BOND_LEN / 8));
      if (selectedGroup.length || selectedArrow || selectedLabel) {
        snapshot();
        if (selectedGroup.length) {
          selectedGroup.forEach(function (a) { a.x += d[0] * step; a.y += d[1] * step; });
        }
        if (selectedArrow) {
          selectedArrow.x1 += d[0] * step; selectedArrow.x2 += d[0] * step;
          selectedArrow.y1 += d[1] * step; selectedArrow.y2 += d[1] * step;
        }
        if (selectedLabel) { selectedLabel.x += d[0] * step; selectedLabel.y += d[1] * step; }
        updateMassReadout();
      } else {
        // No selection: move the view instead, in screen pixels.
        viewX -= d[0] * step * 3;
        viewY -= d[1] * step * 3;
      }
      draw();
    });
    // Only steal the arrow keys when the editor is actually on screen -
    // otherwise they would stop scrolling the page from everywhere else on it.
    function editorInView() {
      var r = canvas.getBoundingClientRect();
      return r.bottom > 0 && r.top < (window.innerHeight || document.documentElement.clientHeight);
    }
    canvas.addEventListener('touchstart', function (evt) { evt.preventDefault(); handleDown(getPos(evt)); }, { passive: false });
    canvas.addEventListener('touchmove', function (evt) { evt.preventDefault(); handleMove(getPos(evt)); }, { passive: false });
    canvas.addEventListener('touchend', function (evt) { evt.preventDefault(); handleUp(getPos(evt)); }, { passive: false });

    // Element hotkeys: pick an atom with the Select tool (or a marquee for
    // several at once) and press a letter key to relabel it - no need to keep
    // the mouse parked on the atom. Hovering an atom still works as a
    // fallback when nothing is selected, in any mode. Unambiguous letters
    // (n/o/f) apply immediately; c/s/b wait briefly for a second letter to
    // disambiguate Cl vs C, Si vs S, and Br, falling back to the
    // single-letter element if nothing follows in time.
    var HOTKEY_SINGLE = { n: 'N', o: 'O', f: 'F' };
    var HOTKEY_COMBO = { cl: 'Cl', si: 'Si', br: 'Br' };
    var HOTKEY_FALLBACK = { c: 'C', s: 'S' };
    function applyHotkeyElement(el) {
      var targets = selectedGroup.length ? selectedGroup : (hoverAtom ? [hoverAtom] : []);
      if (!targets.length) return;
      snapshot();
      targets.forEach(function (t) { t.el = el; });
      draw();
    }

    // Expand condensed group labels into their real atoms and bonds for
    // anything RDKit sees. Original atoms keep their array positions (an NO2
    // vertex becomes its nitrogen, charged +1, with =O and -O(-) appended at
    // the end in the charged Lewis form), so callers that map RDKit output
    // back by index can still address the originals. Editor state is never
    // mutated; the canvas keeps the one-vertex label.
    // Expand every superatom vertex into its atomic subgraph before handing
    // the drawing to RDKit. Backed by window.PolymerSuperatoms (superatoms.js)
    // which owns the dictionary and its aliases. If the module fails to load,
    // fall back to the previous NO2-only behavior rather than silently emit an
    // invalid molblock full of unknown element labels.
    function expandSuperatoms(atomList, bondList) {
      var SA = window.PolymerSuperatoms;
      var atoms2 = atomList.map(function (a) { return { id: a.id, el: a.el, x: a.x || 0, y: a.y || 0, charge: a.charge }; });
      var bonds2 = bondList.map(function (b) { return { a: b.a, b: b.b, order: b.order, stereo: b.stereo }; });
      var extra = 0;
      // Iterate a SNAPSHOT of the original length: the array grows in-place as
      // fragment atoms are appended, and expanding those appended atoms again
      // would recurse into the fragment's own element symbols (which are real
      // elements, but re-checking them is wasted work).
      var origLen = atoms2.length;
      for (var i = 0; i < origLen; i++) {
        var a = atoms2[i];
        var canon = SA ? SA.canonicalize(a.el) : (a.el === 'NO2' ? 'NO2' : null);
        var entry = SA && canon ? SA.SUPERATOMS[canon] : (canon === 'NO2' ? { atoms: [{ el: 'N', charge: 1 }, { el: 'O' }, { el: 'O', charge: -1 }], bonds: [[0, 1, 2], [0, 2, 1]] } : null);
        if (!entry) continue;
        // First fragment atom REPLACES the parent in-place so any bond that
        // already points to a.id keeps working - no bond rewriting needed.
        var anchor = entry.atoms[0];
        a.el = anchor.el;
        a.charge = anchor.charge || 0;
        // Append the remaining fragment atoms with fresh ids, laid out around
        // (a.x, a.y). The coordinates are cosmetic - RDKit does its own layout
        // if needed - but keeping them near the anchor avoids surprises in the
        // debug SVG and in fitParsedCoords.
        var localIds = [a.id];
        var extraCount = entry.atoms.length - 1;
        for (var k = 1; k < entry.atoms.length; k++) {
          var atom = entry.atoms[k];
          var angle = 2 * Math.PI * (k - 1) / Math.max(1, extraCount);
          var newAtom = { id: '_sa' + (extra++), el: atom.el, x: a.x + 24 * Math.cos(angle), y: a.y + 24 * Math.sin(angle) };
          if (atom.charge) newAtom.charge = atom.charge;
          atoms2.push(newAtom);
          localIds.push(newAtom.id);
        }
        for (var j = 0; j < entry.bonds.length; j++) {
          var b = entry.bonds[j];
          bonds2.push({ a: localIds[b[0]], b: localIds[b[1]], order: b[2] });
        }
      }
      return { atoms: atoms2, bonds: bonds2 };
    }
    document.addEventListener('keydown', function (evt) {
      if (evt.key === 'Escape') {
        var overlayEl = document.getElementById('mol-periodic-overlay');
        if (overlayEl && !overlayEl.hidden) { closePeriodicTable(); return; }
        if (selectedAtom) { selectedAtom = null; draw(); }
        if (selectedGroup.length) { selectedGroup = []; draw(); }
        // Annotations were not cleared here, so an arrow stayed selected after
        // Escape - and the shape buttons act on the selection, which meant
        // picking a shape for the NEXT arrow silently rewrote the last one.
        if (selectedArrow || selectedLabel) {
          selectedArrow = null; selectedLabel = null;
          syncAnnotationPanel();
          draw();
        }
        return;
      }
      var focused = document.activeElement;
      var typing = !!(focused && (focused.tagName === 'INPUT' || focused.tagName === 'TEXTAREA'));

      // Ctrl/Cmd shortcuts have to be handled BEFORE the modifier early-return
      // below. That return exists so element hotkeys don't fire on browser
      // shortcuts, but it was also swallowing Ctrl+Z whole - the first key
      // anybody presses after a mistake did nothing at all, on a canvas where
      // the Undo button was the only way back.
      if ((evt.ctrlKey || evt.metaKey) && !evt.altKey) {
        if (typing) return;   // a focused text field keeps its own undo stack
        var ck = evt.key.toLowerCase();
        if (ck === 'z' && !evt.shiftKey) { evt.preventDefault(); undo(); return; }
        if ((ck === 'z' && evt.shiftKey) || ck === 'y') { evt.preventDefault(); redo(); return; }
        if (ck === 'd') { evt.preventDefault(); duplicateSelection(); return; }
        return;
      }
      if (typing) return;

      // Ring sizes on the number keys. The digits were completely unbound:
      // the element hotkeys below only accept single letters, and only while
      // an atom is hovered, so nothing collides. Seven ring buttons is a lot
      // of trips to the toolbar when drawing a page of structures.
      //
      // A plain digit gives the plain ring of that size, so the rule is "N
      // gives an N-membered ring" with nothing to remember. Benzene sits on
      // Shift+6 - the same ring, aromatic - read from evt.code, because a
      // shifted 6 arrives as "^" on a US layout and as something else
      // elsewhere, while the physical key is what the shortcut means.
      if (!evt.ctrlKey && !evt.metaKey && !evt.altKey && editorInView()) {
        var ringDigit = /^Digit([3-8])$/.exec(evt.code || "");
        if (ringDigit) {
          var wantN = ringDigit[1];
          var wantAromatic = evt.shiftKey && wantN === "6";
          // Shift on any other digit is not a shortcut; leave it alone.
          if (!evt.shiftKey || wantAromatic) {
            var ringBtn = null;
            document.querySelectorAll("[data-ring-n]").forEach(function (b) {
              if (b.getAttribute("data-ring-n") !== wantN) return;
              if ((b.getAttribute("data-ring-aromatic") === "true") === wantAromatic) ringBtn = b;
            });
            if (ringBtn) {
              evt.preventDefault();
              // Click the button rather than setting the mode here, so the
              // pending ring, the active-button styling and anything else
              // that handler does all stay in one place.
              ringBtn.click();
              return;
            }
          }
        }
      }

      // Delete/Backspace clears the selection. Without it, removing a group
      // means switching to the erase tool and clicking every atom in turn.
      // Handled here because the element-hotkey path below only accepts
      // single letters and would drop "Delete" on the floor.
      if (evt.key === 'Delete' || evt.key === 'Backspace') {
        // A selected arrow or text label is deletable too. It draws a selection
        // box and the Erase tool could already remove it, so the Delete key
        // ignoring it was just an inconsistency.
        if (selectedArrow || selectedLabel) {
          evt.preventDefault();
          snapshot();
          if (selectedArrow) arrows = arrows.filter(function (x) { return x !== selectedArrow; });
          if (selectedLabel) labels = labels.filter(function (x) { return x !== selectedLabel; });
          selectedArrow = null; selectedLabel = null;
          syncAnnotationPanel();
          draw();
          return;
        }
        var doomed = selectedGroup.length ? selectedGroup.slice() : (hoverAtom ? [hoverAtom] : []);
        if (!doomed.length) return;
        evt.preventDefault();
        snapshot();
        doomed.forEach(function (a) { removeAtom(a.id); });
        selectedGroup = [];
        selectedAtom = null;
        hoverAtom = null;
        draw();
        return;
      }

      if ((!hoverAtom && !selectedGroup.length) || evt.altKey) return;
      var k = evt.key.toLowerCase();
      if (!/^[a-z]$/.test(k)) return;

      // Shift+N turns the selection (or the hovered atom) into a condensed
      // nitro-group vertex: the atom's label becomes NO2, structure and
      // charges implicit. No extra atoms or bonds are drawn.
      if (evt.shiftKey && k === 'n') {
        var nitroTargets = selectedGroup.length ? selectedGroup : (hoverAtom ? [hoverAtom] : []);
        nitroTargets = nitroTargets.filter(function (t) { return t.el !== '*'; });
        if (nitroTargets.length) {
          snapshot();
          nitroTargets.forEach(function (t) { t.el = 'NO2'; t.charge = 0; });
          draw();
        }
        return;
      }

      if (comboKey) {
        var combo = comboKey + k;
        clearTimeout(comboTimer);
        var pendingSingle = comboKey;
        comboKey = null;
        if (HOTKEY_COMBO[combo]) { applyHotkeyElement(HOTKEY_COMBO[combo]); return; }
        if (HOTKEY_FALLBACK[pendingSingle]) applyHotkeyElement(HOTKEY_FALLBACK[pendingSingle]);
      }
      if (HOTKEY_SINGLE[k]) { applyHotkeyElement(HOTKEY_SINGLE[k]); return; }
      if (k === 'c' || k === 's' || k === 'b') {
        comboKey = k;
        comboTimer = setTimeout(function () {
          if (HOTKEY_FALLBACK[comboKey]) applyHotkeyElement(HOTKEY_FALLBACK[comboKey]);
          comboKey = null;
        }, 500);
      }
    });

    // Copy the selected atoms and every bond BETWEEN them, offset by half a
    // bond length so the copy is visibly separate, and leave the copy selected
    // so it can be dragged straight into place. Bonds to atoms outside the
    // selection are deliberately not copied: they would have to attach the
    // copy back to the original, which is a guess about what was meant.
    //
    // Worth having because polymer repeat units are so often near-symmetric -
    // a diacid, a bisphenol, a diol - and both halves were being drawn by hand.
    function duplicateSelection() {
      // Annotations duplicate too - a scheme with three identical "+" signs
      // should not mean drawing three of them by hand.
      if (selectedArrow || selectedLabel) {
        snapshot();
        if (selectedArrow) {
          var ac = JSON.parse(JSON.stringify(selectedArrow));
          ac.x1 += 18; ac.x2 += 18; ac.y1 += 18; ac.y2 += 18;
          arrows.push(ac);
          selectedArrow = ac;
        } else {
          var lc = JSON.parse(JSON.stringify(selectedLabel));
          lc.x += 18; lc.y += 18;
          labels.push(lc);
          selectedLabel = lc;
        }
        syncAnnotationPanel();
        setStatus('Copied — drag it into place, or Ctrl+D again.');
        draw();
        return;
      }
      if (!selectedGroup.length) {
        setStatus('Select something first: the Select tool for atoms, or click an arrow or label with its own tool.');
        return;
      }
      snapshot();
      var idMap = {};
      var copies = selectedGroup.map(function (a) {
        var made = addAtom(a.el, a.x + BOND_LEN * 0.6, a.y + BOND_LEN * 0.6);
        made.charge = a.charge;
        idMap[a.id] = made.id;
        return made;
      });
      bonds.slice().forEach(function (b) {
        if (idMap[b.a] === undefined || idMap[b.b] === undefined) return;
        addBond(idMap[b.a], idMap[b.b], b.order);
        var nb = bonds[bonds.length - 1];
        if (nb && b.geom) nb.geom = b.geom;
        if (nb && b.stereo) nb.stereo = b.stereo;
      });
      selectedGroup = copies;
      selectedAtom = null;
      setStatus('Copied ' + copies.length + (copies.length === 1 ? ' atom' : ' atoms') + ' — drag to position, or Ctrl+D again.');
      draw();
    }

    // The chosen tool and element were shown by colour alone; mirror the
    // "active" class into aria-pressed so a screen reader can say which is on.
    function syncPressed(sel) {
      document.querySelectorAll(sel).forEach(function (x) { x.setAttribute('aria-pressed', String(x.classList.contains('active'))); });
    }
    function selectElement(el, fromFixedBtn) {
      currentEl = el;
      document.querySelectorAll('.mol-el-btn').forEach(function (x) { x.classList.remove('active'); });
      if (fromFixedBtn) fromFixedBtn.classList.add('active');
      syncPressed('.mol-el-btn');
      var customInput = document.getElementById('mol-custom-el');
      if (customInput && !fromFixedBtn) customInput.value = el;
      else if (customInput) customInput.value = '';
    }
    document.querySelectorAll('.mol-el-btn').forEach(function (btn) {
      btn.addEventListener('click', function () { selectElement(btn.getAttribute('data-el'), btn); });
    });
    var customElInput = document.getElementById('mol-custom-el');
    if (customElInput) {
      customElInput.addEventListener('change', function () {
        var v = customElInput.value.trim();
        if (!v) return;
        selectElement(v.charAt(0).toUpperCase() + v.slice(1).toLowerCase(), null);
      });
    }

    // ---------- Periodic table popout ----------
    // period/group position for every element, laid out the way a chemist
    // expects to see it; lanthanides and actinides drop into their own two
    // rows below the main table instead of stretching row 6/7 to 32 columns.
    var PERIODIC_MAIN = [
      ['H', 1, 1], ['He', 1, 18],
      ['Li', 2, 1], ['Be', 2, 2], ['B', 2, 13], ['C', 2, 14], ['N', 2, 15], ['O', 2, 16], ['F', 2, 17], ['Ne', 2, 18],
      ['Na', 3, 1], ['Mg', 3, 2], ['Al', 3, 13], ['Si', 3, 14], ['P', 3, 15], ['S', 3, 16], ['Cl', 3, 17], ['Ar', 3, 18],
      ['K', 4, 1], ['Ca', 4, 2], ['Sc', 4, 3], ['Ti', 4, 4], ['V', 4, 5], ['Cr', 4, 6], ['Mn', 4, 7], ['Fe', 4, 8], ['Co', 4, 9], ['Ni', 4, 10], ['Cu', 4, 11], ['Zn', 4, 12], ['Ga', 4, 13], ['Ge', 4, 14], ['As', 4, 15], ['Se', 4, 16], ['Br', 4, 17], ['Kr', 4, 18],
      ['Rb', 5, 1], ['Sr', 5, 2], ['Y', 5, 3], ['Zr', 5, 4], ['Nb', 5, 5], ['Mo', 5, 6], ['Tc', 5, 7], ['Ru', 5, 8], ['Rh', 5, 9], ['Pd', 5, 10], ['Ag', 5, 11], ['Cd', 5, 12], ['In', 5, 13], ['Sn', 5, 14], ['Sb', 5, 15], ['Te', 5, 16], ['I', 5, 17], ['Xe', 5, 18],
      ['Cs', 6, 1], ['Ba', 6, 2], ['La', 6, 3], ['Hf', 6, 4], ['Ta', 6, 5], ['W', 6, 6], ['Re', 6, 7], ['Os', 6, 8], ['Ir', 6, 9], ['Pt', 6, 10], ['Au', 6, 11], ['Hg', 6, 12], ['Tl', 6, 13], ['Pb', 6, 14], ['Bi', 6, 15], ['Po', 6, 16], ['At', 6, 17], ['Rn', 6, 18],
      ['Fr', 7, 1], ['Ra', 7, 2], ['Ac', 7, 3], ['Rf', 7, 4], ['Db', 7, 5], ['Sg', 7, 6], ['Bh', 7, 7], ['Hs', 7, 8], ['Mt', 7, 9], ['Ds', 7, 10], ['Rg', 7, 11], ['Cn', 7, 12], ['Nh', 7, 13], ['Fl', 7, 14], ['Mc', 7, 15], ['Lv', 7, 16], ['Ts', 7, 17], ['Og', 7, 18]
    ];
    var LANTHANIDES = ['Ce', 'Pr', 'Nd', 'Pm', 'Sm', 'Eu', 'Gd', 'Tb', 'Dy', 'Ho', 'Er', 'Tm', 'Yb', 'Lu'];
    var ACTINIDES = ['Th', 'Pa', 'U', 'Np', 'Pu', 'Am', 'Cm', 'Bk', 'Cf', 'Es', 'Fm', 'Md', 'No', 'Lr'];

    function buildPeriodicTable() {
      var grid = document.getElementById('mol-periodic-grid');
      if (!grid || grid.childElementCount) return;
      function addCell(sym, row, col) {
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'mol-periodic-el';
        btn.textContent = sym;
        btn.style.gridRow = row;
        btn.style.gridColumn = col;
        btn.addEventListener('click', function () {
          selectElement(sym, null);
          closePeriodicTable();
        });
        grid.appendChild(btn);
      }
      PERIODIC_MAIN.forEach(function (e) { addCell(e[0], e[1], e[2]); });
      LANTHANIDES.forEach(function (sym, i) { addCell(sym, 9, i + 4); });
      ACTINIDES.forEach(function (sym, i) { addCell(sym, 10, i + 4); });
    }
    function openPeriodicTable() {
      buildPeriodicTable();
      var overlay = document.getElementById('mol-periodic-overlay');
      if (overlay) overlay.hidden = false;
      document.getElementById('mol-periodic-close').focus();
    }
    function closePeriodicTable() {
      var overlay = document.getElementById('mol-periodic-overlay');
      if (overlay) overlay.hidden = true;
      document.getElementById('mol-periodic-open').focus({ preventScroll: true });
    }
    var periodicOpenBtn = document.getElementById('mol-periodic-open');
    if (periodicOpenBtn) periodicOpenBtn.addEventListener('click', openPeriodicTable);
    var periodicCloseBtn = document.getElementById('mol-periodic-close');
    if (periodicCloseBtn) periodicCloseBtn.addEventListener('click', closePeriodicTable);
    var periodicOverlay = document.getElementById('mol-periodic-overlay');
    if (periodicOverlay) {
      periodicOverlay.addEventListener('click', function (evt) {
        if (evt.target === periodicOverlay) closePeriodicTable();
      });
    }

    var exportOpenBtn = document.getElementById('mol-export-open');
    var exportMenu = document.getElementById('mol-export-menu');
    if (exportOpenBtn && exportMenu) {
      exportOpenBtn.addEventListener('click', function (evt) {
        evt.stopPropagation();
        exportMenu.hidden = !exportMenu.hidden;
      });
      exportMenu.querySelectorAll('button[data-export]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          var kind = btn.getAttribute('data-export');
          if (kind === 'clipboard') {
            var off = renderToOffscreen(3);
            if (!off) smilesNote('Draw something first.');
            else copyCanvasToClipboard(off, function (err) {
              smilesNote(err || 'Copied to the clipboard — paste it straight into a slide or a document.');
            });
          }
          else if (kind === 'svg') exportSVG();
          else exportRaster(kind);
          exportMenu.hidden = true;
        });
      });
      document.addEventListener('click', function (evt) {
        if (!exportMenu.hidden && !exportMenu.contains(evt.target) && evt.target !== exportOpenBtn) exportMenu.hidden = true;
      });
      document.addEventListener('keydown', function (evt) {
        if (evt.key === 'Escape' && !exportMenu.hidden) exportMenu.hidden = true;
      });
    }
    document.querySelectorAll('.mol-mode-btn').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var newMode = btn.getAttribute('data-mode');
        if (btn.hasAttribute('data-delta')) chargeDelta = parseInt(btn.getAttribute('data-delta'), 10);
        if (btn.hasAttribute('data-ring-n')) {
          pendingRing = { n: parseInt(btn.getAttribute('data-ring-n'), 10), aromatic: btn.getAttribute('data-ring-aromatic') === 'true' };
          ringRotationSteps = 0;
          ringHoverKey = null;
        }
        draggingBracketPreview = null;
        marqueeRect = null; marqueeing = false;
        if (newMode !== 'select' && newMode !== 'rotate') selectedGroup = [];

        // Picking a ring only arms it - it never bonds automatically to
        // whatever atom happened to be highlighted. You always click where
        // you want it: an atom to attach there, or empty space to place it
        // free-standing.
        mode = newMode;
        selectedAtom = null;
        document.querySelectorAll('.mol-mode-btn').forEach(function (x) { x.classList.remove('active'); });
        btn.classList.add('active');
        syncPressed('.mol-mode-btn');
        // Arming the arrow tool brings up its shape row, so the order is the
        // one you would expect: choose the arrow you want, then click where it
        // goes. Nothing else in the toolbar needs the panel.
        syncAnnotationPanel();
        if (newMode === 'arrow' && !selectedArrow) {
          setStatus('Pick an arrow shape, then click the canvas to drop one there — or drag to aim it.');
        }
        draw();
      });
    });
    var undoBtn = document.getElementById('mol-undo');
    if (undoBtn) undoBtn.addEventListener('click', undo);
    var redoBtn = document.getElementById('mol-redo');
    if (redoBtn) redoBtn.addEventListener('click', redo);
    syncHistoryButtons();
    var clearBtn = document.getElementById('mol-clear');
    if (clearBtn) clearBtn.addEventListener('click', function () {
      snapshot();
      atoms = []; bonds = []; brackets = []; arrows = []; labels = [];
      selectedAtom = null; selectedGroup = []; selectedArrow = null; selectedLabel = null; nextAtomId = 1; nextBondId = 1;
      syncAnnotationPanel();
      resetView();
      draw();
    });
    // Zoom buttons act on the middle of the canvas, which is where the
    // structure is laid out, so the drawing stays put rather than sliding off.
    var zoomInBtn = document.getElementById('mol-zoom-in');
    if (zoomInBtn) zoomInBtn.addEventListener('click', function () { zoomAbout(canvas.width / 2, canvas.height / 2, 1.25); });
    var zoomOutBtn = document.getElementById('mol-zoom-out');
    if (zoomOutBtn) zoomOutBtn.addEventListener('click', function () { zoomAbout(canvas.width / 2, canvas.height / 2, 1 / 1.25); });
    var zoomResetBtn = document.getElementById('mol-zoom-reset');
    if (zoomResetBtn) zoomResetBtn.addEventListener('click', function () { resetView(); draw(); });
    var zoomFitBtn = document.getElementById('mol-zoom-fit');
    if (zoomFitBtn) zoomFitBtn.addEventListener('click', function () { fitToContent(); draw(); });

    // ---------- Repeat-unit extraction + search ----------
    // otherRects (optional): the other blocks' brackets in a copolymer. A pendant
    // fragment that reaches into another block is a chain continuation, not a
    // side group, so it must stay an open end rather than be absorbed.
    function extractRepeatUnit(rect, otherRects) {
      var x1 = Math.min(rect.x1, rect.x2), x2 = Math.max(rect.x1, rect.x2);
      var y1 = Math.min(rect.y1, rect.y2), y2 = Math.max(rect.y1, rect.y2);
      function inside(a) { return a.x >= x1 && a.x <= x2 && a.y >= y1 && a.y <= y2; }
      var interiorIds = {};
      // A bracket built from a declared repeat already knows exactly which atoms
      // it encloses, so believe that over the box. Geometry alone cannot be
      // trusted for a unit that does not lie left-to-right: an upright box drawn
      // around a diagonal oxyethylene clips its terminal O, and the search would
      // go looking for ethylene.
      if (rect.atomIds) atoms.forEach(function (a) { if (rect.atomIds[a.id]) interiorIds[a.id] = true; });
      else atoms.forEach(function (a) { if (inside(a)) interiorIds[a.id] = true; });

      // Atoms sitting inside a sibling block's bracket: a pendant flood that
      // reaches one of these is crossing into the next block, so it is a
      // backbone continuation and must not be swallowed as a side group.
      var otherIds = {};
      (otherRects || []).forEach(function (r) {
        var ox1 = Math.min(r.x1, r.x2), ox2 = Math.max(r.x1, r.x2);
        var oy1 = Math.min(r.y1, r.y2), oy2 = Math.max(r.y1, r.y2);
        atoms.forEach(function (a) {
          if (a.x >= ox1 && a.x <= ox2 && a.y >= oy1 && a.y <= oy2) otherIds[a.id] = true;
        });
      });

      // Pull in pendant groups that hang past the bracket edge but are still
      // part of the repeat unit - the phenyl of a hand-drawn polystyrene, say,
      // when the box was dragged tight around the backbone. For each bond
      // leaving the interior, flood the outside fragment (without re-entering
      // the interior): a fragment that contains a ring is a side group, so its
      // atoms are absorbed; an acyclic fragment is a neighbor-unit stub and
      // stays an open chain end. Only ever pulls in atoms a tight bracket would
      // otherwise have miscounted as extra ends, so it can't change a search
      // that already worked.
      var adj = {};
      atoms.forEach(function (a) { adj[a.id] = []; });
      bonds.forEach(function (b) { adj[b.a].push(b.b); adj[b.b].push(b.a); });
      var absorbed = {};
      function considerPendant(startId) {
        if (absorbed[startId] || interiorIds[startId]) return;
        var seen = {}, stack = [startId], count = 0;
        seen[startId] = true;
        while (stack.length) {
          var u = stack.pop(); count++;
          adj[u].forEach(function (v) { if (!interiorIds[v] && !seen[v]) { seen[v] = true; stack.push(v); } });
        }
        var reachesOtherBlock = Object.keys(seen).some(function (id) { return otherIds[id]; });
        if (reachesOtherBlock) return;        // crosses into the next block: keep as an open end
        var edges = 0;
        bonds.forEach(function (b) { if (seen[b.a] && seen[b.b]) edges++; });
        if (edges >= count) {                 // a connected fragment with a cycle
          Object.keys(seen).forEach(function (id) { absorbed[id] = true; });
        }
      }
      // With exactly two bonds leaving the bracket, both are the chain ends, and
      // absorbing either would leave fewer than two. That is a ring-bearing end
      // group, not a pendant: a maleimide- or norbornene-capped PEG lost both its
      // ends this way and was reported as a closed structure.
      var crossings = bonds.filter(function (b) { return !interiorIds[b.a] !== !interiorIds[b.b]; }).length;
      if (crossings !== 2) bonds.forEach(function (b) {
        if (interiorIds[b.a] && !interiorIds[b.b]) considerPendant(b.b);
        else if (interiorIds[b.b] && !interiorIds[b.a]) considerPendant(b.a);
      });
      function isIn(id) { return !!interiorIds[id] || !!absorbed[id]; }

      var interior = atoms.filter(function (a) { return isIn(a.id); });
      var subAtoms = interior.map(function (a) { return { id: a.id, el: a.el, charge: a.charge }; });
      var subBonds = [];
      var starCount = 0;
      var boundaryCount = 0;
      bonds.forEach(function (b) {
        var aIn = isIn(b.a), bIn = isIn(b.b);
        if (aIn && bIn) {
          subBonds.push({ a: b.a, b: b.b, order: b.order, stereo: b.geom || undefined });
        } else if (aIn || bIn) {
          boundaryCount++;
          var interiorEnd = aIn ? b.a : b.b;
          var starId = 'S' + (starCount++);
          subAtoms.push({ id: starId, el: '*' });
          subBonds.push({ a: interiorEnd, b: starId, order: b.order, stereo: b.geom || undefined });
        }
      });
      return { atoms: subAtoms, bonds: subBonds, boundaryCount: boundaryCount, atomCount: interior.length };
    }

    // A drawing that already carries exactly two "*" attachment points (loaded
    // from a SMILES, or from photo recognition) is itself the repeat unit with
    // its open ends marked. Use the whole drawing as the substructure directly,
    // matching the shape a bracket produces, so no hand-drawn box is needed.
    function extractFromStars() {
      var subAtoms = atoms.map(function (a) { return { id: a.id, el: a.el, charge: a.charge }; });
      var subBonds = bonds.map(function (b) { return { a: b.a, b: b.b, order: b.order, stereo: b.geom || undefined }; });
      var starCount = atoms.filter(function (a) { return a.el === '*'; }).length;
      return { atoms: subAtoms, bonds: subBonds, boundaryCount: starCount, atomCount: atoms.length - starCount };
    }

    // Extract a repeat unit from an explicit set of atom ids (the block's known
    // atoms), instead of geometry. Used for loaded copolymers so a tight,
    // image-style bracket can sit on the backbone with acyclic pendants (an
    // ester, a methyl) poking outside without being miscounted as chain ends.
    function extractFromAtomIds(idSet) {
      var subAtoms = [], subBonds = [], starCount = 0, boundaryCount = 0, count = 0;
      atoms.forEach(function (a) { if (idSet[a.id]) { subAtoms.push({ id: a.id, el: a.el, charge: a.charge }); count++; } });
      bonds.forEach(function (b) {
        var ain = !!idSet[b.a], bin = !!idSet[b.b];
        if (ain && bin) { subBonds.push({ a: b.a, b: b.b, order: b.order, stereo: b.geom || undefined }); }
        else if (ain || bin) {
          boundaryCount++;
          var interiorEnd = ain ? b.a : b.b;
          var starId = 'S' + (starCount++);
          subAtoms.push({ id: starId, el: '*' });
          subBonds.push({ a: interiorEnd, b: starId, order: b.order, stereo: b.geom || undefined });
        }
      });
      return { atoms: subAtoms, bonds: subBonds, boundaryCount: boundaryCount, atomCount: count };
    }

    // A sub-zero temperature typed with a hyphen ("-125 °C") set with a true
    // minus sign, for display only (scripts/build-family-pages.js does the same).
    // Ranges, locants and CAS numbers have a digit before the hyphen and are left alone.
    function trueMinus(s) {
      return String(s).replace(/(^|[\s(~≈≥≤])-(?=\d)/g, '$1−');
    }

    // A monomer name where it opens a sentence or stands alone. Most are stored
    // lower-case ("isobornyl methacrylate"); capitalise those, but not a prefix
    // like "n-" or "p-" or a locant, which keep their own case.
    function capFirst(s) {
      s = String(s);
      return /^[a-z]{2}/.test(s) ? s.charAt(0).toUpperCase() + s.slice(1) : s;
    }

    function escapeHtml(s) {
      return String(s).replace(/[&<>"']/g, function (c) {
        return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
      });
    }
    // Real chemistry databases don't expose a public "search by structure"
    // API a static page can call directly, so once a structure is matched
    // to a name in the local library, the useful thing we *can* do is hand
    // off to the literature search engines people already use, pre-filled
    // with that name so the click lands straight on results.
    function publicationLinks(p) {
      var q = encodeURIComponent(p.name);
      var sites = [
        { label: 'PubChem', url: 'https://pubchem.ncbi.nlm.nih.gov/#query=' + q },
        { label: 'Google Scholar', url: 'https://scholar.google.com/scholar?q=' + q },
        { label: 'Google Patents', url: 'https://patents.google.com/?q=' + q },
        { label: 'PubMed', url: 'https://pubmed.ncbi.nlm.nih.gov/?term=' + q },
        { label: 'ScienceDirect', url: 'https://www.sciencedirect.com/search?qs=' + q }
      ];
      return '<div class="mol-pub-links">' +
        '<span class="mol-pub-label">Find publications:</span>' +
        '<button type="button" class="mol-pub-link" data-papers="' + escapeHtml(p.name) +
        '" title="List journal articles on ' + escapeHtml(p.name) + ' here">Papers</button>' +
        sites.map(function (s) {
          return '<a class="mol-pub-link" href="' + s.url + '" target="_blank" rel="noopener noreferrer">' + s.label + '</a>';
        }).join('') +
        '</div>';
    }
    // Is there anything for the Draw button to draw? An entry can sit in the
    // library with atoms: [] - a natural bottlebrush, an architecture rather than
    // a compound - and "atoms: []" is truthy, so the button used to be offered on
    // all of them. Clicking it could only ever produce an apology, which is worse
    // than not offering it: the reader learns there is no structure by trying.
    function canDrawEntry(p) {
      if (!p) return false;
      if (p.atoms && p.atoms.length) return true;
      // A brush is not its blocks laid end to end, so the compose-from-components
      // path declines it. One that can be drawn carries its own atoms, caught above.
      if (p.arch === 'bottlebrush') return false;
      if (p.type !== 'copolymer' || !p.components || p.components.length < 2) return false;
      // Every block has to have a structure of its own, or composing fails partway.
      var db = window.POLYMER_DB || [];
      return p.components.every(function (name) {
        return db.some(function (c) { return c.name === name && c.atoms && c.atoms.length; });
      });
    }
    // Why this one has no structure. The note on the entry usually says so in its
    // last sentence ("Not drawn: ...", "Undrawn: ..."), which is more useful than
    // a generic line, so prefer it and fall back to the architecture.
    function noStructureReason(p) {
      var m = (p.note || '').match(/(?:Not drawn|Undrawn|No structure is drawn|No separate structure is drawn)\b[:,]?\s*([^]*)$/i);
      if (m && m[1]) return m[1].replace(/\s+/g, ' ').trim();
      if (p.arch === 'bottlebrush') return 'a brush is an architecture, and its blocks are not laid end to end along one chain.';
      return 'see the publication links below.';
    }
    // The other tools on the site hold real measured data for some of these
    // polymers, and a card had no way to say so. These links are drawn only
    // where the target actually has the material - the cross-reference is
    // precomputed by scripts/build-xref.js, because deciding it live would mean
    // loading a 200 KB thermal library on every visit to this page, and a link
    // that lands on "not in this library" is worse than no link.
    function crossToolLinks(p) {
      var x = (window.POLYMER_XREF || {})[p.name];
      if (!x) return '';
      var out = [];
      if (x.t) out.push('<a class="mol-xref-link" href="thermal-analysis.html?m=' +
        encodeURIComponent(x.t) + '">&#128293; DSC / TGA / DMA</a>');
      if (x.c) out.push('<a class="mol-xref-link" href="chain-dimensions.html?m=' +
        encodeURIComponent(x.c) + '">&#128207; Chain dimensions</a>');
      return out.length ? '<div class="mol-xref">' + out.join('') + '</div>' : '';
    }

    // The end-group block for a telechelic grade. Equivalent weight is the
    // number someone actually weighs out, so it leads; the supplier's own
    // published figure is shown next to it rather than instead of it, because
    // AHEW and equivalent weight are not the same quantity and quietly
    // presenting one as the other is how a formulation ends up off by two.
    function telechelicHtml(p) {
      var t = p && p.telechelic;
      if (!t) return '';
      // On a star the same number means something more concrete: Mn/f is the
      // ARM molecular weight, which is what sets the mesh size of a gel made
      // from it. Saying "per end group" there buries the useful reading.
      var isStar = p.arch === 'star';
      var bits = [escapeHtml(t.endGroup) + '-terminated'];
      bits.push(isStar ? t.functionality + ' arms' + (t.core ? ' on ' + escapeHtml(t.core) : '') : 'f ≈ ' + t.functionality);
      bits.push('<strong>' + t.equivalentWeight + ' g/eq</strong> ' + (isStar ? 'per arm' : 'per end group'));
      if (t.mn) bits.push('M<sub>n</sub> ≈ ' + t.mn + (isStar ? ' total' : ''));
      return '<div class="mol-result-note mol-telechelic">' +
        '<strong>' + (isStar ? 'Arms and end groups.' : 'End groups.') + '</strong> ' +
        bits.join(' &nbsp;&middot;&nbsp; ') +
        '. Supplier figure: ' + escapeHtml(t.spec) + '. ' +
        '<em>' + escapeHtml(t.source) + '</em></div>';
    }

    // Can this polymer be tactic, and does the entry say which it is?
    //
    // Three answers, not two. "unknown" is for the entries whose drawing cannot
    // settle it - copolymers and blends without a single two-ended repeat unit,
    // and chains running through an sp3 ring - and calling those "no" would be
    // a claim the structure does not support. Cached on the entry the same way
    // the facet terms are, because a result page renders a card and asks for
    // its facets in the same breath.
    function tacticityState(p) {
      if (p._tactic) return p._tactic;
      var state = 'unknown';
      if (p.atoms && p.atoms.length && p.bonds) {
        try {
          var st = PG.stereocentres(p.atoms, p.bonds);
          if (st) state = st.centres.length ? 'capable' : (st.unsure ? 'unknown' : 'no');
        } catch (e) { state = 'unknown'; }
      }
      try { Object.defineProperty(p, '_tactic', { value: state, enumerable: false }); } catch (e2) { p._tactic = state; }
      return state;
    }

    // Said only where it changes what you would do: the chain has a stereocentre
    // in every unit and the entry does not record which arrangement this is, so
    // any Tm on the card belongs to some particular tacticity nobody has named.
    function tacticityHtml(p) {
      if (p.tacticity || tacticityState(p) !== 'capable') return '';
      // Only where it qualifies something the card is actually showing. 441
      // entries are capable and 438 declare no tacticity, so an unconditional
      // note would land on 45% of every result page - and on 411 of those the
      // card carries no Tg or Tm at all, leaving a warning about numbers that
      // are not there. Restricted to the 27 that display one, it qualifies a
      // figure the reader can see.
      if (!p.tg && !p.tm) return '';
      return '<div class="mol-result-note"><strong>Tacticity is a variable here.</strong> ' +
        'Every repeat unit carries a stereocentre, and this entry does not say which arrangement the values above belong to. ' +
        'It decides whether the polymer crystallises at all: isotactic polypropylene melts at 165&nbsp;&deg;C, and the ' +
        'atactic form of the same chain has no melting point.</div>';
    }

    function polymerCard(p) {
      var props = [];
      if (p.tg) props.push('T<sub>g</sub> ≈ ' + trueMinus(escapeHtml(p.tg)));
      if (p.tm) props.push('T<sub>m</sub> ≈ ' + trueMinus(escapeHtml(p.tm)));
      if (p.cas) props.push('CAS ' + escapeHtml(p.cas));
      if (p.tacticity) props.push(escapeHtml(p.tacticity));
      return '<div class="mol-result-card">' +
        '<div class="mol-result-name">' + escapeHtml(p.name) + '</div>' +
        (p.aka && p.aka.length ? '<div class="mol-result-aka">' + escapeHtml(p.aka.join(', ')) + '</div>' : '') +
        '<div class="mol-result-meta mol-facts">' + [p.monomer && capFirst(p.monomer), p.cls].filter(Boolean).map(function (s) { return '<span>' + escapeHtml(s) + '</span>'; }).join(' ') + '</div>' +
        (props.length ? '<div class="mol-result-props mol-facts"><span>' + props.join('</span> <span>') + '</span></div>' : '') +
        telechelicHtml(p) +
        (p.note ? '<div class="mol-result-note">' + trueMinus(escapeHtml(p.note)) + '</div>' : '') +
        tacticityHtml(p) +
        (canDrawEntry(p)
          ? '<div class="mol-result-actions">' +
              '<button type="button" class="mol-draw-btn" data-poly-name="' + escapeHtml(p.name) +
              '" title="Load this ' + (p.type === 'copolymer' ? 'copolymer, block by block,' : 'repeat unit') + ' into the editor and pull its publications">' +
              '&#9998; Draw &amp; find publications</button>' +
            '</div>'
          : '<div class="mol-result-actions mol-no-structure">' +
              'No repeat unit on file &mdash; ' + escapeHtml(noStructureReason(p)) +
            '</div>') +
        crossToolLinks(p) +
        publicationLinks(p) +
        '</div>';
    }
    // Put the publications panel back below the results. It can sit among the
    // cards, so anything about to rewrite the results has to call this first or
    // it would delete the panel with them.
    function parkPubs() {
      var resultsEl = document.getElementById('mol-results'), pubEl = document.getElementById('mol-publications');
      if (pubEl && resultsEl && resultsEl.nextSibling !== pubEl) resultsEl.parentNode.insertBefore(pubEl, resultsEl.nextSibling);
    }
    // Clear the previous polymer's identification and publications WITHOUT
    // touching the results list. The decline paths below need exactly this: they
    // tell the reader to use the publication links on the card, so the card has
    // to survive. They used to call renderResults([]), which also wiped the
    // results - so clicking "Draw" on a polymer with no repeat unit replaced the
    // card and its five publication links with "No matches.", and the message
    // pointed at links the same click had just deleted.
    function clearIdentification() {
      var idEl = document.getElementById('mol-identify');   // only the no-match path shows it
      if (idEl) { idEl.hidden = true; idEl.innerHTML = ''; }
      parkPubs();   // the no-match path lifts it up under the identification
      renderPublications(null);   // structure-search paths refill this after
    }
    function renderResults(list, schemeFor) {
      var resultsEl = document.getElementById('mol-results');
      if (!resultsEl) return;
      clearIdentification();
      pendingScheme = null;
      // Every path into the results goes through here - name, category,
      // structure, SMARTS - so this is the one place that knows what is on
      // screen. The guard is for applyResultTools, which re-renders a FILTERED
      // subset: without it the filter would overwrite the set it is filtering
      // and there would be no way to widen it again.
      if (!suppressResultCapture) setResultSet(list);
      if (!list.length) { resultsEl.innerHTML = '<p class="guide-note">No matches.</p>'; return; }
      // Which polymer the scheme belongs to is the CALLER's call, because only
      // the caller knows how confident the answer is. An exact structure match
      // is one polymer. A name search that resolves to one entry is one
      // polymer. Browsing a category is a list, and drawing a scheme for
      // whichever entry sorted first would dress an arbitrary pick up as the
      // answer. Guessing from the list alone got this wrong in both
      // directions - a name search for "polystyrene" returns 23 entries across
      // 7 mechanism classes and showed nothing at all.
      var scheme = schemeFor ? reactionSchemeHtml(schemeFor) : '';
      resultsEl.innerHTML = scheme + list.map(polymerCard).join('');
      drawPendingScheme();
      makeResultsNavigable(resultsEl);
    }

    // ---------- Keyboard navigation of the results list ----------
    // Every keyboard affordance on this page went to the canvas - undo, redo,
    // duplicate, delete, nudge, pan, zoom - and none to the list you actually
    // read. The cards were plain divs with no tabindex, so a search returning
    // 25 polymers could only be traversed by Tab, which stops at each of the
    // five external-link chips inside every card: 125 stops to reach the end.
    //
    // Roving tabindex is the standard fix. One card is tabbable at a time;
    // Up/Down move between cards, Home/End jump to either end, and Tab from a
    // focused card still drills into that card's own links.
    var resultsNavWired = false;
    function makeResultsNavigable(resultsEl) {
      var cards = resultsEl.querySelectorAll('.mol-result-card');
      for (var i = 0; i < cards.length; i++) {
        cards[i].setAttribute('tabindex', i === 0 ? '0' : '-1');
      }
      if (resultsNavWired) return;
      resultsNavWired = true;

      resultsEl.addEventListener('keydown', function (evt) {
        var STEP = { ArrowDown: 1, ArrowUp: -1 };
        var isJump = (evt.key === 'Home' || evt.key === 'End');
        if (!STEP[evt.key] && !isJump) return;
        var all = Array.prototype.slice.call(resultsEl.querySelectorAll('.mol-result-card'));
        if (!all.length) return;
        var current = evt.target.closest ? evt.target.closest('.mol-result-card') : null;
        // Only steer when focus is on a card itself. Inside a card's own links
        // the arrow keys belong to the browser, and Home/End to the text field
        // if one is focused.
        if (!current || current !== evt.target) return;
        var at = all.indexOf(current);
        var next = isJump
          ? (evt.key === 'Home' ? 0 : all.length - 1)
          : Math.min(all.length - 1, Math.max(0, at + STEP[evt.key]));
        if (next === at) return;
        evt.preventDefault();
        current.setAttribute('tabindex', '-1');
        all[next].setAttribute('tabindex', '0');
        all[next].focus();
        all[next].scrollIntoView({ block: 'nearest' });
      });

      // Focusing a card by mouse or Tab makes it the one the arrows resume
      // from, so the roving index never points at a card the user has left.
      resultsEl.addEventListener('focusin', function (evt) {
        var card = evt.target.closest ? evt.target.closest('.mol-result-card') : null;
        if (!card || card !== evt.target) return;
        var all = resultsEl.querySelectorAll('.mol-result-card');
        for (var i = 0; i < all.length; i++) {
          all[i].setAttribute('tabindex', all[i] === card ? '0' : '-1');
        }
      });
    }

    // For a structure match: the hits share a repeat unit, so they share a
    // monomer - but only claim that when they also agree on the mechanism.
    function schemeCandidate(list) {
      if (!list || !list.length) return null;
      return list.every(function (p) { return p.cls === list[0].cls; }) ? list[0] : null;
    }

    // ---------- RDKit-powered graph matching ----------
    // The WL-hash comparison above is instant but strictly all-or-nothing.
    // RDKit (self-hosted WASM build, ~7 MB) adds two things: canonical-SMILES
    // identity as a second opinion, and Morgan-fingerprint Tanimoto similarity
    // so a close-but-not-identical drawing surfaces its nearest neighbors
    // instead of a crude element-count ranking. Loaded lazily on the first
    // structure search so name-searchers never pay for it.
    var rdkitPromise = null;
    var rdkitLib = null;
    var FP_OPTS = JSON.stringify({ radius: 2, nBits: 1024 });

    // See the note above ensureRDKit: this only warms it, it never blocks.
    var rdkitPrefetched = false;
    function prefetchRDKit() {
      if (rdkitPrefetched || rdkitPromise) return;
      rdkitPrefetched = true;
      // Respect a metered or slow connection, and an explicit data-saver.
      var c = navigator.connection;
      if (c && (c.saveData || /^(slow-)?2g$/.test(c.effectiveType || ''))) return;
      var go = function () { try { ensureRDKit(); } catch (e) {} };
      if (typeof requestIdleCallback === 'function') requestIdleCallback(go, { timeout: 3000 });
      else setTimeout(go, 1200);
    }

    function ensureRDKit() {
      if (rdkitPromise) return rdkitPromise;
      rdkitPromise = new Promise(function (resolve, reject) {
        var s = document.createElement('script');
        s.src = 'vendor/RDKit_minimal.js';
        s.onload = function () {
          // If the vendored script loaded but window.initRDKitModule is
          // missing or throws, the promise would sit unresolved forever and
          // every future Search/Copy would hang the same way. Force it to
          // reject so the .catch below clears rdkitPromise and the next click
          // retries from scratch.
          try {
            if (typeof window.initRDKitModule !== 'function') {
              reject(new Error('initRDKitModule not defined after script load'));
              return;
            }
            var p = window.initRDKitModule({ locateFile: function (f) { return 'vendor/' + f; } });
            if (!p || typeof p.then !== 'function') {
              reject(new Error('initRDKitModule did not return a promise'));
              return;
            }
            p.then(resolve, reject);
          } catch (e) { reject(e); }
        };
        s.onerror = function () { reject(new Error('RDKit script failed to load')); };
        document.head.appendChild(s);
      }).catch(function (e) {
        rdkitPromise = null;   // allow a retry on the next search
        throw e;
      });
      return rdkitPromise;
    }

    function padCol(v, w) { var s = String(v); while (s.length < w) s = ' ' + s; return s; }

    // Minimal V2000 molblock from editor- or library-format atoms and bonds.
    // Library entries carry no coordinates; zeros are fine, only the topology
    // matters here. Charges ride in M CHG lines; * chain ends parse as dummy
    // atoms, which is exactly the chemistry they represent.
    function molblockFrom(atomList, bondList) {
      var idx = {};
      atomList.forEach(function (a, i) { idx[a.id] = i + 1; });
      var mb = '\n  PolyTech\n\n' + padCol(atomList.length, 3) + padCol(bondList.length, 3) +
        '  0  0  0  0  0  0  0  0999 V2000\n';
      atomList.forEach(function (a) {
        var x = ((a.x || 0) / 40).toFixed(4), y = (-(a.y || 0) / 40).toFixed(4);
        mb += padCol(x, 10) + padCol(y, 10) + padCol('0.0000', 10) + ' ' +
          (a.el + '   ').slice(0, 3) + ' 0  0  0  0  0  0  0  0  0  0  0  0\n';
      });
      bondList.forEach(function (b) {
        mb += padCol(idx[b.a], 3) + padCol(idx[b.b], 3) + padCol(b.order, 3) + '  0\n';
      });
      atomList.forEach(function (a) {
        if (a.charge) mb += 'M  CHG  1' + padCol(idx[a.id], 4) + padCol(a.charge, 4) + '\n';
      });
      mb += 'M  END\n';
      return mb;
    }

    function molFrom(RDKit, mb) {
      var mol = null;
      try { mol = RDKit.get_mol(mb); } catch (e) { mol = null; }
      if (!mol) {
        try { mol = RDKit.get_mol(mb, JSON.stringify({ sanitize: false })); } catch (e2) { mol = null; }
      }
      return mol;
    }

    function tanimoto(fp1, fp2) {
      var inter = 0, uni = 0;
      for (var i = 0; i < fp1.length; i++) {
        var a = fp1.charCodeAt(i) === 49, b = fp2.charCodeAt(i) === 49;
        if (a && b) inter++;
        if (a || b) uni++;
      }
      return uni ? inter / uni : 0;
    }

    // Drop the "*" chain-end pseudo-atoms (and their bonds) so RDKit sees a
    // plain capped fragment. Morgan fingerprints computed WITH the dummies
    // fold "next to a dummy atom" into every environment near a chain end,
    // which distorts similarity; both the query and every library entry go
    // through this same strip so the comparison stays apples-to-apples.
    function stripStars(atomList, bondList) {
      var starIds = {};
      atomList.forEach(function (a) { if (a.el === '*') starIds[a.id] = 1; });
      return {
        atoms: atomList.filter(function (a) { return !starIds[a.id]; }),
        bonds: bondList.filter(function (b) { return !starIds[b.a] && !starIds[b.b]; })
      };
    }

    // What similarity fingerprints: three repeat units joined head to tail
    // into a ring. One H-capped unit depended on where it was cut: cut at
    // another backbone bond, a library polymer kept a mean Tanimoto of 0.52 to
    // itself and 40% of its top-5 neighbours, so the bracket's position chose
    // the "closest" list, and the caps' methyls dominated short units. A ring
    // has no ends, so every environment is one the real chain has, wherever
    // the unit was cut and however many units were drawn.
    // n units in a ring; also builds the cyclosiloxane monomers (ringEnds says
    // which atoms the two chain ends hang off).
    function ringEnds(atomList, bondList) {
      var ends = atomList.filter(function (a) { return a.el === '*'; }).map(function (s) {
        var b = bondList.filter(function (x) { return x.a === s.id || x.b === s.id; });
        return b.length === 1 && { at: b[0].a === s.id ? b[0].b : b[0].a, order: b[0].order };
      });
      return ends.length === 2 && ends[0] && ends[1] ? ends : null;
    }
    function ringOf(atomList, bondList, n) {
      var ends = ringEnds(atomList, bondList), core = stripStars(atomList, bondList);
      if (!ends) return core;
      var out = { atoms: [], bonds: [] }, link = Math.max(ends[0].order, ends[1].order);
      for (var c = 0; c < n; c++) {
        core.atoms.forEach(function (a) { out.atoms.push({ id: c + '_' + a.id, el: a.el, charge: a.charge }); });
        core.bonds.forEach(function (b) { out.bonds.push({ a: c + '_' + b.a, b: c + '_' + b.b, order: b.order }); });
        out.bonds.push({ a: c + '_' + ends[1].at, b: ((c + 1) % n) + '_' + ends[0].at, order: link });
      }
      return out;
    }

    // n units joined head to tail in a line, open at both ends, for patterns
    // that cross the link between units (PDMS's Si-O-Si; four carbons of
    // polyethylene). Unlike ringOf it invents no ring, so cyclohexane does not
    // match polyethylene. `unit[i]` is the index in atomList of chain atom i.
    function chainOf(atomList, bondList, n) {
      var ends = ringEnds(atomList, bondList), core = stripStars(atomList, bondList);
      if (!ends) return null;
      var idx = {}, out = { atoms: [], bonds: [], unit: [] }, link = Math.max(ends[0].order, ends[1].order);
      atomList.forEach(function (a, i) { idx[a.id] = i; });
      for (var c = 0; c < n; c++) {
        core.atoms.forEach(function (a) { out.atoms.push({ id: c + '_' + a.id, el: a.el, charge: a.charge }); out.unit.push(idx[a.id]); });
        core.bonds.forEach(function (b) { out.bonds.push({ a: c + '_' + b.a, b: c + '_' + b.b, order: b.order }); });
        if (c) out.bonds.push({ a: (c - 1) + '_' + ends[1].at, b: c + '_' + ends[0].at, order: link });
      }
      out.atoms.push({ id: 'h*', el: '*' }, { id: 't*', el: '*' });
      out.bonds.push({ a: 'h*', b: '0_' + ends[0].at, order: ends[0].order }, { a: 't*', b: (n - 1) + '_' + ends[1].at, order: ends[1].order });
      return out;
    }

    // Binary Morgan bits say which environments occur, not how often, so
    // nylon 15 and nylon 5,6 set identical bits. Similarity is the Tanimoto
    // score weighted by heavy-atom composition (1 - half the summed difference
    // in element fractions). Leave-one-out over 812 entries, nearest neighbour
    // with the same backbone linkage: 82% before, 92% with ring + composition;
    // nearest relative's measured Tg off by 44 K on average, was 50 K.
    function compositionOf(atomList) {
      var f = {}, n = 0;
      atomList.forEach(function (a) { if (a.el !== '*' && a.el !== 'H') { f[a.el] = (f[a.el] || 0) + 1; n++; } });
      Object.keys(f).forEach(function (k) { f[k] /= n; });
      return f;
    }
    function compositionSimilarity(f, g) {
      var d = 0, seen = {};
      Object.keys(f).concat(Object.keys(g)).forEach(function (k) {
        if (seen[k]) return; seen[k] = 1; d += Math.abs((f[k] || 0) - (g[k] || 0));
      });
      return 1 - d / 2;
    }

    function prepRdkitLibrary(RDKit) {
      if (rdkitLib) return rdkitLib;
      rdkitLib = [];
      (window.POLYMER_DB || []).forEach(function (p) {
        // What disqualifies an entry is having no structure, NOT being typed a
        // copolymer - the same correction fingerprintOf already carries. A
        // bottlebrush is typed 'copolymer' and does have one drawable unit,
        // with the side chain nested inside it, so this guard was hiding ten
        // entries from every RDKit-backed answer: similarity ranking, "contains
        // fragment", and SMARTS. They were findable by exact hash and invisible
        // to everything else.
        if (!p.atoms || !p.atoms.length) return;
        var mol = molFrom(RDKit, molblockFrom(p.atoms, p.bonds));
        if (!mol) return;
        var smiles = null;
        try { smiles = mol.get_smiles(); } catch (e) {}
        // Keep the with-dummies mol alive: substructure search matches against
        // it, where the dummies correctly act as repeat-unit boundaries.
        var st = ringOf(p.atoms, p.bonds, 3);
        var capped = molFrom(RDKit, molblockFrom(st.atoms, st.bonds));
        var fp = null;
        if (capped) {
          try { fp = capped.get_morgan_fp(FP_OPTS); } catch (e2) {}
          capped.delete();
        }
        if (smiles && fp) rdkitLib.push({ p: p, smiles: smiles, fp: fp, mol: mol, comp: compositionOf(p.atoms) });
        else mol.delete();

        // The 46 entries that carry a depiction get a SECOND searchable form:
        // the whole molecule, end groups and all.
        //
        // Their identity is the repeat unit, and that is right for exact match -
        // every PEG grade shares one oxyethylene unit and what separates them is
        // the telechelic signature, not the graph. But it left the end group,
        // which is the entire reason those entries exist, unreachable by
        // structure. Drawing a maleimide and asking "contains fragment" found
        // nothing, while the library held five maleimide-terminated PEGs.
        //
        // Fragment search is the one question that IS well posed against a
        // finished molecule: does this contain that? So depictions join the
        // fragment path only, flagged, and never the exact-match path.
        if (p.depiction && p.depiction.atoms && p.depiction.atoms.length) {
          var dmol = molFrom(RDKit, molblockFrom(p.depiction.atoms, p.depiction.bonds));
          if (dmol) {
            var dfp = null;
            try { dfp = dmol.get_morgan_fp(FP_OPTS); } catch (e3) {}
            rdkitLib.push({ p: p, smiles: null, fp: dfp, mol: dmol, viaDepiction: true, comp: compositionOf(p.depiction.atoms) });
          }
        }
      });
      return rdkitLib;
    }

    // Similarity threshold below which a library card is more noise than
    // signal: a 19%-similar polypropylene tells the user nothing about their
    // azlactone. Weak cards still render, but folded away.
    // Both cut-offs were set at 0.40 and 0.25 on single capped units and moved
    // with the switch to ring trimers weighted by composition (ringOf,
    // compositionSimilarity), so the same share of top-15 neighbours clears
    // each one as before: 61% and 90% of them.
    var SIM_STRONG = 0.33;
    // Below this a Morgan/Tanimoto score is not telling you anything useful
    // about a repeat unit, so there is no point listing it at all.
    var SIM_WEAK_FLOOR = 0.18;
    var SIM_MAX_SHOWN = 15;
    function renderRanked(ranked) {
      var resultsEl = document.getElementById('mol-results');
      if (!resultsEl) return;
      function card(r) {
        var pct = Math.round(r.sim * 100);
        // A short bar beside the number, so a ranked list reads at a glance.
        return '<div class="mol-sim-item">' +
          '<div class="mol-sim-label"><span class="mol-sim-meter" aria-hidden="true"><span style="width:' + pct + '%"></span></span>' +
          pct + '% similar</div>' + polymerCard(r.p) + '</div>';
      }
      var strong = ranked.filter(function (r) { return r.sim >= SIM_STRONG; });
      var weak = ranked.filter(function (r) { return r.sim < SIM_STRONG; });
      parkPubs();
      resultsEl.innerHTML = tgAnaloguePanel(ranked) + strong.map(card).join('') +
        (weak.length
          ? '<details class="mol-sim-weak"><summary>' +
            (strong.length ? 'Weaker similarities' : 'No close library structures &mdash; weak similarities') +
            ' (below ' + Math.round(SIM_STRONG * 100) + '%)</summary>' + weak.map(card).join('') + '</details>'
          : '');
    }

    // ---------- Measured Tg of the nearest relatives ----------
    //
    // Deliberately NOT a predicted Tg. A group-contribution model was fitted to
    // this library's own 60 measured values and leave-one-out tested: RMSE 58 K
    // against a 84 K "always guess the mean" baseline, with individual misses
    // over 200 K (polyisobutylene, -70 C, came out at +141 C). Similarity-
    // weighted neighbours do better - RMSE 36 K - but only where a >=95%-similar
    // relative exists, which is barely half the library, and the errors are
    // worst exactly where the structures look most alike: poly(methacrylic acid)
    // is 185 C and PMMA is 105 C at 97% similarity. A single number carrying
    // that error would be read as an answer.
    //
    // So the measured values are shown as themselves, with the spread visible,
    // and the reader does the extrapolating. The panel exists because only 60 of
    // the library's 402 structures carry a Tg at all, so the nearest relative
    // that HAS one is usually not among the similarity cards above.
    var TG_ANALOGUES = 4;
    function tgOf(p) {
      // The "-" is a minus only where no digit precedes it: "170-180 °C" is a
      // range, and reading its second half as -180 would rank a glassy polymer
      // with the rubbers.
      var m = /(?:^|[^\d.])(-?\d+(?:\.\d+)?)\s*°?\s*C/.exec(p && p.tg);
      return m ? parseFloat(m[1]) : null;
    }
    function tgAnaloguePanel(ranked) {
      var hits = [];
      for (var i = 0; i < ranked.length && hits.length < TG_ANALOGUES; i++) {
        var t = tgOf(ranked[i].p);
        if (t !== null) hits.push({ p: ranked[i].p, sim: ranked[i].sim, tg: t });
      }
      if (hits.length < 2) return '';
      var lo = hits[0].tg, hi = hits[0].tg;
      hits.forEach(function (h) { lo = Math.min(lo, h.tg); hi = Math.max(hi, h.tg); });
      var spread = hi - lo;
      return '<div class="mol-tg-analogues">' +
        '<h3>Measured T<sub>g</sub> of the nearest relatives</h3>' +
        '<ul>' + hits.map(function (h) {
          return '<li><span class="mol-tg-val">' + trueMinus(h.tg) + ' &deg;C</span> ' +
            escapeHtml(h.p.name) + ' <span class="mol-tg-sim">' + Math.round(h.sim * 100) + '% similar</span></li>';
        }).join('') + '</ul>' +
        '<p>These are <strong>measured values for other polymers</strong>, not an estimate for your structure. ' +
        (spread >= 40
          ? 'They span ' + Math.round(spread) + ' &deg;C, so this neighbourhood does not pin a value down: a methyl or a hydrogen bond in the wrong place moves T<sub>g</sub> further than the whole spread. '
          : 'They agree to within ' + Math.round(spread) + ' &deg;C here, which is about as tight as structural analogy gets. ') +
        'This site does not compute a group-contribution T<sub>g</sub>, because tested against its own measured values the method was wrong by more than it was right.</p>' +
        '</div>';
    }

    // Once a structure is matched to a named polymer, list publications on it
    // from Crossref (journals of every field, searched by title) and Europe PMC
    // (exact phrase in title or abstract, leaning to the life sciences). Both
    // are free, keyless and CORS-open. This is matched by name, not a true
    // structure-indexed search of the literature (no free API offers that for
    // a polymer repeat unit) — the PubChem/Patents links on the card remain
    // the route for a structure/patent lookup.
    // Publication time-range options. "Anytime" is the default (broadest, so a
    // match usually has something to show); the others cap how far back the
    // search may reach, letting a user pull only what's new.
    var PUB_RANGES = [
      { id: 'week', label: 'Last week', days: 7 },
      { id: 'month', label: 'Last month', days: 30 },
      { id: 'year', label: 'Last year', days: 365 },
      { id: 'anytime', label: 'Anytime', days: 0 }
    ];
    var pubRange = 'anytime';   // remembered across searches so the choice sticks
    var pubToken = 0;           // bumped per search, so a stale reply is ignored
    // Crossref's polite pool wants a contact address; it triples the rate limit.
    // Already published on the founder and privacy pages, so this is not a new
    // disclosure.
    var CROSSREF_CONTACT = 'ngpierini@gmail.com';

    // High-impact journal weighting. Neither index can rank by venue, so each
    // fetched page is re-ranked client-side: a paper in a flagship chemistry
    // or polymer journal floats above same-query hits in lesser-known venues,
    // while the index's own relevance position still breaks ties within a tier
    // and orders the unweighted remainder. The polymer terms and the date
    // filter on the query itself are untouched - this only reorders what the
    // query already returned. Europe PMC gives the abbreviated journal names.
    var JOURNAL_WEIGHTS = [
      { m: 'exact', t: 'macromolecules', w: 70 },
      { m: 'prefix', t: 'journal of the american chemical society', w: 70 },
      { m: 'exact', t: 'j am chem soc', w: 70 },
      { m: 'prefix', t: 'nature', w: 70 },
      { m: 'exact', t: 'science', w: 70 },
      { m: 'prefix', t: 'angewandte chemie', w: 65 },
      { m: 'prefix', t: 'angew chem', w: 65 },
      { m: 'prefix', t: 'chemical reviews', w: 65 },
      { m: 'exact', t: 'chem rev', w: 65 },
      { m: 'prefix', t: 'chemical society reviews', w: 65 },
      { m: 'exact', t: 'chem soc rev', w: 65 },
      { m: 'exact', t: 'acs macro letters', w: 60 },
      { m: 'exact', t: 'acs macro lett', w: 60 },
      { m: 'exact', t: 'polymer chemistry', w: 60 },
      { m: 'exact', t: 'polym chem', w: 60 },
      { m: 'prefix', t: 'progress in polymer science', w: 60 },
      { m: 'exact', t: 'prog polym sci', w: 60 },
      { m: 'prefix', t: 'macromolecular rapid communications', w: 55 },
      { m: 'exact', t: 'macromol rapid commun', w: 55 },
      { m: 'exact', t: 'biomacromolecules', w: 55 },
      { m: 'prefix', t: 'advanced materials', w: 50 },
      { m: 'prefix', t: 'adv mater', w: 50 },
      { m: 'prefix', t: 'acs applied materials', w: 45 },
      { m: 'prefix', t: 'acs appl mater', w: 45 },
      { m: 'prefix', t: 'journal of polymer science', w: 45 },
      { m: 'prefix', t: 'j polym sci', w: 45 },
      { m: 'prefix', t: 'chemistry of materials', w: 45 },
      { m: 'exact', t: 'chem mater', w: 45 },
      { m: 'exact', t: 'soft matter', w: 40 },
      { m: 'exact', t: 'langmuir', w: 35 },
      { m: 'prefix', t: 'journal of materials chemistry', w: 35 },
      { m: 'prefix', t: 'j mater chem', w: 35 },
      { m: 'prefix', t: 'advanced functional materials', w: 35 },
      { m: 'exact', t: 'adv funct mater', w: 35 },
      { m: 'exact', t: 'chemical science', w: 35 },
      { m: 'exact', t: 'chem sci', w: 35 },
      { m: 'prefix', t: 'chemical communications', w: 35 },
      { m: 'prefix', t: 'chem commun', w: 35 },
      { m: 'exact', t: 'science advances', w: 35 },
      { m: 'exact', t: 'sci adv', w: 35 },
      { m: 'exact', t: 'nat commun', w: 35 },
      { m: 'exact', t: 'nat mater', w: 35 },
      { m: 'exact', t: 'nat chem', w: 35 },
      { m: 'exact', t: 'jacs au', w: 35 },
      { m: 'prefix', t: 'green chem', w: 35 },
      { m: 'prefix', t: 'the journal of physical chemistry b', w: 30 },
      { m: 'exact', t: 'j phys chem b', w: 30 },
      { m: 'prefix', t: 'the journal of chemical physics', w: 30 },
      { m: 'exact', t: 'j chem phys', w: 30 },
      { m: 'prefix', t: 'journal of rheology', w: 30 },
      { m: 'prefix', t: 'journal of membrane science', w: 30 },
      { m: 'exact', t: 'j memb sci', w: 30 }
    ];
    function journalWeight(name) {
      var j = String(name || '').toLowerCase().trim();
      if (!j) return 0;
      for (var i = 0; i < JOURNAL_WEIGHTS.length; i++) {
        var e = JOURNAL_WEIGHTS[i];
        if (e.m === 'exact' ? j === e.t : j.indexOf(e.t) === 0) return e.w;
      }
      // Any other polymer journal, full name or abbreviated ("Eur Polym J",
      // "Makromolekulare Chemie"), but not biological macromolecules.
      return /polym|ma[ck]romol/.test(j) && !/biol/.test(j) ? 40 : 0;
    }
    // Pollution and medicine reach the chemistry journals too.
    var PUB_NOT_CHEMISTRY = /(micro|nano)-?plastics?\b|\btoxi(city|cology)|\b(mice|rats?|patients?|clinical|arthroplasty|lung|soils?|vaccines?)\b/i;

    // Both services want the start date as YYYY-MM-DD; build it from "days ago".
    function pubFromDate(days) {
      if (!days) return '';
      var d = new Date(Date.now() - days * 86400000);
      return d.getFullYear() + '-' +
        ('0' + (d.getMonth() + 1)).slice(-2) + '-' +
        ('0' + d.getDate()).slice(-2);
    }

    // Papers for a typed name. The list of cards is rebuilt on every keystroke,
    // so while that runs (`pubQuiet`) renderPublications only notes which polymer
    // was meant, and suggestPubs decides afterwards.
    var pubQuiet = false;
    var pubPick = null;      // the polymer noted during a quiet run
    var pubPolymer = null;   // whose papers are on screen
    var pubWanted = null;    // whose papers the search asked for, on screen or filtered away
    var pubTimer = null;

    function pubCard(p) {
      var btn = p && [].filter.call(document.querySelectorAll('#mol-results [data-papers]'), function (b) {
        return b.getAttribute('data-papers') === p.name;
      })[0];
      return btn ? btn.closest('.mol-result-card') : null;
    }
    // Right under that polymer's own card, not below all of them.
    function placePubs(p) {
      var card = pubCard(p), el = document.getElementById('mol-publications');
      if (card && el) card.parentNode.insertBefore(el, card.nextSibling);
    }
    // Show papers for `p` once typing has stopped. The same polymer as before
    // keeps its list and asks nothing; one filtered off the screen shows none.
    function suggestPubs(p) {
      clearTimeout(pubTimer);
      var onScreen = p && ((window.POLYMER_DB || []).indexOf(p) < 0 || pubCard(p));
      if (onScreen && pubPolymer && pubPolymer.name === p.name) { placePubs(p); pubWanted = p; return; }
      renderPublications(null);
      pubWanted = p || null;
      if (onScreen) pubTimer = setTimeout(function () { renderPublications(p); placePubs(p); }, 700);
    }

    function renderPublications(polymer) {
      if (pubQuiet) { pubPick = polymer; return; }
      clearTimeout(pubTimer);
      pubPolymer = pubWanted = polymer && polymer.name ? polymer : null;
      var el = document.getElementById('mol-publications');
      if (!el) return;
      document.getElementById('mol-pub-jump').hidden = true;   // showPubs brings it back
      if (!polymer || !polymer.name) { ++pubToken; el.hidden = true; el.innerHTML = ''; return; }

      el.hidden = false;
      // Persistent shell: heading + range control + a results slot that each
      // search refills, so re-querying on a range change doesn't rebuild (and
      // re-bind) the buttons under the user's cursor.
      el.innerHTML = '<div class="mol-pub-heading">Publications on ' + escapeHtml(polymer.name) + '</div>' +
        '<div class="mol-pub-loading guide-note" id="mol-pub-count" style="margin:-4px 0 10px;"></div>' +
        '<div class="mol-pub-filter" role="group" aria-label="Publication date range">' +
        PUB_RANGES.map(function (r) {
          return '<button type="button" class="mol-pub-range' + (r.id === pubRange ? ' active' : '') +
            '" data-range="' + r.id + '"' + (r.id === pubRange ? ' aria-pressed="true"' : ' aria-pressed="false"') +
            '>' + escapeHtml(r.label) + '</button>';
        }).join('') +
        '</div>' +
        '<div id="mol-pub-list"></div>';

      var filter = el.querySelector('.mol-pub-filter');
      filter.addEventListener('click', function (e) {
        var btn = e.target.closest('.mol-pub-range');
        if (!btn || btn.getAttribute('data-range') === pubRange) return;
        pubRange = btn.getAttribute('data-range');
        filter.querySelectorAll('.mol-pub-range').forEach(function (b) {
          var on = b.getAttribute('data-range') === pubRange;
          b.classList.toggle('active', on);
          b.setAttribute('aria-pressed', on ? 'true' : 'false');
        });
        fetchPublications(polymer);
      });
      fetchPublications(polymer);
    }

    // One spelling for every way of writing a name, so "Poly(lactic acid)",
    // "polylactic acid" and "poly-lactic acid" compare equal, as do "Nylon 6",
    // "polyamide-6" and "PA6". Padded with spaces so a match is whole words.
    function pubKey(s) {
      return ' ' + String(s || '').toLowerCase()
        .replace(/ε/g, 'epsilon').replace(/α/g, 'alpha').replace(/β/g, 'beta').replace(/γ/g, 'gamma')
        .replace(/[‐‑‒–]/g, '-')
        .replace(/\bpoly[\s(\[-]+(?:n(?:,\s?n)?-)?/g, 'poly')
        .replace(/\b(?:nylon|polyamide|pa)[\s-]*(?=\d)/g, 'nylon ')
        .replace(/[^a-z0-9]+/g, ' ').trim() + ' ';
    }

    // Library synonyms that mean something else in a paper: a monomer, an
    // everyday word, an ant (Formica), a lab method (PAGE gel).
    var PUB_AMBIGUOUS = /^(acetal|glyme|spectra|formica|vectra|topas|maxon|radel|boltorn|halar|dgeba|dmapma|iboma|veova|bis-acrylamide|modified ppe|page gel|solvent-free gel|thiourethane|super glue|tetrafluoroethylene propylene|[dt]-\d+|(?!.*poly).*(acrylate|acrylamide|precursor|crosslinker))$/i;

    // What to search for. Each entry is a list of phrases that must ALL be
    // present: one phrase for a name, several words for a queryTerms line.
    function pubTerms(polymer) {
      var names = [polymer.name].concat(polymer.aka || []).map(function (n, i) {
        // "Polyisoprene (cis-1,4)", "PEG diamine, 2 kDa": the qualifier is this
        // library's, not something a paper prints after the name.
        n = String(n || '').replace(/["\\]/g, '').replace(/\s+\([^)]*\)$/, '').replace(/,\s*[\d.,]+ (k?Da|cSt)$/, '').trim();
        // Four letters or fewer (PLA, PS, PET) mean too many other things.
        return i && (n.replace(/[^a-z0-9]/gi, '').length < 5 || PUB_AMBIGUOUS.test(n)) ? '' : n;
      }).filter(Boolean);
      // A one-word name ("polylactide") makes the cleanest title query.
      function word(n) { return /^poly[a-z]+$/i.test(n) ? 0 : 1; }
      names.sort(function (a, b) { return word(a) - word(b); });
      var variants = [];
      names.forEach(function (n) {
        var inner = /^poly\(([a-z]{3,}[a-z ]*)\)$/i.exec(n), ny = /^nylon (\d+)(?:,(\d+))?$/i.exec(n);
        if (inner) variants.push('poly' + inner[1], 'poly' + inner[1].replace(/ /g, ''));
        if (ny) variants.push('polyamide ' + n.slice(6));
        if (ny && ny[2]) variants.push('nylon ' + ny[1] + ny[2], 'polyamide ' + ny[1] + ny[2]);
      });
      var seen = {};
      var terms = names.concat(variants).filter(function (n) {
        var k = n.toLowerCase();
        return seen[k] ? false : (seen[k] = true);
      }).slice(0, 12).map(function (n) { return [n]; });
      (polymer.queryTerms || []).forEach(function (q) {
        terms.push(q.replace(/["\\]/g, '').match(/(?:[^\s()]|\([^)]*\))+/g) || [q]);
      });
      // A telechelic's end group is the whole point of the grade.
      if (polymer.telechelic && /\bPEG\b/.test(polymer.name)) terms.push(['PEG', polymer.telechelic.endGroup]);
      return terms;
    }

    // Words that turn this name into a different polymer's: "polyethylene" +
    // glycol, "nylon 6" + 6, "poly(lactide" + co. Read from the library itself.
    function pubNextWords(name) {
      var k = pubKey(name), next = ['co', 'b', 'block', 'g', 'graft', 'alt', 'ran', 'stat'];
      (window.POLYMER_DB || []).forEach(function (p) {
        [p.name].concat(p.aka || []).forEach(function (n) {
          var nk = pubKey(n), w = nk.indexOf(k) === 0 && nk.slice(k.length).split(' ')[0];
          // The words listed here only describe the same polymer.
          if (w && next.indexOf(w) < 0 && !/^(stereocomplex|crosslinked|random|impact|high|cis|trans|diol|1)$/.test(w)) next.push(w);
        });
      });
      return next;
    }

    // Does the title name the polymer? 1 yes, 0 no, -1 it names a different
    // polymer whose name merely starts the same way.
    function pubTitleMatch(title, terms) {
      // Poly(L-lactide) is a polylactide, so try the title without the prefix too.
      var keys = [pubKey(title), pubKey(String(title).replace(/\bpoly[\s(-]*(?:d,?\s?l|l|d)-/gi, 'poly('))];
      var other = 0;
      for (var i = 0; i < terms.length; i++) {
        var parts = terms[i].parts.map(pubKey);
        for (var j = 0; j < keys.length; j++) {
          if (parts.length > 1) {
            if (parts.every(function (p) { return keys[j].indexOf(p.slice(0, -1)) >= 0; })) return 1;
            continue;
          }
          for (var at = keys[j].indexOf(parts[0]); at >= 0; at = keys[j].indexOf(parts[0], at + 1)) {
            if (terms[i].next.indexOf(keys[j].slice(at + parts[0].length).split(' ')[0]) < 0) return 1;
            other = -1;
          }
        }
      }
      return other;
    }

    function pubEuropeQuery(terms, from) {
      function field(s) { return 'TITLE_ABS:"' + s + '"'; }
      return '(' + terms.map(function (t) {
        if (t.parts.length > 1) return '(' + t.parts.map(field).join(' AND ') + ')';
        return '(' + field(t.parts[0]) + ' NOT (' + t.next.map(function (w) {
          return field(t.parts[0].replace(/\)$/, '') + ' ' + w);
        }).join(' OR ') + '))';
      }).join(' OR ') + ') AND (SRC:MED OR SRC:PMC OR SRC:AGR)' +   // journal records, not preprints or patents
        (from ? ' AND FIRST_PDATE:[' + from + ' TO 3000-12-31]' : '');
    }

    // One retry when a service says to slow down: throttling corrects itself,
    // and must not be reported as an empty literature.
    function pubGet(url, retried) {
      return Promise.race([fetch(url), new Promise(function (_, reject) {
        setTimeout(function () { reject(new Error('timeout')); }, 20000);
      })]).then(function (r) {
        if (r.status === 429 && !retried) {
          return new Promise(function (go) { setTimeout(go, 1500); }).then(function () { return pubGet(url, true); });
        }
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.json();
      });
    }

    function newPubSearch(polymer, from) {
      var terms = pubTerms(polymer).map(function (parts) {
        return { parts: parts, next: parts.length > 1 ? [] : pubNextWords(parts[0]) };
      });
      return {
        // `aim` is how many should be on screen, `shown` how many are. `early`
        // lasts until Crossref has answered, failed, or taken too long.
        terms: terms, from: from, papers: [], shown: 0, aim: 10, early: true, seen: {},
        // Crossref takes one spelling per request, so the spellings take turns.
        crossref: { queue: terms.map(function (t) { return { q: t.parts.join(' '), offset: 0 }; }), failed: false, pending: false },
        europe: { cursor: '*', total: 0, failed: false, pending: false }
      };
    }

    function pubCrossrefPage(s) {
      var turn = s.crossref.queue[0];
      if (!turn) return Promise.resolve([]);
      // `mailto` puts this in Crossref's "polite pool". It is not etiquette
      // alone: measured against the live API, an anonymous caller is capped at
      // ONE request per second and starts returning 429 on the third rapid
      // call, while a request carrying a contact address is allowed three.
      // `select` keeps a reply at 12 KB instead of 111 KB. Fewer rows would not
      // be faster: the three to six seconds are Crossref's own search.
      return pubGet('https://api.crossref.org/works?query.title=' + encodeURIComponent(turn.q) +
        '&filter=' + encodeURIComponent('type:journal-article' + (s.from ? ',from-pub-date:' + s.from : '')) +
        '&rows=100' + (turn.offset ? '&offset=' + turn.offset : '') +
        '&mailto=' + encodeURIComponent(CROSSREF_CONTACT) +
        '&select=' + encodeURIComponent('title,author,container-title,short-container-title,DOI,published,published-print,published-online')
      ).then(function (data) {
        // Crossref ranks but never filters, so only a title that names the
        // polymer counts, and a page without one retires that spelling.
        var hits = ((data.message && data.message.items) || []).map(normalizePub).filter(function (p) {
          return p && (p.named = pubTitleMatch(p.title, s.terms)) > 0;
        });
        s.crossref.queue.shift();
        turn.offset += 100;
        if (hits.length && turn.offset < 10000) s.crossref.queue.push(turn);   // 10,000 is Crossref's offset limit
        return hits;
      });
    }

    function pubEuropePage(s) {
      if (!s.europe.cursor) return Promise.resolve([]);
      return pubGet('https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json&pageSize=100&cursorMark=' +
        encodeURIComponent(s.europe.cursor) + '&query=' + encodeURIComponent(pubEuropeQuery(s.terms, s.from))
      ).then(function (data) {
        var items = (data.resultList && data.resultList.result) || [];
        s.europe.total = data.hitCount || 0;
        s.europe.cursor = items.length === 100 && data.nextCursorMark !== s.europe.cursor ? data.nextCursorMark : '';
        return items.map(normalizeEuropePub).filter(function (p) {
          return p && (p.named = pubTitleMatch(p.title, s.terms)) >= 0;
        });
      });
    }

    // Merge a page into the papers waiting to be shown. Those already on screen
    // keep their place; the rest are re-ranked.
    function addPubs(s, list) {
      var rest = s.papers.splice(s.shown);
      list.forEach(function (p, i) {
        var title = 'title:' + pubKey(p.title), doi = p.doi ? 'doi:' + p.doi.toLowerCase() : title;
        if (s.seen[title] || s.seen[doi]) return;
        s.seen[title] = s.seen[doi] = true;
        // Polymer and chemistry journals come first; within them, and within the
        // rest, a title that names the polymer beats an abstract that mentions
        // it; then venue weight minus a relevance-position penalty.
        var w = PUB_NOT_CHEMISTRY.test(p.title) ? 0 : journalWeight(p.journal);
        p.score = (w ? 200 : 0) + (p.named ? 100 : 0) + w - i / 2;
        p.core = w > 0 && p.named > 0;
        rest.push(p);
      });
      rest.sort(function (a, b) { return b.score - a.score; });
      s.papers = s.papers.concat(rest);
    }

    // How many papers may be on screen now. While Crossref, which holds most of
    // the polymer literature, is still out: at most five, core ones only.
    function pubReady(s) {
      if (!s.early) return Math.min(s.aim, s.papers.length);
      var n = s.shown;
      while (n < 5 && s.papers[n] && s.papers[n].core) n++;
      return n;
    }

    // Ask both services, each on its own clock: Europe PMC answers in about a
    // second, Crossref in three to six. Each takes up to three pages until
    // there are enough papers. `update` runs after every arrival and returns
    // false once a newer search has taken over.
    function loadPubs(s, update) {
      function pull(source, get, rounds) {
        if (source.pending || !rounds || s.papers.length >= s.aim || !(source === s.europe ? source.cursor : source.queue.length)) return;
        source.pending = true;
        source.failed = false;
        get(s).catch(function () { source.failed = true; return []; }).then(function (list) {
          source.pending = false;
          if (source === s.crossref) s.early = false;
          addPubs(s, list);
          if (update() && !source.failed) { pull(source, get, rounds - 1); update(); }
        });
      }
      pull(s.europe, pubEuropePage, 3);
      pull(s.crossref, pubCrossrefPage, 3);
    }

    function fetchPublications(polymer) {
      var list = document.getElementById('mol-pub-list');
      if (!list) return;
      var myToken = ++pubToken;                 // ignore any earlier in-flight request
      var range = PUB_RANGES.filter(function (r) { return r.id === pubRange; })[0];
      var s = newPubSearch(polymer, pubFromDate(range.days));
      list.innerHTML = '<div class="mol-pub-list"></div>' +
        '<div class="mol-pub-filter"><button type="button" class="copy-btn mol-pub-refresh"></button></div>' +
        '<div class="mol-pub-foot guide-note">Matched by name via Crossref and Europe PMC, not by structure; the PubChem / Patents links above search by structure.</div>';
      function update() {
        if (myToken !== pubToken) return false; // a newer search superseded this
        showPubs(s, polymer, range);
        return true;
      }
      list.querySelector('.mol-pub-refresh').addEventListener('click', function () {
        if (s.shown < s.aim && (s.crossref.pending || s.europe.pending)) return;   // still filling the last request
        s.aim = s.shown + 20;
        loadPubs(s, update);
        update();
      });
      var line = document.getElementById('mol-pub-count');
      line.textContent = line.style.minHeight = '';
      loadPubs(s, update);
      update();
      setTimeout(function () { if (s.early) { s.early = false; update(); } }, 8000);
    }

    // Append the papers that are ready and bring the count line and button up to date.
    function showPubs(s, polymer, range) {
      var list = document.getElementById('mol-pub-list');
      var box = list.querySelector('.mol-pub-list'), btn = list.querySelector('.mol-pub-refresh');
      var pending = s.crossref.pending || s.europe.pending;
      var page = s.papers.slice(s.shown, pubReady(s));
      box.insertAdjacentHTML('beforeend', page.map(function (p) {
        var venue = [p.journal, p.year].filter(Boolean).join(' · ');
        return '<a class="mol-pub-paper" href="' + escapeHtml(p.url) + '" target="_blank" rel="noopener noreferrer">' +
          '<span class="mol-pub-paper-title">' + escapeHtml(p.title) + '</span>' +
          '<span class="mol-pub-paper-meta">' + escapeHtml(p.author) + (p.author && venue ? ' · ' : '') +
          '<span class="mol-pub-venue">' + escapeHtml(venue) + '</span></span>' +
          '</a>';
      }).join(''));
      var firstNew = box.children[s.shown] || box.lastElementChild;
      s.shown += page.length;

      // Never shorter than it was, or losing "Still checking" would pull the papers up.
      var line = document.getElementById('mol-pub-count');
      line.style.minHeight = line.offsetHeight + 'px';
      line.textContent = pubSummary(s, polymer, range);
      var jump = document.getElementById('mol-pub-jump');
      jump.textContent = pubJumpText(s, polymer, range);
      jump.hidden = !s.papers.length;
      list.querySelector('.mol-pub-foot').hidden = !s.shown;
      var more = s.papers.length > s.shown || ((s.shown > 0 || !pending) && (s.crossref.queue.length > 0 || !!s.europe.cursor));
      btn.textContent = pending && s.shown < s.aim ? 'Loading…'
        : s.papers.length > s.shown || (s.shown > 0 && !s.crossref.failed && !s.europe.failed) ? 'Show more' : 'Try again';
      // Hiding the focused button would drop keyboard focus to the top of the page.
      if (!more && document.activeElement === btn && firstNew) firstNew.focus();
      btn.hidden = !more;
    }

    function pubBroad(s) { return s.terms.some(function (t) { return t.parts.length > 1; }); }
    function pubWithin(range) { return range.days ? ' in the ' + range.label.toLowerCase() : ''; }

    // The link beside the Results heading. No number when the total also counts
    // loose search terms: those papers are not all on this polymer.
    function pubJumpText(s, polymer, range) {
      var n = pubBroad(s) ? 0 : s.europe.total;
      return (n ? n.toLocaleString('en-US') + (n === 1 ? ' paper' : ' papers') : 'Papers') + ' on ' + polymer.name + pubWithin(range);
    }

    // The line under the heading. The only total given is Europe PMC's: Crossref's
    // own is a loose word match and says nothing about the polymer.
    function pubSummary(s, polymer, range) {
      var within = pubWithin(range);
      function names(state) {
        return [s.crossref[state] && 'Crossref', s.europe[state] && 'Europe PMC'].filter(Boolean);
      }
      var failed = names('failed'), pending = names('pending');
      var text = '', n = s.europe.total;
      if (!s.papers.length && pending.length) return 'Finding publications…';
      if (s.papers.length) {
        if (n) {
          var broad = pubBroad(s);
          text += n.toLocaleString('en-US') + (n === 1 ? ' paper' : ' papers') + ' in Europe PMC' + within +
            (broad ? (n === 1 ? ' matches' : ' match') + ' its name or search terms' : (n === 1 ? ' names' : ' name') + ' it') +
            ' in the title or abstract. ';
        }
        text += s.papers.length.toLocaleString('en-US') + ' found so far, showing ' + s.shown + '. ';
        if (pending.length) text += 'Still checking ' + pending.join(' and ') + '. ';
      } else if (failed.length < 2) {
        text = 'No journal articles that name ' + polymer.name + ' came back' + within +
          (range.days ? '. Try a wider range, or use' : '. It may be too new or too niche; use') +
          ' the PubChem, Scholar and Patents links on the match above. ';
      }
      if (failed.length === 1) text += failed[0] + ' did not answer, so some papers may be missing.';
      if (failed.length === 2) text += 'Neither Crossref nor Europe PMC answered. The search links on the match above still work.';
      return text.trim();
    }

    // Index metadata can arrive with HTML entities already baked in
    // (a journal literally containing "&amp;"). Decode to raw text here so the
    // single escapeHtml at render time doesn't double-encode it. A detached
    // textarea decodes named/numeric entities without running any markup.
    var entityDecoder = document.createElement('textarea');
    function decodeEntities(s) { entityDecoder.innerHTML = String(s); return entityDecoder.value; }

    // Titles carry inline markup (<scp>, <i>, <sub>…); strip the tags so they
    // read as plain text, and collapse the whitespace left over. A correction
    // or retraction notice is not a paper on the polymer.
    function pubTitle(s) {
      var title = decodeEntities(s || '').replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim();
      return /^\W*(correction|corrigendum|erratum|retraction|retracted|withdrawn|expression of concern)\b/i.test(title) ? '' : title;
    }

    function normalizeEuropePub(it) {
      var title = pubTitle(it.title).replace(/\.$/, '');
      if (!title) return null;
      var authors = String(it.authorString || '').replace(/\.$/, '').split(', ');
      var author = authors[0].replace(/ [A-Z-]{1,4}$/, '') + (authors.length > 1 ? ' et al.' : '');
      var journal = decodeEntities(it.journalTitle || '');
      var year = it.pubYear || String(it.firstPublicationDate || '').slice(0, 4);
      return {
        title: title, author: author, year: year, journal: journal, doi: it.doi || '',
        url: it.doi ? 'https://doi.org/' + it.doi : 'https://europepmc.org/article/' + it.source + '/' + it.id
      };
    }

    function normalizePub(it) {
      var title = pubTitle(it.title && it.title[0]);
      if (!title) return null;
      var doi = it.DOI || '';
      // Prefer the full journal name for readability; the short form is often a
      // cryptic registered abbreviation ("pk"), so only fall back to it.
      var journal = decodeEntities((it['container-title'] && it['container-title'][0]) ||
        (it['short-container-title'] && it['short-container-title'][0]) || '');
      var dateParts =
        (it.published && it.published['date-parts']) ||
        (it['published-print'] && it['published-print']['date-parts']) ||
        (it['published-online'] && it['published-online']['date-parts']) || [[]];
      var year = dateParts[0] && dateParts[0][0] ? dateParts[0][0] : '';
      var author = '';
      if (it.author && it.author.length) {
        var a0 = it.author[0];
        author = (a0.family || a0.name || '') + (it.author.length > 1 ? ' et al.' : '');
      }
      // journalWeight() also ranks by the journal name.
      return { title: title, author: author, year: year, journal: journal, doi: doi, url: doi ? 'https://doi.org/' + doi : (it.URL || '#') };
    }

    // ---------- SMILES in/out and structure clean-up ----------
    // Both directions ride on RDKit: paste a SMILES and it lands on the canvas
    // with computed 2D coordinates; copy turns the canvas back into a
    // canonical SMILES or InChI for pasting into PubChem, SciFinder, or a
    // manuscript. Clean-up rewrites the current drawing's coordinates with
    // RDKit's ideal geometry, ChemDraw-style.
    // RDKit writes a [*] attachment point as element "R" (also "R#" / "R1"…)
    // in the molblock. Map those to the editor's own "*" chain-end atom so a
    // loaded repeat unit uses the same representation as the bracket tool and
    // the reference database, instead of an unknown element with no mass.
    // Real two-letter elements starting with R (Rb, Rh, Ru, Re, Ra, Rn, Rf…)
    // are left alone.
    function normalizeDummy(el) {
      if (el === '*' || el === 'R' || el === 'R#' || /^R\d+$/.test(el)) return '*';
      return el;
    }

    function parseMolblockToEditor(mb) {
      var lines = mb.split('\n');
      if (lines.length < 4) return null;
      var nA = parseInt(lines[3].slice(0, 3), 10), nB = parseInt(lines[3].slice(3, 6), 10);
      if (isNaN(nA) || isNaN(nB) || lines.length < 4 + nA + nB) return null;
      var rawAtoms = [], rawBonds = [], charges = {};
      for (var i = 0; i < nA; i++) {
        var L = lines[4 + i];
        rawAtoms.push({ x: parseFloat(L.slice(0, 10)), y: parseFloat(L.slice(10, 20)), el: normalizeDummy(L.slice(31, 34).trim()) });
      }
      for (var j = 0; j < nB; j++) {
        var Lb = lines[4 + nA + j];
        rawBonds.push({ a: parseInt(Lb.slice(0, 3), 10), b: parseInt(Lb.slice(3, 6), 10), order: parseInt(Lb.slice(6, 9), 10) });
      }
      lines.forEach(function (L) {
        if (L.indexOf('M  CHG') !== 0) return;
        var n = parseInt(L.slice(6, 9), 10) || 0;
        for (var k = 0; k < n; k++) {
          var ai = parseInt(L.slice(9 + k * 8, 13 + k * 8), 10);
          var q = parseInt(L.slice(13 + k * 8, 17 + k * 8), 10);
          if (!isNaN(ai) && !isNaN(q)) charges[ai] = q;
        }
      });
      return { atoms: rawAtoms, bonds: rawBonds, charges: charges };
    }

    // Canvas placement for parsed molblock coordinates: scale so the median
    // bond matches the editor's bond length (clamped so the whole structure
    // fits), center it, and flip y (molblock y points up, canvas y down).
    function fitParsedCoords(parsed, target) {
      target = target || canvas;
      var lens = parsed.bonds.map(function (b) {
        var p = parsed.atoms[b.a - 1], q = parsed.atoms[b.b - 1];
        return Math.sqrt((p.x - q.x) * (p.x - q.x) + (p.y - q.y) * (p.y - q.y));
      }).filter(function (l) { return l > 0.01; }).sort(function (x, y) { return x - y; });
      var unit = lens.length ? lens[Math.floor(lens.length / 2)] : 1.5;
      var scale = BOND_LEN / unit;
      var xs = parsed.atoms.map(function (a) { return a.x; });
      var ys = parsed.atoms.map(function (a) { return a.y; });
      var w = Math.max.apply(null, xs) - Math.min.apply(null, xs);
      var h = Math.max.apply(null, ys) - Math.min.apply(null, ys);
      if (w > 0) scale = Math.min(scale, (target.width - 70) / w);
      if (h > 0) scale = Math.min(scale, (target.height - 70) / h);
      var cx0 = (Math.min.apply(null, xs) + Math.max.apply(null, xs)) / 2;
      var cy0 = (Math.min.apply(null, ys) + Math.max.apply(null, ys)) / 2;
      return parsed.atoms.map(function (a) {
        return {
          x: target.width / 2 + (a.x - cx0) * scale,
          y: target.height / 2 - (a.y - cy0) * scale
        };
      });
    }

    var smilesStatusEl = document.getElementById('mol-smiles-status');
    function smilesNote(msg) { if (smilesStatusEl) smilesStatusEl.textContent = msg; }

    // Lay a linear-backbone repeat unit out the textbook way: the chain between
    // the two "*" ends runs as a horizontal zigzag, and each pendant drops off
    // it, so polystyrene reads as a backbone with the phenyl hanging straight
    // down instead of RDKit's arbitrary fold. Pendant shapes (rings, ester
    // arms) are lifted straight from RDKit's coordinates and rigidly rotated
    // onto the backbone, so their geometry stays correct. Returns false when the
    // repeat unit isn't a simple chain (a ring sits in the backbone, e.g. PET),
    // so the caller can fall back to orientRepeatUnit. Rewrites parsed.atoms in
    // place, in the molblock frame fitParsedCoords expects (y up).
    // `ends` overrides how the two ends of the chain are found. A repeat unit
    // marks them with "*"; a depiction has no "*" at all, so it names them in
    // its data instead - the longest path through JEFFAMINE D-230 is a tie
    // between amine-to-amine and methyl-to-methyl, and the wrong choice lays
    // the methyls along the backbone with the amines hanging off the side.
    function layoutRepeatUnit(parsed, ends) {
      var A = parsed.atoms, BND = parsed.bonds, n = A.length;
      function sub(p, q) { return { x: p.x - q.x, y: p.y - q.y }; }
      function nrm(p) { var m = Math.hypot(p.x, p.y) || 1; return { x: p.x / m, y: p.y / m }; }
      function rot(p, a) { var c = Math.cos(a), s = Math.sin(a); return { x: p.x * c - p.y * s, y: p.x * s + p.y * c }; }

      var stars = [];
      if (ends && ends.length === 2) stars = ends.slice();
      else for (var i = 0; i < n; i++) if (A[i].el === '*') stars.push(i);
      if (stars.length !== 2 || stars[0] === stars[1]) return false;
      var adj = []; for (i = 0; i < n; i++) adj.push([]);
      BND.forEach(function (bd) { var a = bd.a - 1, b = bd.b - 1; adj[a].push(b); adj[b].push(a); });

      // Shortest path between the two chain ends is the backbone.
      var prev = new Array(n).fill(-1), seen = new Array(n).fill(false), q = [stars[0]];
      seen[stars[0]] = true;
      while (q.length) {
        var u = q.shift();
        if (u === stars[1]) break;
        adj[u].forEach(function (v) { if (!seen[v]) { seen[v] = true; prev[v] = u; q.push(v); } });
      }
      if (!seen[stars[1]]) return false;
      var backbone = []; for (var c = stars[1]; c !== -1; c = prev[c]) backbone.unshift(c);
      var isBk = new Array(n).fill(false), posInBk = {};
      backbone.forEach(function (b, k) { isBk[b] = true; posInBk[b] = k; });
      // A chord between non-consecutive backbone atoms means a ring rides in the
      // backbone; hand those to the generic layout instead.
      var bail = false;
      BND.forEach(function (bd) {
        var a = bd.a - 1, b = bd.b - 1;
        if (isBk[a] && isBk[b] && Math.abs(posInBk[a] - posInBk[b]) !== 1) bail = true;
      });
      if (bail) return false;

      var Lb = BOND_LEN, dx = Lb * Math.cos(Math.PI / 6), dyv = Lb * Math.sin(Math.PI / 6);
      var P = {};                        // index -> {x, y} in a y-down working frame
      backbone.forEach(function (idx, k) { P[idx] = { x: k * dx, y: (k % 2) * dyv }; });
      function rd(i) { return { x: A[i].x, y: -A[i].y }; }   // RDKit coords, y-down

      // Everything hanging off a backbone atom (a pendant subtree); null if it
      // loops back to another backbone atom (a ring bridging the chain).
      function pendantGroup(start, root) {
        var stack = [start], group = [], ok = true, ls = {}; ls[start] = true;
        while (stack.length) {
          var x = stack.pop(); group.push(x);
          for (var j = 0; j < adj[x].length; j++) {
            var v = adj[x][j];
            if (v === root) continue;
            if (isBk[v]) { ok = false; continue; }
            if (!ls[v]) { ls[v] = true; stack.push(v); }
          }
        }
        return ok ? group : null;
      }

      for (var bi = 0; bi < backbone.length; bi++) {
        var Bx = backbone[bi];
        if (A[Bx].el === '*') continue;                 // no pendants on chain ends
        var gsum = { x: 0, y: 0 };
        adj[Bx].forEach(function (v) {
          if (isBk[v]) { var d = nrm(sub(P[v], P[Bx])); gsum.x += d.x; gsum.y += d.y; }
        });
        var outward = nrm({ x: -gsum.x, y: -gsum.y });
        if (!isFinite(outward.x) || (outward.x === 0 && outward.y === 0)) outward = { x: 0, y: 1 };
        var pend = adj[Bx].filter(function (v) { return !isBk[v]; });
        if (!pend.length) continue;
        // Collect each pendant's whole subtree up front so direction slots can
        // be handed out by size.
        var pgroups = [];
        for (var pj = 0; pj < pend.length; pj++) {
          var g = pendantGroup(pend[pj], Bx);
          if (g === null) return false;                  // ring bridges the backbone
          pgroups.push({ atom: pend[pj], group: g });
        }
        var dirs;
        if (pgroups.length === 1) dirs = [outward];
        else if (pgroups.length === 2) {
          // Textbook vinyl convention (PMMA): the two substituents on one
          // backbone carbon sit on opposite sides of the chain, methyl up and
          // ester down, not fanned to the same side. The bulkier subtree takes
          // the outward slot; the end-of-layout mirror then settles it below
          // the chain with the small group pointing up.
          pgroups.sort(function (a, b) { return b.group.length - a.group.length; });
          dirs = [outward, { x: -outward.x, y: -outward.y }];
        } else {
          dirs = []; for (var pk = 0; pk < pgroups.length; pk++) dirs.push(rot(outward, (pk - (pgroups.length - 1) / 2) * 0.7));
        }
        for (pj = 0; pj < pgroups.length; pj++) {
          var Q = pgroups[pj].atom;
          var group = pgroups[pj].group;
          var dir = dirs[Math.min(pj, dirs.length - 1)];
          var vrd = sub(rd(Q), rd(Bx));
          var rdLen = Math.hypot(vrd.x, vrd.y) || 1;
          var scale = Lb / rdLen;
          var rotAng = Math.atan2(dir.y, dir.x) - Math.atan2(vrd.y, vrd.x);
          var ca = Math.cos(rotAng), sa = Math.sin(rotAng);
          group.forEach(function (a) {
            var rel = sub(rd(a), rd(Bx));
            P[a] = { x: P[Bx].x + (rel.x * ca - rel.y * sa) * scale, y: P[Bx].y + (rel.x * sa + rel.y * ca) * scale };
          });
        }
      }
      for (i = 0; i < n; i++) if (!P[i]) return false;

      // Mirror so the bulk of the pendants hangs below the chain, matching the
      // usual polymer drawing (phenyl down, not up).
      var bkY = 0; backbone.forEach(function (b) { bkY += P[b].y; }); bkY /= backbone.length;
      var pSum = 0, pCount = 0;
      for (i = 0; i < n; i++) if (!isBk[i]) { pSum += P[i].y; pCount++; }
      if (pCount && pSum / pCount < bkY) for (i = 0; i < n; i++) P[i].y = 2 * bkY - P[i].y;

      for (i = 0; i < n; i++) { A[i].x = P[i].x; A[i].y = -P[i].y; }   // back to y-up
      return true;
    }

    // Orient a two-ended repeat unit so its "*" chain ends lie on a horizontal
    // axis, left end first. RDKit's generic 2D layout can fold the backbone so
    // both ends point the same way (its polystyrene puts both "*" on the right),
    // which then collapses a left/right repeat-unit bracket onto a sliver of the
    // chain. Rotating onto the star-star axis lays the backbone across the
    // middle with pendants above/below, the way a repeat unit is drawn, so the
    // bracket spans the whole unit. Mutates parsed.atoms in place; a no-op
    // unless the drawing has exactly two "*" atoms.
    function orientRepeatUnit(parsed) {
      var starIdx = [];
      parsed.atoms.forEach(function (a, i) { if (a.el === '*') starIdx.push(i); });
      if (starIdx.length !== 2) return;
      var s0 = parsed.atoms[starIdx[0]], s1 = parsed.atoms[starIdx[1]];
      var dx = s1.x - s0.x, dy = s1.y - s0.y;
      if (Math.sqrt(dx * dx + dy * dy) < 1e-6) return;
      var ang = Math.atan2(dy, dx), cos = Math.cos(-ang), sin = Math.sin(-ang);
      var cx = 0, cy = 0;
      parsed.atoms.forEach(function (a) { cx += a.x; cy += a.y; });
      cx /= parsed.atoms.length; cy /= parsed.atoms.length;
      parsed.atoms.forEach(function (a) {
        var x = a.x - cx, y = a.y - cy;
        a.x = cx + x * cos - y * sin;
        a.y = cy + x * sin + y * cos;
      });
      // Ensure the first "*" ends up on the left; mirror horizontally if not.
      if (parsed.atoms[starIdx[0]].x > parsed.atoms[starIdx[1]].x) {
        parsed.atoms.forEach(function (a) { a.x = 2 * cx - a.x; });
      }
    }

    // How badly a candidate layout runs into itself: non-bonded atoms sitting on
    // top of each other, plus bonds crossing. Measured in units of the drawing's
    // own median bond length, so the two candidates can be compared even though
    // one comes back in RDKit's units and the other in canvas pixels.
    function layoutCrowding(parsed) {
      var A = parsed.atoms, B = parsed.bonds;
      if (!B.length) return 0;
      var lens = B.map(function (b) {
        return Math.hypot(A[b.a - 1].x - A[b.b - 1].x, A[b.a - 1].y - A[b.b - 1].y);
      }).sort(function (p, q) { return p - q; });
      var unit = lens[Math.floor(lens.length / 2)] || 1;
      var bonded = {};
      B.forEach(function (b) { bonded[b.a + '-' + b.b] = 1; bonded[b.b + '-' + b.a] = 1; });
      var lim = unit * 0.75, hits = 0, i, j;
      for (i = 0; i < A.length; i++) {
        for (j = i + 1; j < A.length; j++) {
          if (bonded[(i + 1) + '-' + (j + 1)]) continue;
          if (Math.hypot(A[i].x - A[j].x, A[i].y - A[j].y) < lim) hits++;
        }
      }
      // Crossed bonds read as badly as overlapping atoms, and a folded-back
      // pendant arm usually produces them before it produces true overlaps.
      function crosses(p1, p2, p3, p4) {
        function side(a, b, c) { return (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x); }
        var d1 = side(p3, p4, p1), d2 = side(p3, p4, p2), d3 = side(p1, p2, p3), d4 = side(p1, p2, p4);
        return ((d1 > 0) !== (d2 > 0)) && ((d3 > 0) !== (d4 > 0));
      }
      for (i = 0; i < B.length; i++) {
        for (j = i + 1; j < B.length; j++) {
          var b1 = B[i], b2 = B[j];
          if (b1.a === b2.a || b1.a === b2.b || b1.b === b2.a || b1.b === b2.b) continue;
          if (crosses(A[b1.a - 1], A[b1.b - 1], A[b2.a - 1], A[b2.b - 1])) hits++;
        }
      }
      return hits;
    }

    // Rescale a laid-out unit so one bond spans BOND_LEN, whichever layout
    // produced it. Anything that places several units side by side has to do
    // this first, or it is adding pixel offsets to RDKit-scale coordinates.
    function normalizeBondScale(parsed) {
      var A = parsed.atoms;
      var lens = parsed.bonds.map(function (b) {
        var p = A[b.a - 1], q = A[b.b - 1];
        return Math.hypot(p.x - q.x, p.y - q.y);
      }).filter(function (l) { return l > 1e-6; }).sort(function (x, y) { return x - y; });
      if (!lens.length) return;
      var k = BOND_LEN / lens[Math.floor(lens.length / 2)];
      if (!isFinite(k) || Math.abs(k - 1) < 1e-6) return;
      A.forEach(function (a) { a.x *= k; a.y *= k; });
    }

    // layoutRepeatUnit draws the textbook picture - backbone horizontal, pendants
    // hanging off it - by lifting each pendant's shape from RDKit and rotating it
    // rigidly outward. That is right for a vinyl polymer with a small side group,
    // but a bottlebrush's pendant is a whole chain, and swinging it onto the
    // backbone normal can fold it back through itself. So build both candidates,
    // count how badly each runs into itself, and keep the cleaner one; ties go to
    // the horizontal backbone, which leaves every structure that already drew
    // well exactly as it was.
    // Turn a drawing so a named pair of bonds lies on a horizontal axis, the
    // first on the left. layoutBest orients a repeat unit by its two "*" chain
    // ends; a DEPICTION has none - it is a finished molecule - so both layout
    // routines bail out and it keeps whatever angle RDKit happened to produce.
    // That is why the brackets on a telechelic met their bonds at unrelated
    // angles and did not read as a pair. The bracket's own two cut bonds are
    // the axis a polymer is conventionally drawn along, so use those.
    function orientByCuts(parsed, srcAtoms, cuts) {
      var idxOf = {};
      srcAtoms.forEach(function (a, i) { idxOf[a.id] = i; });
      var mid = cuts.map(function (c) {
        var p = parsed.atoms[idxOf[c[0]]], q = parsed.atoms[idxOf[c[1]]];
        if (!p || !q) return null;
        return { x: (p.x + q.x) / 2, y: (p.y + q.y) / 2 };
      });
      if (!mid[0] || !mid[1]) return;
      var dx = mid[1].x - mid[0].x, dy = mid[1].y - mid[0].y;
      if (Math.hypot(dx, dy) < 1e-6) return;
      var ang = Math.atan2(dy, dx), cos = Math.cos(-ang), sin = Math.sin(-ang);
      var cx = 0, cy = 0;
      parsed.atoms.forEach(function (a) { cx += a.x; cy += a.y; });
      cx /= parsed.atoms.length; cy /= parsed.atoms.length;
      parsed.atoms.forEach(function (a) {
        var x = a.x - cx, y = a.y - cy;
        a.x = cx + x * cos - y * sin;
        a.y = cy + x * sin + y * cos;
      });
    }

    function layoutBest(parsed) {
      var rdkit = parsed.atoms.map(function (a) { return { x: a.x, y: a.y }; });
      function restore() { parsed.atoms.forEach(function (a, i) { a.x = rdkit[i].x; a.y = rdkit[i].y; }); }

      if (!layoutRepeatUnit(parsed)) { restore(); orientRepeatUnit(parsed); return; }
      var zig = parsed.atoms.map(function (a) { return { x: a.x, y: a.y }; });
      var zigCrowd = layoutCrowding(parsed);
      if (zigCrowd === 0) return;

      restore();
      orientRepeatUnit(parsed);
      // Fewer collisions wins, and a tie goes to the textbook backbone. Nothing
      // else: an earlier version also preferred whichever drew bigger, which was
      // wrong twice over. It depended on the canvas size, so the same polymer
      // drew differently in different windows; and RDKit's layout can leave both
      // chain ends low and close together, which puts the bracket bars in a
      // huddle at one corner with the repeat unit sitting outside them. The
      // horizontal backbone is what makes a polymer bracket read correctly, so
      // it is only given up for a drawing that genuinely collides less.
      if (layoutCrowding(parsed) < zigCrowd) return;
      parsed.atoms.forEach(function (a, i) { a.x = zig[i].x; a.y = zig[i].y; });
    }

    // One bracket bar, sitting on the bond it cuts. "ax,ay" is the bar's own
    // direction and "tx,ty" the way its ticks turn. A main-chain bracket keeps
    // upright bars even where the backbone zigzags, because that is how the
    // notation is drawn and turning them to each bond makes the pair look
    // crooked. A side chain has no such axis to follow, so its bars are set
    // across the bond instead, which is right at whatever angle it runs.
    // The bracket geometry itself lives in bracket-geometry.js, DOM-free, so
    // scripts/check-bracket-geometry.js can exercise it over a sweep of bond
    // angles in Node. These three are thin adapters that hand it the editor's
    // current atoms and bonds; the call sites are unchanged.
    //
    // BAR_OUT slides each bar along its bond away from the unit. The midpoint is
    // the crowded end whenever the bond leaves a ring - which is exactly when
    // the clipper has least room - so a small outward bias buys clearance
    // without touching the clipper's floor, and the floor is what stops a bar
    // slicing through a neighbouring bond.
    var BAR_OUT = 0.16;
    var BAR_FLOOR_FRAC = 0.22;

    function barOnBond(outside, inside, upright, bias) {
      return BG.barOnBond(outside, inside, upright, bias === undefined ? BAR_OUT : bias);
    }

    function clearRun(px, py, dx, dy, want, cutA, cutB) {
      return BG.clearRun(atoms, bonds, px, py, dx, dy, want, cutA, cutB);
    }

    function clipBarHalf(bar, want) {
      return BG.clipBarHalf(atoms, bonds, bar, want, BOND_LEN * BAR_FLOOR_FRAC);
    }

    // A repeat unit marked by two "*" chain ends gets a cosmetic bracket. Put
    // the two vertical bars ON the bonds that leave the unit (each "*"-to-
    // backbone bond), the way a polymer bracket is drawn, instead of boxing the
    // atom cloud: a wide pendant group (PNIPAM's isopropylamide, say) otherwise
    // shoves a bounding box out past the "*" atoms. Each bar starts at its
    // crossing bond's midpoint, then only moves outward if a pendant atom pokes
    // past it — so a clean backbone keeps its bars on the bonds while a splayed
    // ring (polystyrene's phenyl) still ends up fully enclosed. The height spans
    // the whole unit. Returns null if the drawing isn't a clean two-ended unit,
    // so the caller leaves the bracket off. Runs after orientRepeatUnit, which
    // lays the backbone horizontal so pendants fall above/below, not across a bar.
    // Every atom reachable from one atom, as an id map. A repeat unit has to be
    // ONE connected fragment: two separate pieces carrying one open end each are
    // not a repeat unit, however much the pair looks like one on screen.
    function fragmentOf(startId) {
      var seen = {}, stack = [startId];
      seen[startId] = true;
      while (stack.length) {
        var id = stack.pop();
        for (var i = 0; i < bonds.length; i++) {
          var b = bonds[i], other = null;
          if (b.a === id) other = b.b;
          else if (b.b === id) other = b.a;
          else continue;
          if (!seen[other]) { seen[other] = true; stack.push(other); }
        }
      }
      return seen;
    }

    function fragmentCount() {
      var seen = {}, n = 0;
      atoms.forEach(function (a) {
        if (seen[a.id]) return;
        n++;
        var f = fragmentOf(a.id);
        Object.keys(f).forEach(function (k) { seen[k] = true; });
      });
      return n;
    }

    // Split a list of atoms into its connected pieces.
    //
    // Needed because adding the formulas of separate molecules together yields
    // something that is not a molecule. A drawn propane beside a drawn propanol
    // was reported as one structure, C6H16O at 104.19 g/mol - a hydrogen pair
    // past the saturated limit for six carbons, with a degree of unsaturation
    // of -1. The number was right for the atoms on the canvas and wrong about
    // what they were, and nothing on screen said there were two of them.
    function connectedPieces(list) {
      var seen = {}, out = [];
      list.forEach(function (a) {
        if (seen[a.id]) return;
        var f = fragmentOf(a.id);
        Object.keys(f).forEach(function (k) { seen[k] = true; });
        out.push(list.filter(function (x) { return f[x.id]; }));
      });
      return out;
    }

    function repeatUnitBracket() {
      var stars = atoms.filter(function (a) { return a.el === '*'; });
      var core = atoms.filter(function (a) { return a.el !== '*'; });
      if (stars.length !== 2 || !core.length) return null;
      // Both open ends must sit on the same fragment. Without this, the image
      // recogniser returning two disconnected pieces with one "*" each was
      // bracketed and announced as "a repeat unit with two attachment points",
      // and then searched as though it were one.
      if (!fragmentOf(stars[0].id)[stars[1].id]) return null;
      function neighborOf(star) {
        for (var i = 0; i < bonds.length; i++) {
          if (bonds[i].a === star.id) return atomById(bonds[i].b);
          if (bonds[i].b === star.id) return atomById(bonds[i].a);
        }
        return null;
      }
      var nA = neighborOf(stars[0]), nB = neighborOf(stars[1]);
      if (!nA || !nB) return null;
      var barsRU = [barOnBond(stars[0], nA, true), barOnBond(stars[1], nB, true)];
      // Each bar sits at the midpoint of a "*"-to-backbone bond, so it crosses
      // that bond the way a polymer bracket does. The height is deliberately
      // small: just enough to span the two crossing points (plus a little), so
      // pendant groups hang below the bracket instead of being boxed in. The
      // "repeat unit" readout reads the "*" atoms, not this box, so a compact
      // bracket doesn't change what the unit is.
      var crossA = { x: (stars[0].x + nA.x) / 2, y: (stars[0].y + nA.y) / 2 };
      var crossB = { x: (stars[1].x + nB.x) / 2, y: (stars[1].y + nB.y) / 2 };
      var yc = (crossA.y + crossB.y) / 2;
      var halfH = Math.max(BOND_LEN * 0.6, Math.abs(crossA.y - crossB.y) / 2 + BOND_LEN * 0.4);
      return {
        x1: Math.min(crossA.x, crossB.x),
        x2: Math.max(crossA.x, crossB.x),
        y1: yc - halfH,
        y2: yc + halfH,
        bars: barsRU
      };
    }

    // Tight cosmetic bracket for an explicit atom-id set: two bars on the bonds
    // that cross the set's boundary (the backbone entering/leaving), with a small
    // height so pendant groups hang outside. Returns null unless exactly two
    // bonds cross. Shared by the drawn-bracket snap and the copolymer loader.
    function tightBracketForIds(idSet) {
      var crossings = [], barsT = [];
      bonds.forEach(function (b) {
        var ain = !!idSet[b.a], bin = !!idSet[b.b];
        if (ain === bin) return;
        var ia = atomById(ain ? b.a : b.b), ea = atomById(ain ? b.b : b.a);
        // INWARD bias here, the opposite of a repeat-unit bracket. Two adjacent
        // blocks share their junction bond, so each puts a bar on it. Biased
        // outward, each bar slides away from its own block and the two cross:
        // the left block's closing bar ends up to the RIGHT of the right
        // block's opening bar, which draws "[ ]" where "] [" belongs. Measured
        // on polystyrene-b-polyisoprene, where the two bars on the shared bond
        // sat at x = 467 and x = 442. Biasing each toward its own block keeps
        // them in order and separates them at the same time.
        if (ia && ea) { crossings.push({ x: (ia.x + ea.x) / 2, y: (ia.y + ea.y) / 2 }); barsT.push(barOnBond(ea, ia, true, -BAR_OUT)); }
      });
      if (crossings.length !== 2) return null;
      var a = crossings[0], b2 = crossings[1];
      var yc = (a.y + b2.y) / 2;
      var halfH = Math.max(BOND_LEN * 0.6, Math.abs(a.y - b2.y) / 2 + BOND_LEN * 0.4);
      return { x1: Math.min(a.x, b2.x), x2: Math.max(a.x, b2.x), y1: yc - halfH, y2: yc + halfH, bars: barsT };
    }

    // The same thing for a unit that does not run left-to-right. Upright bars in
    // a box only separate a repeat unit when its chain is roughly horizontal; a
    // bottlebrush's pendant chain climbs diagonally, and there the box clips the
    // atom at the far end off the unit (the terminal O of an oxyethylene, which
    // would then read as ethylene). So each bar is drawn across the bond it cuts
    // instead, which is right at any angle. The box is kept as the unit's bounds
    // for panning and for fitting the canvas; extractRepeatUnit reads atomIds.
    function angledBracketForIds(idSet) {
      var bars = [], xs = [], ys = [];
      bonds.forEach(function (b) {
        var ain = !!idSet[b.a], bin = !!idSet[b.b];
        if (ain === bin) return;
        var ia = atomById(ain ? b.a : b.b), ea = atomById(ain ? b.b : b.a);
        if (!ia || !ea) return;
        bars.push(barOnBond(ea, ia, false));
      });
      if (bars.length !== 2) return null;
      atoms.forEach(function (at) { if (idSet[at.id]) { xs.push(at.x); ys.push(at.y); } });
      if (!xs.length) return null;
      bars.forEach(function (bar) { xs.push(bar.x); ys.push(bar.y); });
      return {
        x1: Math.min.apply(null, xs) - 6, x2: Math.max.apply(null, xs) + 6,
        y1: Math.min.apply(null, ys) - 6, y2: Math.max.apply(null, ys) + 6,
        bars: bars
      };
    }

    // Shrink a hand-dragged bracket box onto the repeat unit's backbone bonds so
    // a bracketed block reads like a proper polymer bracket (bars on the bonds,
    // pendants hanging out). Falls back to the drawn box when the enclosed region
    // isn't a clean two-ended unit, which still searches correctly.
    function snapBracketTight(rect) {
      var x1 = Math.min(rect.x1, rect.x2), x2 = Math.max(rect.x1, rect.x2);
      var y1 = Math.min(rect.y1, rect.y2), y2 = Math.max(rect.y1, rect.y2);
      var idSet = {};
      atoms.forEach(function (a) { if (a.x >= x1 && a.x <= x2 && a.y >= y1 && a.y <= y2) idSet[a.id] = true; });
      var tight = tightBracketForIds(idSet);
      // Only adopt the tight bracket if it still extracts to a clean two-ended
      // unit. A ring pendant (phenyl) gets re-absorbed and stays valid; an
      // acyclic pendant (methyl, ester) would poke out and add a spurious end,
      // so there we keep the drawn box, which already encloses it.
      if (!tight) return rect;
      return extractRepeatUnit(tight).boundaryCount === 2 ? tight : rect;
    }

    // The main chain is the path between the two open ends. Returns the ids on
    // it, or null when the drawing has no two chain ends to define one.
    function mainChainIds() {
      var stars = atoms.filter(function (a) { return a.el === '*'; });
      if (stars.length !== 2) return null;
      var adj = {};
      atoms.forEach(function (a) { adj[a.id] = []; });
      bonds.forEach(function (b) {
        if (adj[b.a]) adj[b.a].push(b.b);
        if (adj[b.b]) adj[b.b].push(b.a);
      });
      var prev = {}, seen = {}, q = [stars[0].id];
      seen[stars[0].id] = true;
      while (q.length) {
        var u = q.shift();
        if (u === stars[1].id) break;
        adj[u].forEach(function (v) { if (!seen[v]) { seen[v] = true; prev[v] = u; q.push(v); } });
      }
      if (!seen[stars[1].id]) return null;
      var path = {};
      for (var c = stars[1].id; c !== undefined; c = prev[c]) path[c] = true;
      return path;
    }

    // Turn a dragged box into the right kind of bracket. A second bracket used to
    // mean a second block without asking where it sat, so there was no way to
    // draw a bottlebrush: its pendant repeat is not another block further along
    // the chain. A bracket whose atoms all lie OFF the main chain is a side
    // chain, and the drawing already says which that is - no extra tool or mode
    // needed, just where the user dragged the box.
    function makeDrawnBracket(rect) {
      var x1 = Math.min(rect.x1, rect.x2), x2 = Math.max(rect.x1, rect.x2);
      var y1 = Math.min(rect.y1, rect.y2), y2 = Math.max(rect.y1, rect.y2);
      var idSet = {}, count = 0;
      atoms.forEach(function (a) {
        if (a.el === '*') return;
        if (a.x >= x1 && a.x <= x2 && a.y >= y1 && a.y <= y2) { idSet[a.id] = true; count++; }
      });
      var main = mainChainIds();
      var offMain = !!main && count > 0 && Object.keys(idSet).every(function (id) { return !main[id]; });
      if (offMain) {
        var ang = angledBracketForIds(idSet);
        // Only a unit the chain enters once and leaves once can carry a bracket;
        // anything else (a box over a branch point, or over a whole end group)
        // falls through to the ordinary block bracket rather than being drawn as
        // a repeat it is not.
        if (ang) {
          ang.atomIds = idSet;
          ang.role = 'sidechain';
          return ang;
        }
      }
      var box = snapBracketTight(rect);
      if (main && count > 0) box.role = 'backbone';
      return box;
    }

    // Subscripts only mean anything once a side chain is in the picture: until
    // then the brackets are blocks and the existing positional lettering applies.
    function labelDrawnBrackets() {
      if (!brackets.some(function (r) { return r.role === 'sidechain'; })) return;
      var m = 0, n = 0;
      brackets.forEach(function (r) {
        if (r.role === 'sidechain') { n++; r.label = n > 1 ? 'n' + n : 'n'; }
        else { m++; r.label = m > 1 ? 'm' + m : 'm'; }
      });
    }

    // Read double-bond geometry off the laid-out drawing. "cis" here means the
    // two ranking substituents sit on the SAME side of the double bond, which
    // for a polymer repeat unit is the chain on both ends - cis-1,4-polyisoprene
    // in the sense a polymer chemist means it, and CIP Z as well, because the
    // chain outranks the hydrogen or methyl it competes with.
    //
    // Only ever called on a SMILES that actually wrote "/" or "\": RDKit lays
    // an unspecified C=C out in a zigzag like any other, so deriving geometry
    // from coordinates unasked would invent a trans that the input never
    // claimed - and silently turn "which polybutadiene?" into a wrong answer.
    function geomOf(atomList, bondList, bond) {
      if (bond.order !== 2 || inSameRing(atomList, bondList, bond)) return null;
      var by = {};
      atomList.forEach(function (a) { by[a.id] = a; });
      var a1 = by[bond.a], a2 = by[bond.b];
      if (!a1 || !a2) return null;
      // Which branch off this alkene carbon is the CHAIN. Not CIP: "cis-1,4-
      // polyisoprene" and "trans-1,4-polychloroprene" both name where the
      // BACKBONE goes, and for chloroprene those two answers disagree, because
      // chlorine outranks carbon and CIP would call the backbone-cis polymer E.
      // Naming it after the priority rule instead of the chain would have
      // printed "trans" on the cis structure. So: the branch that reaches a
      // chain end wins, and failing that the branch that carries more of the
      // molecule.
      function branch(centre, other) {
        var cands = [];
        bondList.forEach(function (nb) {
          if (nb === bond) return;
          var o = nb.a === centre.id ? by[nb.b] : (nb.b === centre.id ? by[nb.a] : null);
          if (o && o.id !== other.id) cands.push(o);
        });
        if (cands.length === 1) return cands[0];
        if (!cands.length) return null;
        var scored = cands.map(function (o) { return { at: o, s: reach(o, centre.id) }; });
        scored.sort(function (x, y) {
          return (y.s.star - x.s.star) || (y.s.n - x.s.n);
        });
        // Equally sized, equally star-free branches are equivalent substituents,
        // and then the double bond has no cis or trans to state.
        if (scored[0].s.star === scored[1].s.star && scored[0].s.n === scored[1].s.n) return null;
        return scored[0].at;
      }
      // Size of the branch hanging off `from`, and whether it reaches a chain
      // end, walking away from `blocked` (the alkene carbon).
      function reach(from, blocked) {
        var seen = {}, stack = [from.id], n = 0, star = 0;
        seen[blocked] = 1; seen[from.id] = 1;
        while (stack.length) {
          var cur = stack.pop();
          n++;
          if (by[cur] && by[cur].el === '*') star = 1;
          bondList.forEach(function (nb) {
            var o = nb.a === cur ? nb.b : (nb.b === cur ? nb.a : null);
            if (o != null && !seen[o]) { seen[o] = 1; stack.push(o); }
          });
        }
        return { n: n, star: star };
      }
      var r1 = branch(a1, a2), r2 = branch(a2, a1);
      if (!r1 || !r2) return null;
      var ux = a2.x - a1.x, uy = a2.y - a1.y;
      var s1 = ux * (r1.y - a1.y) - uy * (r1.x - a1.x);
      var s2 = ux * (r2.y - a2.y) - uy * (r2.x - a2.x);
      if (!s1 || !s2) return null;
      return (s1 > 0) === (s2 > 0) ? 'cis' : 'trans';
    }

    function geomFromPositions(bond) { return geomOf(atoms, bonds, bond); }

    // Geometry as the SMILES stated it, read off RDKit's own coordinates and
    // keyed by position in parsed.bonds. It has to be taken HERE, before
    // layoutBest runs: that lays the backbone out as a horizontal zigzag, which
    // is trans by construction and would silently turn every cis polymer the
    // user pasted into its own geometric isomer.
    function geomFromParsed(parsed) {
      var shimAtoms = parsed.atoms.map(function (a, i) { return { id: i + 1, el: a.el || 'C', x: a.x, y: a.y }; });
      var out = {};
      parsed.bonds.forEach(function (b, i) {
        var g = geomOf(shimAtoms, parsed.bonds, b);
        if (g) out[i] = g;
      });
      return out;
    }

    // Mirror everything on one side of a double bond across the bond axis. That
    // is the whole of a cis/trans flip: bond lengths and angles are preserved,
    // only which side the far substituents sit on changes. Safe only because
    // the caller has already excluded ring double bonds - in a ring the two
    // ends are connected the other way round too, and there is no "far side".
    function flipAcrossBond(bond) {
      var a1 = atomById(bond.a), a2 = atomById(bond.b);
      if (!a1 || !a2) return;
      var side = {}, stack = [a2.id];
      side[a2.id] = 1;
      while (stack.length) {
        var cur = stack.pop();
        bonds.forEach(function (nb) {
          if (nb === bond) return;
          var o = nb.a === cur ? nb.b : (nb.b === cur ? nb.a : null);
          if (o != null && !side[o]) { side[o] = 1; stack.push(o); }
        });
      }
      if (side[a1.id]) return;   // cyclic the long way round; nothing to mirror
      var ux = a2.x - a1.x, uy = a2.y - a1.y;
      var len = Math.hypot(ux, uy) || 1;
      ux /= len; uy /= len;
      atoms.forEach(function (at) {
        if (!side[at.id] || at.id === a2.id) return;
        var dx = at.x - a1.x, dy = at.y - a1.y;
        var along = dx * ux + dy * uy;
        // reflection across the line: keep the component along it, negate the
        // perpendicular one.
        at.x = a1.x + ux * along * 2 - dx;
        at.y = a1.y + uy * along * 2 - dy;
      });
    }

    // Put the geometry the SMILES stated onto the laid-out drawing, moving the
    // atoms where the layout disagrees. The label and the picture have to say
    // the same thing: the search now reads geometry as part of the polymer's
    // identity, so a drawing that shows trans while the entry means cis would
    // be the wrong answer displayed confidently.
    function applyStatedGeom(made, parsedBonds, stated) {
      Object.keys(stated).forEach(function (k) {
        var rb = parsedBonds[k];
        var ma = made[rb.a - 1], mb2 = made[rb.b - 1];
        if (!ma || !mb2) return;
        bonds.forEach(function (x) {
          if (!((x.a === ma.id && x.b === mb2.id) || (x.a === mb2.id && x.b === ma.id))) return;
          if (x.order !== 2 || bondInRing(x)) return;
          if (geomFromPositions(x) !== stated[k]) flipAcrossBond(x);
          x.geom = stated[k];
        });
      });
    }

    // BigSMILES -> PSMILES for the two forms that are one repeat unit: a single
    // unit, {[][$]CC([$])c1ccccc1[]}, and a step-growth A-B pair whose ends
    // pair <-to-> ({[][<]OCCO[<],[>]C(=O)c1ccc(cc1)C(=O)[>][]} is PET). End
    // groups outside the braces are dropped. Returns null for plain SMILES.
    function bigSmilesToPSmiles(text) {
      var OBJ = /\{\[[^\]]*\]([\s\S]*?)\[[^\]]*\]\}/g, objs = [], mm;
      while ((mm = OBJ.exec(text))) objs.push(mm[1]);
      if (!objs.length) return null;
      var DESC = /\[[$<>]\d*\]/g;
      var count = function (u) { return (u.match(DESC) || []).length; };
      // Stochastic objects in a row are blocks: one unit each, a block copolymer.
      if (objs.length > 1) {
        var blocks = objs.map(function (o) { return o.split(';')[0].trim(); });
        if (blocks.every(function (u) { return u.indexOf(',') < 0 && count(u) === 2; })) {
          // SBS repeats its styrene block; components list each homopolymer once.
          var uniq = blocks.map(function (u) { return u.replace(DESC, '[*]'); })
            .filter(function (u, i, all) { return all.indexOf(u) === i; });
          return { units: uniq, blocks: blocks.length };
        }
        return { error: 'That BigSMILES has ' + objs.length + ' stochastic objects; only blocks of one repeat unit each can be read here.' };
      }
      var m = [null, objs[0]];
      var units = m[1].split(';')[0].split(',').map(function (u) { return u.trim(); });
      if (units.length === 1 && count(units[0]) === 2) return { smiles: units[0].replace(DESC, '[*]') };
      var ends = /^\[([$<>])\d*\]([\s\S]*)\[([$<>])\d*\]$/;   // with count() === 2, nothing in between
      var a = units.length === 2 && ends.exec(units[0]), b = units.length === 2 && ends.exec(units[1]);
      var pairs = function (x, y) { return (x === '<' && y === '>') || (x === '>' && y === '<'); };
      if (a && b && count(units[0]) === 2 && count(units[1]) === 2) {
        if (pairs(a[3], b[1])) return { smiles: '[*]' + a[2] + b[2] + '[*]' };
        if (pairs(b[3], a[1])) return { smiles: '[*]' + b[2] + a[2] + '[*]' };
      }
      // Several units, each with two ends, that are not one A-B pair: a
      // copolymer ({[][$]CC[$],[$]CC(C)[$][]} is ethylene-propylene).
      if (units.length > 1 && units.every(function (u) { return count(u) === 2; })) {
        return { units: units.map(function (u) { return u.replace(DESC, '[*]'); }) };
      }
      return { error: units.length > 1
        ? 'That BigSMILES has ' + units.length + ' repeat units that are not one alternating A-B pair (a random or block copolymer, perhaps). Search each unit on its own, or draw them as blocks with the Bracket tool.'
        : 'That BigSMILES could not be read as one repeat unit: it needs exactly two bonding descriptors such as [$] or [<] and [>].' };
    }

    // A copolymer BigSMILES is answered straight from the box: each unit is
    // matched to its homopolymer, and the copolymers those make up are listed
    // (the same component rule as monomers drawn side by side).
    function searchBigSmilesCopolymer(units, blocks) {
      var statusEl = document.getElementById('mol-status');
      smilesNote(rdkitPromise ? 'Reading the units…' : 'Loading the chemistry engine (about 7 MB, one time; it stays cached)…');
      ensureRDKit().then(function (RDKit) {
        var db = window.POLYMER_DB || [];
        var found = units.map(function (u) {
          var mol = null, mb = null;
          try { mol = RDKit.get_mol(u); } catch (e) { mol = null; }
          if (!mol) return null;
          try { mol.convert_to_kekule_form(); } catch (e1) {}
          try { mb = mol.get_molblock(); } catch (e2) {}
          mol.delete();
          var parsed = mb && parseMolblockToEditor(mb);
          if (!parsed) return null;
          var al = parsed.atoms.map(function (a, i) { return { id: i + 1, el: a.el, charge: parsed.charges[i + 1] }; });
          var h = null, hb = null;
          try { h = closedHash(al, parsed.bonds); hb = blindHash(al, parsed.bonds); } catch (e3) {}
          // A unit that states no C=C geometry (CC=CC) is any of them, as a
          // drawn repeat unit is: butadiene here has to reach cis-1,4 for ABS.
          var hits = db.filter(function (p) { var f = fingerprintOf(p); return (h != null && f._chash === h) || (hb != null && f._bhash === hb); });
          return hits.length ? hits : null;
        });
        smilesNote('');
        var missing = found.map(function (f, i) { return f ? null : units[i]; }).filter(Boolean);
        if (missing.length) {
          statusEl.textContent = 'That BigSMILES is a copolymer of ' + units.length + ' units, and ' +
            (missing.length === 1 ? 'one of them, ' + missing[0] + ', matches' : missing.length + ' of them match') +
            ' no homopolymer in this library, so its copolymers cannot be looked up.';
          renderResults([]);
          return;
        }
        var made = found.map(function (hits) { return hits.map(function (p) { return p.name; }); });
        var copolymers = db.filter(function (p) { return Array.isArray(p.components) && coversComponents(p.components, made); });
        // Written as blocks, so block copolymers first, and among them the ones
        // with as many blocks as were written (SBS for three, SB for two).
        if (blocks) {
          var fit = function (p) { return (p.arch === 'block' ? 2 : 0) + ((p.name.match(/-b-/g) || []).length === blocks - 1 ? 1 : 0); };
          copolymers.sort(function (a, b) { return fit(b) - fit(a); });
        }
        var names = found.map(function (hits) {   // the plain homopolymer, not a grade of it
          // ... and without a geometry the unit did not state: "Polybutadiene", not "(cis-1,4)".
          // Grades with end groups carry a depiction; the plain entry has none.
          return hits.slice().sort(function (a, b) { return (!!a.depiction - !!b.depiction) || (a.name.length - b.name.length); })[0]
            .name.replace(/ \([^()]*\)$/, '');
        });
        var of = names.slice(0, -1).join(', ') + ' and ' + names[names.length - 1];
        if (copolymers.length) {
          statusEl.textContent = 'That BigSMILES is a ' + (blocks ? 'block ' : '') + 'copolymer of ' + of + ' units. In this library:';
          renderResults(copolymers, null);
          renderPublications(copolymers[0]);
        } else {
          statusEl.textContent = 'That BigSMILES is a copolymer of ' + of + ' units; no copolymer of exactly those is in this library. The homopolymers:';
          var each = [];
          found.forEach(function (hits) { hits.forEach(function (p) { if (each.indexOf(p) < 0) each.push(p); }); });
          renderResults(each, null);
          renderPublications(null);
        }
      }).catch(function () { smilesNote('The chemistry engine could not load.'); });
    }

    function importSmiles() {
      var input = document.getElementById('mol-smiles-input');
      var text = input && input.value.trim();
      if (!text) { smilesNote('Paste a SMILES string first, e.g. CC(c1ccccc1) for a polystyrene backbone.'); return; }
      var big = bigSmilesToPSmiles(text);
      if (big && big.error) { smilesNote(big.error); return; }
      if (big && big.units) { searchBigSmilesCopolymer(big.units, big.blocks); return; }
      if (big) text = big.smiles;
      smilesNote(rdkitPromise ? 'Reading structure…' : 'Loading the chemistry engine (about 7 MB, one time; it stays cached)…');
      ensureRDKit().then(function (RDKit) {
        var mol = null;
        try { mol = RDKit.get_mol(text); } catch (e) { mol = null; }
        if (!mol) { smilesNote('That SMILES could not be parsed. Check for unbalanced rings or brackets.'); return; }
        var mb = null;
        try { mol.convert_to_kekule_form(); } catch (e1) {}
        try { mb = mol.get_new_coords(); } catch (e2) {}
        if (!mb) { try { mb = mol.get_molblock(); } catch (e3) {} }
        mol.delete();
        var parsed = mb && parseMolblockToEditor(mb);
        if (!parsed || !parsed.atoms.length) { smilesNote('That SMILES could not be converted to a drawing.'); return; }
        if (parsed.bonds.some(function (b) { return b.order > 3; })) {
          smilesNote('The aromatic form could not be kekulized; try writing the SMILES in Kekulé form (C1=CC=CC=C1).');
          return;
        }
        // Read geometry off RDKit's coordinates BEFORE layoutBest touches them,
        // and only when the SMILES actually wrote "/" or "\": an unspecified
        // C=C gets laid out in a zigzag like any other, so deriving geometry
        // unasked would invent a trans the input never claimed.
        var stated = (text.indexOf('/') !== -1 || text.indexOf('\\') !== -1) ? geomFromParsed(parsed) : null;
        layoutBest(parsed);
        // A freshly laid-out structure is positioned in canvas coordinates, so
        // any zoom or pan left over from the previous drawing would put it
        // off-screen or the wrong size.
        resetView();
        var pos = fitParsedCoords(parsed);
        snapshot();
        atoms = []; bonds = []; brackets = []; selectedAtom = null; selectedGroup = []; nextAtomId = 1; nextBondId = 1;
        var made = parsed.atoms.map(function (ra, i) { return addAtom(ra.el || 'C', pos[i].x, pos[i].y); });
        parsed.bonds.forEach(function (rb) { addBond(made[rb.a - 1].id, made[rb.b - 1].id, rb.order); });
        if (stated) applyStatedGeom(made, parsed.bonds, stated);
        Object.keys(parsed.charges).forEach(function (idx) {
          var at = made[parseInt(idx, 10) - 1];
          if (at) at.charge = parsed.charges[idx];
        });
        draw();
        // A SMILES with exactly two attachment points is already a repeat unit
        // with its open ends marked, so it is searchable as-is (see
        // runStructureSearch, which reads the "*" atoms directly). Draw a
        // cosmetic bracket around the core so it reads as a repeat unit rather
        // than an open chain with two loose ends; search does not depend on it.
        var rb = repeatUnitBracket();
        if (rb) {
          brackets = [rb];
          draw();
          smilesNote('Loaded a repeat unit with two attachment points — press Search this structure. Check the drawing first.');
          return;
        }
        // Naming the actual problem matters most here, because this is where a
        // misread image lands. "Add neighbor stubs" is useless advice for a
        // drawing that came back in pieces.
        var frags = fragmentCount();
        if (frags > 1) {
          smilesNote('Loaded, but this came in as ' + frags + ' disconnected pieces, so it is not a repeat unit — those have to be one connected fragment with two open ends. If this came from an image, the reading is probably wrong: check it against your original before searching.');
          return;
        }
        smilesNote('Loaded. Add neighbor stubs and drag the Bracket tool over the repeat unit to search.');
      }).catch(function () { smilesNote('The chemistry engine could not load. Check your connection and try again.'); });
    }

    // Explore hands the drawing off to the editor: take a library polymer's
    // repeat-unit graph (its atoms/bonds already carry the two "*" chain ends),
    // lay it out with RDKit's 2D coordinates, drop it on the canvas with a
    // repeat-unit bracket, then run the structure search so the publications
    // panel fills in. Reuses the SMILES-import path's draw/bracket logic; only
    // the source of the molblock differs (library graph, not a pasted SMILES).
    function loadPolymerStructure(p) {
      if (!p) return;
      // A star has no two-ended backbone, so the graph the library SEARCHES on
      // (one arm's repeat unit) is not what the molecule looks like. Loading
      // that put a linear two-ended PEG on the canvas and presented it as a
      // 4-arm star. Where an entry carries a depiction - the whole molecule,
      // core and all, with a bracket per arm - draw that instead.
      var hasDepiction = p.depiction && Array.isArray(p.depiction.atoms) && p.depiction.atoms.length;
      var src = hasDepiction ? p.depiction : p;
      if (!src.atoms || !src.bonds) return;
      // An entry can be in the library without a drawable repeat unit - a natural
      // bottlebrush, a macrocycle whose point is that it has no ends, a synthetic
      // route rather than one compound. Say so before loading the chemistry
      // engine, and clear the search line: leaving the previous polymer's result
      // sitting there reads as the answer for this one.
      if (!src.atoms.length) {
        smilesNote('No repeat unit on file for ' + p.name + ' — use the publication links on its card.');
        var noStructEl = document.getElementById('mol-status');
        if (noStructEl) noStructEl.textContent = '';
        clearIdentification();   // keep the card: the message points at its links
        return;
      }
      smilesNote(rdkitPromise ? 'Drawing ' + p.name + '…' : 'Loading the chemistry engine (about 7 MB, one time; it stays cached)…');
      ensureRDKit().then(function (RDKit) {
        var mol = molFrom(RDKit, molblockFrom(src.atoms, src.bonds));
        var mb = null;
        if (mol) {
          try { mb = mol.get_new_coords(); } catch (e) {}
          if (!mb) { try { mb = mol.get_molblock(); } catch (e2) {} }
          mol.delete();
        }
        var parsed = mb && parseMolblockToEditor(mb);
        if (!parsed || !parsed.atoms.length) {
          smilesNote('Could not draw ' + p.name + '. Use the publication links on its card instead.');
          return;
        }
        // A linear telechelic's depiction names its two chain ends, so it can be
        // laid out as a proper zigzag with the end groups IN LINE with the chain
        // and the substituents hanging off it - the same routine a repeat unit
        // gets. Rotating RDKit's own layout, which is what this did before, put
        // the axis flat but left a terminal NH2 sitting above the chain, so the
        // bond its bracket bar had to cut still pointed steeply up and the two
        // bars came out at unrelated angles. Laying the chain out properly is
        // what actually fixes that. Falls back to the rotation if the zigzag
        // cannot be built (a ring riding in the backbone, say).
        var laidOut = false;
        if (hasDepiction && Array.isArray(src.chainEnds) && src.chainEnds.length === 2) {
          var idxByDepId = {};
          src.atoms.forEach(function (a, i) { idxByDepId[a.id] = i; });
          var e0 = idxByDepId[src.chainEnds[0]], e1 = idxByDepId[src.chainEnds[1]];
          if (e0 !== undefined && e1 !== undefined) laidOut = layoutRepeatUnit(parsed, [e0, e1]);
        }
        if (!laidOut) {
          layoutBest(parsed);
          if (hasDepiction && Array.isArray(src.repeats) && src.repeats.length === 1 &&
              Array.isArray(src.repeats[0].cuts) && src.repeats[0].cuts.length === 2) {
            orientByCuts(parsed, src.atoms, src.repeats[0].cuts);
          }
        }
        // A freshly laid-out structure is positioned in canvas coordinates, so
        // any zoom or pan left over from the previous drawing would put it
        // off-screen or the wrong size.
        resetView();
        var pos = fitParsedCoords(parsed);
        snapshot();
        atoms = []; bonds = []; brackets = []; selectedAtom = null; selectedGroup = []; nextAtomId = 1; nextBondId = 1;
        var made = parsed.atoms.map(function (ra, i) { return addAtom(ra.el || 'C', pos[i].x, pos[i].y); });
        parsed.bonds.forEach(function (rb) { addBond(made[rb.a - 1].id, made[rb.b - 1].id, rb.order); });
        // The entry states its double-bond geometry outright, and the molblock
        // round trip does not carry it. Re-apply it from the entry rather than
        // reading it back off coordinates RDKit invented - and move the drawing
        // to match, so loading cis-polyisoprene shows a cis double bond.
        (function () {
          var byLibId2 = {};
          src.atoms.forEach(function (la, i) { if (made[i]) byLibId2[la.id] = made[i].id; });
          src.bonds.forEach(function (lb) {
            if (lb.stereo !== 'cis' && lb.stereo !== 'trans') return;
            var ea = byLibId2[lb.a], eb = byLibId2[lb.b];
            bonds.forEach(function (x) {
              if (!((x.a === ea && x.b === eb) || (x.a === eb && x.b === ea))) return;
              if (x.order !== 2 || bondInRing(x)) return;
              if (geomFromPositions(x) !== lb.stereo) flipAcrossBond(x);
              x.geom = lb.stereo;
            });
          });
        })();
        Object.keys(parsed.charges).forEach(function (idx) {
          var at = made[parseInt(idx, 10) - 1];
          if (at) at.charge = parsed.charges[idx];
        });
        // Cosmetic repeat-unit bracket on the crossing bonds (matches SMILES import).
        var rbLoad = repeatUnitBracket();
        brackets = rbLoad ? [rbLoad] : [];
        if (rbLoad && src.repeats) {
          var bbRepeat = src.repeats.filter(function (r) { return r.role === 'backbone'; })[0];
          if (bbRepeat) { rbLoad.label = bbRepeat.label; rbLoad.role = 'backbone'; }
        }
        // A bottlebrush's pendant chain is a polymer in its own right, so it gets
        // its own bracket and its own subscript, the way the literature draws it
        // (backbone m, side chain n). Without the second bracket the drawing would
        // assert the side chain is one oxyethylene rather than a chain of them.
        // The declared unit is mapped through the layout: molblockFrom writes atoms
        // in library order, so p.atoms[i] is parsed.atoms[i] is made[i].
        if (src.repeats) {
          var byLibId = {};
          src.atoms.forEach(function (la, i) { if (made[i]) byLibId[la.id] = made[i].id; });
          src.repeats.forEach(function (r) {
            if (r.role === 'backbone' || !Array.isArray(r.unit)) return;
            var set = {}, mapped = true;
            r.unit.forEach(function (u) {
              if (byLibId[u] === undefined) mapped = false; else set[byLibId[u]] = true;
            });
            if (!mapped) return;
            var sb = angledBracketForIds(set);
            if (!sb) return;             // no clean pair of crossing bonds; leave it off
            sb.atomIds = set;
            sb.label = r.label;
            sb.role = 'sidechain';
            brackets.push(sb);
          });
        }
        draw();
        var editorCard = document.getElementById('mol-editor-card');
        if (editorCard) editorCard.scrollIntoView({ behavior: (matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'), block: 'start' });
        if (hasDepiction) {
          // A depiction is a finished molecule with no open chain ends, so the
          // structure search - which needs exactly two - cannot match it, and
          // running it would answer "no match" about a polymer we already know.
          // Identify it directly instead, which is what the button promised.
          // The "core and all, a bracket per arm" wording was written when every
          // depiction was a star. Linear telechelics have one bracketed run and
          // no core at all, and describing those as arms off a core is simply
          // wrong on the 27 alpha,omega-difunctional PEGs.
          var depArms = (p.depiction && p.depiction.repeats || []).length;
          smilesNote('Loaded ' + p.name + ' — the whole molecule, ' +
            (depArms > 1 ? 'core and all, with a bracket on each arm. '
                         : 'end groups and all, with a bracket on the repeating run. ') +
            'It has no open chain ends, so “Search this structure” does not apply to it; the identification is below.');
          renderResults([p], null);
          renderPublications(p);
          var starStatus = document.getElementById('mol-status');
          if (starStatus) starStatus.textContent = p.name + ':';
          return;
        }
        smilesNote('Loaded ' + p.name + ' into the editor.');
        runStructureSearch();
      }).catch(function () {
        smilesNote('The chemistry engine could not load. Check your connection and try again.');
      });
    }

    // Draw a named copolymer into the editor as a chained, per-block-bracketed
    // structure (the way one is drawn on paper), then run the search so it
    // round-trips back to the same identification. Each component's repeat unit
    // is laid out horizontally on its own (reusing layoutRepeatUnit, the proven
    // single-unit layout), then the blocks are placed in adjacent, non-
    // overlapping slots and stitched at the junctions, so every block's bracket
    // sits cleanly on its own backbone bonds.
    function loadCopolymerStructure(entry) {
      if (!entry.components || entry.components.length < 2) { smilesNote('This copolymer has no drawable blocks.'); return; }
      // This path chains the components end to end, which says they follow one
      // another along a single chain. That is true of a block copolymer and false
      // of a bottlebrush, whose second component hangs off the first as side
      // chains - and false again of a brush-arm star, where the arms are whole
      // bottlebrushes joined at a crosslinked core. Drawing either as a diblock
      // would state something about the architecture that is not so, and a
      // bottlebrush that can be drawn carries its own atoms and never gets here.
      if (entry.arch === 'bottlebrush') {
        smilesNote(entry.name + ' has no repeat unit on file. Its components are not blocks along one chain, so it is not drawn as a block copolymer — use the publication links on its card.');
        var archEl = document.getElementById('mol-status');
        if (archEl) archEl.textContent = '';
        clearIdentification();   // keep the card: the message points at its links
        return;
      }
      smilesNote(rdkitPromise ? 'Drawing ' + entry.name + '…' : 'Loading the chemistry engine (about 7 MB, one time; it stays cached)…');
      ensureRDKit().then(function (RDKit) {
        var db = window.POLYMER_DB || [];
        var cAtoms = [], cBonds = [], blockCore = [];
        var prevRightIdx = null, firstLeftIdx = null, lastRightIdx = null, xCursor = 0;

        for (var ci = 0; ci < entry.components.length; ci++) {
          // An entry can carry an empty atoms array (a polymer the library names
          // but has no drawable repeat unit for, DNA among them). That is not a
          // structure, so say which block is missing rather than failing later
          // with a generic layout error that reads like a bug.
          var comp = db.filter(function (p) { return p.name === entry.components[ci] && p.atoms && p.atoms.length; })[0];
          if (!comp) {
            smilesNote('No structure on file for "' + entry.components[ci] + '", so ' + entry.name + ' cannot be drawn. Use the publication links on its card.');
            // Clear the search line too, or the last polymer's identification
            // stays on screen and reads as the result for this one.
            var bailEl = document.getElementById('mol-status');
            if (bailEl) bailEl.textContent = '';
            clearIdentification();   // keep the card: the message points at its links
            return;
          }
          var mol = molFrom(RDKit, molblockFrom(comp.atoms, comp.bonds));
          var mb = null;
          if (mol) { try { mb = mol.get_new_coords(); } catch (e) {} if (!mb) { try { mb = mol.get_molblock(); } catch (e2) {} } mol.delete(); }
          var parsed = mb && parseMolblockToEditor(mb);
          if (!parsed || !parsed.atoms.length) { smilesNote('Could not lay out ' + comp.name + '.'); return; }
          if (!layoutRepeatUnit(parsed)) orientRepeatUnit(parsed);
          // The two layouts do not speak the same units: layoutRepeatUnit places
          // atoms in canvas pixels, orientRepeatUnit leaves RDKit's own scale,
          // about twenty times smaller. Blocks are then butted together and
          // spaced by BOND_LEN, so a copolymer that mixes the two drew one block
          // full size and collapsed the other into a knot of overlapping atoms -
          // which is what happens whenever a ring sits in one block's backbone
          // and not the other's. Put every block on the canvas scale first.
          normalizeBondScale(parsed);
          var A = parsed.atoms;
          var starIdx = [];
          for (var i = 0; i < A.length; i++) if (A[i].el === '*') starIdx.push(i);
          if (starIdx.length !== 2) { smilesNote('Could not lay out ' + comp.name + '.'); return; }
          var nbOf = function (si) {
            for (var k = 0; k < parsed.bonds.length; k++) {
              var b = parsed.bonds[k];
              if (b.a - 1 === si) return b.b - 1;
              if (b.b - 1 === si) return b.a - 1;
            }
            return -1;
          };
          var s0 = starIdx[0], s1 = starIdx[1];
          if (A[s0].x > A[s1].x) { var tmp = s0; s0 = s1; s1 = tmp; }   // s0 = left end, s1 = right end
          var leftNbL = nbOf(s0), rightNbL = nbOf(s1);
          var coreLocal = [];
          for (i = 0; i < A.length; i++) if (i !== s0 && i !== s1) coreLocal.push(i);
          var coreXs = coreLocal.map(function (li) { return A[li].x; });
          var shiftX = xCursor - Math.min.apply(null, coreXs);
          var map = {};
          coreLocal.forEach(function (li) {
            map[li] = cAtoms.length;
            cAtoms.push({ el: A[li].el, x: A[li].x + shiftX, y: A[li].y, charge: parsed.charges[li + 1] });
          });
          parsed.bonds.forEach(function (b) {
            var a = b.a - 1, bb = b.b - 1;
            if (a === s0 || a === s1 || bb === s0 || bb === s1) return;
            cBonds.push({ a: map[a], b: map[bb], order: b.order });
          });
          var thisLeftIdx = map[leftNbL], thisRightIdx = map[rightNbL];
          if (prevRightIdx !== null) cBonds.push({ a: prevRightIdx, b: thisLeftIdx, order: 1 });
          else firstLeftIdx = thisLeftIdx;
          prevRightIdx = thisRightIdx;
          lastRightIdx = thisRightIdx;
          blockCore.push(coreLocal.map(function (li) { return map[li]; }));
          xCursor = Math.max.apply(null, coreLocal.map(function (li) { return A[li].x + shiftX; })) + BOND_LEN;
        }

        // Cap the two outer ends with a stub so the end blocks still have a bond
        // crossing their outer side for the bracket.
        function addStub(nbIdx, dir) {
          var idx = cAtoms.length;
          cAtoms.push({ el: 'C', x: cAtoms[nbIdx].x + dir * BOND_LEN, y: cAtoms[nbIdx].y });
          cBonds.push({ a: nbIdx, b: idx, order: 1 });
        }
        addStub(firstLeftIdx, -1);
        addStub(lastRightIdx, 1);

        var parsedC = {
          atoms: cAtoms,
          bonds: cBonds.map(function (b) { return { a: b.a + 1, b: b.b + 1, order: b.order }; }),
          charges: {}
        };
        cAtoms.forEach(function (a, i) { if (a.charge) parsedC.charges[i + 1] = a.charge; });
        var pos = fitParsedCoords(parsedC);
        snapshot();
        atoms = []; bonds = []; brackets = []; selectedAtom = null; selectedGroup = []; nextAtomId = 1; nextBondId = 1;
        var made = cAtoms.map(function (a, i) { return addAtom(a.el, pos[i].x, pos[i].y); });
        cBonds.forEach(function (b) { addBond(made[b.a].id, made[b.b].id, b.order); });
        cAtoms.forEach(function (a, i) { if (a.charge) made[i].charge = a.charge; });
        brackets = blockCore.map(function (idxs) {
          var set = {};
          idxs.forEach(function (i) { set[made[i].id] = true; });
          var b = tightBracketForIds(set);
          if (b) b.atomIds = set;   // remember the block's atoms for robust re-extraction
          return b;
        }).filter(Boolean);
        draw();
        smilesNote('Loaded ' + entry.name + ' as a ' + blockCore.length + '-block copolymer. Press Search this structure.');
        var editorCard = document.getElementById('mol-editor-card');
        if (editorCard) editorCard.scrollIntoView({ behavior: (matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'), block: 'start' });
        runStructureSearch();
      }).catch(function () {
        smilesNote('The chemistry engine could not load. Check your connection and try again.');
      });
    }

    // Every result card (Explore by tag, image OCR, or a similarity hit) carries
    // a "Draw & find publications" button; one delegated listener handles them
    // all, since the results list is re-rendered from several code paths.
    (function wireDrawButtons() {
      var resultsEl = document.getElementById('mol-results');
      if (!resultsEl) return;
      resultsEl.addEventListener('click', function (e) {
        var btn = e.target.closest && e.target.closest('.mol-draw-btn, [data-papers]');
        if (!btn) return;
        var name = btn.getAttribute('data-poly-name') || btn.getAttribute('data-papers');
        var p = (window.POLYMER_DB || []).filter(function (x) { return x.name === name; })[0];
        if (btn.hasAttribute('data-papers')) {
          if (!pubPolymer || pubPolymer.name !== name) renderPublications(p || { name: name });
          placePubs({ name: name });
          document.getElementById('mol-publications').scrollIntoView({ behavior: (matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'), block: 'start' });
          return;
        }
        // A copolymer without a structure of its own is composed from its blocks,
        // chained end to end. That is only right for a linear one: a bottlebrush's
        // side chain hangs off the backbone, not in line with it, so an entry that
        // carries its own atoms is always drawn from those.
        if (p) {
          if (p.atoms && p.atoms.length) loadPolymerStructure(p);
          else if (p.type === 'copolymer') loadCopolymerStructure(p);
          else loadPolymerStructure(p);
        }
      });
      // The architecture selector repaints the copolymer name + publications.
      resultsEl.addEventListener('change', function (e) {
        var sel = e.target.closest && e.target.closest('.mol-arch-select');
        if (sel) paintCopolymer(sel.value);
      });
    })();

    // ---------- Canonical PSMILES ----------
    // PSMILES is a repeat unit written as SMILES with two "*" wildcards where
    // the chain continues: [*]CCO[*] is poly(ethylene oxide). It is what the
    // open polymer-ML datasets are keyed on, so it is the portable identity our
    // internal 32-bit graph hash can never be.
    //
    // Canonicalizing it is the hard part, because one polymer has many valid
    // PSMILES: the bracket can be cut at any backbone bond, and it can enclose
    // any whole number of repeat units. polymer-graph.js handles both - folding
    // to the shortest period, then enumerating every legal framing - and this
    // just canonicalizes each framing with RDKit and keeps the lexicographically
    // smallest. Since every drawing of a given polymer produces the SAME set of
    // framings, the minimum is stable across drawings, which is the whole point.
    //
    // Implemented here from the published four-step recipe rather than ported
    // from the reference package, whose licence forbids commercial use. The
    // canonicalization itself is RDKit's, which is BSD-3 and already vendored.
    function canonicalPSmiles(RDKit, atomList, bondList) {
      if (!window.PolymerGraph || !window.PolymerGraph.repeatUnitFramings) return null;
      var ex = expandSuperatoms(atomList, bondList);
      var framings = window.PolymerGraph.repeatUnitFramings(ex.atoms, ex.bonds);
      if (!framings || !framings.length) return null;
      var best = null, i;
      for (i = 0; i < framings.length; i++) {
        var mol = molFrom(RDKit, molblockFrom(framings[i].atoms, framings[i].bonds));
        if (!mol) continue;
        var s = null;
        try { s = mol.get_smiles(); } catch (e) { s = null; }
        mol.delete();
        if (!s) continue;
        // "*" round-trips out of RDKit unbracketed; PSMILES convention brackets it.
        s = s.replace(/(?:\[\*\]|\*)/g, '[*]');
        if (best === null || s < best) best = s;
      }
      return best;
    }

    function copyCanvasAs(kind, btn) {
      if (!atoms.length) { smilesNote('Draw a structure first.'); return; }
      smilesNote(rdkitPromise ? '' : 'Loading the chemistry engine (about 7 MB, one time)…');
      ensureRDKit().then(function (RDKit) {
        var out = null;
        if (kind === 'psmiles' || kind === 'bigsmiles') {
          out = canonicalPSmiles(RDKit, atoms, bonds);
          // One repeat unit is one stochastic object; [<] ... [>] pairs each
          // unit's tail with the next one's head, the order PSMILES implies.
          var star = 0;
          if (out && kind === 'bigsmiles') out = '{[]' + out.replace(/\[\*\]/g, function () { return star++ ? '[>]' : '[<]'; }) + '[]}';
          if (!out) {
            var fmt = kind === 'bigsmiles' ? 'BigSMILES' : 'PSMILES';
            smilesNote(fmt + ' needs a repeat unit: bracket the unit so it has exactly two open ' +
                       'chain ends. A whole molecule with no attachment points has no ' + fmt + ' form.');
            return;
          }
        } else {
          var ex = expandSuperatoms(atoms, bonds);
          var mol = molFrom(RDKit, molblockFrom(ex.atoms, ex.bonds));
          if (!mol) { smilesNote('The drawing could not be interpreted as a molecule.'); return; }
          try { out = kind === 'inchi' ? mol.get_inchi() : mol.get_smiles(); } catch (e) {}
          mol.delete();
        }
        if (!out) { smilesNote('Conversion failed. Check the structure for impossible valences.'); return; }
        var flash = function () {
          var orig = btn.textContent;
          btn.textContent = 'Copied!';
          setTimeout(function () { btn.textContent = orig; }, 1200);
          smilesNote('');
        };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(out).then(flash, function () { smilesNote(out); });
        } else {
          smilesNote(out);
        }
      }).catch(function () { smilesNote('The chemistry engine could not load.'); });
    }

    function cleanUpStructure() {
      if (!atoms.length) { smilesNote('Draw a structure first.'); return; }
      smilesNote(rdkitPromise ? 'Cleaning up…' : 'Loading the chemistry engine (about 7 MB, one time)…');
      ensureRDKit().then(function (RDKit) {
        var ex = expandSuperatoms(atoms, bonds);
        var mol = molFrom(RDKit, molblockFrom(ex.atoms, ex.bonds));
        if (!mol) { smilesNote('The drawing could not be interpreted, so it was left as it is.'); return; }
        var mb = null;
        try { mb = mol.get_new_coords(); } catch (e) {}
        mol.delete();
        var parsed = mb && parseMolblockToEditor(mb);
        if (!parsed || parsed.atoms.length !== ex.atoms.length) {
          smilesNote('Clean-up failed; the drawing was left unchanged.');
          return;
        }
        // molblockFrom writes atoms in array order and RDKit preserves it, so
        // the new coordinates map back onto the same atoms: ids, bonds,
        // charges, and stereo marks all survive. Expanded group atoms sit at
        // the end of the list, so the first atoms.length entries are the
        // editor's own atoms; the appended ones are layout-only and dropped.
        // A freshly laid-out structure is positioned in canvas coordinates, so
        // any zoom or pan left over from the previous drawing would put it
        // off-screen or the wrong size.
        resetView();
        var pos = fitParsedCoords(parsed);
        snapshot();
        atoms.forEach(function (a, i) { a.x = pos[i].x; a.y = pos[i].y; });
        var hadBracket = brackets.length > 0;
        brackets = [];   // the geometry it framed no longer exists
        draw();
        smilesNote(hadBracket
          ? 'Structure cleaned up. The bracket was cleared; drag it over the repeat unit again.'
          : 'Structure cleaned up.');
      }).catch(function () { smilesNote('The chemistry engine could not load.'); });
    }

    (function wireSmilesRow() {
      var loadBtn = document.getElementById('mol-smiles-load');
      var input = document.getElementById('mol-smiles-input');
      var copySmi = document.getElementById('mol-copy-smiles');
      var copyInchi = document.getElementById('mol-copy-inchi');
      var copyPs = document.getElementById('mol-copy-psmiles');
      var cleanBtn = document.getElementById('mol-cleanup');
      if (loadBtn) loadBtn.addEventListener('click', importSmiles);
      if (input) input.addEventListener('keydown', function (e) { if (e.key === 'Enter') importSmiles(); });
      if (copySmi) copySmi.addEventListener('click', function () { copyCanvasAs('smiles', copySmi); });
      if (copyInchi) copyInchi.addEventListener('click', function () { copyCanvasAs('inchi', copyInchi); });
      if (copyPs) copyPs.addEventListener('click', function () { copyCanvasAs('psmiles', copyPs); });
      var copyBig = document.getElementById('mol-copy-bigsmiles');
      if (copyBig) copyBig.addEventListener('click', function () { copyCanvasAs('bigsmiles', copyBig); });
      if (cleanBtn) cleanBtn.addEventListener('click', cleanUpStructure);
    })();

    // ---------- PubChem helpers: polite queue, synonym ranking, CAS ----------
    // PubChem hard-caps at 5 requests/second (returns 503, and browsers can't
    // read its throttling header), so every call goes through one serial queue
    // with a 220ms floor between requests.
    var pcChain = Promise.resolve();
    var pcLastAt = 0;
    function pcFetch(url, opts) {
      // Hand the caller its own promise and keep the queue itself always
      // fulfilled with .catch. Without this, one rejected fetch (dropped
      // connection, DNS failure, CORS block) leaves pcChain in a rejected
      // state and every subsequent PubChem lookup rejects immediately with
      // the same error until the page reloads. On a locked DoD network
      // that intermittently blocks pubchem.ncbi.nlm.nih.gov that is one
      // transient blip away from bricking name/CAS/structure identification
      // for the entire session.
      var slot = pcChain.then(function () {
        var wait = Math.max(0, 220 - (Date.now() - pcLastAt));
        return new Promise(function (res) { setTimeout(res, wait); });
      });
      pcChain = slot.catch(function () { /* swallow so the queue survives */ });
      return slot.then(function () { pcLastAt = Date.now(); return fetch(url, opts); });
    }

    // Synonym ranking: PubChem orders synonyms by depositor frequency, so
    // POSITION dominates the score; length, systematic-name markers, registry
    // codes, and non-chemical trade names only nudge or reject. Tuned and
    // holdout-tested so "2-Vinyl-4,4-dimethylazlactone" beats the oxazolinone
    // systematic name while "Bisphenol A" and "Nylon 6" survive intact.
    var PC_REJECT_PREFIX = new RegExp('^(' + [
      'CHEMBL', 'DTXSID', 'DTXCID', 'SCHEMBL', 'AKOS', 'MFCD', 'EINECS', 'UNII',
      'NSC', 'BRN', 'ZINC', 'CHEBI', 'RefChem', 'HSDB', 'CCRIS', 'CAS[- ]', 'NCGC',
      'BDBM', 'Tox21', 'DB\\d{5}', 'LS-\\d', 'STL\\d', 'SY\\d{6}', 'CS-\\d', 'GS-\\d{3,}',
      'FT-\\d', 'AC1[A-Z0-9]', 'AI3-', 'BRD-', 'EN300', 'WLN', 'InChI', 'UN\\d{4}',
      'EPA\\b', 'Caswell', 'FEMA', 'RCRA', 'NIOSH', 'USAF', 'MLS\\d', 'SMR\\d',
      'BSPBio', 'KBio', 'SPECTRUM', 'Oprea\\d', 'PubChem', 'HY-[A-Z]?\\d', 'Q\\d{6,}',
      'SR-\\d', 'A8\\d{5}', 'J-\\d{6}', 'W-\\d{6}', 'AB\\d{7}', 'BP-\\d{5}', 'DA-\\d{5}',
      'SB\\d{5}', 'KS-\\d', 'NCI\\d', 'CID\\s?\\d', 'EC[- ]?\\d'
    ].join('|') + ')', 'i');
    var PC_REJECT_EXACT = [
      /^\d+$/,
      /^\d{2,7}-\d{2}-\d$/,
      /^\d{3}-\d{3}-\d$/,
      /^(?=[A-Z0-9]{10}$)(?:[A-Z0-9]*\d){2,}[A-Z0-9]*$/,
      /^[A-Z]{14}-[A-Z]{10}-[A-Z]$/,
      /^[A-Z]{2,6}[\s-]?\d{1,6}$/,
      /^[A-Z]{1,4}-\d{2,}[A-Z]*$/,
      /^[A-Z]\d{5,}$/,
      /\bNO\.\s*\d+/i,
      /\bwaste number\b/i,
      /^[A-Za-z]{0,3}\d+[A-Za-z]{0,3}$/
    ];
    var PC_CHEM_SUFFIX = /(?:ene|ane|yne|ol|one|al|oate|ate|ite|amide|amine|imide|imine|nitrile|cyanide|acid|ester|ether|oxide|lactone|lactam|anhydride|ketone|aldehyde|ide|ine|arin)\b/i;
    var PC_CHEM_ROOT = /(?:benz|phenyl|vinyl|allyl|acryl|styr|meth|eth|prop|but|pent|hex|hept|oct|non|dec|azlacton|oxazol|silox|glycol|urethan|sulf|chlor|fluor|brom|iod|nitro|hydroxy|carbox|thio|amin|amid|lacton|bisphenol|nylon)/i;
    function pcLooksChemical(s) { return PC_CHEM_SUFFIX.test(s) || PC_CHEM_ROOT.test(s); }
    var PC_SIGNALS = [
      { re: /,\s*[a-z0-9(),'\s-]*-$/i, pts: 70, title: true },
      { re: /-$|^\s*-/, pts: 40, title: true },
      { re: /\(\d+\)$/, pts: 40, title: true },
      { re: /,\s/, pts: 10, title: true },
      { re: /(?:oxazol|isoxazol|thiazol|imidazol|pyrrolidin|piperidin|pyrimidin|dihydro|tetrahydro|ylidene|ylium|carboxylat|carbonitril|carboxamid)/i, pts: 16, title: true },
      { re: /\b(?:prop|but|pent|hex|eth|non|oct|dec)-\d/i, pts: 14, title: true },
      { re: /\d+H-|\(\d+H\)/, pts: 20, title: true },
      { re: /\d,\d/, pts: 5, title: true },
      { re: /\((?:[RSEZ]|\d*[RSEZ](?:,\s*\d*[RSEZ])*)\)-/, pts: 22, title: true },
      { re: /\b(?:alpha|beta|gamma|delta|epsilon|omega|ortho|meta|para|cis|trans|sym|tert|sec)[\s-]/i, pts: 5, title: true },
      { re: /\b(?:stabilized|inhibited|solution|anhydrous|pure|liquid|gas|technical|grade|compressed|refrigerated|monomer|polymer(?:ized)?|homopolymer|reagent|analytical)\b/i, pts: 26, title: true },
      { re: /\(\d+CI\)|\[[A-Z]{3,}\]|\bUSP\b|\bJAN\b|\bINN\b|\bBAN\b/i, pts: 45, title: true },
      { re: /\s[A-Z]{1,4}\d*$/, pts: 38, title: false }   // trade suffix; Title exempt ("Bisphenol A")
    ];
    function pcIsJunk(s) {
      if (!s) return true;
      var t = String(s).trim();
      if (t.length < 3 || t.length > 40) return true;
      if (PC_REJECT_PREFIX.test(t)) return true;
      for (var i = 0; i < PC_REJECT_EXACT.length; i++) if (PC_REJECT_EXACT[i].test(t)) return true;
      if (/\d/.test(t) && t === t.toUpperCase() && !/[\s,()]/.test(t) && t.length > 8) return true;
      return false;
    }
    function pcNorm(s) { return String(s).toLowerCase().replace(/[^a-z0-9]/g, ''); }
    var PC_KEEP_UPPER = /^(N|O|S|P|C|R|Z|E|D|L|H)$/;
    function pcPrettyCase(s) {
      if (s.replace(/[^A-Za-z]/g, '').length < 4) return s;
      if (s !== s.toUpperCase()) {
        return s.replace(/[A-Z]{4,}/g, function (w) { return w[0] + w.slice(1).toLowerCase(); });
      }
      return s.toLowerCase().replace(/[A-Za-z]+/g, function (w, off) {
        if (w.length <= 2 && PC_KEEP_UPPER.test(w.toUpperCase())) return w.toUpperCase();
        var prev = s[off - 1], prev2 = s[off - 2];
        var afterNumericHyphen = prev === '-' && (prev2 === undefined || /[\d,]/.test(prev2));
        return (off === 0 || prev === ' ' || prev === '(' || afterNumericHyphen)
          ? w[0].toUpperCase() + w.slice(1) : w;
      });
    }
    // "poly(" + the monomer's name, minus PubChem's title case. Lower-casing
    // the whole name also lowered what belongs to it: poly(n-isopropyl...),
    // bisphenol a. Only capitalised words are lowered; single capitals
    // (N-, O-, D/L, E/Z, bisphenol A) and acronyms stay.
    // Sentence-case names ("1,3-Butadiene", "N-Vinylpyrrolidone") read wrong
    // mid-sentence; lower the words but keep locants and N- prefixes.
    function midSentence(name) {
      return String(name).replace(/\b[A-Z][a-z]{2,}/g, function (w) { return w.toLowerCase(); });
    }
    function polyNameOf(name) {
      return 'poly(' + midSentence(name) + ')';
    }
    function pcPickCommonName(synonyms, title) {
      var seen = {}, cands = [];
      var tk = title ? pcNorm(title) : null;
      (synonyms || []).slice(0, 32).forEach(function (raw, i) {
        var s = String(raw).trim();
        if (pcIsJunk(s)) return;
        var k = pcNorm(s);
        if (!k || seen[k]) return;
        seen[k] = 1;
        var isTitle = tk !== null && k === tk;
        var pts = i * 3.2;
        PC_SIGNALS.forEach(function (sig) {
          if (isTitle && !sig.title) return;
          if (sig.re.test(s)) pts += sig.pts;
        });
        pts += Math.max(0, s.length - 14) * 0.95;
        var words = s.trim().split(/\s+/).length;
        if (words > 3) pts += (words - 3) * 10;
        if (/^[a-z]/.test(s) && s === s.toLowerCase() && /\d/.test(s)) pts += 6;
        if (!pcLooksChemical(s)) pts += 30;
        if (isTitle) pts -= 10;
        cands.push({ name: pcPrettyCase(isTitle ? title : s), score: pts });
      });
      cands.sort(function (a, b) { return a.score - b.score; });
      return cands.length ? cands[0].name : (title || null);
    }
    // CAS lives only in the synonym list. The regex is anchored on purpose:
    // EC/EINECS numbers (3-3-1 digits) would otherwise pass, and the check
    // digit rejects near-miss registry strings.
    function pcCasCheck(body) {
      var sum = 0, rev = body.split('').reverse();
      for (var i = 0; i < rev.length; i++) sum += (i + 1) * Number(rev[i]);
      return sum % 10;
    }
    function pcExtractCAS(synonyms) {
      for (var i = 0; i < (synonyms || []).length; i++) {
        var m = /^(\d{2,7})-(\d{2})-(\d)$/.exec(String(synonyms[i]).trim());
        if (m && pcCasCheck(m[1] + m[2]) === Number(m[3])) return m[0];
      }
      return null;
    }

    // ---------- Monomer reconstruction (validated rule chain) ----------
    // When a drawing has no library match, reconstruct the most plausible
    // monomer so PubChem can NAME the polymer, instead of naming an H-capped
    // fragment (polyethylene's unit caps to "ethane"). Rules, in priority
    // order, each validated against the whole library plus adversarial cases:
    //   V vinyl: ends on adjacent atoms -> double that bond (styrene). Guarded
    //     to C-C/C-O/C-N/C-S pairs (never Si=O for a siloxane) outside rings.
    //   D diene: ends 3 bonds apart across C-C=C-C -> shift to C=C-C=C
    //     (butadiene). Ring atoms excluded so poly(p-phenylene) can't misfire.
    //   R ring-opening: ends 3-7 atoms apart, one end C and the other O/N/S,
    //     no ring atoms on the path -> close the ring (caprolactone, lactide).
    //     3-rings with an acyl end (alpha-lactone) or an N-acyl heteroatom
    //     (2-oxazoline backbones) are refused - both would name confidently
    //     wrong monomers.
    //   S condensation: an acyl end plus a heteroatom end -> hydrolytically
    //     cut every internal ester/amide linkage, cap acyls with OH, and
    //     report the co-monomer pieces (PET -> ethylene glycol + terephthalic
    //     acid). The condensate note stays honest: "with loss of water".
    //   Fragment: everything else (PPS, PEEK, siloxanes) - any rule that
    //     named these would name them wrongly.
    var RECON_HETERO = { O: 1, N: 1, S: 1 };
    var RECON_MAXVAL = { C: 4, N: 3, O: 2, S: 2, Si: 4, P: 3, F: 1, Cl: 1, Br: 1, I: 1 };
    var RECON_DBL_OK = { 'C|C': 1, 'C|O': 1, 'C|N': 1, 'C|S': 1 };

    function reconPrep(sub) {
      var stars = sub.atoms.filter(function (a) { return a.el === '*'; });
      if (stars.length !== 2) return null;
      var starId = {}; stars.forEach(function (s) { starId[s.id] = true; });
      var atoms = sub.atoms.filter(function (a) { return !starId[a.id]; })
        .map(function (a) { return { id: a.id, el: a.el, charge: a.charge }; });
      var bonds = sub.bonds.filter(function (b) { return !starId[b.a] && !starId[b.b]; })
        .map(function (b) { return { a: b.a, b: b.b, order: b.order || 1 }; });
      var nbrOfStar = {};
      sub.bonds.forEach(function (b) {
        if (starId[b.a] && !starId[b.b]) nbrOfStar[b.a] = b.b;
        else if (starId[b.b] && !starId[b.a]) nbrOfStar[b.b] = b.a;
      });
      var n0 = nbrOfStar[stars[0].id], n1 = nbrOfStar[stars[1].id];
      if (n0 == null || n1 == null) return null;
      var el = {}, adj = {}, valSum = {};
      atoms.forEach(function (a) { el[a.id] = a.el; adj[a.id] = []; valSum[a.id] = 0; });
      bonds.forEach(function (b) {
        adj[b.a].push({ to: b.b, bond: b }); adj[b.b].push({ to: b.a, bond: b });
        valSum[b.a] += b.order; valSum[b.b] += b.order;
      });
      return { atoms: atoms, bonds: bonds, n0: n0, n1: n1, el: el, adj: adj, valSum: valSum };
    }
    function reconPath(g, from, to) {
      var prev = {}, q = [from];
      prev[from] = null;
      while (q.length) {
        var cur = q.shift();
        if (cur === to) break;
        g.adj[cur].forEach(function (e) { if (!(e.to in prev)) { prev[e.to] = cur; q.push(e.to); } });
      }
      if (!(to in prev)) return null;
      var path = [], c = to;
      while (c != null) { path.unshift(c); c = prev[c]; }
      return path;
    }
    function reconBond(g, x, y) {
      for (var i = 0; i < g.adj[x].length; i++) if (g.adj[x][i].to === y) return g.adj[x][i].bond;
      return null;
    }
    function reconInRing(g, bond) {
      var seen = {}, q = [bond.a];
      seen[bond.a] = 1;
      while (q.length) {
        var cur = q.shift();
        for (var i = 0; i < g.adj[cur].length; i++) {
          var e = g.adj[cur][i];
          if (e.bond === bond) continue;
          if (e.to === bond.b) return true;
          if (!seen[e.to]) { seen[e.to] = 1; q.push(e.to); }
        }
      }
      return false;
    }
    function reconRingAtoms(g) {
      var set = {};
      g.bonds.forEach(function (b) { if (reconInRing(g, b)) { set[b.a] = 1; set[b.b] = 1; } });
      return set;
    }
    function reconCanAdd(g, id, n) {
      var m = RECON_MAXVAL[g.el[id]];
      return m != null && g.valSum[id] + n <= m;
    }
    function reconIsAcyl(g, c) {
      return g.el[c] === 'C' && g.adj[c].some(function (e) { return e.bond.order === 2 && g.el[e.to] === 'O'; });
    }
    function reconVinyl(g) {
      if (g.n0 === g.n1) return null;
      var bb = reconBond(g, g.n0, g.n1);
      if (!bb || bb.order !== 1) return null;
      var pair = [g.el[g.n0], g.el[g.n1]].sort().join('|');
      if (!RECON_DBL_OK[pair]) return null;
      if (reconInRing(g, bb)) return null;
      if (!reconCanAdd(g, g.n0, 1) || !reconCanAdd(g, g.n1, 1)) return null;
      return { kind: 'vinyl', atoms: g.atoms,
        bonds: g.bonds.map(function (b) { return b === bb ? { a: b.a, b: b.b, order: 2 } : { a: b.a, b: b.b, order: b.order }; }) };
    }
    function reconDiene(g) {
      if (g.n0 === g.n1) return null;
      var path = reconPath(g, g.n0, g.n1);
      if (!path || path.length !== 4) return null;
      for (var i = 0; i < 4; i++) if (g.el[path[i]] !== 'C') return null;
      var b1 = reconBond(g, path[0], path[1]), b2 = reconBond(g, path[1], path[2]), b3 = reconBond(g, path[2], path[3]);
      if (b1.order !== 1 || b2.order !== 2 || b3.order !== 1) return null;
      var rings = reconRingAtoms(g);
      for (var j = 0; j < 4; j++) if (rings[path[j]]) return null;
      if (!reconCanAdd(g, path[0], 1) || !reconCanAdd(g, path[3], 1)) return null;
      var bonds = g.bonds.map(function (x) { return { a: x.a, b: x.b, order: x.order }; });
      bonds[g.bonds.indexOf(b1)].order = 2;
      bonds[g.bonds.indexOf(b2)].order = 1;
      bonds[g.bonds.indexOf(b3)].order = 2;
      return { kind: 'diene', atoms: g.atoms, bonds: bonds };
    }
    function reconRing(g) {
      if (g.n0 === g.n1 || reconBond(g, g.n0, g.n1)) return null;
      var path = reconPath(g, g.n0, g.n1);
      if (!path) return null;
      var size = path.length;
      if (size < 3 || size > 7) return null;    // past 7 the closure names wrong macrocycles
      var rings = reconRingAtoms(g);
      for (var i = 0; i < path.length; i++) if (rings[path[i]]) return null;
      var e0 = g.el[g.n0], e1 = g.el[g.n1];
      var het = (RECON_HETERO[e0] ? 1 : 0) + (RECON_HETERO[e1] ? 1 : 0);
      if (het !== 1 || !(e0 === 'C' || e1 === 'C')) return null;
      if (!reconCanAdd(g, g.n0, 1) || !reconCanAdd(g, g.n1, 1)) return null;
      if (size === 3 && (reconIsAcyl(g, g.n0) || reconIsAcyl(g, g.n1))) return null;
      if (size === 3) {
        var hetEnd = RECON_HETERO[e0] ? g.n0 : g.n1;
        if (g.adj[hetEnd].some(function (e) { return reconIsAcyl(g, e.to); })) return null;
      }
      return { kind: 'ring', atoms: g.atoms,
        bonds: g.bonds.map(function (x) { return { a: x.a, b: x.b, order: x.order }; }).concat([{ a: g.n0, b: g.n1, order: 1 }]) };
    }
    function reconStep(g) {
      var endAcyl = reconIsAcyl(g, g.n0) ? g.n0 : (reconIsAcyl(g, g.n1) ? g.n1 : null);
      var endHet = RECON_HETERO[g.el[g.n0]] ? g.n0 : (RECON_HETERO[g.el[g.n1]] ? g.n1 : null);
      if (endAcyl == null || endHet == null || endAcyl === endHet) return null;
      var cuts = [];
      g.bonds.forEach(function (bd) {
        if (bd.order !== 1) return;
        var pairs = [[bd.a, bd.b], [bd.b, bd.a]];
        for (var i = 0; i < 2; i++) {
          var c = pairs[i][0], h = pairs[i][1];
          if (reconIsAcyl(g, c) && RECON_HETERO[g.el[h]] && !reconIsAcyl(g, h)) { cuts.push({ bond: bd, acyl: c }); return; }
        }
      });
      var cutSet = {};
      cuts.forEach(function (c) { cutSet[g.bonds.indexOf(c.bond)] = 1; });
      var atoms = g.atoms.map(function (a) { return { id: a.id, el: a.el, charge: a.charge }; });
      var bonds = g.bonds.filter(function (b, i) { return !cutSet[i]; })
        .map(function (b) { return { a: b.a, b: b.b, order: b.order }; });
      var n = 0;
      cuts.forEach(function (c) { var o = '_oh' + (n++); atoms.push({ id: o, el: 'O' }); bonds.push({ a: c.acyl, b: o, order: 1 }); });
      var oEnd = '_oh' + (n++); atoms.push({ id: oEnd, el: 'O' }); bonds.push({ a: endAcyl, b: oEnd, order: 1 });
      var adj = {}; atoms.forEach(function (a) { adj[a.id] = []; });
      bonds.forEach(function (b) { adj[b.a].push(b.b); adj[b.b].push(b.a); });
      var seen = {}, pieces = [];
      atoms.forEach(function (a) {
        if (seen[a.id]) return;
        var comp = {}, q = [a.id];
        seen[a.id] = 1; comp[a.id] = 1;
        while (q.length) {
          var c = q.shift();
          adj[c].forEach(function (t) { if (!seen[t]) { seen[t] = 1; comp[t] = 1; q.push(t); } });
        }
        pieces.push({
          atoms: atoms.filter(function (x) { return comp[x.id]; }),
          bonds: bonds.filter(function (x) { return comp[x.a] && comp[x.b]; })
        });
      });
      return { kind: pieces.length > 1 ? 'comonomers' : 'condensation', pieces: pieces };
    }
    function reconstructMonomer(sub) {
      var g = reconPrep(sub);
      if (!g) return null;
      return reconVinyl(g) || reconDiene(g) || reconRing(g) || reconStep(g) ||
        { kind: 'fragment', atoms: g.atoms, bonds: g.bonds };
    }

    // ---------- External identification via PubChem ----------
    var identifyToken = 0;
    function smilesOf(RDKit, atomList, bondList) {
      var ex = expandSuperatoms(atomList, bondList);
      var mol = molFrom(RDKit, molblockFrom(ex.atoms, ex.bonds));
      if (!mol) return null;
      var s = null;
      try { s = mol.get_smiles(); } catch (e) {}
      mol.delete();
      return s;
    }
    function pcLookupSmiles(smiles) {
      return pcFetch('https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/smiles/property/Title,IUPACName/JSON',
        { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: 'smiles=' + encodeURIComponent(smiles) })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (data) {
          var p = data && data.PropertyTable && data.PropertyTable.Properties && data.PropertyTable.Properties[0];
          return (p && p.CID) ? { cid: p.CID, title: p.Title || p.IUPACName || ('CID ' + p.CID) } : null;
        });
    }
    function pcSynonyms(cid) {
      return pcFetch('https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/' + cid + '/synonyms/JSON')
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (data) {
          var info = data && data.InformationList && data.InformationList.Information && data.InformationList.Information[0];
          return (info && info.Synonym) || [];
        });
    }
    function pcLink(cid, label) {
      return '<a href="https://pubchem.ncbi.nlm.nih.gov/compound/' + cid + '" target="_blank" rel="noopener noreferrer"><strong>' + escapeHtml(label) + '</strong></a>';
    }
    function liftPublications(el) {
      // Sit the publications right under the identification, ahead of the
      // weak "closest in library" cards, so the search visibly continues
      // into the papers for the identified polymer. Only ahead of WEAK ones:
      // a close analogue (a card above SIM_STRONG, outside the folded weak
      // list) is what the status line just announced, so it stays first.
      var resultsEl = document.getElementById('mol-results');
      if (resultsEl && resultsEl.querySelector(':scope > .mol-sim-item')) return;
      var pubEl = document.getElementById('mol-publications');
      if (pubEl && el.nextSibling !== pubEl) el.parentNode.insertBefore(pubEl, el.nextSibling);
    }

    function identifyExternally(sub, RDKit) {
      var el = document.getElementById('mol-identify');
      var myToken = ++identifyToken;
      var recon = reconstructMonomer(sub);
      if (!el || !recon) { renderPublications(null); return; }

      el.hidden = false;
      el.innerHTML = '<div class="mol-id-body guide-note">Identifying this structure in PubChem&hellip;</div>';
      var HEAD = '<div class="mol-id-head">Not in the reference library &mdash; identified by structure</div>';

      // Condensation family: name each hydrolysis piece (deduped), report the
      // co-monomer pair. Titles here are already common names, so the synonym
      // pass is skipped to stay inside PubChem's rate budget.
      if (recon.kind === 'comonomers' || recon.kind === 'condensation') {
        var smilesList = [], seenSmi = {};
        for (var i = 0; i < recon.pieces.length; i++) {
          var s = smilesOf(RDKit, recon.pieces[i].atoms, recon.pieces[i].bonds);
          if (!s) { showNoId(el, ''); renderPublications(null); return; }
          if (!seenSmi[s]) { seenSmi[s] = 1; smilesList.push(s); }
        }
        Promise.all(smilesList.map(pcLookupSmiles)).then(function (hits) {
          if (myToken !== identifyToken) return;
          hits = hits.filter(function (h) { return h; });
          if (!hits.length) { showNoId(el, smilesList[0]); renderPublications(null); return; }
          var names = hits.map(function (h) { return pcPrettyCase(h.title); });
          var links = hits.map(function (h, j) { return pcLink(h.cid, names[j]); });
          liftPublications(el);
          el.innerHTML = HEAD + '<div class="mol-id-body">This repeat unit is consistent with a condensation polymer of ' +
            links.join(' and ') + ' (with loss of water or another condensate). Publications below cover polymers of ' +
            (names.length > 1 ? 'this pair' : 'this monomer') + '.</div>';
          renderPublications({ name: 'polymers of ' + names.join(' + '), aka: [], queryTerms: [names.join(' ') + ' polymer'] });
        }).catch(function () {
          if (myToken !== identifyToken) return;
          showNoId(el, smilesList[0] || '');
          renderPublications(null);
        });
        return;
      }

      // Single-structure kinds: look up the reconstruction, then refine with
      // the synonym list (short common name + CAS) before naming the polymer.
      var smiles = smilesOf(RDKit, recon.atoms, recon.bonds);
      if (!smiles) { el.hidden = true; el.innerHTML = ''; renderPublications(null); return; }
      var MECH = {
        vinyl: 'The monomer of this repeat unit is ',
        diene: 'This repeat unit is consistent with 1,4-polymerisation of the diene ',
        ring: 'This repeat unit is consistent with ring-opening polymerisation of ',
        fragment: 'The closest compound in PubChem is '
      };
      pcLookupSmiles(smiles).then(function (hit) {
        if (myToken !== identifyToken) return;
        if (!hit) { showNoId(el, smiles); renderPublications(null); return; }
        if (recon.kind === 'fragment') {
          liftPublications(el);
          el.innerHTML = HEAD + '<div class="mol-id-body">' + MECH.fragment + pcLink(hit.cid, pcPrettyCase(hit.title)) +
            ' (CID ' + hit.cid + '). The linkage chemistry of this backbone can&rsquo;t be reduced to one monomer automatically.</div>';
          renderPublications({ name: pcPrettyCase(hit.title), aka: [] });
          return;
        }
        pcSynonyms(hit.cid).then(function (syn) {
          if (myToken !== identifyToken) return;
          var common = pcPickCommonName(syn, hit.title) || pcPrettyCase(hit.title);
          var cas = pcExtractCAS(syn);
          var polyName = polyNameOf(common);
          liftPublications(el);
          el.innerHTML = HEAD + '<div class="mol-id-body">' + MECH[recon.kind] + pcLink(hit.cid, common) +
            (cas ? ' (CAS ' + escapeHtml(cas) + ')' : ' (CID ' + hit.cid + ')') +
            ', so the polymer is likely <strong>' + escapeHtml(polyName) + '</strong>. Publications below are for that polymer.</div>';
          renderPublications({ name: polyName });   // the monomer's own papers are not the polymer's
        }).catch(function () {
          if (myToken !== identifyToken) return;
          var polyName = polyNameOf(hit.title);
          liftPublications(el);
          el.innerHTML = HEAD + '<div class="mol-id-body">' + MECH[recon.kind] + pcLink(hit.cid, pcPrettyCase(hit.title)) +
            ' (CID ' + hit.cid + '), so the polymer is likely <strong>' + escapeHtml(polyName) + '</strong>.</div>';
          renderPublications({ name: polyName });
        });
      }).catch(function () {
        if (myToken !== identifyToken) return;
        showNoId(el, smiles);
        renderPublications(null);
      });
    }
    // Name a plain drawn molecule through PubChem. Same lookup the repeat-unit
    // path uses, pointed at the drawing itself rather than at a reconstructed
    // monomer, and it says plainly that the library has no polymer from it -
    // which is a fact about this library, not about the molecule.
    function identifyDrawnMolecule(statusEl) {
      var el = document.getElementById('mol-identify');
      var myToken = ++identifyToken;
      statusEl.textContent = 'Not a repeat unit, and not a monomer of any polymer in this library. Identifying the molecule…';
      renderResults([]);
      if (!el) return;
      el.hidden = false;
      el.innerHTML = '<div class="mol-id-body guide-note">Identifying this structure in PubChem&hellip;</div>';
      var HEAD = '<div class="mol-id-head">Identified by structure</div>';
      var TAIL = ' No polymer in this library is made from it.';
      ensureRDKit().then(function (RDKit) {
        if (myToken !== identifyToken) return;
        var ex = expandSuperatoms(atoms, bonds);
        var smiles = smilesOf(RDKit, ex.atoms, ex.bonds);
        if (!smiles) { showNoId(el, ''); renderPublications(null); return; }
        return pcLookupSmiles(smiles).then(function (hit) {
          if (myToken !== identifyToken) return;
          if (!hit) { showNoId(el, smiles); renderPublications(null); return; }
          return pcSynonyms(hit.cid).then(function (syn) {
            if (myToken !== identifyToken) return;
            var common = pcPickCommonName(syn, hit.title) || pcPrettyCase(hit.title);
            var cas = pcExtractCAS(syn);
            liftPublications(el);
            el.innerHTML = HEAD + '<div class="mol-id-body">That is ' + pcLink(hit.cid, common) +
              (cas ? ' (CAS ' + escapeHtml(cas) + ')' : ' (CID ' + hit.cid + ')') + '.' + TAIL + '</div>';
            renderPublications({ name: common, aka: [] });
          }).catch(function () {
            if (myToken !== identifyToken) return;
            liftPublications(el);
            el.innerHTML = HEAD + '<div class="mol-id-body">That is ' + pcLink(hit.cid, pcPrettyCase(hit.title)) +
              ' (CID ' + hit.cid + ').' + TAIL + '</div>';
            renderPublications({ name: pcPrettyCase(hit.title), aka: [] });
          });
        });
      }).catch(function () {
        if (myToken !== identifyToken) return;
        showNoId(el, '');
        renderPublications(null);
      });
    }

    function showNoId(el, smiles) {
      el.hidden = false;
      el.innerHTML = '<div class="mol-id-head">Not in the reference library</div>' +
        '<div class="mol-id-body">Couldn’t name this structure automatically. Look it up by structure on ' +
        '<a href="https://pubchem.ncbi.nlm.nih.gov/#query=' + encodeURIComponent(smiles) +
        '" target="_blank" rel="noopener noreferrer">PubChem</a>.</div>';
    }

    // The drawing as a vinyl monomer's repeat unit: one connected molecule
    // with exactly one C=C outside any ring (so not a diene, an allene or a
    // cyclic olefin), opened to a single bond with a chain end on each carbon.
    function openedVinyl() {
      if (!atoms.length || atoms.some(function (a) { return a.el === '*' || a.charge; }) || fragmentCount() !== 1) return null;
      var byId = {};
      atoms.forEach(function (a) { byId[a.id] = a; });
      var cc = bonds.filter(function (b) { return b.order === 2 && byId[b.a].el === 'C' && byId[b.b].el === 'C' && !bondInRing(b); });
      if (cc.length !== 1) return null;
      var dbl = cc[0];
      if (bonds.some(function (b) { return b !== dbl && b.order >= 2 && (b.a === dbl.a || b.b === dbl.a || b.a === dbl.b || b.b === dbl.b) && byId[b.a].el === 'C' && byId[b.b].el === 'C'; })) return null;
      var subAtoms = atoms.map(function (a) { return { id: a.id, el: a.el, charge: a.charge }; })
        .concat([{ id: 'S0', el: '*' }, { id: 'S1', el: '*' }]);
      var subBonds = bonds.map(function (b) {
        return b === dbl ? { a: b.a, b: b.b, order: 1 } : { a: b.a, b: b.b, order: b.order, stereo: b.geom || undefined };
      }).concat([{ a: 'S0', b: dbl.a, order: 1 }, { a: 'S1', b: dbl.b, order: 1 }]);
      return { atoms: subAtoms, bonds: subBonds, boundaryCount: 2, atomCount: atoms.length };
    }

    // The drawing as a ring-opening monomer's repeat unit: a lactone or lactam
    // opened at its acyl-heteroatom ring bond, or a 3- to 5-membered cyclic
    // ether (epoxide, oxetane, THF) at a ring C-O bond. Cyclic carbonates are
    // left out on purpose: the five-membered ones are by-products that do not
    // ring-open back to the polymer, and saying otherwise was a fixed error.
    function openedRing() {
      if (!atoms.length || atoms.some(function (a) { return a.el === '*' || a.charge; }) || fragmentCount() !== 1) return null;
      var byId = {}, adj = {};
      atoms.forEach(function (a) { byId[a.id] = a; adj[a.id] = []; });
      bonds.forEach(function (b) { adj[b.a].push(b); adj[b.b].push(b); });
      var other = function (b, id) { return b.a === id ? b.b : b.a; };
      var ringSize = function (bond) {   // shortest path between its ends, avoiding it
        var dist = {}, q = [bond.a]; dist[bond.a] = 0;
        while (q.length) {
          var x = q.shift();
          if (x === bond.b) return dist[x] + 1;
          adj[x].forEach(function (e) { var y = other(e, x); if (e !== bond && dist[y] == null) { dist[y] = dist[x] + 1; q.push(y); } });
        }
        return null;
      };
      var carbonylC = function (id) {
        return byId[id].el === 'C' && adj[id].some(function (e) { return e.order === 2 && byId[other(e, id)].el === 'O'; });
      };
      var acyl = [], ether = [];
      bonds.forEach(function (b) {
        if (b.order !== 1) return;
        var n = ringSize(b);
        if (!n || n > 8) return;
        var c = carbonylC(b.a) ? b.a : carbonylC(b.b) ? b.b : null, h = c && other(b, c);
        if (c && (byId[h].el === 'O' || byId[h].el === 'N')) {
          // O-C(=O)-O in the ring is a carbonate, not a lactone.
          var carbonate = adj[c].some(function (e) { var y = other(e, c); return y !== h && e.order === 1 && byId[y].el === 'O'; });
          if (!carbonate) acyl.push(b);
          return;
        }
        var o = byId[b.a].el === 'O' ? b.a : byId[b.b].el === 'O' ? b.b : null;
        if (o && n <= 5 && byId[other(b, o)].el === 'C' && !carbonylC(other(b, o)) &&
            adj[o].length === 2 && adj[o].every(function (e) { var y = other(e, o); return byId[y].el === 'C' && !carbonylC(y); })) ether.push(b);
      });
      var cut = acyl.length === 1 ? acyl[0] : (!acyl.length && ether.length && ether.length <= 2 ? ether[0] : null);
      if (!cut) return null;
      var subAtoms = atoms.map(function (a) { return { id: a.id, el: a.el, charge: a.charge }; })
        .concat([{ id: 'S0', el: '*' }, { id: 'S1', el: '*' }]);
      var subBonds = bonds.filter(function (b) { return b !== cut; })
        .map(function (b) { return { a: b.a, b: b.b, order: b.order, stereo: b.geom || undefined }; })
        .concat([{ a: 'S0', b: cut.a, order: 1 }, { a: 'S1', b: cut.b, order: 1 }]);
      return { atoms: subAtoms, bonds: subBonds, boundaryCount: 2, atomCount: atoms.length };
    }

    // Under the status after an opened-monomer search: the repeat unit the
    // search actually used is not on the canvas, so offer to put it there
    // (through the SMILES import, which lays it out and brackets it).
    function showDerivedUnit(sub) {
      var status = document.getElementById('mol-status');
      if (!status) return;
      var el = document.getElementById('mol-derived');
      if (!el) {
        el = document.createElement('p');
        el.id = 'mol-derived';
        el.className = 'guide-note';
        status.parentNode.insertBefore(el, status.nextSibling);
        // Any other search rewrites the status without the opened-monomer
        // lead-in; the offer goes with it.
        new MutationObserver(function () {
          if (!/^That is not a listed monomer/.test(status.textContent)) el.hidden = true;
        }).observe(status, { childList: true, characterData: true, subtree: true });
      }
      el.hidden = false;
      el.innerHTML = 'The results above are for the repeat unit, not the monomer you drew. ' +
        '<button type="button" class="copy-btn" id="mol-derived-draw">Put that repeat unit on the canvas</button>';
      document.getElementById('mol-derived-draw').addEventListener('click', function () {
        ensureRDKit().then(function (RDKit) {
          var mol = molFrom(RDKit, molblockFrom(sub.atoms, sub.bonds)), smi = null;
          if (mol) { try { smi = mol.get_smiles(); } catch (e) {} mol.delete(); }
          var input = document.getElementById('mol-smiles-input');
          if (!smi || !input) return;
          input.value = smi;
          el.hidden = true;
          importSmiles();
        });
      });
    }
    function hideDerivedUnit() {
      var el = document.getElementById('mol-derived');
      if (el) el.hidden = true;
    }

    function runStructureSearch() {
      hideDerivedUnit();
      var statusEl = document.getElementById('mol-status');
      if (!statusEl) return;
      // Explicit "*" attachment points define the repeat unit's ends more
      // directly than a drawn box, so when the drawing has exactly two of them
      // (a loaded or recognized repeat unit) search from those and ignore any
      // cosmetic bracket. Otherwise a hand-drawn bracket marks the unit.
      // Two or more brackets means a copolymer: identify each bracketed block
      // separately and report the combination. A bottlebrush is the exception:
      // its second bracket is a side chain nested inside the repeat unit, not a
      // second block further along the chain, so it is searched as the single
      // unit it is. Sent down the block path it reports the backbone as having
      // too many open ends, which is true of every graft and beside the point.
      var hasNestedRepeat = brackets.some(function (r) { return r.role === 'sidechain'; });
      if (brackets.length >= 2 && !hasNestedRepeat) { runCopolymerSearch(); return; }

      var sub = currentRepeatUnit();
      if (!sub) {
        // Before refusing, ask the other question: is this a monomer?
        if (searchAsMonomer(statusEl)) return;
        // Two separate molecules on the canvas is the commonest reason a
        // drawing identifies as nothing, and the least obvious - the drawing
        // looks fine and the mass readout used to add the pieces together.
        var pieceCount = fragmentCount();
        if (pieceCount > 1) {
          statusEl.textContent = 'This drawing is ' + pieceCount + ' separate molecules, so there is nothing single to identify. ' +
            'Join them into one structure, or delete all but the one you want.';
          renderResults([]);
          return;
        }
        // One connected molecule that is not a repeat unit and not a monomer of
        // anything here is still a molecule, and this tool already knows how to
        // name one - it does it for unrecognised repeat units. Answering "draw a
        // monomer" to someone who has just drawn one is the least useful reply
        // available.
        // A vinyl monomer the library does not list still says what it would
        // make: open its one C=C and search that repeat unit, which finds the
        // polymer if it is here under another route and the nearest ones if not.
        var opened = openedVinyl();
        if (opened) {
          searchSub(opened, 'That is not a listed monomer, so the search used the repeat unit its C=C opens to. ');
          showDerivedUnit(opened);
          return;
        }
        var ring = openedRing();
        if (ring) {
          searchSub(ring, 'That is not a listed monomer, so the search used the repeat unit its ring opens to. ');
          showDerivedUnit(ring);
          return;
        }
        if (atoms.some(function (a) { return a.el !== '*'; })) {
          identifyDrawnMolecule(statusEl);
          return;
        }
        statusEl.textContent = 'Draw a repeat unit and mark it with the Bracket tool — or draw a monomer, and this will tell you what it polymerises to.';
        renderResults([]);
        return;
      }
      searchSub(sub);
    }

    // ---------- Reaction scheme: monomer -> polymer ----------
    //
    // Shown for an exact match whose monomer can be RECOVERED from the repeat
    // unit and verified by round trip (polymer-graph.js deriveMonomer). About
    // 500 of the library's drawn entries qualify; the rest say why they cannot
    // rather than render a guess.
    //
    // Step-growth used to be excluded wholesale, on the reasoning that a
    // polyester unit came from a diol and a diacid and one unit cannot say
    // which pair. That is true of the OPEN unit only. Closing it turns the
    // backbone into a ring whose ester or amide linkages are exactly the bonds
    // that formed, so the pair is recoverable after all - and comes back with
    // the byproduct, which is what separates a polyester from a polyurethane.
    //
    // What sits over the arrow is the entry's own mechanism class and nothing
    // else. THERE IS NO REAGENT DATA IN THIS LIBRARY: no initiator, catalyst,
    // solvent or temperature field exists on any of the 654 entries. Printing
    // "AIBN, 60 °C" here would be inventing it, so the arrow carries what is
    // actually known and points at the mechanisms page for the rest.
    var SCHEME_LABEL = {
      vinyl: 'chain-growth addition',
      diene: '1,4-addition',
      ring: 'ring-opening'
    };
    // A condensation and a polyaddition are both step-growth and are not the
    // same reaction: a polyester expels water at every bond it forms, a
    // polyurethane expels nothing. The byproduct is what tells them apart, so
    // the arrow is labelled from that rather than from the class.
    function schemeLabelFor(m) {
      if (m.kind === 'condensation') {
        if (!m.byproduct) return 'step-growth addition';
        var n = m.bondsFormed > 1 ? m.bondsFormed + ' ' : '';
        return 'step-growth condensation, − ' + n + 'H₂O';
      }
      return SCHEME_LABEL[m.kind] || 'polymerisation';
    }

    // Where the "+" goes when a laid-out half holds more than one molecule.
    // A condensation puts two monomers left of the arrow and RDKit sets them
    // side by side with nothing between them, which reads as one molecule drawn
    // oddly rather than as two reagents. Positions are found from the laid-out
    // coordinates rather than assumed, so the sign lands in the real gap
    // whatever order RDKit chose to place the fragments in.
    function plusPositions(part) {
      if (!part || !part.atoms || !part.atoms.length) return [];
      if (part.plus) return part.plus;   // layoutParts knows where its labels end
      var adj = {}, byId = {};
      part.atoms.forEach(function (a) { adj[a.id] = []; byId[a.id] = a; });
      part.bonds.forEach(function (b) {
        if (adj[b.a] && adj[b.b]) { adj[b.a].push(b.b); adj[b.b].push(b.a); }
      });
      var seen = {}, comps = [];
      part.atoms.forEach(function (a) {
        if (seen[a.id]) return;
        var stack = [a.id], ids = [];
        seen[a.id] = 1;
        while (stack.length) {
          var c = stack.pop(); ids.push(c);
          (adj[c] || []).forEach(function (nb) { if (!seen[nb]) { seen[nb] = 1; stack.push(nb); } });
        }
        var xs = ids.map(function (i) { return byId[i].x; });
        var ys = ids.map(function (i) { return byId[i].y; });
        comps.push({
          min: Math.min.apply(null, xs), max: Math.max.apply(null, xs),
          cy: (Math.min.apply(null, ys) + Math.max.apply(null, ys)) / 2
        });
      });
      if (comps.length < 2) return [];
      comps.sort(function (p, q) { return p.min - q.min; });
      var out = [];
      for (var i = 1; i < comps.length; i++) {
        out.push({ x: (comps[i - 1].max + comps[i].min) / 2, y: (comps[i - 1].cy + comps[i].cy) / 2 });
      }
      return out;
    }
    function reactionSchemeHtml(p) {
      if (!p) return '';
      // No stored repeat unit used to return '' here, before anything looked at
      // the conditions - so Butyl rubber and LLDPE, both copolymers with no
      // single unit to draw, showed nothing at all despite having a sourced
      // procedure. The conditions do not depend on there being a structure.
      if (!Array.isArray(p.atoms) || !p.atoms.length) {
        return conditionsOnlyHtml(p, 'no single repeat unit is stored for this entry, so there is nothing to derive a monomer from');
      }
      // Some entries pass every structural test and are still wrong, because
      // the polymerisation is not the isomerisation the class implies and only
      // the curated monomer NAME reveals it. Those carry an explicit opt-out
      // with the reason, rather than being caught by a rule that does not exist.
      if (p.noScheme) return conditionsOnlyHtml(p, p.noScheme);
      var m = PG.deriveMonomer(p.atoms, p.bonds, p.cls);
      // No derivable monomer does not mean nothing is known: where a sourced
      // procedure exists it is the only way the tool can say how the polymer is
      // made, and gating the conditions behind the drawing hid them on exactly
      // the entries that needed them most.
      // Step-growth used to end here unconditionally. Most of it no longer
      // does - closing the repeat unit turns the backbone into a ring whose
      // ester or amide linkages are the bonds that formed, and cutting them
      // gives the pair back. What still lands here is the step-growth the
      // repeat unit genuinely cannot resolve: a carbonate (the diol is
      // recoverable, the phosgene or diaryl carbonate is not), a urea
      // (symmetric in its two nitrogens, so nothing says which came from the
      // diamine), an anhydride, or a glycosidic backbone.
      if (!m) return conditionsOnlyHtml(p, 'the backbone of this one cannot be resolved into a monomer pair - either the linkage is symmetric, so the repeat unit does not say which side came from which reagent, or one of the two reagents leaves nothing of itself behind');
      pendingScheme = { polymer: p, monomer: m };
      return '<div class="mol-scheme" id="mol-scheme">' +
        '<h3>How it is made</h3>' +
        '<canvas id="mol-scheme-canvas" width="900" height="200"></canvas>' +
        '<div class="mol-scheme-actions">' +
        '<button type="button" id="mol-scheme-edit" class="copy-btn" title="Put this scheme on the drawing canvas, where you can add reagents and conditions and export it">&#9998; Edit as a drawing</button>' +
        '<button type="button" id="mol-scheme-copy" class="copy-btn" title="Copy this scheme to the clipboard as an image, ready to paste into a slide or a document">&#128203; Copy image</button>' +
        '</div>' +
        '<p id="mol-scheme-note"></p>' +
        '</div>';
    }
    // The conditions on their own, for a polymer whose reaction cannot be
    // drawn. Same panel, no canvas.
    // `why` is the actual reason no scheme could be drawn, and it differs per
    // entry - step-growth, no stored repeat unit, or a curated noScheme opt-out
    // whose text explains a monomer that does not exist. It used to be hardcoded
    // to the step-growth sentence, which would have told a reader that
    // poly(vinyl alcohol) is a step polymerisation.
    function conditionsOnlyHtml(p, why) {
      var c = p && p.conditions;
      if (!c) return '';
      return '<div class="mol-scheme" id="mol-scheme">' +
        '<h3>How it is made</h3>' +
        '<p id="mol-scheme-note"><span class="mol-cond" style="border-top:0;margin-top:0;padding-top:0;">' +
        '<strong>How it is run (' + escapeHtml(c.process) + ').</strong> ' + escapeHtml(c.detail) +
        ' <em>' + escapeHtml(c.source) + '</em></span>' +
        '<br><span style="font-size:0.92em;">No scheme is drawn: ' + escapeHtml(why || 'no monomer can be derived from this repeat unit') + '. ' +
        '<a href="mechanisms.html">Mechanisms</a> covers how these polymerisations are actually run.</span></p>' +
        '</div>';
    }
    var pendingScheme = null;

    // Lay the monomer in the left third and the polymer in the right third of
    // a box, in that box's coordinates. Shared by the preview panel and by
    // "Edit as a drawing", so the figure you edit is the figure you were shown.
    // Lay a graph out with RDKit coordinates, fitted to a box. Atom ORDER is
    // preserved end to end, which is what lets a substructure match's atom
    // indices be used against the result.
    function layoutGraph(RDKit, graph, w, h, textbook) {
      var ex = expandSuperatoms(graph.atoms, graph.bonds);
      var mol = molFrom(RDKit, molblockFrom(ex.atoms, ex.bonds));
      var mb = null;
      if (mol) {
        try { mb = mol.get_new_coords(); } catch (e) {}
        if (!mb) { try { mb = mol.get_molblock(); } catch (e2) {} }
        mol.delete();
      }
      var parsed = mb && parseMolblockToEditor(mb);
      if (!parsed || !parsed.atoms.length) return null;
      // A repeat unit laid out the textbook way - backbone level, pendants
      // hanging - as the SMILES import does, so its bracket stands upright.
      if (textbook) layoutBest(parsed);
      var pos = fitParsedCoords(parsed, { width: w, height: h });
      return {
        atoms: parsed.atoms.map(function (ra, i) { return { id: i + 1, el: ra.el || 'C', x: pos[i].x, y: pos[i].y }; }),
        bonds: parsed.bonds.map(function (rb) { return { id: rb.a * 1000 + rb.b, a: rb.a, b: rb.b, order: rb.order }; })
      };
    }

    // Two or more molecules, each laid out on its own at the same bond length
    // and set side by side with room for a "+" between. Laid out as one, RDKit
    // packed the fragments as it pleased: PET's ethylene glycol sat on
    // terephthalic acid's hydroxyl with the "+" drawn over the ring. Atoms keep
    // their source order, which highlightCentre relies on.
    function layoutParts(RDKit, graph, w, h) {
      var idx = {}, comp = graph.atoms.map(function () { return -1; }), n = 0;
      graph.atoms.forEach(function (a, i) { idx[a.id] = i; });
      graph.atoms.forEach(function (a, i) {
        if (comp[i] >= 0) return;
        var stack = [i]; comp[i] = n;
        while (stack.length) {
          var c = stack.pop();
          graph.bonds.forEach(function (b) {
            var j = idx[b.a] === c ? idx[b.b] : idx[b.b] === c ? idx[b.a] : -1;
            if (j >= 0 && comp[j] < 0) { comp[j] = n; stack.push(j); }
          });
        }
        n++;
      });
      if (n < 2) return layoutGraph(RDKit, graph, w, h);
      // The gaps are screen pixels and are not scaled with the molecules: the
      // labels and the "+" they hold stay full size however small the
      // structures are drawn. Each is sized from the atoms at the two facing
      // edges - a label reaches further right than left, because drawStructure
      // puts the H of NH2 or OH after the element - plus room for the "+".
      var BIG = 10000, PLUS = 26, pieces = [];
      function edgePad(laid, edge, side) {
        var labelled = laid.atoms.some(function (a) { return Math.abs(a.x - edge) < BOND_LEN * 0.5 && a.el !== 'C'; });
        return labelled ? (side > 0 ? 30 : 12) : 6;
      }
      for (var k = 0; k < n; k++) {
        var sub = { atoms: graph.atoms.filter(function (a, i) { return comp[i] === k; }) };
        var keep = {}; sub.atoms.forEach(function (a) { keep[a.id] = 1; });
        sub.bonds = graph.bonds.filter(function (b) { return keep[b.a]; });
        var laid = layoutGraph(RDKit, sub, BIG, BIG);
        if (!laid || laid.atoms.length !== sub.atoms.length) return layoutGraph(RDKit, graph, w, h);
        var xs = laid.atoms.map(function (a) { return a.x; }), ys = laid.atoms.map(function (a) { return a.y; });
        var minX = Math.min.apply(null, xs), maxX = Math.max.apply(null, xs);
        pieces.push({ laid: laid, minX: minX, maxX: maxX, padL: edgePad(laid, minX, -1), padR: edgePad(laid, maxX, 1),
          cy: (Math.min.apply(null, ys) + Math.max.apply(null, ys)) / 2, hgt: Math.max.apply(null, ys) - Math.min.apply(null, ys) });
      }
      var gaps = pieces.slice(1).map(function (p, k) { return pieces[k].padR + PLUS + p.padL; });
      var gapSum = gaps.reduce(function (s, g) { return s + g; }, 0);
      var total = pieces.reduce(function (s, p) { return s + p.maxX - p.minX; }, 0);
      var tall = Math.max.apply(null, pieces.map(function (p) { return p.hgt; }));
      var s = Math.min(1, (w - 70 - gapSum) / (total || 1), (h - 70) / (tall || 1));
      var out = { atoms: new Array(graph.atoms.length), bonds: [], plus: [] }, x = w / 2 - (total * s + gapSum) / 2, seen = 0;
      pieces.forEach(function (p, k) {
        var members = [];
        graph.atoms.forEach(function (a, i) { if (comp[i] === k) members.push(i); });
        p.laid.atoms.forEach(function (a, j) {
          out.atoms[members[j]] = { id: members[j] + 1, el: a.el, x: x + (a.x - p.minX) * s, y: h / 2 + (a.y - p.cy) * s };
        });
        p.laid.bonds.forEach(function (b) {
          var ia = members[b.a - 1], ib = members[b.b - 1];
          out.bonds.push({ id: (ia + 1) * 1000 + ib + 1, a: ia + 1, b: ib + 1, order: b.order });
        });
        x += (p.maxX - p.minX) * s;
        if (k < gaps.length) out.plus.push({ x: x + p.padR + PLUS / 2, y: h / 2 });
        x += gaps[k] || 0;
        seen += members.length;
      });
      return seen === graph.atoms.length ? out : layoutGraph(RDKit, graph, w, h);
    }

    function schemeLayout(RDKit, job, boxW, boxH) {
      function layout(graph, w, h, textbook) { return layoutGraph(RDKit, graph, w, h, textbook); }
      var third = Math.round(boxW * 0.36);
      var left = layoutParts(RDKit, job.monomer, third, boxH);
      var right = layout({ atoms: job.polymer.atoms, bonds: job.polymer.bonds }, third, boxH, true);
      if (!left || !right) return null;
      right.atoms.forEach(function (a) { a.x += boxW - third; });
      return { third: third, left: left, right: right };
    }

    // Put the derived scheme on the canvas so it can be finished by hand. This
    // is the join between the two halves of the feature: the tool supplies the
    // chemistry it can prove, and the annotation tools add the conditions it
    // deliberately refuses to invent. Until now the scheme was a picture with
    // no way out of it.
    function editSchemeOnCanvas(job) {
      ensureRDKit().then(function (RDKit) {
        var placed = schemeLayout(RDKit, job, canvas.width, canvas.height);
        if (!placed) { setStatus('That scheme could not be laid out for editing.'); return; }
        snapshot();
        atoms = []; bonds = []; brackets = []; arrows = []; labels = [];
        selectedAtom = null; selectedGroup = []; selectedArrow = null; selectedLabel = null;
        nextAtomId = 1; nextBondId = 1;
        resetView();
        [placed.left, placed.right].forEach(function (part) {
          var map = {};
          part.atoms.forEach(function (a) { map[a.id] = addAtom(a.el, a.x, a.y).id; });
          part.bonds.forEach(function (b) { addBond(map[b.a], map[b.b], b.order); });
        });
        var midY = canvas.height / 2;
        arrows.push({
          x1: placed.third + 24, y1: midY,
          x2: canvas.width - placed.third - 24, y2: midY,
          above: (job.polymer.conditions && job.polymer.conditions.summary) || '',
          below: schemeLabelFor(job.monomer),
          kind: 'arrow'
        });
        labels.push({ x: (canvas.width) / 2, y: midY + 24, text: 'n' });
        // The "+" has to come across to the editing canvas too, or a scheme
        // exported from here shows two reagents with nothing between them.
        plusPositions(placed.left).forEach(function (p) {
          labels.push({ x: p.x, y: p.y, text: '+' });
        });
        syncAnnotationPanel();
        draw();
        scrollEditorIntoView();
        setStatus('Scheme loaded for editing. Add your own reagents over the arrow — the library records none, so nothing here is claimed for you. ' +
          'Two molecules are on the canvas now, so "Search this structure" will not apply until you clear it.');
      }).catch(function () { setStatus('The chemistry engine could not load.'); });
    }
    function scrollEditorIntoView() {
      var card = document.getElementById('mol-editor-card');
      if (card && card.scrollIntoView) card.scrollIntoView({ behavior: (matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'), block: 'start' });
    }

    // Paint a soft band along each reaction-centre bond. `part` is the laid-out
    // half (atoms numbered 1..n in source order); `sourceAtoms` is the graph it
    // came from, so a library atom id maps to a laid-out atom by POSITION -
    // molblockFrom writes atoms in order and the layout preserves it. If the
    // counts disagree (a superatom expanded) the highlight is skipped rather
    // than drawn in the wrong place.
    var CENTRE_COLOR = 'rgba(37, 99, 235, 0.28)';
    function highlightCentre(pctx, part, centre, sourceAtoms) {
      if (!centre || !centre.length || !sourceAtoms) return;
      if (part.atoms.length !== sourceAtoms.length) return;
      var indexOfId = {};
      sourceAtoms.forEach(function (a, i) { indexOfId[a.id] = i; });
      pctx.save();
      pctx.strokeStyle = CENTRE_COLOR;
      pctx.lineWidth = 11;
      pctx.lineCap = 'round';
      centre.forEach(function (pair) {
        var ia = indexOfId[pair[0]], ib = indexOfId[pair[1]];
        if (ia == null || ib == null) return;
        var p1 = part.atoms[ia], p2 = part.atoms[ib];
        if (!p1 || !p2) return;
        // Only mark a bond that is actually THERE. A ring-opening centre is the
        // bond the ring closes across: it exists in the monomer and not in the
        // polymer, and drawing it on the polymer would be a band over nothing.
        var present = part.bonds.some(function (b) {
          return (b.a === p1.id && b.b === p2.id) || (b.a === p2.id && b.b === p1.id);
        });
        if (!present) return;
        pctx.beginPath();
        pctx.moveTo(p1.x, p1.y);
        pctx.lineTo(p2.x, p2.y);
        pctx.stroke();
      });
      pctx.restore();
    }

    function drawPendingScheme() {
      if (!pendingScheme) return;
      var job = pendingScheme;
      pendingScheme = null;
      var cv = document.getElementById('mol-scheme-canvas');
      var note = document.getElementById('mol-scheme-note');
      if (!cv) return;
      // The panel is re-created on every render, so its buttons are wired here
      // rather than once at startup.
      var editBtn = document.getElementById('mol-scheme-edit');
      if (editBtn) editBtn.addEventListener('click', function () { editSchemeOnCanvas(job); });
      var copyBtn = document.getElementById('mol-scheme-copy');
      if (copyBtn) copyBtn.addEventListener('click', function () {
        copyCanvasToClipboard(cv, function (err) {
          if (note) note.textContent = err || 'Scheme copied — paste it into a slide or a document.';
        });
      });
      ensureRDKit().then(function (RDKit) {
        var placed = schemeLayout(RDKit, job, cv.width, cv.height);
        if (!placed) { if (note) note.textContent = ''; return; }
        var third = placed.third, left = placed.left, right = placed.right;
        var pctx = cv.getContext('2d');
        pctx.clearRect(0, 0, cv.width, cv.height);
        var styles = getComputedStyle(document.body);
        var textColor = (styles.getPropertyValue('--text') || '#111').trim() || '#111';
        var bgColor = (styles.getPropertyValue('--card-bg') || '#fff').trim() || '#fff';
        var dim = (styles.getPropertyValue('--text-dim') || '#666').trim() || '#666';

        var savedAtoms = atoms, savedBonds = bonds, savedBrackets = brackets, savedCtx = ctx;
        var savedHover = hoverAtom, savedSel = selectedAtom, savedGroup = selectedGroup;
        ctx = pctx; brackets = []; hoverAtom = null; selectedAtom = null; selectedGroup = [];
        try {
          // The reaction centre, painted UNDER the structure so the bonds that
          // change are obvious without redrawing them. This is what a reaction
          // database charges for, and here it costs nothing: deriveMonomer had
          // to know which bond moved in order to move it.
          highlightCentre(pctx, left, job.monomer.centre, job.monomer.atoms);
          highlightCentre(pctx, right, job.monomer.centre, job.polymer.atoms);
          atoms = left.atoms; bonds = left.bonds;
          drawStructure(textColor, bgColor);
          // The repeat unit in the bracket-and-n a chemist writes, rather than
          // bare "*" ends: the same cosmetic bracket a loaded unit gets, with
          // its bars across the two bonds that continue the chain.
          atoms = right.atoms; bonds = right.bonds;
          var unitBracket = repeatUnitBracket();
          brackets = unitBracket ? [unitBracket] : [];
          // With the bracket drawn, a "*" beyond each bar says the same thing twice.
          hideStars = !!unitBracket;
          try { drawStructure(textColor, bgColor); } finally { hideStars = false; }
          brackets = [];
          plusPositions(left).forEach(function (p) {
            pctx.save();
            pctx.fillStyle = dim;
            pctx.font = '600 18px system-ui, sans-serif';
            pctx.textAlign = 'center';
            pctx.textBaseline = 'middle';
            pctx.fillText('+', p.x, p.y);
            pctx.restore();
          });
        } finally {
          ctx = savedCtx;
          atoms = savedAtoms; bonds = savedBonds; brackets = savedBrackets;
          hoverAtom = savedHover; selectedAtom = savedSel; selectedGroup = savedGroup;
        }

        // the arrow, and the mechanism over it
        var ax = third + 20, bx = cv.width - third - 20, ay = cv.height / 2;
        pctx.save();
        pctx.strokeStyle = dim;
        pctx.fillStyle = dim;
        pctx.lineWidth = 1.6;
        pctx.beginPath();
        pctx.moveTo(ax, ay);
        pctx.lineTo(bx - 8, ay);
        pctx.stroke();
        pctx.beginPath();
        pctx.moveTo(bx, ay);
        pctx.lineTo(bx - 9, ay - 4.5);
        pctx.lineTo(bx - 9, ay + 4.5);
        pctx.closePath();
        pctx.fill();
        // Sourced conditions ride above the arrow where a scheme puts them;
        // the mechanism drops below it. Where no conditions are recorded the
        // mechanism stays on top and the arrow says no more than it did.
        var cond = job.polymer.conditions;
        pctx.textAlign = 'center';
        if (cond) {
          pctx.font = '600 12px system-ui, sans-serif';
          pctx.textBaseline = 'bottom';
          pctx.fillText(cond.summary, (ax + bx) / 2, ay - 8);
          pctx.font = '11px system-ui, sans-serif';
          pctx.textBaseline = 'top';
          pctx.fillText(schemeLabelFor(job.monomer), (ax + bx) / 2, ay + 7);
        } else {
          pctx.font = '600 12px system-ui, sans-serif';
          pctx.textBaseline = 'bottom';
          pctx.fillText(schemeLabelFor(job.monomer), (ax + bx) / 2, ay - 7);
          pctx.font = '11px system-ui, sans-serif';
          pctx.textBaseline = 'top';
          pctx.fillText('n', (ax + bx) / 2, ay + 6);
        }
        pctx.restore();

        if (note) {
          var extra = job.monomer.kind === 'diene'
            ? ' The monomer carries no geometry of its own: the same butadiene gives the cis or the trans polymer depending on the catalyst, which is why both are separate entries here.'
            : '';
          var condHtml = cond
            ? ' <span class="mol-cond"><strong>How it is run (' + escapeHtml(cond.process) + ').</strong> ' +
              escapeHtml(cond.detail) + ' <em>' + escapeHtml(cond.source) + '</em></span>'
            : '';
          var plural = job.monomer.kind === 'condensation' && (job.monomer.parts || []).length > 1;
          // The monomer opens the sentence, and most are stored lower-case
          // ("isobornyl methacrylate"); capitalise it, but not a prefix like
          // "n-", "p-" or a locant, which keep their own case.
          note.innerHTML = escapeHtml(capFirst(job.polymer.monomer || 'The monomer')) +
            ' polymerises to this repeat unit. ' +
            (plural
              ? 'Both structures on the left are derived from the one on the right, by closing the repeat unit into a ring and cutting the linkages that formed when it polymerised, then checked by putting the polymer back together from them.'
              : 'The structure on the left is derived from the one on the right and checked by rebuilding the polymer from it.') +
            extra +
            (cond ? '' : ' <strong>No conditions are recorded for this polymer.</strong> Only a handful of entries carry a sourced procedure; the arrow names the mechanism and nothing more for the rest.') +
            ' <a href="mechanisms.html">Mechanisms</a> covers how these polymerisations are actually run.' + condHtml;
        }
      }).catch(function () { if (note) note.textContent = ''; });
    }

    // ---------- Chain preview: what your bracket actually means ----------
    //
    // The most common way a drawn repeat unit is wrong is silent: a bracket
    // cutting the wrong bond, or enclosing two units where one was meant. The
    // drawing looks fine either way, and the first sign of trouble is a search
    // that returns the wrong polymer or nothing at all. So draw the answer:
    // three units joined end to end, which is what the bracket claims.
    //
    // Rendering reuses drawStructure by swapping `ctx` and the atom/bond
    // arrays, the same trick the PNG and SVG exports already use, so the
    // preview cannot drift from how the editor draws.
    var CHAIN_PREVIEW_UNITS = 3;
    function showChainPreview() {
      var wrap = document.getElementById('mol-chain-preview');
      var note = document.getElementById('mol-chain-note');
      var pcanvas = document.getElementById('mol-chain-canvas');
      if (!wrap || !pcanvas) return;
      var sub = currentRepeatUnit();
      if (!sub) {
        wrap.hidden = false;
        if (note) note.textContent = 'Bracket a repeat unit first (or load one with two * chain ends) — the preview shows what that unit repeats into.';
        pcanvas.getContext('2d').clearRect(0, 0, pcanvas.width, pcanvas.height);
        return;
      }
      if (sub.boundaryCount !== 2) {
        wrap.hidden = false;
        if (note) note.textContent = 'A repeat unit needs exactly two open chain ends; this one has ' + sub.boundaryCount + '. Nothing to chain up yet.';
        pcanvas.getContext('2d').clearRect(0, 0, pcanvas.width, pcanvas.height);
        return;
      }
      // chainCopies names the chain ends __h/__t; the extractors name them S0/S1.
      var starIds = sub.atoms.filter(function (a) { return a.el === '*'; }).map(function (a) { return a.id; });
      var rename = {};
      rename[starIds[0]] = '__h';
      rename[starIds[1]] = '__t';
      var unit = {
        atoms: sub.atoms.map(function (a) { return { id: rename[a.id] || a.id, el: a.el, charge: a.charge }; }),
        bonds: sub.bonds.map(function (b) {
          var na = rename[b.a] || b.a, nb = rename[b.b] || b.b;
          // the head bond must read __h -> atom and the tail atom -> __t
          if (nb === '__h' || na === '__t') { var t = na; na = nb; nb = t; }
          return { a: na, b: nb, order: b.order, stereo: b.stereo };
        })
      };
      var chained = PG.chainCopies(unit, CHAIN_PREVIEW_UNITS);
      if (!chained) {
        wrap.hidden = false;
        if (note) note.textContent = 'That unit could not be chained up — its two open ends need to sit on the backbone.';
        return;
      }
      wrap.hidden = false;
      if (note) note.textContent = 'Loading the chemistry engine…';
      ensureRDKit().then(function (RDKit) {
        var ex = expandSuperatoms(chained.atoms, chained.bonds);
        var mol = molFrom(RDKit, molblockFrom(ex.atoms, ex.bonds));
        var mb = null;
        if (mol) {
          try { mb = mol.get_new_coords(); } catch (e) {}
          if (!mb) { try { mb = mol.get_molblock(); } catch (e2) {} }
          mol.delete();
        }
        var parsed = mb && parseMolblockToEditor(mb);
        if (!parsed || !parsed.atoms.length) {
          if (note) note.textContent = 'Could not lay out the chained units.';
          return;
        }
        var pos = fitParsedCoords(parsed, pcanvas);
        // Swap the editor's own state for the chained copy, draw, put it back.
        var savedAtoms = atoms, savedBonds = bonds, savedBrackets = brackets, savedCtx = ctx;
        var savedHover = hoverAtom, savedSel = selectedAtom, savedGroup = selectedGroup;
        atoms = parsed.atoms.map(function (ra, i) { return { id: i + 1, el: ra.el || 'C', x: pos[i].x, y: pos[i].y }; });
        bonds = parsed.bonds.map(function (rb) { return { id: rb.a * 1000 + rb.b, a: rb.a, b: rb.b, order: rb.order }; });
        brackets = []; hoverAtom = null; selectedAtom = null; selectedGroup = [];
        var pctx = pcanvas.getContext('2d');
        pctx.clearRect(0, 0, pcanvas.width, pcanvas.height);
        ctx = pctx;
        var styles = getComputedStyle(document.body);
        try {
          drawStructure((styles.getPropertyValue('--text') || '#111').trim() || '#111',
                        (styles.getPropertyValue('--card-bg') || '#fff').trim() || '#fff');
        } finally {
          ctx = savedCtx;
          atoms = savedAtoms; bonds = savedBonds; brackets = savedBrackets;
          hoverAtom = savedHover; selectedAtom = savedSel; selectedGroup = savedGroup;
        }
        if (note) {
          note.textContent = CHAIN_PREVIEW_UNITS + ' of your repeat unit joined end to end. If this is not the polymer you meant, ' +
            'the bracket is cutting the wrong bond or holding more than one unit.';
        }
      }).catch(function () {
        if (note) note.textContent = 'The chemistry engine could not load. Check your connection and try again.';
      });
    }

    // ---------- Search by monomer ----------
    //
    // The other direction: draw what you HAVE and find what it makes. Until
    // now drawing styrene - the actual monomer - returned "draw a repeat unit"
    // and no matches, even though the library derives styrene from polystyrene
    // for 207 entries. The information was there and only ran one way.
    //
    // Keyed on the plain-molecule hash of the DERIVED monomer, so a match means
    // the same verified round trip that put the scheme on screen; nothing new
    // is claimed here.
    // Indexed one MOLECULE at a time, not one derivation at a time. A
    // step-growth derivation returns two molecules, and hashing them together
    // indexes a disconnected pair that nobody will ever draw: terephthalic acid
    // on its own matched nothing, while the index held "terephthalic acid and
    // ethylene glycol, side by side". Split into parts it answers the question
    // a chemist actually asks - here is a diacid, what does it make? - and
    // terephthalic acid returns PET, PBT, PTT, PCT and Kevlar.
    // monomer-data.js: the same monomers, but named. Generated from this very
    // library by scripts/build-monomer-library.js, so a monomer's structure
    // cannot drift from the polymer it was derived out of - and CI fails if the
    // file is stale. Keyed Kekule-blind, because the drawn ring may alternate
    // the other way round from the stored one.
    var monomerByHash = null;
    function monomerRecordFor(atomList, bondList) {
      var mdb = window.MONOMER_DB;
      if (!mdb || !mdb.length) return null;
      if (!monomerByHash) {
        monomerByHash = {};
        mdb.forEach(function (m) {
          if (!m.atoms || !m.atoms.length) return;
          try { monomerByHash[PG.aromaticBlindHash(m.atoms, m.bonds)] = m; } catch (e) {}
        });
      }
      try { return monomerByHash[PG.aromaticBlindHash(atomList, bondList)] || null; }
      catch (e) { return null; }
    }

    // 78 silicones are made by ring-opening a cyclosiloxane, and decline a
    // scheme because one unit closed on itself is a two-membered ring that
    // never existed. That left D3 and D4 themselves unrecognised. Match the
    // real rings instead: three to six -[SiR2-O]- units closed into one (D3 is
    // the anionic living-ROP monomer, D4 the industrial one, D5/D6 also sold).
    // Rings are built only for the silicon count drawn, and cached by it:
    // building all four sizes for every silicone cost ~350 ms on first search.
    var cyclosiloxaneIdx = {};
    function cyclosiloxaneFor(al, bl) {
      var si = al.filter(function (a) { return a.el === 'Si'; }).length;
      if (si < 3) return null;
      var idx = cyclosiloxaneIdx[si];
      if (!idx) {
        idx = cyclosiloxaneIdx[si] = {};
        (window.POLYMER_DB || []).forEach(function (p) {
          if (p.cls !== 'Ring-opening (silicone)' || !Array.isArray(p.atoms) || !p.atoms.length) return;
          var perUnit = p.atoms.filter(function (a) { return a.el === 'Si'; }).length, n = si / perUnit;
          if (!perUnit || n !== Math.floor(n) || n < 3 || n > 6) return;
          var ends = ringEnds(p.atoms, p.bonds), byId = {};
          if (!ends) return;
          p.atoms.forEach(function (a) { byId[a.id] = a; });
          var els = [byId[ends[0].at].el, byId[ends[1].at].el].sort().join('');
          var linked = p.bonds.some(function (b) {
            return (b.a === ends[0].at && b.b === ends[1].at) || (b.a === ends[1].at && b.b === ends[0].at);
          });
          if (els !== 'OSi' || !linked) return;
          var r = ringOf(p.atoms, p.bonds, n), h = PG.aromaticBlindHash(r.atoms, r.bonds);
          (idx[h] || (idx[h] = { n: n, polymers: [] })).polymers.push(p);
        });
      }
      try { return idx[PG.aromaticBlindHash(al, bl)] || null; } catch (e) { return null; }
    }

    // Step-growth diacids are drawn as the acid chloride (the nylon rope trick)
    // or the dimethyl ester (DMT for PET) as often as the diacid the library
    // derives. Read those as the diacid. Two or more groups only, so methyl
    // acrylate is never "really" acrylic acid.
    function asDiacid(al, bl) {
      var adj = {}, byId = {}, toO = {}, drop = {}, n = 0;
      al.forEach(function (a) { adj[a.id] = []; byId[a.id] = a; });
      bl.forEach(function (b) {
        if (adj[b.a] && adj[b.b]) { adj[b.a].push({ n: b.b, o: b.order || 1 }); adj[b.b].push({ n: b.a, o: b.order || 1 }); }
      });
      function carbonyl(id) {
        return byId[id].el === 'C' && adj[id].some(function (e) { return e.o === 2 && byId[e.n].el === 'O'; });
      }
      var kind = '';
      al.forEach(function (a) {
        if (adj[a.id].length !== 1 || adj[a.id][0].o !== 1) return;
        var nb = adj[a.id][0].n;
        if (a.el === 'Cl' && carbonyl(nb)) { toO[a.id] = 1; n++; kind = 'acid chloride'; }
        else if (a.el === 'C' && byId[nb].el === 'O' && adj[nb].length === 2 &&
                 adj[nb].some(function (e) { return e.n !== a.id && carbonyl(e.n); })) { drop[a.id] = 1; n++; kind = 'dimethyl ester'; }
      });
      if (n < 2) return null;
      return {
        kind: kind,
        atoms: al.filter(function (a) { return !drop[a.id]; })
                 .map(function (a) { return toO[a.id] ? { id: a.id, el: 'O', charge: a.charge } : a; }),
        bonds: bl.filter(function (b) { return !drop[b.a] && !drop[b.b]; })
      };
    }
    // Look a drawn molecule up in the monomer library, as drawn and then as the
    // diacid it may stand in for. Returns { hits, atoms, bonds, via }.
    function monomerHits(al, bl) {
      var hits = withRecordHits(al, bl);
      if (hits.length) return { hits: hits, atoms: al, bonds: bl, via: '' };
      var acid = asDiacid(al, bl);
      hits = acid ? withRecordHits(acid.atoms, acid.bonds) : [];
      return hits.length ? { hits: hits, atoms: acid.atoms, bonds: acid.bonds, via: acid.kind } : null;
    }
    // monomer-data.js holds every monomer derived from a repeat unit (worked
    // out at build time, so the page no longer re-derives ~900 of them on the
    // first search) plus the real monomers of polymers whose repeat unit cannot
    // be reversed. `paired` marks the polymers it makes only with a partner.
    // Hits made alone come first (polyethylene and its grades before ETFE),
    // each group in library order.
    var polymerByName = null;
    function withRecordHits(al, bl) {
      var rec = monomerRecordFor(al, bl);
      if (!rec || !rec.polymers) return [];
      if (!polymerByName) {
        polymerByName = {};
        (window.POLYMER_DB || []).forEach(function (p, i) { if (p && p.name) polymerByName[p.name] = { p: p, i: i }; });
      }
      return rec.polymers.filter(function (n) { return polymerByName[n]; }).map(function (n) {
        return { p: polymerByName[n].p, i: polymerByName[n].i, m: { kind: rec.kind }, ofPair: (rec.paired || []).indexOf(n) >= 0 };
      }).sort(function (a, b) { return (a.ofPair - b.ofPair) || (a.i - b.i); });
    }
    function monomerLabel(r) {
      if (r.label) return r.label;
      var known = monomerRecordFor(r.atoms, r.bonds);
      var name = known && known.name ? midSentence(known.name) : (r.via ? 'a diacid' : 'a monomer');
      return name + (r.via ? ', drawn as its ' + r.via : '');
    }
    var RING_SIZE = ['tri', 'tetra', 'penta', 'hexa'];
    // One drawn piece as a monomer: the monomer index first, then a
    // cyclosiloxane ring (D3 + styrene is how PS-b-PDMS is made).
    function partHits(al, bl) {
      var r = monomerHits(al, bl);
      if (r) return r;
      var cyc = cyclosiloxaneFor(al, bl);
      return cyc ? {
        hits: cyc.polymers.map(function (p) { return { p: p, m: { kind: 'ring' }, ofPair: false }; }),
        atoms: al, bonds: bl, via: '', label: 'a cyclo' + RING_SIZE[cyc.n - 3] + 'siloxane'
      } : null;
    }
    // True when each drawn monomer makes a different one of the copolymer's
    // components and together they make all of them.
    function coversComponents(c, made) {
      if (!c.every(function (a) { return made.some(function (m) { return m.indexOf(a) >= 0; }); })) return false;
      return (function assign(i, used) {
        if (i === made.length) return true;
        return c.some(function (a, k) {
          if (used[k] || made[i].indexOf(a) < 0) return false;
          var u = used.slice(); u[k] = 1;
          return assign(i + 1, u);
        });
      })(0, []);
    }
    // A diol and a diacid side by side is how a step-growth polymer is drawn
    // on paper; styrene, butadiene and acrylonitrile side by side is ABS. Name
    // the parts and the polymer(s) they make together.
    function searchAsMonomerPair(ex, statusEl) {
      var comp = {}, ids = [];
      ex.atoms.forEach(function (a) { comp[a.id] = a.id; });
      function root(x) { while (comp[x] !== x) x = comp[x] = comp[comp[x]]; return x; }
      ex.bonds.forEach(function (b) { if (comp[b.a] != null && comp[b.b] != null) comp[root(b.a)] = root(b.b); });
      ex.atoms.forEach(function (a) { var r = root(a.id); if (ids.indexOf(r) < 0) ids.push(r); });
      if (ids.length !== 2 && ids.length !== 3) return false;
      var parts = ids.map(function (r) {
        var al = ex.atoms.filter(function (a) { return root(a.id) === r; });
        var bl = ex.bonds.filter(function (b) { return root(b.a) === r; });
        return partHits(al, bl);
      });
      // A monomer drawn beside an initiator, a solvent or a stray fragment is
      // still a monomer: answer for the pieces that are, and say what was left out.
      var known = parts.filter(Boolean), skipped = parts.length - known.length;
      if (!known.length) return false;
      var aside = !skipped ? '' : ' The other ' + (skipped === 1 ? 'molecule is' : skipped + ' molecules are') +
        ' not a monomer of any polymer here, so ' + (skipped === 1 ? 'it is' : 'they are') + ' left out.';
      if (known.length === 1) { reportMonomer(known[0], statusEl, aside); return true; }
      parts = known;
      var both = parts.length !== 2 ? [] : parts[0].hits.filter(function (x) {
        return x.ofPair && parts[1].hits.some(function (y) { return y.p === x.p; });
      }).map(function (x) { return x.p; });
      // Chain-growth copolymers: styrene + butadiene is SBR. A copolymer entry
      // names its homopolymers in `components`; it counts only when nothing
      // else is needed (ABS is not made from styrene and butadiene alone).
      var made = parts.map(function (r) { return r.hits.map(function (x) { return x.p.name; }); });
      (window.POLYMER_DB || []).forEach(function (p) {
        if (Array.isArray(p.components) && both.indexOf(p) < 0 && coversComponents(p.components, made)) both.push(p);
      });
      var labels = parts.map(monomerLabel);
      var names = 'Those are ' + labels.slice(0, -1).join(', ') + ' and ' + labels[labels.length - 1] + '.' + aside + ' ';
      if (!both.length) {
        // Real monomers that share no polymer here are still answers each.
        var each = [];
        parts.forEach(function (r) { r.hits.forEach(function (x) { if (each.indexOf(x.p) < 0) each.push(x.p); }); });
        statusEl.textContent = names + 'No polymer in this library is made from ' + (parts.length === 2 ? 'both' : 'all three') + '; on their own they give:';
        renderResults(each, null);
        renderPublications(null);
        return true;
      }
      var drawn = both.length === 1 && Array.isArray(both[0].atoms) && both[0].atoms.length && !both[0].noScheme;
      statusEl.textContent = names + 'Together they give ' +
        (both.length === 1 ? both[0].name + (drawn ? ' — the scheme below shows the pair:' : ':')
                           : both.length + ' polymers in this library:');
      renderResults(both, drawn ? schemeCandidate(both) : null);
      renderPublications(both[0]);
      return true;
    }

    // A drawn monomer gets the parent form a repeat unit gets (PG.parentForm
    // works from the chain ends, which a monomer has none of): lone
    // counter-ions dropped, ionised acids and protonated amines neutralised,
    // so sodium styrenesulfonate drawn as SO3- and Na+ is one molecule again.
    // Common polyatomic counter-ions by heavy-atom composition (elements in
    // alphabetical order): BF4-, PF6-, tosylate, triflate, TFSI, methyl and
    // ethyl sulfate, hydrogen sulfate, acetate.
    var COUNTER_IONS = { BF4: 1, F6P: 1, C7O3S: 1, CF3O3S: 1, C2F6NO4S2: 1, CO4S: 1, C2O4S: 1, O4S: 1, C2O2: 1 };
    function monomerParent(al, bl) {
      var bonded = {}, adj = {}, comp = {};
      al.forEach(function (a) { adj[a.id] = []; comp[a.id] = a.id; });
      function root(x) { while (comp[x] !== x) x = comp[x] = comp[comp[x]]; return x; }
      bl.forEach(function (b) {
        bonded[b.a] = bonded[b.b] = 1;
        if (adj[b.a] && adj[b.b]) { adj[b.a].push(b); adj[b.b].push(b); comp[root(b.a)] = root(b.b); }
      });
      // A charged piece whose composition is a known counter-ion goes, as a
      // lone Na+ or Cl- does.
      var pieces = {};
      al.forEach(function (a) { var r = root(a.id); (pieces[r] || (pieces[r] = [])).push(a); });
      var counter = {};
      Object.keys(pieces).forEach(function (r) {
        var ps = pieces[r], q = 0, n = {};
        ps.forEach(function (a) { q += a.charge || 0; n[a.el] = (n[a.el] || 0) + 1; });
        var key = Object.keys(n).sort().map(function (el) { return el + (n[el] > 1 ? n[el] : ''); }).join('');
        if (q && COUNTER_IONS[key] && ps.length < al.length) ps.forEach(function (a) { counter[a.id] = 1; });
      });
      var out = al.filter(function (a) { return !counter[a.id] && (bonded[a.id] || !(a.charge || /^(Li|Na|K|Rb|Cs|Mg|Ca|Ba)$/.test(a.el))); });
      if (!out.length || !out.concat(al).some(function (a) { return a.charge; })) return { atoms: al, bonds: bl };
      var chg = {}, net = 0;
      out = out.map(function (a) { chg[a.id] = a.charge || 0; net += a.charge || 0; return { id: a.id, el: a.el, charge: a.charge }; });
      out.forEach(function (a) {
        var nbs = adj[a.id].map(function (b) { return b.a === a.id ? b.b : b.a; });
        var nextToIon = nbs.some(function (n) { return chg[n]; });
        var valence = adj[a.id].reduce(function (s, b) { return s + (b.order || 1); }, 0);
        if (net < 0 && a.charge === -1 && /^(O|S|N)$/.test(a.el) && !nextToIon) { a.charge = 0; net++; }
        else if (net > 0 && a.charge === 1 && a.el === 'N' && valence < 4 && !nextToIon) { a.charge = 0; net--; }
      });
      return { atoms: out, bonds: bl.filter(function (b) { return !counter[b.a] && !counter[b.b]; }) };
    }

    function searchAsMonomer(statusEl) {
      if (!atoms.length) return false;
      if (atoms.some(function (a) { return a.el === '*'; })) return false;  // that is a repeat unit
      var ex = expandSuperatoms(atoms, bonds);
      ex = monomerParent(ex.atoms, ex.bonds);
      var found = monomerHits(ex.atoms, ex.bonds);
      var hits = found && found.hits;
      if (!hits) {
        if (searchAsMonomerPair(ex, statusEl)) return true;
        var cyc = cyclosiloxaneFor(ex.atoms, ex.bonds);
        if (!cyc) return false;
        statusEl.textContent = 'That is a cyclo' + RING_SIZE[cyc.n - 3] + 'siloxane, a ring of ' + cyc.n +
          ' Si–O units. Ring-opening polymerisation gives ' +
          (cyc.polymers.length === 1 ? cyc.polymers[0].name + ':' : cyc.polymers.length + ' polymers in this library:');
        renderResults(cyc.polymers, null);
        renderPublications(cyc.polymers[0]);
        return true;
      }
      reportMonomer(found, statusEl, '');
      return true;
    }
    // Say what one recognised monomer polymerises to. `aside` is a sentence
    // added after its name (what else in the drawing was left out).
    function reportMonomer(found, statusEl, aside) {
      var hits = found.hits;
      var names = hits.map(function (x) { return x.p.name; });
      // Dienes are the interesting case: one monomer, two polymers, and the
      // catalyst decides which. Say so rather than listing them silently.
      var isDiene = hits.every(function (x) { return x.m.kind === 'diene'; });
      // monomer-data.js knows what this molecule is CALLED. The index above
      // only knows that some polymer derives it, so without this the answer
      // was "that is a monomer" about a compound the library can name.
      // A step-growth monomer is only half the story, and saying so matters:
      // terephthalic acid does not polymerise on its own. The scheme drawn
      // below shows the partner, so the message only has to point at it.
      var allPaired = hits.every(function (x) { return x.ofPair; });
      var what = 'That is ' + monomerLabel(found) + '.' + aside;
      var lead = allPaired ? what + ' With its co-monomer it gives '
                           : what + ' It polymerises to ';
      statusEl.textContent = hits.length === 1
        ? lead + names[0] + (allPaired && !hits[0].p.noScheme ? ' — the scheme below shows the pair:' : ':')
        : lead + hits.length + ' polymers in this library' +
          (isDiene ? ' — same monomer, and the catalyst decides how it adds: cis-1,4, trans-1,4 or through one double bond' : '') +
          (allPaired ? ', each with a different partner:' : ':');
      // Several hits from one monomer usually means one polymer with declared
      // variants (polystyrene and its foam) or the diene pair, and those share a
      // repeat unit - so the scheme still belongs to the set.
      var hitPolymers = hits.map(function (x) { return x.p; });
      // One hit gets its scheme drawn. Several do not: they are different
      // polymers from different partners, and picking one to illustrate would
      // put a single diol on screen as though it were the answer for all of
      // them. The cards carry their own schemes when opened.
      renderResults(hitPolymers, hits.length === 1 ? schemeCandidate(hitPolymers) : null);
      renderPublications(hits[0].p);
      return true;
    }

    // The one place that decides what the drawing's repeat unit IS. The chain
    // preview has to answer this the same way the search does, or it would
    // illustrate a different polymer from the one being matched - which is
    // worse than not illustrating it at all.
    function currentRepeatUnit() {
      if (atoms.filter(function (a) { return a.el === '*'; }).length === 2) return extractFromStars();
      if (brackets.length === 1) return extractRepeatUnit(brackets[0]);
      return null;
    }

    // Match one extracted repeat unit (exactly two open ends) against the
    // library, then fall back to similarity + external identification. Shared by
    // the single-unit search and the homopolymer case of the copolymer search.
    // A repeat unit is one unit, and some polymer identities live in the
    // relationship BETWEEN successive units. Tacticity is the case that
    // matters: the four polypropylenes are genuinely one drawing, so they
    // arrive as one exact match with four entries in it. Listing them with no
    // explanation reads like the matcher failed; saying why is the answer.
    var VARIANT_FIELDS = [
      { key: 'tacticity', what: 'tacticity', why: 'which describes how successive units are arranged, and so cannot be shown in a single unit' },
      { key: 'form', what: 'form', why: 'branching, molar mass and how the solid was made - none of which one repeat unit can show' }
    ];
    function tacticityNote(hits) {
      if (!hits || hits.length < 2) return '';
      // Every discriminator present, not just the first one found. A group can
      // use more than one: polystyrene, its two stereoregular forms and the
      // expanded grade are four entries on one drawing, told apart by tacticity
      // and by form. Reporting only tacticity there claimed all four differed
      // by something two of them do not declare.
      var parts = [];
      for (var f = 0; f < VARIANT_FIELDS.length; f++) {
        var field = VARIANT_FIELDS[f], vals = [];
        hits.forEach(function (p) {
          if (!p[field.key]) return;
          if (vals.indexOf(p[field.key]) === -1) vals.push(p[field.key]);
        });
        if (!vals.length) continue;
        parts.push({ what: field.what, vals: vals, why: field.why });
      }
      if (!parts.length) return '';
      var lead = ' These ' + hits.length + ' entries share one repeat unit and are told apart by ';
      var listed = parts.map(function (p) { return p.what + ' (' + p.vals.join('; ') + ')'; });
      var tail = listed.length === 1
        ? listed[0] + ' — ' + parts[0].why + '.'
        : listed.slice(0, -1).join(', ') + ' and ' + listed[listed.length - 1] +
          ', none of which one repeat unit can show.';
      // Deliberately silent about entries that declare none of these. Calling
      // them "the polymer as ordinarily made" is true for polystyrene and false
      // for poly(ethylene oxide), whose drawing is shared by 38 entries of
      // which 37 are telechelic derivatives told apart by their end groups.
      return lead + tail;
    }

    // "cis" / "trans" if the entry declares double-bond geometry, else null.
    function isomerOf(p) {
      if (!p || !Array.isArray(p.bonds)) return null;
      for (var i = 0; i < p.bonds.length; i++) {
        if (p.bonds[i].stereo === 'cis' || p.bonds[i].stereo === 'trans') return p.bonds[i].stereo;
      }
      return null;
    }

    // Closed-graph hashes of every side-chain-repeat entry with its bracketed
    // tail written out k = 2..12 times, so OEGMA drawn with four ethylene
    // glycol units finds POEGMA. Twelve entries, built on first use.
    var sideChainIdx = null;
    function expandSideChain(p, r, k) {
      var inUnit = {}, byId = {};
      r.unit.forEach(function (x) { inUnit[x] = 1; });
      p.atoms.forEach(function (a) { byId[a.id] = a; });
      var c0 = r.cuts[0], c1 = r.cuts[1];
      var aIn = inUnit[c0[0]] ? c0[0] : c0[1], bIn = inUnit[c1[0]] ? c1[0] : c1[1], bOut = inUnit[c1[0]] ? c1[1] : c1[0];
      var cutB = p.bonds.filter(function (b) { return (b.a === bIn && b.b === bOut) || (b.a === bOut && b.b === bIn); })[0];
      if (!cutB || !inUnit[aIn] || !inUnit[bIn]) return null;
      var atoms = p.atoms.slice(), bonds = p.bonds.filter(function (b) { return b !== cutB; }), last = bIn;
      for (var c = 1; c < k; c++) {
        var tag = 'x' + c + '_';
        r.unit.forEach(function (x) { atoms.push({ id: tag + x, el: byId[x].el, charge: byId[x].charge }); });
        p.bonds.forEach(function (b) { if (inUnit[b.a] && inUnit[b.b]) bonds.push({ a: tag + b.a, b: tag + b.b, order: b.order }); });
        bonds.push({ a: last, b: tag + aIn, order: cutB.order || 1 });
        last = tag + bIn;
      }
      bonds.push({ a: last, b: bOut, order: cutB.order || 1 });
      return { atoms: atoms, bonds: bonds };
    }
    function sideChainIndex() {
      if (sideChainIdx) return sideChainIdx;
      sideChainIdx = {};
      (window.POLYMER_DB || []).forEach(function (p) {
        if (!Array.isArray(p.repeats) || !Array.isArray(p.atoms)) return;
        p.repeats.forEach(function (r) {
          if (r.role !== 'sidechain' || !Array.isArray(r.unit) || !Array.isArray(r.cuts) || r.cuts.length !== 2) return;
          for (var k = 2; k <= 12; k++) {
            var g = expandSideChain(p, r, k), h = null;
            try { h = g && closedHash(g.atoms, g.bonds); } catch (e) {}
            if (h != null && !sideChainIdx[h]) sideChainIdx[h] = { p: p, n: k };
          }
        });
      });
      return sideChainIdx;
    }

    function searchSub(sub, prefix) {
      var statusEl = document.getElementById('mol-status');
      if (!statusEl) return;
      // Every message below, including the asynchronous ones, gets the
      // caller's lead-in (the opened-monomer route says what it searched).
      if (prefix) {
        var realStatus = statusEl;
        statusEl = { get textContent() { return realStatus.textContent; }, set textContent(v) { realStatus.textContent = prefix + v; } };
      }
      if (sub.atomCount === 0) {
        statusEl.textContent = 'No atoms found inside the bracket. Drag the bracket over your repeat unit backbone.';
        renderResults([]);
        return;
      }
      if (sub.boundaryCount !== 2) {
        statusEl.textContent = sub.boundaryCount === 0
          ? 'This looks like a closed structure with no open chain ends inside the bracket. This tool matches linear repeat units with two open ends.'
          : 'Found ' + sub.boundaryCount + ' open chain ends inside the bracket; a linear repeat unit has exactly two. If a side group (an ester or alkyl chain) is sticking out past the bracket, enlarge the box to enclose the whole repeat unit. Genuinely branched or crosslinked structures aren’t matched yet.';
        renderResults([]);
        return;
      }
      var parent = PG.parentForm(sub.atoms, sub.bonds);
      var saltNote = parent.changed ? ' Compared in parent form: counter-ions dropped and ionised groups neutralised, as the library stores them.' : '';
      if (parent.changed) { sub.atoms = parent.atoms; sub.bonds = parent.bonds; }
      // Match on the closed-graph hash so the SAME polymer matches no matter
      // where the user cut the repeat unit (*-CH2-S-S-CH2-* and
      // *-CH2-CH2-S-S-* are one polymer, two framings; before this, 186 of
      // the library's 253 possible reframings failed to exact-match). The
      // open-graph hash stays as the fallback for anything closeRepeatUnit
      // can't interpret, which preserves the old behavior exactly there.
      var qClosed = closedHash(sub.atoms, sub.bonds);
      var qOpen = wlHash(sub.atoms, sub.bonds);
      var db = window.POLYMER_DB || [];
      var exact = db.filter(function (p) {
        var f = fingerprintOf(p);
        return qClosed != null ? f._chash === qClosed : f._hash === qOpen;
      });
      // An entry that declines to state its double-bond geometry is compatible
      // with a drawing that states one, and the reverse. HTPB forced this: it is
      // a mixture of cis-1,4, trans-1,4 and 1,2-vinyl, so its repeat unit states
      // no geometry - which made it invisible to anyone who drew trans-1,4
      // polybutadiene, while a geometry-free drawing found HTPB and none of the
      // stereoregular polybutadienes. Two entries that BOTH state a geometry and
      // disagree are still different materials and stay out of this.
      var qCompat = blindHash(sub.atoms, sub.bonds);
      var drawnIsomer = isomerOf(sub);
      var compatible = qCompat == null ? [] : db.filter(function (p) {
        if (exact.indexOf(p) !== -1) return false;
        if (fingerprintOf(p)._bhash !== qCompat) return false;
        return !drawnIsomer || !isomerOf(p);
      });
      function compatibilityNote(extras) {
        if (!extras.length) return '';
        var named = extras.map(function (p) {
          return isomerOf(p) ? p.name + ' (' + isomerOf(p) + ')' : p.name + ' (geometry not stated)';
        });
        return ' Also shown, because one side leaves the backbone double bond’s geometry open rather than because it is the same material: ' +
          named.join(', ') + '.';
      }
      // An entry that draws a variable side chain once and brackets it "n"
      // (POEGMA's tail, a bottlebrush's arms) also matches the one-unit
      // drawing. List plain entries first and say why the other is there; and
      // when nothing matches, try the tail written out 2 to 12 times.
      var sideNote = '';
      var hasSide = function (p) { return Array.isArray(p.repeats) && p.repeats.some(function (r) { return r.role === 'sidechain'; }); };
      if (exact.length > 1 && exact.some(hasSide) && !exact.every(hasSide)) {
        exact.sort(function (a, b) { return hasSide(a) - hasSide(b); });
        sideNote = ' ' + exact.filter(hasSide).map(function (p) { return p.name; }).join(', ') +
          ' draws its side chain as one unit bracketed n, so a single unit matches it too.';
      }
      if (!exact.length && qClosed != null) {
        var longer = sideChainIndex()[qClosed];
        if (longer) {
          exact = [longer.p];
          sideNote = ' Matched with the side chain written out ' + longer.n + ' times; the library draws it as one unit bracketed n.';
        }
      }
      if (exact.length) {
        statusEl.textContent = 'Exact match found:' + tacticityNote(exact) + compatibilityNote(compatible) + sideNote + saltNote;
        // The scheme stays tied to the exact hits: a merely geometry-compatible
        // entry must not be the one whose reaction gets drawn.
        renderResults(exact.concat(compatible), schemeCandidate(exact));
        renderPublications(exact[0]);
        return;
      }

      // Nothing matched with geometry taken literally. A backbone C=C the user
      // left unspecified is a question, not a miss: *CC=CC* IS 1,4-polybutadiene,
      // the drawing just hasn't said which one. Match again ignoring double-bond
      // geometry and name what would separate the hits, rather than dropping to
      // a similarity ranking that would list the right answer as 96% similar to
      // itself.
      var qBlind = blindHash(sub.atoms, sub.bonds);
      if (qBlind != null) {
        var blind = db.filter(function (p) { return fingerprintOf(p)._bhash === qBlind; });
        if (blind.length) {
          var drawn = isomerOf(sub);
          var named = blind.map(function (p) {
            return isomerOf(p) ? p.name + ' (' + isomerOf(p) + ')' : p.name + ' (geometry not stated)';
          });
          if (!drawn && hasUnsetStereo(sub.atoms, sub.bonds)) {
            // The drawing didn't say, so the honest answer is every isomer of
            // this skeleton plus an explanation of what would narrow it.
            statusEl.textContent = blind.length === 1
              ? 'Matched on skeleton. Your drawing leaves the backbone double bond’s geometry open; the library entry is ' + named[0] +
                '. Use the cis/trans tool to state it.'
              : 'Matched ' + blind.length + ' entries with this skeleton, differing only in the geometry of the backbone double bond: ' +
                named.join(', ') + '. Use the cis/trans tool on the double bond to pick one.' + tacticityNote(blind);
          } else if (drawn) {
            // The drawing DID say, and nothing in the library matches it. Say
            // that plainly rather than showing the other isomer as if it were
            // the answer.
            var allStated = blind.every(function (p) { return isomerOf(p); });
            statusEl.textContent = 'No ' + drawn + ' entry for this skeleton. The library has ' + named.join(', ') + ' — ' +
              (allStated
                ? 'the same connectivity with the double bond the other way round, which is a different material.'
                : 'the same connectivity, with no geometry stated either way.');
          } else {
            statusEl.textContent = 'Matched on skeleton: ' + named.join(', ') + '.';
          }
          renderResults(blind, schemeCandidate(blind));
          renderPublications(blind[0]);
          return;
        }
      }

      // Not a known single repeat unit: maybe it's an alternating/periodic
      // copolymer drawn as one bracket (…A-B-A-B…). If its backbone splits into
      // 2+ distinct known vinyl monomers, report it as a copolymer.
      var altCopoly = tryAlternatingDecompose(sub);
      if (altCopoly) { renderCopolymer(altCopoly.parts, 'alternating'); return; }

      // The old element-composition ranking, kept as the fallback when the
      // matching engine can't load (first visit offline, blocked wasm).
      function compositionFallback(message) {
        var profile = elementProfile(sub.atoms);
        var ranked = db.filter(function (p) { return p.type !== 'copolymer' && p.atoms; }).map(function (p) {
          return { p: p, d: profileDistance(profile, fingerprintOf(p)._profile) };
        }).sort(function (x, y) { return x.d - y.d; }).slice(0, 5).map(function (r) { return r.p; });
        statusEl.textContent = message;
        renderResults(ranked);
        renderPublications(ranked[0]);
      }

      statusEl.textContent = rdkitPromise
        ? 'No instant match. Comparing structures…'
        : 'No instant match. Loading the structure-matching engine (about 7 MB, one time; it stays cached)…';
      ensureRDKit().then(function (RDKit) {
        var ex = expandSuperatoms(sub.atoms, sub.bonds);
        var mol = molFrom(RDKit, molblockFrom(ex.atoms, ex.bonds));
        if (!mol) {
          compositionFallback('The drawing could not be interpreted as a molecule. Closest by composition:');
          return;
        }
        var smiles = null, fp = null;
        try { smiles = mol.get_smiles(); } catch (e) {}
        mol.delete();
        // Fingerprint the capped (star-stripped) form, matching how the
        // library fingerprints are computed in prepRdkitLibrary.
        var exStripped = ringOf(ex.atoms, ex.bonds, 3);
        var molCapped = molFrom(RDKit, molblockFrom(exStripped.atoms, exStripped.bonds));
        if (molCapped) {
          try { fp = molCapped.get_morgan_fp(FP_OPTS); } catch (e1) {}
          molCapped.delete();
        }
        if (!smiles || !fp) {
          compositionFallback('The drawing could not be interpreted as a molecule. Closest by composition:');
          return;
        }
        var lib = prepRdkitLibrary(RDKit);
        var identical = lib.filter(function (e) { return e.smiles === smiles; });
        if (identical.length) {
          statusEl.textContent = 'Exact match found:';
          renderResults(identical.map(function (e) { return e.p; }));
          renderPublications(identical[0].p);
          return;
        }
        var qComp = compositionOf(ex.atoms);
        var ranked = lib.map(function (e) {
          return { p: e.p, sim: tanimoto(fp, e.fp) * compositionSimilarity(qComp, e.comp) };
        }).sort(function (x, y) { return y.sim - x.sim; });
        // Five was an arbitrary cut that could drop a genuinely close relative
        // just off the end. Keep everything that clears the weak floor, capped
        // so a broad fragment cannot return the whole library, and never fewer
        // than the five it used to show. renderRanked already folds anything
        // below SIM_STRONG into a collapsed section, so widening this does not
        // make the answer noisier - it just stops hiding the tail.
        var keep = ranked.filter(function (r) { return r.sim >= SIM_WEAK_FLOOR; }).length;
        ranked = ranked.slice(0, Math.max(5, Math.min(SIM_MAX_SHOWN, keep)));
        statusEl.textContent = 'No exact match in the reference library. Closest structures by similarity:';
        renderRanked(ranked);
        // Not in the library: name it from its structure via PubChem and search
        // publications on that, instead of on the weakly-similar local match.
        identifyExternally(sub, RDKit);
      }).catch(function () {
        compositionFallback('The structure-matching engine could not load. Closest by element composition:');
      });
    }

    // ---------- Copolymer search (two or more bracketed blocks) ----------
    // Each bracket is one repeat unit; identify each block with the same
    // machinery a homopolymer uses, then report the combination and drive
    // publications on the monomer pair.
    function canonName(s) { return String(s || '').toLowerCase().replace(/\s+/g, ' ').trim(); }
    function joinNames(arr) {
      if (arr.length <= 1) return arr[0] || '';
      if (arr.length === 2) return arr[0] + ' and ' + arr[1];
      return arr.slice(0, -1).join(', ') + ', and ' + arr[arr.length - 1];
    }

    // Chain architecture: what the drawing/name can and can't tell us. Separate
    // chained brackets are the block notation, so a drawn multi-block copolymer
    // is inferred as 'block'; the user can restate it for the cases geometry
    // can't decide (random/gradient), and a typed name's -co-/-b-/-alt-/-g-
    // infix states it outright.
    var ARCH_INFO = {
      block:       { label: 'Block copolymer',       infix: 'b',    q: 'block copolymer' },
      random:      { label: 'Random copolymer',      infix: 'ran',  q: 'random copolymer' },
      statistical: { label: 'Statistical copolymer', infix: 'stat', q: 'statistical copolymer' },
      alternating: { label: 'Alternating copolymer', infix: 'alt',  q: 'alternating copolymer' },
      gradient:    { label: 'Gradient copolymer',    infix: 'grad', q: 'gradient copolymer' },
      graft:       { label: 'Graft copolymer',       infix: 'g',    q: 'graft copolymer' },
      bottlebrush: { label: 'Bottlebrush polymer',   infix: 'g',    q: 'bottlebrush polymer molecular brush' },
      copolymer:   { label: 'Copolymer',             infix: 'co',   q: 'copolymer' }
    };
    var ARCH_ORDER = ['block', 'random', 'alternating', 'gradient', 'graft', 'statistical'];
    function archInfo(a) { return ARCH_INFO[a] || ARCH_INFO.copolymer; }
    function copolyFormalName(names, arch) {
      var inf = archInfo(arch).infix;
      return names.map(function (n, i) { return i === 0 ? n : n.toLowerCase(); }).join('-' + inf + '-');
    }

    // A named copolymer in the library (type:'copolymer', components:[names])
    // matches when its listed components line up one-to-one with the identified
    // blocks (by each block's name/aka/monomer). Surfaces SBR from PS + PBd, etc.
    function matchNamedCopolymer(parts) {
      var db = window.POLYMER_DB || [];
      // Every drawn block must be identified, or we can't claim a specific named
      // copolymer: an unnamed block could be the piece that makes it a different
      // material (a PS+PBd+? terpolymer is not SBR).
      if (parts.length < 2 || parts.some(function (p) { return !p.name; })) return null;
      var blockIds = parts.map(function (p) {
        var ids = [canonName(p.name)];
        if (p.entry) {
          (p.entry.aka || []).forEach(function (a) { ids.push(canonName(a)); });
          if (p.entry.monomer) ids.push(canonName(p.entry.monomer));
        }
        return ids;
      });
      var co = db.filter(function (p) { return p.type === 'copolymer' && p.components && p.components.length; });
      for (var i = 0; i < co.length; i++) {
        var comps = co[i].components.map(canonName);
        if (comps.length !== blockIds.length) continue;
        var used = {}, ok = true;
        for (var c = 0; c < comps.length; c++) {
          var m = -1;
          for (var b = 0; b < blockIds.length; b++) {
            if (!used[b] && blockIds[b].indexOf(comps[c]) !== -1) { m = b; break; }
          }
          if (m === -1) { ok = false; break; }
          used[m] = true;
        }
        if (ok) return co[i];
      }
      return null;
    }

    // Alternating (single-bracket) decomposition: a repeat unit whose all-carbon
    // backbone splits cleanly into 2-carbon vinyl monomers, each of which is a
    // known library homopolymer, is an alternating/periodic copolymer of those.
    // Heavily guarded so it only fires on genuine vinyl-alt-vinyl units and never
    // on a homopolymer, diene, or ring-opening unit (their halves don't identify).
    // Returns {parts:[{name,entry,count}...]} with 2+ distinct monomers, else null.
    function tryAlternatingDecompose(sub) {
      var atomsL = sub.atoms, bondsL = sub.bonds;
      var stars = atomsL.filter(function (a) { return a.el === '*'; });
      if (stars.length !== 2) return null;
      var byId = {}; atomsL.forEach(function (a) { byId[a.id] = a; });
      var adj = {}; atomsL.forEach(function (a) { adj[a.id] = []; });
      bondsL.forEach(function (b) { adj[b.a].push({ id: b.b, order: b.order }); adj[b.b].push({ id: b.a, order: b.order }); });
      function nbOfStar(s) { return adj[s.id].length ? adj[s.id][0].id : null; }
      var n0 = nbOfStar(stars[0]), n1 = nbOfStar(stars[1]);
      if (n0 == null || n1 == null) return null;
      // Backbone path between the two star neighbours (BFS over non-star atoms).
      var prev = {}, seen = {}, q = [n0]; seen[n0] = 1; prev[n0] = null;
      while (q.length) {
        var u = q.shift(); if (u === n1) break;
        adj[u].forEach(function (e) { if (byId[e.id].el === '*') return; if (!seen[e.id]) { seen[e.id] = 1; prev[e.id] = u; q.push(e.id); } });
      }
      if (!seen[n1]) return null;
      var path = []; for (var cc = n1; cc != null; cc = prev[cc]) path.unshift(cc);
      if (path.length < 4 || path.length % 2 !== 0) return null;   // need an even backbone >= 4
      var onPath = {}; path.forEach(function (id) { onPath[id] = 1; });
      for (var i = 0; i < path.length; i++) if (byId[path[i]].el !== 'C') return null;   // vinyl backbone only
      function bondOrder(a, b) { var e = adj[a].filter(function (x) { return x.id === b; })[0]; return e ? e.order : 0; }
      for (i = 0; i < path.length - 1; i++) if (bondOrder(path[i], path[i + 1]) !== 1) return null;  // no backbone C=C (rules out dienes)

      // Build one monomer sub-unit for the backbone pair (a0,a1): the two carbons
      // plus their (fully terminating) pendants, capped with a star on each bond
      // that leaves the pair.
      function buildMonomer(a0, a1) {
        var core = {}; core[a0] = 1; core[a1] = 1;
        [a0, a1].forEach(function (bk) {
          adj[bk].forEach(function (e) {
            if (byId[e.id].el === '*' || core[e.id] || onPath[e.id]) return;   // star/backbone -> boundary
            var st = [e.id], ls = {}; ls[e.id] = 1;
            var hitsBackbone = false;
            while (st.length) {
              var x = st.pop();
              adj[x].forEach(function (y) {
                if (byId[y.id].el === '*') return;
                if (y.id === a0 || y.id === a1) return;            // the pair's own carbons are the attachment, not a hit
                if (onPath[y.id]) { hitsBackbone = true; return; } // reaching another backbone atom means it isn't a simple pendant
                if (!ls[y.id]) { ls[y.id] = 1; st.push(y.id); }
              });
            }
            if (!hitsBackbone) Object.keys(ls).forEach(function (id) { core[id] = 1; });
          });
        });
        var mAtoms = [], mBonds = [], sc = 0, bc = 0;
        Object.keys(core).forEach(function (id) { var a = byId[id]; mAtoms.push({ id: id, el: a.el, charge: a.charge }); });
        bondsL.forEach(function (b) {
          var ain = !!core[b.a], bin = !!core[b.b];
          if (ain && bin) mBonds.push({ a: b.a, b: b.b, order: b.order });
          else if (ain || bin) { bc++; var inEnd = ain ? b.a : b.b; var sid = 'MS' + (sc++); mAtoms.push({ id: sid, el: '*' }); mBonds.push({ a: inEnd, b: sid, order: b.order }); }
        });
        return bc === 2 ? { atoms: mAtoms, bonds: mBonds } : null;
      }

      var db = window.POLYMER_DB || [];
      function idMonomer(mon) {
        if (!mon) return null;
        var qc = closedHash(mon.atoms, mon.bonds);
        if (qc == null) return null;
        return db.filter(function (p) { if (p.type === 'copolymer' || !p.atoms) return false; return fingerprintOf(p)._chash === qc; })[0] || null;
      }

      // Pair the backbone from the star-defined junction (path[0]/path[1], ...).
      var entries = [];
      for (var m = 0; m < path.length / 2; m++) {
        var e = idMonomer(buildMonomer(path[2 * m], path[2 * m + 1]));
        if (!e) return null;
        entries.push(e);
      }
      var keys = {}; entries.forEach(function (e) { keys[e.name] = (keys[e.name] || 0) + 1; });
      var distinct = Object.keys(keys);
      if (distinct.length < 2) return null;   // all the same -> a homopolymer, not a copolymer
      return { parts: distinct.map(function (n) { var ent = entries.filter(function (e) { return e.name === n; })[0]; return { name: n, entry: ent, count: keys[n] }; }) };
    }

    // Name one unknown block via reconstruction + PubChem (a lean version of
    // identifyExternally that returns a name instead of rendering).
    function nameBlockExternally(block, RDKit) {
      var recon = reconstructMonomer(block);
      if (!recon) return Promise.resolve(null);
      var a, b;
      if ((recon.kind === 'comonomers' || recon.kind === 'condensation') && recon.pieces && recon.pieces.length) {
        a = recon.pieces[0].atoms; b = recon.pieces[0].bonds;
      } else { a = recon.atoms; b = recon.bonds; }
      if (!a) return Promise.resolve(null);
      var smiles = smilesOf(RDKit, a, b);
      if (!smiles) return Promise.resolve(null);
      return pcLookupSmiles(smiles).then(function (hit) {
        if (!hit) return null;
        if (recon.kind === 'fragment') return { name: pcPrettyCase(hit.title), cid: hit.cid };
        return pcSynonyms(hit.cid).then(function (syn) {
          var common = pcPickCommonName(syn, hit.title) || pcPrettyCase(hit.title);
          return { name: polyNameOf(common), cid: hit.cid };
        }).catch(function () { return { name: polyNameOf(hit.title), cid: hit.cid }; });
      }).catch(function () { return null; });
    }

    function runCopolymerSearch() {
      var statusEl = document.getElementById('mol-status');
      if (!statusEl) return;
      var blocks = brackets.map(function (r, i) {
        if (r.atomIds) return extractFromAtomIds(r.atomIds);   // loaded block: exact atom set
        return extractRepeatUnit(r, brackets.filter(function (_, j) { return j !== i; }));
      });
      for (var i = 0; i < blocks.length; i++) {
        if (blocks[i].atomCount === 0) {
          statusEl.textContent = 'Bracket ' + (i + 1) + ' is empty. Drag each bracket over one repeat-unit backbone.';
          renderResults([]); return;
        }
        if (blocks[i].boundaryCount !== 2) {
          statusEl.textContent = 'Bracket ' + (i + 1) + ' encloses ' + blocks[i].boundaryCount + ' open chain ends; each block must be a linear repeat unit with exactly two. Enclose the whole repeat unit (side groups included) in each bracket.';
          renderResults([]); return;
        }
      }
      var db = window.POLYMER_DB || [];
      var ided = blocks.map(function (block) {
        var qc = closedHash(block.atoms, block.bonds);
        var qo = wlHash(block.atoms, block.bonds);
        var hit = db.filter(function (p) {
          if (p.type === 'copolymer' || !p.atoms) return false;
          var f = fingerprintOf(p);
          return qc != null ? f._chash === qc : f._hash === qo;
        })[0];
        return { block: block, key: (qc != null ? 'c' + qc : 'o' + qo), entry: hit || null };
      });
      // Collapse identical blocks (PS-b-PS-b-PEG becomes PS + PEG).
      var order = [], byKey = {};
      ided.forEach(function (r) {
        if (!byKey[r.key]) { byKey[r.key] = { key: r.key, entry: r.entry, block: r.block, count: 0 }; order.push(byKey[r.key]); }
        byKey[r.key].count++;
      });
      if (order.length < 2) {
        statusEl.textContent = 'All brackets enclose the same repeat unit, so this is a homopolymer. Searching that unit:';
        searchSub(order[0].block);
        return;
      }
      function toPart(o, nm) {
        return { name: nm ? nm.name : (o.entry ? o.entry.name : null), entry: o.entry, cid: nm ? nm.cid : null, count: o.count };
      }
      if (order.every(function (o) { return o.entry; })) {
        renderCopolymer(order.map(function (o) { return toPart(o, null); }), 'block');
        return;
      }
      statusEl.textContent = rdkitPromise ? 'Identifying each block…'
        : 'Loading the structure-matching engine (about 7 MB, one time; it stays cached)…';
      ensureRDKit().then(function (RDKit) {
        return Promise.all(order.map(function (o) {
          if (o.entry) return Promise.resolve(toPart(o, null));
          return nameBlockExternally(o.block, RDKit).then(function (nm) { return toPart(o, nm); });
        }));
      }).then(function (parts) {
        renderCopolymer(parts, 'block');
      }).catch(function () {
        renderCopolymer(order.map(function (o) { return toPart(o, null); }), 'block');
      });
    }

    // The active copolymer result, so the architecture selector can repaint the
    // name and publications without re-running the structure search.
    var copolyState = null;
    function renderCopolymer(parts, inferredArch) {
      var named = matchNamedCopolymer(parts);
      var arch = (named && named.arch) || inferredArch || 'copolymer';
      copolyState = { parts: parts, named: named };
      paintCopolymer(arch);
    }

    function paintCopolymer(arch) {
      if (!copolyState) return;
      var parts = copolyState.parts, named = copolyState.named;
      copolyState.arch = arch;
      var statusEl = document.getElementById('mol-status');
      var resultsEl = document.getElementById('mol-results');
      if (!resultsEl) return;
      var idEl = document.getElementById('mol-identify');
      if (idEl) { idEl.hidden = true; idEl.innerHTML = ''; }

      var known = parts.filter(function (p) { return p.name; });
      var names = known.map(function (p) { return p.name; });
      var unknownCount = parts.length - known.length;
      var ai = archInfo(arch);

      if (statusEl) {
        statusEl.textContent = named ? 'Copolymer identified: ' + named.name
          : (names.length ? ai.label + ' of ' + joinNames(names) + (unknownCount ? ' (plus ' + unknownCount + ' unidentified)' : '') : 'Could not identify the blocks of this copolymer.');
      }

      var blockList = parts.map(function (p, i) {
        var s = BLOCK_SUBSCRIPTS[i] || String(i + 1);
        return escapeHtml(p.name || 'unidentified') + ' <span style="color:var(--text-dim);">[' + s + (p.count > 1 ? '] &times;' + p.count : ']') + '</span>';
      }).join('</span> <span>');   // each block its own .mol-facts span (the caller wraps the first and last)

      var archSelect = '<div class="mol-result-meta" style="margin-top:6px;">Architecture: ' +
        '<select class="mol-arch-select" style="font:inherit;padding:2px 4px;">' +
        ARCH_ORDER.map(function (a) { return '<option value="' + a + '"' + (a === arch ? ' selected' : '') + '>' + archInfo(a).label + '</option>'; }).join('') +
        '</select>' +
        (named ? '' : ' <span style="color:var(--text-dim);">inferred from your bracketing; set it for random / gradient / graft</span>') +
        '</div>';

      var summary = '<div class="mol-result-card">' +
        '<div class="mol-result-name">' + (named ? escapeHtml(named.name) : (names.length ? ai.label + ' of ' + escapeHtml(joinNames(names)) : 'Copolymer')) + '</div>' +
        (named && named.aka && named.aka.length ? '<div class="mol-result-aka">' + escapeHtml(named.aka.join(', ')) + '</div>'
          : (names.length ? '<div class="mol-result-aka">' + escapeHtml(copolyFormalName(names, arch)) + '</div>' : '')) +
        '<div class="mol-result-meta mol-facts">' + (named && named.cls ? '<span>' + escapeHtml(named.cls) + '</span> ' : '') + '<span>Blocks: ' + blockList + '</span></div>' +
        archSelect +
        (named && named.note ? '<div class="mol-result-note">' + escapeHtml(named.note) + '</div>' : '') +
        '<div class="mol-result-note" style="color:var(--text-dim);">A drawing shows which repeat units are present; the architecture is inferred from how the blocks are bracketed (or set above). Random and gradient copolymers have no periodic unit to draw, so state those. Publications below cover this combination.</div>' +
        '</div>';

      var blockCards = parts.map(function (p) {
        if (p.entry) return polymerCard(p.entry);
        if (p.name) return '<div class="mol-result-card"><div class="mol-result-name">' + escapeHtml(p.name) + '</div>' +
          '<div class="mol-result-meta mol-facts"><span>Identified by structure</span>' + (p.cid ? ' <span>PubChem CID ' + p.cid + '</span>' : '') + '</div>' +
          publicationLinks({ name: p.name }) + '</div>';
        return '<div class="mol-result-card"><div class="mol-result-name">Unidentified block</div>' +
          '<div class="mol-result-meta">This repeat unit could not be matched or named. Enclose the whole unit, or search it on its own.</div></div>';
      }).join('');

      parkPubs();
      resultsEl.innerHTML = summary + blockCards;

      var pubEl = document.getElementById('mol-publications');
      if (pubEl && resultsEl.nextSibling !== pubEl) resultsEl.parentNode.insertBefore(pubEl, resultsEl.nextSibling);
      if (!names.length) { renderPublications(null); return; }
      var queryTerms = named ? named.queryTerms : [names.join(' ') + ' ' + ai.q];
      renderPublications({ name: named ? named.name : (ai.label + ' of ' + joinNames(names)),
                           aka: named ? (named.aka || []) : [copolyFormalName(names, arch)], queryTerms: queryTerms });
    }

    // After an explicit search action, bring the Results card into view if it
    // sits below the fold (common on phones, where the editor fills the screen).
    // Name-search typing intentionally doesn't trigger this - scrolling on
    // every keystroke would fight the user.
    function scrollResultsIntoView() {
      var statusEl = document.getElementById('mol-status');
      var card = statusEl && statusEl.closest('.card');
      if (!card) return;
      var rect = card.getBoundingClientRect();
      if (rect.top > window.innerHeight - 120) {
        card.scrollIntoView({ behavior: (matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'), block: 'start' });
      }
    }

    var searchBtn = document.getElementById('mol-search-structure');
    if (searchBtn) searchBtn.addEventListener('click', function () {
      runStructureSearch();
      scrollResultsIntoView();
    });

    // ---------- Substructure ("contains this fragment") search ----------
    // A different question from repeat-unit matching: which library polymers
    // CONTAIN the drawn motif (an ester linkage, a phenyl ring, a fluorinated
    // backbone)? Any drawing works - no bracket or chain ends required.
    // The query routes molblock -> get_mol -> get_smarts -> get_qmol. Feeding
    // the molblock straight to get_qmol would skip aromaticity perception, so
    // a hand-drawn benzene would match none of the aromatic polymers; and
    // get_smiles-derived SMARTS means aliphatic-only carbon, silently dropping
    // aryl esters. get_smarts emits [#6], which matches both. Chain-end "*"
    // atoms and explicit H are stripped from the query (containment shouldn't
    // care about drawn chain ends), while the library targets KEEP their
    // dummies, which act as repeat-unit boundary walls.
    // Boolean containment over the library, with no engine to download.
    // Stars and explicit hydrogens come off first, the same way the RDKit path
    // prepares its query, so the two are asking the same question.
    function nativeSubstructScan(frag) {
      if (!PG.hasSubstructure || !frag.atoms.length) return null;
      var db = window.POLYMER_DB || [];
      var out = [];
      for (var i = 0; i < db.length; i++) {
        var p = db[i];
        if (!p.atoms || !p.atoms.length || !p.bonds) continue;
        try {
          if (PG.hasSubstructure(p.atoms, p.bonds, frag.atoms, frag.bonds)) out.push(p);
        } catch (e) { /* a unit this matcher cannot read is not a match */ }
      }
      return out;
    }

    // The provisional list. Deliberately plain: no shading, no occurrence
    // count, no coverage, because those are the things only RDKit knows and
    // promising them here then changing them would be worse than waiting.
    function renderNativeSubstructPreview(list, statusEl) {
      var resultsEl = document.getElementById('mol-results');
      if (!resultsEl) return;
      var idEl = document.getElementById('mol-identify');
      if (idEl) { idEl.hidden = true; idEl.innerHTML = ''; }
      parkPubs();
      resultsEl.innerHTML = list.map(function (p) {
        return '<div class="mol-sim-item">' + polymerCard(p) + '</div>';
      }).join('');
      // Deliberately 'candidates', not an answer. This pass ignores hydrogen
      // counts and matches the closed repeat unit, so it casts a wider net than
      // the chemical match that is about to replace it: the styrene example
      // gives 10 here and 5 once RDKit lands. Claiming the larger number as a
      // result and then halving it would read as a bug.
      statusEl.innerHTML = list.length
        ? list.length + ' candidate' + (list.length === 1 ? '' : 's') +
          ' from an exact structure-graph match, shown while the chemistry engine loads. ' +
          '<em>The chemical match is stricter and will usually narrow this.</em>'
        : 'Nothing matches on an exact structure-graph pass. ' +
          '<em>Loading the chemistry engine, which matches more loosely and may still find something&hellip;</em>';
    }

    function runSubstructureSearch() {
      var statusEl = document.getElementById('mol-status');
      if (!statusEl) return;
      if (!atoms.length) {
        statusEl.textContent = 'Draw a fragment first - an ester linkage, a ring, any motif. No bracket needed.';
        renderResults([]);
        return;
      }
      // Prepare the query once, here, so the instant pass and RDKit both see
      // the same fragment rather than two slightly different preparations.
      var preEx = expandSuperatoms(atoms, bonds);
      var preSt = stripStars(preEx.atoms, preEx.bonds);
      var preH = {};
      preSt.atoms.forEach(function (a) { if (a.el === 'H') preH[a.id] = 1; });
      var preFrag = {
        atoms: preSt.atoms.filter(function (a) { return !preH[a.id]; }),
        bonds: preSt.bonds.filter(function (b) { return !preH[b.a] && !preH[b.b]; })
      };
      var alreadyLoaded = !!rdkitPromise;
      if (!alreadyLoaded) {
        var quick = nativeSubstructScan(preFrag);
        if (quick) renderNativeSubstructPreview(quick, statusEl);
        else statusEl.textContent = 'Loading the structure-matching engine (about 7 MB, one time; it stays cached)…';
      } else {
        statusEl.textContent = 'Searching for polymers containing this fragment…';
      }
      ensureRDKit().then(function (RDKit) {
        var ex = expandSuperatoms(atoms, bonds);
        var st = stripStars(ex.atoms, ex.bonds);
        var hIds = {};
        st.atoms.forEach(function (a) { if (a.el === 'H') hIds[a.id] = 1; });
        var frag = {
          atoms: st.atoms.filter(function (a) { return !hIds[a.id]; }),
          bonds: st.bonds.filter(function (b) { return !hIds[b.a] && !hIds[b.b]; })
        };
        if (!frag.atoms.length) {
          statusEl.textContent = 'Nothing left to match once chain ends are removed - draw the fragment itself.';
          renderResults([]);
          return;
        }
        var mol = molFrom(RDKit, molblockFrom(frag.atoms, frag.bonds));
        if (!mol) {
          statusEl.textContent = 'The fragment could not be interpreted as chemistry. Check valences and try again.';
          renderResults([]);
          return;
        }
        var smarts = null, qfp = null;
        try { smarts = mol.get_smarts(); } catch (e) {}
        try { qfp = mol.get_morgan_fp(FP_OPTS); } catch (e1) {}
        mol.delete();
        var qmol = null;
        if (smarts) { try { qmol = RDKit.get_qmol(smarts); } catch (e2) {} }
        if (!qmol) {
          statusEl.textContent = 'The fragment could not be converted to a search pattern.';
          renderResults([]);
          return;
        }
        var disconnected = smarts.indexOf('.') !== -1;
        var lib = prepRdkitLibrary(RDKit);
        var hits = matchQmol(RDKit, lib, qmol, frag.atoms.length, qfp);
        qmol.delete();
        statusEl.textContent = hits.length
          ? (hits.length + ' of ' + libPolymerCount(lib) + ' library polymers contain this fragment' +
            (disconnected ? ' (the drawing has disconnected pieces; each matched independently)' : '') + ':')
          : ('No library polymer contains this fragment.' + (disconnected ? ' Note: the drawing has disconnected pieces.' : ''));
        renderSubstructHits(hits);
      }).catch(function () {
        statusEl.textContent = 'The structure-matching engine could not load. Check your connection and try again.';
        renderResults([]);
      });
    }

    // Run a prepared query molecule against every library repeat unit. Shared
    // by the drawn-fragment search and the typed-SMARTS search, which differ
    // only in where the query comes from - a second copy of this loop is how
    // the two would drift into answering the same question differently.
    // qHeavy is the query's heavy-atom count, used only for the coverage
    // figure; a SMARTS pattern's "size" is approximate, so coverage is a
    // ranking hint rather than a measurement.
    // Distinct polymers in the RDKit library. Entries carrying a depiction
    // appear twice - once as their repeat unit, once as the whole molecule -
    // so lib.length stopped being a number of polymers.
    function libPolymerCount(lib) {
      var seen = new Set();
      lib.forEach(function (e) { seen.add(e.p); });
      return seen.size;
    }

    function matchQmol(RDKit, lib, qmol, qHeavy, qfp) {
      var hits = [];
      var matchesOf = function (mol) {
        var parsed = null;
        try { parsed = JSON.parse(mol.get_substruct_matches(qmol)); } catch (e3) {}
        // RDKit returns '{}' (not '[]') on no match - only an array is a hit
        return Array.isArray(parsed) ? parsed : [];
      };
      lib.forEach(function (e) {
        if (!e.mol) return;
        var arr = matchesOf(e.mol), across = false;
        // One unit cannot show a pattern that crosses into the next unit, so
        // try a short chain, long enough for the pattern (3 to 8 units).
        if (!arr.length && !e.viaDepiction) {
          var heavy = e.p.atoms.filter(function (a) { return a.el !== '*'; }).length || 1;
          var k = Math.min(8, Math.max(3, Math.ceil(qHeavy / heavy) + 2));
          e.chains = e.chains || {};
          if (!(k in e.chains)) {
            var ch = chainOf(e.p.atoms, e.p.bonds, k);
            e.chains[k] = ch && { mol: molFrom(RDKit, molblockFrom(ch.atoms, ch.bonds)), unit: ch.unit };
          }
          var c = e.chains[k];
          if (c && c.mol) {
            arr = matchesOf(c.mol);
            if (arr.length) {
              across = true;
              // Fold the first match back onto the drawn unit for shading.
              var f0 = Array.isArray(arr[0]) ? arr[0] : (arr[0] && arr[0].atoms) || [];
              arr = [f0.map(function (i) { return c.unit[i]; }).filter(function (i, j, all) { return i != null && all.indexOf(i) === j; })];
            }
          }
        }
        if (!arr.length) return;
        var src = e.viaDepiction ? e.p.depiction : e.p;
        var tHeavy = src.atoms.filter(function (a) { return a.el !== '*'; }).length;
        // Keep the first match's atom indices. They were being computed and
        // thrown away - only their COUNT survived - so a fragment search could
        // say "appears 3 times" and never show you where. The indices are into
        // the mol built from p.atoms, and no library entry uses a superatom, so
        // they line up with the drawn atoms one for one.
        // RDKit hands back {atoms:[...], bonds:[...]} per match, not a bare
        // list of indices - both shapes are accepted so a build that returns
        // the plain array still works.
        var first = arr[0];
        var matchAtoms = Array.isArray(first) ? first : ((first && Array.isArray(first.atoms)) ? first.atoms : []);
        hits.push({ p: e.p, count: arr.length, across: across, match: matchAtoms, viaDepiction: !!e.viaDepiction,
          cov: tHeavy ? Math.min(1, qHeavy / tHeavy) : 0, sim: (qfp && e.fp) ? tanimoto(qfp, e.fp) : 0 });
      });
      // An entry can match in both its forms - an oxyethylene fragment is in
      // the repeat unit AND in the whole molecule. Keep one hit per polymer,
      // preferring the repeat-unit match: "this fragment is part of what
      // repeats" is the stronger statement, and the depiction match is only
      // interesting when it is the ONLY one, which is exactly the end group.
      var best = new Map();
      hits.forEach(function (h) {
        var prev = best.get(h.p);
        if (!prev || (prev.viaDepiction && !h.viaDepiction)) best.set(h.p, h);
      });
      hits = Array.from(best.values());
      // Coverage first (the fragment is most OF these polymers), similarity
      // breaks ties. All hits render - a fragment search legitimately returns
      // dozens, and truncating would misreport the set.
      hits.sort(function (x, y) { return (y.cov - x.cov) || (y.sim - x.sim); });
      return hits;
    }

    // ---------- Typed SMARTS search ----------
    // The drawn-fragment search above builds its pattern with get_smarts(),
    // which describes exactly what was drawn: those elements, those bond
    // orders. That cannot ask a GENERIC question - "any halogen on the
    // backbone", "any aromatic ring", "an ester however it is substituted" -
    // because there is no way to draw "any halogen". SMARTS is the notation
    // for that, RDKit already understands it, and the matching machinery is
    // the same from get_qmol onward.
    //
    // An empty or unparseable pattern is refused rather than silently matching
    // nothing: RDKit's get_qmol returns a usable object for some nonsense
    // input, and a query that matches everything looks identical to a query
    // that matches nothing if you only read the count.
    function estimateSmartsSize(s) {
      // Rough heavy-atom count: bracketed atom expressions plus bare organic
      // subset symbols. Only feeds the coverage ranking, never a claim.
      var brackets = (s.match(/\[[^\]]*\]/g) || []).length;
      var bare = (s.replace(/\[[^\]]*\]/g, '').match(/Cl|Br|[BCNOPSFIbcnops]/g) || []).length;
      return Math.max(1, brackets + bare);
    }

    function runSmartsSearch() {
      var statusEl = document.getElementById('mol-status');
      var input = document.getElementById('mol-smarts-input');
      if (!statusEl || !input) return;
      var pattern = input.value.trim();
      if (!pattern) {
        statusEl.textContent = 'Type a SMARTS pattern first, or press one of the examples below it.';
        renderResults([]);
        return;
      }
      statusEl.textContent = rdkitPromise ? 'Matching SMARTS…'
        : 'Loading the structure-matching engine (about 7 MB, one time; it stays cached)…';
      ensureRDKit().then(function (RDKit) {
        var qmol = null;
        try { qmol = RDKit.get_qmol(pattern); } catch (e) { qmol = null; }
        if (!qmol) {
          statusEl.textContent = 'That is not a SMARTS pattern RDKit can read. Check the brackets and ring closures.';
          renderResults([]);
          return;
        }
        var lib = prepRdkitLibrary(RDKit);
        var hits = matchQmol(RDKit, lib, qmol, estimateSmartsSize(pattern), null);
        qmol.delete();
        var total = libPolymerCount(lib);
        statusEl.textContent = hits.length
          ? hits.length + ' of ' + total + ' library polymers match ' + pattern +
            (hits.length === total ? ' — which is all of them, so the pattern is not narrowing anything.' : ':')
          : 'No library polymer matches ' + pattern + '. A pattern that matches nothing and a typo look the same here, so check it against a structure you know first.';
        renderSubstructHits(hits);
      }).catch(function () {
        statusEl.textContent = 'The structure-matching engine could not load. Check your connection and try again.';
        renderResults([]);
      });
    }
    // Draw each substructure hit with the matched atoms lit up. Without this a
    // fragment search reports a count and a percentage about a structure it
    // never shows you, which is most of the question unanswered: WHERE did my
    // fragment land, and is it the part I meant?
    // Painted lazily: an RDKit layout per hit, all up front, held a 292-hit
    // ester search for 0.9 s on a desktop before anything appeared. Now each
    // canvas is laid out as it nears the viewport.
    var hitObserver = null;
    function paintSubstructHits(hits) {
      if (hitObserver) { hitObserver.disconnect(); hitObserver = null; }
      var canvases = document.querySelectorAll('canvas.mol-hit-canvas');
      if (!canvases.length) return;
      ensureRDKit().then(function (RDKit) {
        var styles = getComputedStyle(document.body);
        var textColor = (styles.getPropertyValue('--text') || '#111').trim() || '#111';
        var bgColor = (styles.getPropertyValue('--card-bg') || '#fff').trim() || '#fff';
        var hlColor = (styles.getPropertyValue('--primary') || '').trim() || '#2563eb';
        if (typeof IntersectionObserver !== 'function') {
          for (var i = 0; i < canvases.length; i++) paintHit(canvases[i]);
          return;
        }
        var obs = hitObserver = new IntersectionObserver(function (entries) {
          entries.forEach(function (en) {
            if (!en.isIntersecting) return;
            obs.unobserve(en.target);
            paintHit(en.target);
          });
        }, { rootMargin: '600px 0px' });
        for (var j = 0; j < canvases.length; j++) obs.observe(canvases[j]);
        function paintHit(cv) {
          if (!cv.isConnected) return;
          var hit = hits[parseInt(cv.getAttribute('data-hit'), 10)];
          if (!hit) return;
          var src = hit.viaDepiction ? hit.p.depiction : hit.p;
          var part = layoutGraph(RDKit, { atoms: src.atoms, bonds: src.bonds }, cv.width - 12, cv.height - 12);
          if (!part) { cv.hidden = true; return; }
          part.atoms.forEach(function (a) { a.x += 6; a.y += 6; });
          var pctx = cv.getContext('2d');
          pctx.clearRect(0, 0, cv.width, cv.height);
          // The highlight goes UNDER the structure, so the atom labels stay
          // legible instead of being painted over.
          // Bonds between matched atoms are shaded too, so the fragment reads as
          // one connected shape rather than scattered dots. One stroke for the
          // whole path keeps the alpha even where bands overlap, and the theme's
          // own primary keeps it visible on the dark background.
          var lit = {};
          (hit.match || []).forEach(function (idx) { if (part.atoms[idx]) lit[part.atoms[idx].id] = part.atoms[idx]; });
          pctx.save();
          pctx.globalAlpha = 0.3;
          pctx.strokeStyle = hlColor;
          pctx.lineWidth = 22;
          pctx.lineCap = pctx.lineJoin = 'round';
          pctx.beginPath();
          Object.keys(lit).forEach(function (id) { var a = lit[id]; pctx.moveTo(a.x, a.y); pctx.lineTo(a.x + 0.01, a.y); });
          part.bonds.forEach(function (b) {
            if (lit[b.a] && lit[b.b]) { pctx.moveTo(lit[b.a].x, lit[b.a].y); pctx.lineTo(lit[b.b].x, lit[b.b].y); }
          });
          pctx.stroke();
          pctx.restore();
          var sa = atoms, sb = bonds, sbr = brackets, sc = ctx;
          var sh = hoverAtom, ss = selectedAtom, sg = selectedGroup;
          ctx = pctx; brackets = []; hoverAtom = null; selectedAtom = null; selectedGroup = [];
          try {
            atoms = part.atoms; bonds = part.bonds;
            drawStructure(textColor, bgColor);
          } finally {
            ctx = sc; atoms = sa; bonds = sb; brackets = sbr;
            hoverAtom = sh; selectedAtom = ss; selectedGroup = sg;
          }
        }
      }).catch(function () {});
    }

    function renderSubstructHits(hits) {
      var resultsEl = document.getElementById('mol-results');
      if (!resultsEl) return;
      var idEl = document.getElementById('mol-identify');
      if (idEl) { idEl.hidden = true; idEl.innerHTML = ''; }
      var pubEl = document.getElementById('mol-publications');
      if (pubEl && resultsEl.nextSibling !== pubEl) resultsEl.parentNode.insertBefore(pubEl, resultsEl.nextSibling);
      renderPublications(null);
      resultsEl.innerHTML = hits.map(function (h, i) {
        return '<div class="mol-sim-item">' +
          '<div style="font-size:var(--fs-xs);color:var(--text-dim);margin:10px 0 2px;">' +
          (h.across ? 'spans the link between repeat units'
                    : 'appears ' + h.count + (h.count === 1 ? ' time' : ' times')) +
          ' &middot; fragment is ' + Math.round(h.cov * 100) + '% of ' +
          (h.viaDepiction ? 'the whole molecule &mdash; <strong>matched in the end group, not the repeat unit</strong>'
                          : 'the repeat unit') +
          (h.match && h.match.length ? ' &middot; shaded below' : '') + '</div>' +
          '<canvas class="mol-hit-canvas" data-hit="' + i + '" width="320" height="150" ' +
          'style="max-width:100%;display:block;margin:2px 0 4px;"></canvas>' +
          polymerCard(h.p) + '</div>';
      }).join('');
      paintSubstructHits(hits);
    }
    var subBtn = document.getElementById('mol-search-substruct');
    if (subBtn) subBtn.addEventListener('click', function () {
      runSubstructureSearch();
      scrollResultsIntoView();
    });

    ['mol-arrow-above', 'mol-arrow-below'].forEach(function (id) {
      var el = document.getElementById(id);
      if (!el) return;
      el.addEventListener('input', function () {
        if (!selectedArrow) return;
        selectedArrow[id === 'mol-arrow-above' ? 'above' : 'below'] = el.value;
        draw();
      });
    });
    var labelTextEl = document.getElementById('mol-label-text');
    if (labelTextEl) labelTextEl.addEventListener('input', function () {
      if (!selectedLabel) return;
      selectedLabel.text = labelTextEl.value;
      draw();
    });
    // Changing the shape applies to the selected arrow AND becomes the default
    // for the next one, so drawing three equilibria is three drags, not six
    // clicks.
    document.querySelectorAll('.mol-kind-btn').forEach(function (btn) {
      btn.addEventListener('click', function () {
        pendingArrowKind = btn.getAttribute('data-kind');
        if (selectedArrow) { snapshot(); selectedArrow.kind = pendingArrowKind; }
        syncAnnotationPanel();
        draw();
      });
    });
    // The plus is the one glyph a step-growth scheme cannot do without, so it
    // gets its own button rather than making people type it.
    var plusBtn = document.getElementById('mol-plus-btn');
    if (plusBtn) plusBtn.addEventListener('click', function () {
      pendingLabelText = '+';
      var textBtn = document.querySelector('.mol-mode-btn[data-mode="text"]');
      if (textBtn) textBtn.click();
      setStatus('Click where the + belongs, between the two reactants.');
    });

    // Character inserts act on whichever annotation field was last focused, so
    // they work for the arrow's two lines and for a text label alike.
    var lastAnnotationField = null;
    ['mol-arrow-above', 'mol-arrow-below', 'mol-label-text'].forEach(function (id) {
      var el = document.getElementById(id);
      if (el) el.addEventListener('focus', function () { lastAnnotationField = el; });
    });
    document.querySelectorAll('.mol-char-btn').forEach(function (btn) {
      btn.addEventListener('mousedown', function (evt) { evt.preventDefault(); });  // keep focus
      btn.addEventListener('click', function () {
        var el = lastAnnotationField ||
          document.getElementById(selectedLabel ? 'mol-label-text' : 'mol-arrow-above');
        if (!el || el.hidden) return;
        var ch = btn.getAttribute('data-char');
        var at = typeof el.selectionStart === 'number' ? el.selectionStart : el.value.length;
        el.value = el.value.slice(0, at) + ch + el.value.slice(el.selectionEnd != null ? el.selectionEnd : at);
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.focus();
        try { el.setSelectionRange(at + ch.length, at + ch.length); } catch (e) {}
      });
    });

    var chainBtn = document.getElementById('mol-chain-btn');
    if (chainBtn) chainBtn.addEventListener('click', showChainPreview);

    var smartsBtn = document.getElementById('mol-smarts-search');
    if (smartsBtn) smartsBtn.addEventListener('click', function () {
      runSmartsSearch();
      scrollResultsIntoView();
    });
    var smartsInput = document.getElementById('mol-smarts-input');
    if (smartsInput) smartsInput.addEventListener('keydown', function (evt) {
      if (evt.key === 'Enter') { evt.preventDefault(); runSmartsSearch(); scrollResultsIntoView(); }
    });
    // The example chips exist because SMARTS is the one input on this page
    // nobody types from memory. Each fills the box AND runs, so the notation
    // is learned by seeing a pattern next to its answer.
    document.querySelectorAll('.mol-smarts-chip').forEach(function (chip) {
      chip.addEventListener('click', function () {
        if (!smartsInput) return;
        smartsInput.value = chip.getAttribute('data-smarts');
        runSmartsSearch();
        scrollResultsIntoView();
      });
    });

    // Recent name searches, shown as one-click chips under the search box.
    // A query is remembered once it has sat unchanged for a moment with at
    // least one match, so half-typed prefixes don't pollute the list.
    var RECENT_KEY = 'polytechniques_recent_searches';
    var recentTimer = null;
    function getRecent() {
      try { return JSON.parse(localStorage.getItem(RECENT_KEY)) || []; } catch (e) { return []; }
    }
    function saveRecent(q) {
      var list = getRecent().filter(function (r) { return r.toLowerCase() !== q.toLowerCase(); });
      list.unshift(q);
      try { localStorage.setItem(RECENT_KEY, JSON.stringify(list.slice(0, 5))); } catch (e) {}
      renderRecent();
    }
    function renderRecent() {
      var wrap = document.getElementById('mol-recent');
      if (!wrap) return;
      var list = getRecent();
      if (!list.length) { wrap.hidden = true; return; }
      wrap.hidden = false;
      wrap.innerHTML = '<span class="mol-recent-label">Recent:</span>';
      list.forEach(function (q) {
        var chip = document.createElement('button');
        chip.type = 'button';
        chip.className = 'mol-recent-chip';
        chip.textContent = q;
        chip.addEventListener('click', function () {
          var input = document.getElementById('mol-name-search');
          input.value = q;
          input.dispatchEvent(new Event('input', { bubbles: true }));
          input.focus();
        });
        wrap.appendChild(chip);
      });
      var clear = document.createElement('button');
      clear.type = 'button';
      clear.className = 'mol-recent-clear';
      clear.textContent = 'clear';
      clear.setAttribute('aria-label', 'Clear recent searches');
      clear.addEventListener('click', function () {
        try { localStorage.removeItem(RECENT_KEY); } catch (e) {}
        renderRecent();
      });
      wrap.appendChild(clear);
    }
    renderRecent();

    // ---------- Facet search: the library's own metadata ----------
    //
    // Every entry carries tags and a class, curated alongside the structures,
    // and none of it used to be searchable: the ranking only looked at name,
    // aka and CAS. "Biodegradable" returned nothing while 67 entries were
    // tagged biodegradable; "polyester" returned the 10 with the word in their
    // name out of the 165 that are one. This indexes what was already there.
    //
    // It sits BELOW every name tier, so an abbreviation still beats a category:
    // typing PMMA gives you PMMA, not the forty methacrylates.
    var FACET_TIER = 20;         // first facet rank, above every name tier
    var facetIndexCache = null;

    function facetNorm(s) {
      return String(s || '').toLowerCase().replace(/[‐-―]/g, '-').replace(/\s+/g, ' ').trim();
    }

    // A class reads "Step-growth (polyester)" or "Addition (vinyl)". People
    // type "polyester", "step-growth" or "vinyl", so index the whole string and
    // each parenthesised or hyphenated part of it as separate terms.
    function classTerms(cls) {
      var c = facetNorm(cls);
      if (!c) return [];
      var out = [c];
      var inner = c.match(/\(([^)]+)\)/);
      if (inner) out.push(facetNorm(inner[1]));
      var head = c.replace(/\s*\([^)]*\)/g, '').trim();
      if (head && out.indexOf(head) === -1) out.push(head);
      return out;
    }

    function facetTermsOf(p) {
      if (p._facets) return p._facets;
      var terms = [];
      (p.tags || []).forEach(function (t) { terms.push(facetNorm(t)); });
      classTerms(p.cls).forEach(function (t) { if (terms.indexOf(t) === -1) terms.push(t); });
      if (p.arch) terms.push(facetNorm(p.arch));
      if (p.type) terms.push(facetNorm(p.type));
      // What the CHAIN is made of, computed from the structure rather than
      // declared. This is the distinction no tag can draw: polyacrylamide and
      // nylon 6,6 both carry an amide, and in one it hangs off the chain while
      // in the other it is the chain. Filed as its own term so it reads as
      // "Backbone amide" on a chip and cannot be confused with the polyamide
      // tag, which is a family name rather than a statement about the backbone.
      if (p.atoms && p.atoms.length && p.bonds) {
        var bb = null;
        try { bb = PG.backboneLinkages(p.atoms, p.bonds); } catch (e0) { bb = null; }
        (bb || []).forEach(function (k) { terms.push('backbone ' + k); });
        // Capability is computed; the specific arrangement is declared. Both are
        // worth indexing: "tactic" finds the 441 chains where the question even
        // arises, "isotactic" finds the entries that answer it.
        if (tacticityState(p) === 'capable') terms.push('can be tactic');
        // What the unit CONTAINS, anywhere in it, which is a different
        // question from what the backbone is made of and deliberately worded
        // so the two chips cannot be confused: polyacrylamide contains an
        // amide and has no backbone amide, nylon 6,6 has both. Matched on the
        // closed repeat unit, so a linkage that straddles the drawn bracket
        // still counts.
        if (PG.FRAGMENTS && PG.hasSubstructure) {
          Object.keys(PG.FRAGMENTS).forEach(function (k) {
            var q = PG.FRAGMENTS[k];
            try {
              if (PG.hasSubstructure(p.atoms, p.bonds, q.atoms, q.bonds, q.openOnly)) terms.push(facetNorm('contains ' + k));
            } catch (e1) { /* a malformed unit is not a match */ }
          });
        }
      }
      if (p.tacticity) {
        terms.push(facetNorm(p.tacticity));
        if (p.tacticity === 'isotactic' || p.tacticity === 'syndiotactic') terms.push('stereoregular');
      }
      try { Object.defineProperty(p, '_facets', { value: terms, enumerable: false }); } catch (e) { p._facets = terms; }
      return terms;
    }

    // Counted once so the chip row can show how many entries each facet holds -
    // a category chip with no number is a promise you cannot check.
    function facetIndex() {
      if (facetIndexCache) return facetIndexCache;
      var db = window.POLYMER_DB || [];
      var tagCount = {}, clsCount = {}, bbCount = {}, hasCount = {};
      db.forEach(function (p) {
        (p.tags || []).forEach(function (t) {
          var k = facetNorm(t);
          if (k) tagCount[k] = (tagCount[k] || 0) + 1;
        });
        classTerms(p.cls).forEach(function (t) { clsCount[t] = (clsCount[t] || 0) + 1; });
        facetTermsOf(p).forEach(function (t) {
          if (t.indexOf('backbone ') === 0) bbCount[t] = (bbCount[t] || 0) + 1;
          if (t === 'can be tactic') bbCount[t] = (bbCount[t] || 0) + 1;
          if (t.indexOf('contains ') === 0) hasCount[t] = (hasCount[t] || 0) + 1;
        });
      });
      function toList(obj) {
        return Object.keys(obj).map(function (k) { return { term: k, n: obj[k] }; })
          .sort(function (a, b) { return b.n - a.n || (a.term < b.term ? -1 : 1); });
      }
      facetIndexCache = { tags: toList(tagCount), classes: toList(clsCount),
        backbone: toList(bbCount), contains: toList(hasCount) };
      return facetIndexCache;
    }

    // Does this entry answer this single term? Names count too, so a mixed
    // query like "biodegradable polyester" and one like "polylactide hydrogel"
    // both work without the caller knowing which words are which.
    function termMatches(p, term) {
      var facets = facetTermsOf(p);
      for (var i = 0; i < facets.length; i++) {
        if (facets[i] === term || facets[i].indexOf(term) !== -1) return true;
      }
      if (facetNorm(p.name).indexOf(term) !== -1) return true;
      var aka = p.aka || [];
      for (var j = 0; j < aka.length; j++) {
        if (facetNorm(aka[j]).indexOf(term) !== -1) return true;
      }
      return facetNorm(p.monomer).indexOf(term) !== -1;
    }

    // Whole query first, then word-by-word intersection. Order matters: "drug
    // delivery" is one tag, so splitting it up front would turn an exact
    // category into a two-word AND that happens to give the same answer for the
    // wrong reason - and "self-assembly" would break outright.
    function facetQuery(q) {
      var query = facetNorm(q);
      if (query.length < 3) return null;
      var db = window.POLYMER_DB || [];
      // Categories are indexed in the singular, and the match is a substring
      // test in the wrong direction: "elastomer" is inside "elastomers", not
      // the reverse. So asking in the plural - which is how anyone asks -
      // found nothing at all. Retry a word without its trailing s, and keep
      // the singular only if it actually matches, so "glass" is never quietly
      // read as "glas": nothing matches that, and the word still fails.
      function singularOf(w) {
        return (w.length > 3 && /s$/.test(w) && !/ss$/.test(w)) ? w.slice(0, -1) : null;
      }
      function someEntryHas(term) {
        for (var k = 0; k < db.length; k++) if (termMatches(db[k], term)) return true;
        return false;
      }

      var whole = db.filter(function (p) { return facetTermsOf(p).indexOf(query) !== -1; });
      if (whole.length) return { list: whole, terms: [query], exact: true };
      var wholeSing = singularOf(query);
      if (wholeSing) {
        var whole2 = db.filter(function (p) { return facetTermsOf(p).indexOf(wholeSing) !== -1; });
        if (whole2.length) return { list: whole2, terms: [wholeSing], exact: true };
      }

      var words = query.split(' ').filter(function (w) { return w.length >= 3; });
      if (!words.length) return null;
      // Every word has to land on something, or "polyester recipe" would quietly
      // answer as if you had only typed "polyester".
      var resolved = [];
      for (var i = 0; i < words.length; i++) {
        if (someEntryHas(words[i])) { resolved.push(words[i]); continue; }
        var sing = singularOf(words[i]);
        if (sing && someEntryHas(sing)) { resolved.push(sing); continue; }
        return null;
      }
      var list = db.filter(function (p) {
        return resolved.every(function (w) { return termMatches(p, w); });
      });
      return list.length ? { list: list, terms: resolved, exact: false } : null;
    }

    // ---------- Chips, and paging a category that runs to 165 entries ----------

    var activeFacets = [];
    var pendingRest = null;

    function renderMore(rest, label) {
      var resultsEl = document.getElementById('mol-results');
      if (!resultsEl || !rest.length) return;
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'copy-btn mol-more-btn';
      btn.textContent = 'Show the other ' + rest.length + ' ' + label;
      btn.addEventListener('click', function () {
        btn.remove();
        resultsEl.insertAdjacentHTML('beforeend', rest.map(polymerCard).join(''));
      });
      resultsEl.appendChild(btn);
    }

    // A category answer is a list, not a ranking, so it pages instead of being
    // silently cut to the first twenty the way a name search can afford to be.
    var FACET_PAGE = 24;
    function renderFacetResults(list, statusEl, message, schemeFor) {
      renderResults(list.slice(0, FACET_PAGE), schemeFor);
      if (statusEl) statusEl.textContent = message;
      if (list.length > FACET_PAGE) renderMore(list.slice(FACET_PAGE), 'polymers');
      setResultSet(list);
    }

    // ---------- Working a result set down ----------
    // Searching "polyester" returns 185 polymers, shows 24, and offered exactly
    // two controls: draw-and-find-publications, and show-the-other-161. A set
    // that size was a dead end - you could scroll it or start over.
    //
    // What it can offer is limited by what the library actually holds. Name,
    // monomer, class and tags are on ~100% of entries; a Tg is on 6%, a Tm on
    // 4%, a CAS on 13%. So there is deliberately no "sort by Tg" here: across
    // those 185 polyesters only 10 carry one, and a numeric sort would rank the
    // set on ten data points while implying the other 175 belong at the bottom.
    // The sparse fields are offered the honest way round instead - as filters
    // that say "only the ones where I have this" - and the dense fields carry
    // the text filter and the export.
    var resultSet = [];
    var resultHaves = { tg: false, tm: false, cas: false };
    var suppressResultCapture = false;

    function setResultSet(list) {
      resultSet = (list || []).slice();
      var f = document.getElementById('mol-result-filter');
      if (f) f.value = '';
      resultHaves = { tg: false, tm: false, cas: false };
      syncResultTools();
    }

    function filteredResultSet() {
      var f = document.getElementById('mol-result-filter');
      var q = f ? f.value.trim().toLowerCase() : '';
      return resultSet.filter(function (p) {
        if (resultHaves.tg && !p.tg) return false;
        if (resultHaves.tm && !p.tm) return false;
        if (resultHaves.cas && !p.cas) return false;
        if (!q) return true;
        var hay = [p.name, (p.aka || []).join(' '), p.monomer, p.cls,
          (p.tags || []).join(' '), p.note].join(' ').toLowerCase();
        return hay.indexOf(q) !== -1;
      });
    }

    function syncResultTools() {
      var tools = document.getElementById('mol-result-tools');
      if (!tools) return;
      // One result is an answer, not a set - the tools would be noise on it.
      if (resultSet.length < 2) { tools.hidden = true; return; }
      tools.hidden = false;

      var f = document.getElementById('mol-result-filter');
      if (f) f.placeholder = 'Filter these ' + resultSet.length + '…';

      var haves = document.getElementById('mol-result-haves');
      if (haves) {
        haves.innerHTML = '';
        // innerHTML, not textContent: there is no Unicode subscript "g", so a
        // literal "T₉" would read as T-nine. These two strings are the only
        // markup here and they are mine, not user input.
        [['tg', 'has T<sub>g</sub>'], ['tm', 'has T<sub>m</sub>'], ['cas', 'has CAS']].forEach(function (d) {
          var key = d[0];
          var n = resultSet.filter(function (p) { return !!p[key]; }).length;
          if (!n || n === resultSet.length) return;   // says nothing about this set
          var b = document.createElement('button');
          b.type = 'button';
          b.className = 'mol-have-chip' + (resultHaves[key] ? ' active' : '');
          b.innerHTML = d[1] + ' (' + n + ')';
          b.setAttribute('aria-pressed', resultHaves[key] ? 'true' : 'false');
          b.addEventListener('click', function () {
            resultHaves[key] = !resultHaves[key];
            applyResultTools();
          });
          haves.appendChild(b);
        });
      }
    }

    function applyResultTools() {
      var list = filteredResultSet();
      var statusEl = document.getElementById('mol-status');
      // Re-render from the filtered set. No scheme here on purpose: a scheme is
      // drawn for a single confident answer, and a filtered subset is a list.
      suppressResultCapture = pubQuiet = true;
      try {
        renderResults(list.slice(0, FACET_PAGE));
        if (list.length > FACET_PAGE) renderMore(list.slice(FACET_PAGE), 'polymers');
      } finally { suppressResultCapture = pubQuiet = false; }
      suggestPubs(pubWanted);
      if (statusEl) {
        statusEl.textContent = list.length === resultSet.length
          ? resultSet.length + ' matches:'
          : list.length + ' of ' + resultSet.length + ' shown:';
      }
      syncResultTools();
    }

    function csvCell(v) {
      var s = (v === undefined || v === null) ? '' : String(v);
      return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
    }

    function exportResultsCsv() {
      var list = filteredResultSet();
      if (!list.length) return;
      var cols = ['Name', 'Also known as', 'CAS', 'Monomer', 'Class', 'Tg', 'Tm', 'Tags', 'Note'];
      var rows = [cols.join(',')];
      list.forEach(function (p) {
        rows.push([p.name, (p.aka || []).join('; '), p.cas, p.monomer, p.cls,
          p.tg, p.tm, (p.tags || []).join('; '), p.note].map(csvCell).join(','));
      });
      // A BOM so Excel opens the degree signs and Greek in the notes as UTF-8
      // rather than as mojibake in the local codepage. Note when testing this:
      // Blob.text() strips a leading BOM per spec, so reading the blob back
      // that way always reports it missing. Check arrayBuffer() for EF BB BF.
      var blob = new Blob(['﻿' + rows.join('\r\n') + '\r\n'], { type: 'text/csv;charset=utf-8' });
      downloadBlob(blob, 'polytechniques-' + list.length + '-polymers.csv');
    }

    // ---------- Ask: a question in English, answered from the local library ----------
    //
    // The endpoint never answers a chemistry question and never returns a fact.
    // It returns a FILTER, and everything below applies that filter to the 968
    // curated entries already in the browser. So the model chooses which rows
    // to show and the data decides what they say - which is the only split that
    // makes an AI feature safe to put on a reference site.
    //
    // Its reading of the question is shown back to the user verbatim, because
    // the failure mode here is not a wrong number, it is a reasonable-looking
    // list that answers a different question than the one asked.
    function libraryVocabulary() {
      var db = window.POLYMER_DB || [];
      var tags = {}, classes = {};
      db.forEach(function (p) {
        (p.tags || []).forEach(function (t) { tags[t] = 1; });
        if (p.cls) classes[p.cls] = 1;
      });
      return { tags: Object.keys(tags).sort(), classes: Object.keys(classes).sort() };
    }

    function numOf(v) {
      if (v === undefined || v === null) return null;
      var m = String(v).match(/-?\d+(\.\d+)?/);
      return m ? parseFloat(m[0]) : null;
    }

    function applyAskFilter(f) {
      var db = window.POLYMER_DB || [];
      var all = (f.allTags || []).map(function (t) { return String(t).toLowerCase(); });
      var any = (f.anyTags || []).map(function (t) { return String(t).toLowerCase(); });
      var cls = f.classContains ? String(f.classContains).toLowerCase() : null;
      var txt = f.textContains ? String(f.textContains).toLowerCase() : null;

      return db.filter(function (p) {
        var tags = (p.tags || []).map(function (t) { return t.toLowerCase(); });
        if (all.length && !all.every(function (t) { return tags.indexOf(t) !== -1; })) return false;
        if (any.length && !any.some(function (t) { return tags.indexOf(t) !== -1; })) return false;
        if (cls && String(p.cls || '').toLowerCase().indexOf(cls) === -1) return false;
        if (txt) {
          var hay = [p.name, (p.aka || []).join(' '), p.monomer, p.note].join(' ').toLowerCase();
          if (hay.indexOf(txt) === -1) return false;
        }
        if (f.requireTg && !p.tg) return false;
        if (f.requireTm && !p.tm) return false;
        if (f.requireCas && !p.cas) return false;
        var tg = numOf(p.tg), tm = numOf(p.tm);
        if (f.tgMin !== null && f.tgMin !== undefined) { if (tg === null || tg < f.tgMin) return false; }
        if (f.tgMax !== null && f.tgMax !== undefined) { if (tg === null || tg > f.tgMax) return false; }
        if (f.tmMin !== null && f.tmMin !== undefined) { if (tm === null || tm < f.tmMin) return false; }
        if (f.tmMax !== null && f.tmMax !== undefined) { if (tm === null || tm > f.tmMax) return false; }
        return true;
      });
    }

    function askStatus(msg, busy) {
      var el = document.getElementById('mol-ask-status');
      if (!el) return;
      el.hidden = !msg;
      el.textContent = msg || '';
      el.classList.toggle('is-busy', !!busy);
    }

    var askInFlight = false;
    function runAsk() {
      var box = document.getElementById('mol-ask');
      var btn = document.getElementById('mol-ask-btn');
      if (!box || askInFlight) return;
      var q = box.value.trim();
      if (!q) { askStatus(''); return; }

      askInFlight = true;
      if (btn) btn.disabled = true;
      askStatus('Reading the question…', true);

      var vocab = libraryVocabulary();
      fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: q, tags: vocab.tags, classes: vocab.classes })
      }).then(function (r) { return r.json(); }).then(function (res) {
        if (!res || !res.ok) {
          askStatus((res && res.error) || 'That did not work. Try the name search.');
          return;
        }
        var f = res.filter || {};
        if (f.unanswerable) {
          askStatus(f.interpretation || 'That is not something this library can answer.');
          return;
        }
        var hits = applyAskFilter(f);
        var statusEl = document.getElementById('mol-status');
        if (!hits.length) {
          askStatus(f.interpretation + ' — nothing in the library matches that.');
          renderResults([]);
          if (statusEl) statusEl.textContent = 'No matches.';
          return;
        }
        // Clear the other two inputs: three search boxes showing results for
        // three different queries is how someone ends up reading the wrong list.
        var name = document.getElementById('mol-name-search');
        if (name && name.value) { name.value = ''; }
        if (activeFacets.length) { activeFacets = []; renderFacetBar(); }
        renderFacetResults(hits, statusEl, hits.length + (hits.length === 1 ? ' match:' : ' matches:'));
        if (hits.length === 1) suggestPubs(hits[0]);
        askStatus(f.interpretation);
      }).catch(function () {
        askStatus('Could not reach the interpreter. The name search still works.');
      }).then(function () {
        askInFlight = false;
        if (btn) btn.disabled = false;
        var el = document.getElementById('mol-ask-status');
        if (el) el.classList.remove('is-busy');
      });
    }

    (function wireAsk() {
      var box = document.getElementById('mol-ask');
      var btn = document.getElementById('mol-ask-btn');
      if (btn) btn.addEventListener('click', runAsk);
      if (box) box.addEventListener('keydown', function (e) {
        if (e.key === 'Enter') { e.preventDefault(); runAsk(); }
      });
    })();

    (function wireResultTools() {
      var f = document.getElementById('mol-result-filter');
      if (f) {
        var t = null;
        f.addEventListener('input', function () {
          clearTimeout(t);
          t = setTimeout(applyResultTools, 200);
        });
      }
      var csv = document.getElementById('mol-export-csv');
      if (csv) csv.addEventListener('click', exportResultsCsv);
    })();

    function facetLabel(term) {
      return term.charAt(0).toUpperCase() + term.slice(1);
    }

    function runActiveFacets() {
      var statusEl = document.getElementById('mol-status');

    var nameInput = document.getElementById('mol-name-search');
      if (!activeFacets.length) {
        renderResults([]);
        if (statusEl) statusEl.textContent = '';
        renderFacetBar();
        return;
      }
      if (nameInput) nameInput.value = '';
      var db = window.POLYMER_DB || [];
      var list = db.filter(function (p) {
        return activeFacets.every(function (t) { return termMatches(p, t); });
      });
      renderFacetBar();
      // "288 polymers are Contains ester" is not a sentence. A facet that
      // already carries its own verb reads as one when the template stops
      // supplying a second: "288 polymers contain ester".
      var allContains = activeFacets.length &&
        activeFacets.every(function (t) { return t.indexOf('contains ') === 0; });
      var facetPhrase = allContains
        ? activeFacets.map(function (t) { return facetLabel(t.replace(/^contains /, '')); }).join(' + ')
        : activeFacets.map(facetLabel).join(' + ');
      renderFacetResults(list, statusEl,
        list.length
          ? list.length + ' ' +
            (allContains
              ? (list.length === 1 ? 'polymer contains' : 'polymers contain')
              : (list.length === 1 ? 'polymer is' : 'polymers are')) +
            ' ' + facetPhrase + ':'
          : (allContains ? 'Nothing contains ' : 'Nothing is ') + facetPhrase +
            '. Remove a filter to widen it.');
    }

    function chipButton(term, count, on) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'mol-facet-chip' + (on ? ' is-on' : '');
      b.textContent = facetLabel(term) + (count != null ? ' ' + count : '');
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      b.addEventListener('click', function () {
        var at = activeFacets.indexOf(term);
        if (at === -1) activeFacets.push(term); else activeFacets.splice(at, 1);
        runActiveFacets();
      });
      return b;
    }

    var facetBarOpen = false;

    function renderFacetBar() {      var wrap = document.getElementById('mol-facets');
      if (!wrap) return;
      var idx = facetIndex();
      wrap.innerHTML = '';
      wrap.hidden = false;

      var head = document.createElement('div');
      head.className = 'mol-facet-head';
      var label = document.createElement('span');
      label.className = 'mol-recent-label';
      label.textContent = 'Browse ' + (window.POLYMER_DB || []).length + ' polymers:';
      head.appendChild(label);
      wrap.appendChild(head);

      var row = document.createElement('div');
      row.className = 'mol-facet-row';
      // Classes first: they partition the library, so they are the honest way
      // in. Tags overlap and are the second cut.
      var classes = idx.classes.filter(function (c) { return c.n >= 15 && c.term.indexOf('(') === -1; });
      var tags = idx.tags.filter(function (t) { return t.n >= 12; });
      var shown = facetBarOpen ? classes.concat(tags) : classes.slice(0, 6).concat(tags.slice(0, 8));
      shown.forEach(function (f) {
        row.appendChild(chipButton(f.term, f.n, activeFacets.indexOf(f.term) !== -1));
      });
      // Anything switched on that this view would otherwise hide still shows,
      // or a filter could be active with no way to switch it off.
      activeFacets.forEach(function (t) {
        if (!shown.some(function (f) { return f.term === t; })) row.appendChild(chipButton(t, null, true));
      });
      wrap.appendChild(row);

      // The backbone is a different axis from a tag, so it gets its own row
      // rather than being mixed in. A tag says what a polymer is FOR; this
      // says what its chain is made of, and it is computed from the structure
      // rather than declared - which is the only way to separate the amide in
      // nylon from the amide hanging off polyacrylamide.
      var bbList = (idx.backbone || []).filter(function (b) { return b.n >= 5; });
      if (bbList.length) {
        var bbRow = document.createElement("div");
        bbRow.className = "mol-facet-row";
        var bbLab = document.createElement("span");
        bbLab.className = "mol-recent-label";
        bbLab.textContent = "What the chain is made of:";
        bbRow.appendChild(bbLab);
        bbList.forEach(function (f) {
          var chip = chipButton(f.term, f.n, activeFacets.indexOf(f.term) !== -1);
          chip.textContent = facetLabel(f.term.replace(/^backbone /, "")) + " " + f.n;
          chip.title = f.n + " polymers have this in the backbone itself, not hanging off it";
          bbRow.appendChild(chip);
        });
        wrap.appendChild(bbRow);
      }

      // A neighbouring question to the one above, and deliberately not the
      // same row: the backbone chips say what the chain is made OF, these say
      // what the repeat unit HAS anywhere in it, backbone or hanging off.
      // Both are read off the structure; neither is declared anywhere.
      var hasList = (idx.contains || []).filter(function (b) { return b.n >= 5; });
      if (hasList.length) {
        var hasRow = document.createElement("div");
        hasRow.className = "mol-facet-row";
        var hasLab = document.createElement("span");
        hasLab.className = "mol-recent-label";
        hasLab.textContent = "Groups anywhere in the unit:";
        hasRow.appendChild(hasLab);
        hasList.forEach(function (f) {
          var chip = chipButton(f.term, f.n, activeFacets.indexOf(f.term) !== -1);
          chip.textContent = facetLabel(f.term.replace(/^contains /, "")) + " " + f.n;
          chip.title = f.n + " polymers contain this group somewhere in the repeat unit, " +
            "found by matching the structure rather than by any tag";
          hasRow.appendChild(chip);
        });
        wrap.appendChild(hasRow);
      }

      var more = document.createElement('button');
      more.type = 'button';
      more.className = 'mol-recent-clear';
      more.textContent = facetBarOpen ? 'Fewer categories' : 'All ' + (classes.length + tags.length) + ' categories';
      more.addEventListener('click', function () { facetBarOpen = !facetBarOpen; renderFacetBar(); });
      head.appendChild(more);

      if (activeFacets.length) {
        var clear = document.createElement('button');
        clear.type = 'button';
        clear.className = 'mol-recent-clear';
        clear.textContent = 'Clear filters';
        clear.addEventListener('click', function () { activeFacets = []; runActiveFacets(); });
        head.appendChild(clear);
      }
    }

    // Called here, after the block above: renderFacetBar reads activeFacets,
    // and a var declared later in this handler is still undefined when the
    // line runs, so calling it any earlier threw and left an empty bar.
    renderFacetBar();

    // --- formula and repeat-mass queries ------------------------------------
    var EL_MASS = { H: 1.008, B: 10.81, C: 12.011, N: 14.007, O: 15.999, F: 18.998,
      Si: 28.085, P: 30.974, S: 32.06, Cl: 35.45, Br: 79.904, I: 126.904, Sn: 118.71 };
    // Sulfur is 2 here, not its maximum of 6: a thioether has earned no
    // hydrogens, and the maximum handed four to every -S- in the library.
    const EL_VALENCE = { C: 4, N: 3, O: 2, S: 2, Si: 4, P: 5, F: 1, Cl: 1, Br: 1, I: 1, B: 3, Sn: 4 };
    function formulaKey(counts) {
      var rest = Object.keys(counts).filter(function (k) { return k !== 'C' && k !== 'H'; }).sort();
      return ['C', 'H'].concat(rest).filter(function (k) { return counts[k]; })
        .map(function (k) { return k + counts[k]; }).join('');
    }
    var formulaCache = new WeakMap();
    function entryFormula(p) {
      if (formulaCache.has(p)) return formulaCache.get(p);
      var res = null;
      if (p && p.atoms && p.atoms.length && p.bonds) {
        var used = {}, counts = {}, h = 0;
        p.atoms.forEach(function (a) { used[a.id] = 0; });
        p.bonds.forEach(function (b) {
          if (used[b.a] === undefined || used[b.b] === undefined) return;
          used[b.a] += b.order; used[b.b] += b.order;
        });
        p.atoms.forEach(function (a) {
          if (a.el === '*') return;
          counts[a.el] = (counts[a.el] || 0) + 1;
          var n = EL_VALENCE[a.el];
          if (n !== undefined) h += Math.max(0, n + (a.charge || 0) - used[a.id]);
        });
        if (h) counts.H = h;
        var mass = 0;
        Object.keys(counts).forEach(function (k) { mass += (EL_MASS[k] || 0) * counts[k]; });
        res = { counts: counts, mass: mass, key: formulaKey(counts) };
      }
      formulaCache.set(p, res);
      return res;
    }
    function parseFormula(s) {
      // A digit is required somewhere. Without it "PS" parses as phosphorus
      // plus sulfur and polystyrene stops being findable by its own
      // abbreviation - which is a worse trade than missing "CO".
      if (!/\d/.test(s)) return null;
      var re = /([A-Z][a-z]?)(\d*)/g, m, counts = {}, at = 0, seen = 0;
      while ((m = re.exec(s))) {
        if (m.index !== at) return null;
        at = re.lastIndex;
        if (!(m[1] in EL_MASS)) return null;
        counts[m[1]] = (counts[m[1]] || 0) + (m[2] ? parseInt(m[2], 10) : 1);
        seen++;
      }
      return (seen && at === s.length) ? counts : null;
    }
    function specialQuery(raw) {
      var s = String(raw || '').replace(/\s*g\s*\/\s*mol\s*$/i, '').trim();
      var mm = s.match(/^(\d+(?:\.\d+)?)(?:\s*(?:±|\+\/-|~)\s*(\d+(?:\.\d+)?))?$/);
      if (mm) {
        var target = parseFloat(mm[1]);
        // Below about 20 nothing is a repeat unit, and a bare small number is
        // far more likely to be part of a name - nylon 6, nylon 66.
        if (target >= 20) {
          return { kind: 'mass', target: target,
                   tol: mm[2] ? parseFloat(mm[2]) : Math.max(0.5, target * 0.01) };
        }
        return null;
      }
      var counts = parseFormula(s);
      return counts ? { kind: 'formula', key: formulaKey(counts), pretty: formulaKey(counts) } : null;
    }

    var nameInput = document.getElementById('mol-name-search');
    // Also run by the Tg/Tm boxes: with a range set, every list found here goes
    // through runExploreFilter, so the two narrow each other.
    function runNameSearch() {
      pubQuiet = true;
      pubPick = null;
      try { listNameMatches(); } finally { pubQuiet = false; }
      suggestPubs(pubPick);
    }
    function listNameMatches() {
        var q = nameInput.value.trim().toLowerCase();
        if (activeFacets.length) { activeFacets = []; renderFacetBar(); }
        var statusEl = document.getElementById('mol-status');
        clearTimeout(recentTimer);
        if (!q) {
          if (propRangeOn()) { runExploreFilter(); return; }
          renderResults([]); if (statusEl) statusEl.textContent = ''; return;
        }
        var db = window.POLYMER_DB || [];

        // A formula or a repeat mass is the question you have after an
        // elemental analysis or a mass spectrum, and it was the one question
        // this box could not take - even though every card already prints both.
        // Tried first and, if it finds nothing, allowed to fall through to the
        // name search, so typing something ambiguous still behaves.
        var special = specialQuery(nameInput.value.trim());
        if (special) {
          var found = db.filter(function (p) {
            var f = entryFormula(p);
            if (!f) return false;
            return special.kind === 'formula'
              ? f.key === special.key
              : Math.abs(f.mass - special.target) <= special.tol;
          });
          if (found.length) {
            // Nearest first for a mass query - the whole point is "what weighs
            // about this?" - and by mass for a formula query, where every hit
            // is an exact tie and only the ordering has to be stable.
            found.sort(special.kind === 'mass'
              ? function (a, b) { return Math.abs(entryFormula(a).mass - special.target) - Math.abs(entryFormula(b).mass - special.target); }
              : function (a, b) { return entryFormula(a).mass - entryFormula(b).mass; });
            if (propRangeOn()) { runExploreFilter({ list: found, scheme: schemeCandidate(found.slice(0, 1)) }); renderPublications(found[0]); return; }
            if (statusEl) {
              statusEl.textContent = special.kind === 'formula'
                ? found.length + (found.length === 1 ? ' polymer has' : ' polymers have') +
                  ' the repeat unit ' + special.pretty + ':'
                : found.length + (found.length === 1 ? ' polymer has' : ' polymers have') +
                  ' a repeat unit within ' + special.tol.toFixed(1) + ' of ' + special.target + ' g/mol:';
            }
            renderResults(found.slice(0, 60), schemeCandidate(found.slice(0, 1)));
            renderPublications(found[0]);
            return;
          }
        }
        // How well an entry answers the query. Substring alone is not enough to
        // order by: an abbreviation typed exactly should beat one that merely
        // occurs inside a longer alias, or "PSS" lands on PEDOT (whose alias
        // mentions PEDOT:PSS) and "PBI" on a bottlebrush called PBiBEM-g-PMMA,
        // ahead of the polymers actually abbreviated that way. Lower is better;
        // null means no match at all.
        // Separator-insensitive key. Chemists write "Nylon-6", "nylon6" and
        // "polymethyl methacrylate" for names stored here as "Nylon 6" and
        // "Poly(methyl methacrylate)", and a raw substring test answered every
        // one of those with nothing at all. Stripping everything that is not a
        // letter or a digit makes them the same string.
        function looseKey(t) { return t.toLowerCase().replace(/[^a-z0-9]/g, ""); }
        // Computed once per entry and kept on it: this runs over the whole
        // library on every keystroke.
        function looseName(p) {
          if (p._lk === undefined) p._lk = looseKey(p.name || "");
          return p._lk;
        }
        function looseAkas(p) {
          if (p._lka === undefined) p._lka = (p.aka || []).map(looseKey);
          return p._lka;
        }
        var lq = looseKey(q);

        function rank(p) {
          var name = p.name.toLowerCase();
          var akas = (p.aka || []).map(function (a) { return a.toLowerCase(); });
          if (name === q) return 0;
          if (akas.indexOf(q) !== -1) return 1;
          // Loose exact sits here, above every prefix tier: "nylon66" IS
          // Nylon 6,6, and it used to rank below anything merely starting
          // with the same letters.
          if (lq && looseName(p) === lq) return 2;
          if (lq && looseAkas(p).indexOf(lq) !== -1) return 3;
          if (name.indexOf(q) === 0) return 4;
          if (akas.some(function (a) { return a.indexOf(q) === 0; })) return 5;
          if (lq && looseName(p).indexOf(lq) === 0) return 6;
          if (lq && looseAkas(p).some(function (a) { return a.indexOf(lq) === 0; })) return 7;
          if (name.indexOf(q) !== -1) return 8;
          if (akas.some(function (a) { return a.indexOf(q) !== -1; })) return 9;
          // Loose "contains" only once the query is long enough to mean
          // something: a three-character stripped query lands inside half the
          // library.
          if (lq.length >= 5 && looseName(p).indexOf(lq) !== -1) return 10;
          if (lq.length >= 5 && looseAkas(p).some(function (a) { return a.indexOf(lq) !== -1; })) return 11;
          // Every result card prints "CAS <rn>", so people paste one back in.
          // These are the polymer registry numbers, not the monomer's, so a
          // monomer RN off a bottle label deliberately does not match here.
          if (p.cas && p.cas.toLowerCase().indexOf(q) !== -1) return 12;
          return null;
        }
        var scored = [];
        db.forEach(function (p, i) {
          var r = rank(p);
          if (r !== null) scored.push({ p: p, r: r, i: i });
        });
        scored.sort(function (a, b) { return a.r - b.r || a.i - b.i; });
        // A typed category is answered from the same box as a typed name, and
        // which of the two leads depends on what was typed.
        //
        // When the query IS a category ("polyester" is a class term), the
        // category leads in library order and only an exact name or alias goes
        // ahead of it. Letting the name tiers lead put Poly(ester urethane)
        // above PET, PLA and PCL - an alias that happens to start with the same
        // letters, ranked above the polymers the word actually means.
        //
        // When the query is a name that also happens to touch a category, the
        // name hits lead and the category widens the list underneath.
        var facet = facetQuery(q);
        var matches, added = 0;
        if (facet && facet.exact) {
          var lead = [], rest = [];
          scored.forEach(function (s) { (s.r <= 1 ? lead : rest).push(s.p); });
          matches = lead.slice();
          var have = {};
          matches.forEach(function (p) { have[p.name] = 1; });
          facet.list.forEach(function (p) {
            if (!have[p.name]) { have[p.name] = 1; matches.push(p); added++; }
          });
          rest.forEach(function (p) { if (!have[p.name]) { have[p.name] = 1; matches.push(p); } });
        } else {
          matches = scored.map(function (s) { return s.p; });
          if (facet) {
            var seen = {};
            matches.forEach(function (p) { seen[p.name] = 1; });
            facet.list.forEach(function (p) {
              if (!seen[p.name]) { seen[p.name] = 1; matches.push(p); added++; }
            });
          }
        }
        var named = scored.map(function (s) { return s.p; });
        if (matches.length) {
          // Some abbreviations genuinely belong to more than one polymer - PPO
          // is both poly(propylene oxide) and poly(phenylene oxide), PEA both
          // the ethyl acrylate and the ethylene adipate. Ranking has to put one
          // of them first, which silently looks like an answer, so say when the
          // query is ambiguous rather than letting the order imply a winner.
          var exact = scored.filter(function (s) { return s.r <= 1; });
          var msg;
          if (exact.length > 1) msg = exact.length + ' polymers are known as "' + nameInput.value.trim() + '" — all shown:';
          // On a category query the category leads, so do not claim the named
          // ones are on top: they are ranked among the rest.
          else if (facet && facet.exact) {
            // Only the facet list is actually IN the category. The rest of the
            // list got here because rank() matches a query as a substring of a
            // name or alias, which is deliberate - it is how abbreviations
            // resolve - but it means typing "star" also brings in "starch
            // (linear fraction)", "animal starch", "SIBSTAR" and "Starburst
            // dendrimer". Counting all of them as "in that category" claimed
            // twelve star polymers where the library has five.
            var inCategory = 0;
            matches.forEach(function (p) { if (facet.list.indexOf(p) !== -1) inCategory++; });
            var alsoNamed = matches.length - inCategory;
            msg = inCategory + ' ' + (inCategory === 1 ? 'polymer is' : 'polymers are') + ' in that category' +
              (alsoNamed
                ? ', and ' + alsoNamed + ' more ' + (alsoNamed === 1 ? 'has' : 'have') +
                  ' "' + nameInput.value.trim() + '" inside a name or alias'
                : '') + ':';
          }
          else if (added && named.length) msg = named.length + ' named that, and ' + added + ' more in that category:';
          else if (added) msg = matches.length + ' ' + (matches.length === 1 ? 'polymer is' : 'polymers are') + ' in that category:';
          else msg = matches.length + ' match' + (matches.length === 1 ? '' : 'es') + ':';
          // One entry answering to the typed name is a confident answer; two
          // polymers sharing an abbreviation (PPO, PEA) is not, and a category
          // query is a list rather than an answer at all.
          var scheme = (exact.length === 1 && !(facet && facet.exact)) ? exact[0].p : null;
          if (propRangeOn()) runExploreFilter({ list: matches, scheme: scheme });
          else renderFacetResults(matches, statusEl, msg, scheme);
          // Papers for the best match: the entry with that name or alias, else
          // the first card. A category, or one letter, does not mean a polymer.
          if (scored.length && (scored[0].r <= 1 || (!(facet && facet.exact) && q.length > 1))) renderPublications(scored[0].p);
        } else if (facet) {
          renderFacetResults(facet.list, statusEl, facet.list.length + ' ' +
            (facet.list.length === 1 ? 'polymer is' : 'polymers are') + ' ' + facetLabel(facet.terms.join(' + ')) + ':');
          } else {
          rescueNameSearch(q, statusEl);
        }
        if (matches.length && q.length >= 3) {
          var toSave = nameInput.value.trim();
          recentTimer = setTimeout(function () { saveRecent(toSave); }, 1500);
        }
    }
    if (nameInput) {
      nameInput.addEventListener('input', runNameSearch);

      // Deep link: polymer-search.html?q=name prefills the name search
      // (used by the Ctrl+K palette)
      var deepQ = new URLSearchParams(location.search).get('q');
      if (deepQ) {
        nameInput.value = deepQ;
        nameInput.dispatchEvent(new Event('input', { bubbles: true }));
        // &draw=1 (the family pages' drawings link with it): the visitor clicked
        // a structure, so put that structure on the canvas rather than leaving
        // them one more click away from it. Only an exact name match is drawn.
        if (new URLSearchParams(location.search).get('draw') === '1') {
          var tries = 0;
          (function drawWhenListed() {
            var btn = [].filter.call(document.querySelectorAll('#mol-results .mol-draw-btn'), function (b) {
              return b.getAttribute('data-poly-name') === deepQ;
            })[0];
            // ...and take them to it: on a phone the canvas is ~3000px down the page.
            // An instant jump, then once more after the scheme and publications
            // have rendered above it: measured, the smooth scroll the draw button
            // starts was undone by that re-layout about one time in two, leaving
            // the visitor at the top. Never once they have started scrolling.
            if (btn) {
              btn.click();
              var card = document.getElementById('mol-editor-card'), moved = false;
              var stop = function () { moved = true; };
              ['wheel', 'touchstart', 'keydown'].forEach(function (t) { window.addEventListener(t, stop, { once: true, passive: true }); });
              var jump = function () { if (!moved && card) card.scrollIntoView({ block: 'start' }); };
              jump();
              [500, 1300, 2600].forEach(function (ms) { setTimeout(jump, ms); });   // a cold chemistry engine can take a second or two
            }
            else if (++tries < 20) setTimeout(drawWhenListed, 100);
          })();
        }
      }

      // ...and the same link back out. The page has always READ ?q= - the
      // Ctrl+K palette builds those URLs - but never wrote one, so a search you
      // ran yourself could not be bookmarked, sent to a colleague, or undone
      // with the Back button. replaceState rather than pushState: a search box
      // fires on every keystroke, and pushing a history entry per character
      // would bury the page you arrived from under fifty of them.
      //
      // window.history, not history: `var history = []` on line 188 is the
      // editor's undo stack, and it shadows the global for this whole IIFE.
      // Unqualified, this called .replaceState on an array, threw "not a
      // function", and the try/catch I had wrapped it in swallowed the error -
      // so the URL simply never changed and nothing said why.
      var urlTimer = null;
      nameInput.addEventListener('input', function () {
        clearTimeout(urlTimer);
        urlTimer = setTimeout(function () {
          var q = nameInput.value.trim();
          var url = location.pathname + (q ? '?q=' + encodeURIComponent(q) : '') + location.hash;
          try { window.history.replaceState(null, '', url); } catch (e) {}
        }, 400);
      });
    }

    // Zero-hit name searches get two ladders of rescue before giving up:
    // the monomer field ("caprolactam" finds Nylon 6 even though no polymer
    // is NAMED caprolactam), then fuzzy did-you-mean suggestions over every
    // name and alias (catches "polysytrene"). No PubChem fallback here on
    // purpose: its name resolver knows no polymer names or abbreviations,
    // and its fuzzy route returns confidently wrong compounds (Titanium for
    // "Teflon"), which is worse than admitting no match.
    function editDistLe2(a, b) {
      if (Math.abs(a.length - b.length) > 2) return 3;
      var prev = [], i, j;
      for (j = 0; j <= b.length; j++) prev[j] = j;
      for (i = 1; i <= a.length; i++) {
        var cur = [i], rowMin = i;
        for (j = 1; j <= b.length; j++) {
          cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
          if (cur[j] < rowMin) rowMin = cur[j];
        }
        if (rowMin > 2) return 3;   // bounded: past 2 nothing here cares
        prev = cur;
      }
      return prev[b.length];
    }
    // Resolve a monomer/polymer name fragment (from inside a copolymer name) to
    // a library homopolymer, by name, alias, or monomer.
    function resolveComponent(frag) {
      var db = window.POLYMER_DB || [];
      var full = canonName(frag);
      var mono = full.replace(/^poly[\s(]*/, '').replace(/[)\s]*$/, '').trim();
      function structural(p) { return p.atoms && p.type !== 'copolymer'; }
      return db.filter(function (p) { return structural(p) && (canonName(p.name) === full || (p.aka || []).some(function (a) { return canonName(a) === full; })); })[0]
        || db.filter(function (p) { return structural(p) && p.monomer && canonName(p.monomer) === mono; })[0]
        || db.filter(function (p) { return structural(p) && (p.aka || []).some(function (a) { return canonName(a) === mono; }); })[0]
        || db.filter(function (p) { return structural(p) && p.monomer && mono.length > 3 && canonName(p.monomer).indexOf(mono) !== -1; })[0]
        || null;
    }

    // Parse a typed copolymer name into components + architecture, e.g.
    // "poly(styrene-co-methyl methacrylate)" or "PS-b-PMMA" or
    // "block copolymer of polystyrene and PMMA". Returns null if it doesn't parse.
    function parseCopolymerQuery(q) {
      var s = canonName(q);
      var wrap = s.match(/^poly\s*\((.+)\)\s*$/);
      var inner = wrap ? wrap[1] : s;
      var infixes = [
        { re: /-\s*block\s*-|-\s*b\s*-/, arch: 'block' },
        { re: /-\s*alt\s*-/, arch: 'alternating' },
        { re: /-\s*grad\s*-/, arch: 'gradient' },
        { re: /-\s*stat\s*-/, arch: 'statistical' },
        { re: /-\s*ran\s*-/, arch: 'random' },
        { re: /-\s*co\s*-/, arch: 'random' },
        { re: /-\s*graft\s*-|-\s*g\s*-/, arch: 'graft' }
      ];
      for (var i = 0; i < infixes.length; i++) {
        if (infixes[i].re.test(inner)) {
          var comps = inner.split(infixes[i].re).map(resolveComponent);
          if (comps.length >= 2 && comps.every(Boolean)) {
            return { parts: comps.map(function (e) { return { name: e.name, entry: e, count: 1 }; }), arch: infixes[i].arch };
          }
          return null;
        }
      }
      var m = s.match(/(block|random|statistical|alternating|gradient|graft)?\s*copolymer\s+of\s+(.+?)\s+and\s+(.+)/);
      if (m) {
        var a = resolveComponent(m[2]), b = resolveComponent(m[3]);
        if (a && b) return { parts: [{ name: a.name, entry: a, count: 1 }, { name: b.name, entry: b, count: 1 }], arch: m[1] || 'copolymer' };
      }
      return null;
    }

    function rescueNameSearch(q, statusEl) {
      var db = window.POLYMER_DB || [];
      // A typed copolymer name ("poly(styrene-co-MMA)") that isn't a library
      // entry: identify its components and report it with the stated architecture.
      var copoly = parseCopolymerQuery(q);
      var ranged = propRangeOn();
      // A copolymer that is not an entry has no Tg or Tm, so a range drops it.
      if (copoly && ranged) { runExploreFilter({ list: [] }); return; }
      if (copoly) { renderCopolymer(copoly.parts, copoly.arch); return; }
      var byMonomer = db.filter(function (p) {
        return p.monomer && p.monomer.toLowerCase().indexOf(q) !== -1;
      });
      if (ranged && byMonomer.length) { runExploreFilter({ list: byMonomer, how: 'made from ' }); renderPublications(byMonomer[0]); return; }
      byMonomer = byMonomer.slice(0, 20);
      if (byMonomer.length) {
        if (statusEl) statusEl.textContent = 'No polymer is named that, but ' + byMonomer.length + (byMonomer.length === 1 ? ' is' : ' are') + ' made from it:';
        renderResults(byMonomer);
        renderPublications(byMonomer[0]);
        return;
      }
      var sugg = [];
      db.forEach(function (p) {
        var cands = [p.name].concat(p.aka || []);
        // "Polycarbonate (bisphenol A)" is a name plus a qualifier, and no typo
        // of "polycarbonate" is within two edits of the whole string - so the
        // sixteen entries written that way could not be corrected at all. Compare
        // the bare head as well. It is what gets offered, and what should be
        // typed: "Polycarbonate" finds the entry on a prefix match.
        var head = p.name.replace(/\s+\([^()]*\)\s*$/, "");
        if (head && head !== p.name) cands.push(head);
        var best = null;
        for (var i = 0; i < cands.length; i++) {
          var d = editDistLe2(q, cands[i].toLowerCase());
          if (d <= 2 && (best == null || d < best.d)) best = { label: cands[i], d: d };
        }
        if (best) sugg.push(best);
      });
      sugg.sort(function (x, y) { return x.d - y.d; });
      // Two entries can share a bare head - Polybutadiene (cis-1,4) and
      // (trans-1,4) both give "Polybutadiene" - which offered the same chip
      // twice. Sorted by distance already, so the first of each label is the
      // closest one.
      var seenLabel = {};
      sugg = sugg.filter(function (x) {
        var k = x.label.toLowerCase();
        if (seenLabel[k]) return false;
        seenLabel[k] = true;
        return true;
      });
      sugg = sugg.slice(0, 5);
      if (statusEl) statusEl.textContent = 'No name matches.' + (sugg.length ? ' Did you mean:' : '');
      var resultsEl = document.getElementById('mol-results');
      if (!sugg.length || !resultsEl) { renderResults([]); return; }
      renderResults([]);
      resultsEl.innerHTML = '<div class="mol-suggest-row">' + sugg.map(function (s) {
        return '<button type="button" class="mol-suggest-chip">' + escapeHtml(s.label) + '</button>';
      }).join('') + '</div>';
      resultsEl.querySelectorAll('.mol-suggest-chip').forEach(function (chip) {
        chip.addEventListener('click', function () {
          var input = document.getElementById('mol-name-search');
          input.value = chip.textContent;
          input.dispatchEvent(new Event('input', { bubbles: true }));
        });
      });
    }

    // ---------- Explore: browse the library by tag ----------
    function buildTagFilter() {
      var container = document.getElementById('mol-tag-filter');
      if (!container) return;
      var tagSet = {};
      (window.POLYMER_DB || []).forEach(function (p) {
        (p.tags || []).forEach(function (t) { tagSet[t] = true; });
      });
      var tags = Object.keys(tagSet).sort();
      // Labelled like the rows above it: the category chips carry only the
      // commonest tags, and this is where the rare ones are.
      container.innerHTML = '<span class="mol-recent-label">Every tag:</span>' + tags.map(function (t) {
        return '<button type="button" class="mol-tag-chip" aria-pressed="false" data-tag="' + escapeHtml(t) + '">' + escapeHtml(facetLabel(t)) + '</button>';
      }).join('');
      container.querySelectorAll('.mol-tag-chip').forEach(function (btn) {
        btn.addEventListener('click', function () {
          // aria-pressed too, as the category chips have: the state was colour only.
          btn.setAttribute('aria-pressed', String(btn.classList.toggle('active')));
          runTagFilter();
        });
      });
    }
    // Tg/Tm strings in the library are uniform single integers ("100 °C",
    // "-10 °C", "~92 °C", "130 °C (dry)"); the first signed integer is the
    // value. Missing data stays null so filters can treat it honestly.
    function parseTemp(s) {
      if (s == null) return null;
      var m = String(s).match(/-?\d+/);
      return m ? parseInt(m[0], 10) : null;
    }
    function propInput(id) {
      var el = document.getElementById(id);
      if (!el || el.value.trim() === '') return null;
      var v = parseFloat(el.value);
      return isNaN(v) ? null : v;
    }
    // Explore is one combined filter: every selected tag must be present, then
    // AND with each property range. An entry missing a property that is being
    // filtered on is excluded but COUNTED, so "35 shown, 12 lack Tg data"
    // never silently pretends the library has been fully screened.
    //
    // Tags used to OR-combine, which was wrong here because the chips are not
    // one facet: they mix chemistry (acrylic), architecture (block), and use
    // (biomedical). Picking "acrylic" and "block" returned 21 acrylics plus 2
    // block copolymers and presented the union as though every hit were both.
    // Narrowing is the only reading that makes sense across different facets.
    //
    // `named` is what the name box found, in its own order: { list, how, scheme }.
    // Without it, text in the name box sends the range through that search first.
    function propRangeOn() {
      return ['mol-tg-min', 'mol-tg-max', 'mol-tm-min', 'mol-tm-max'].some(function (id) { return propInput(id) != null; });
    }
    function runExploreFilter(named) {
      var active = Array.prototype.slice.call(document.querySelectorAll('#mol-tag-filter .mol-tag-chip.active')).map(function (b) { return b.getAttribute('data-tag'); });
      var tgMin = propInput('mol-tg-min'), tgMax = propInput('mol-tg-max');
      var tmMin = propInput('mol-tm-min'), tmMax = propInput('mol-tm-max');
      var tgOn = tgMin != null || tgMax != null;
      var tmOn = tmMin != null || tmMax != null;
      var clearBtn = document.getElementById('mol-prop-clear');
      if (clearBtn) clearBtn.hidden = !(tgOn || tmOn);
      var typed = nameInput ? nameInput.value.trim() : '';
      if (!named && typed && (tgOn || tmOn || !active.length)) { runNameSearch(); return; }
      var statusEl = document.getElementById('mol-status');
      if (!active.length && !tgOn && !tmOn) { if (statusEl) statusEl.textContent = ''; renderResults([]); return; }
      var db = named ? named.list : (window.POLYMER_DB || []);
      var noData = 0;
      var matches = db.filter(function (p) {
        var tags = p.tags || [];
        if (active.length && !active.every(function (t) { return tags.indexOf(t) !== -1; })) return false;
        if (tgOn) {
          var tg = parseTemp(p.tg);
          if (tg == null) { noData++; return false; }
          if (tgMin != null && tg < tgMin) return false;
          if (tgMax != null && tg > tgMax) return false;
        }
        if (tmOn) {
          var tm = parseTemp(p.tm);
          if (tm == null) { noData++; return false; }
          if (tmMin != null && tm < tmMin) return false;
          if (tmMax != null && tm > tmMax) return false;
        }
        return true;
      });
      if (statusEl) {
        // "-130 to -40" style, never a bare dash: a range dash next to a
        // negative sign reads as "–-40".
        var rangeText = function (label, lo, hi) {
          if (lo != null && hi != null) return trueMinus(label + ' ' + lo + ' to ' + hi + ' °C');
          if (lo != null) return trueMinus(label + ' ≥ ' + lo + ' °C');
          return trueMinus(label + ' ≤ ' + hi + ' °C');
        };
        var parts = [];
        if (named) parts.push((matches.length ? named.how || 'matching ' : '') + '"' + typed + '"');
        // " + " rather than ", ": a comma list reads as "any of these", which is
        // exactly the wrong impression now that the tags narrow.
        if (active.length) parts.push('tagged ' + active.join(' + '));
        if (tgOn) parts.push(rangeText('Tg', tgMin, tgMax));
        if (tmOn) parts.push(rangeText('Tm', tmMin, tmMax));
        var head;
        if (matches.length) {
          head = matches.length + ' polymer' + (matches.length === 1 ? '' : 's') + ' ' + parts.join(', ');
        } else {
          head = 'No polymers match ' + parts.join(', ');
          // Empty is a normal outcome now that tags narrow, so say why rather
          // than leaving it looking like the library is missing something.
          if (active.length > 1) head += ' — every selected tag has to apply';
        }
        statusEl.textContent = head +
          (noData ? ' (' + noData + ' more lack the filtered data)' : '') + (matches.length ? ':' : '');
      }
      renderResults(matches, named && matches.indexOf(named.scheme) !== -1 ? named.scheme : null);
    }
    var runTagFilter = runExploreFilter;   // tag chips and property inputs share one filter
    (function wirePropFilter() {
      ['mol-tg-min', 'mol-tg-max', 'mol-tm-min', 'mol-tm-max'].forEach(function (id) {
        var el = document.getElementById(id);
        if (el) el.addEventListener('input', function () { runExploreFilter(); });
      });
      var clearBtn = document.getElementById('mol-prop-clear');
      if (clearBtn) clearBtn.addEventListener('click', function () {
        ['mol-tg-min', 'mol-tg-max', 'mol-tm-min', 'mol-tm-max'].forEach(function (id) {
          var el = document.getElementById(id);
          if (el) el.value = '';
        });
        runExploreFilter();
      });
    })();
    buildTagFilter();

    // ---------- Explore: upload an image, OCR any printed text in it
    // (fully in-browser via Tesseract.js, no server/API key), and check the
    // extracted text against every polymer name, synonym, and CAS number in
    // the library. This reads labels, textbook pages, and datasheets - it
    // does not recognize hand-drawn skeletal structures from a photo, which
    // needs a trained structure-recognition model no static page can run.
    var imageUploadInput = document.getElementById('mol-image-upload');
    if (imageUploadInput) {
      imageUploadInput.addEventListener('change', function () {
        var file = imageUploadInput.files && imageUploadInput.files[0];
        if (file) runImageOCR(file);
      });
    }
    // Tesseract (the in-browser OCR engine) is fetched lazily from a public CDN
    // only when the photo-read feature is actually used, so it never sits in the
    // page's blocking load path. A network that blackholes the CDN (as some
    // secure/government networks do) can no longer stall the rest of the search.
    var tesseractPromise = null;
    function ensureTesseract() {
      if (typeof Tesseract !== 'undefined') return Promise.resolve(true);
      if (tesseractPromise) return tesseractPromise;
      tesseractPromise = new Promise(function (resolve) {
        var done = false;
        var finish = function (ok) { if (!done) { done = true; resolve(ok); } };
        var s = document.createElement('script');
        s.src = 'https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js';
        s.onload = function () { finish(typeof Tesseract !== 'undefined'); };
        s.onerror = function () { finish(false); };
        setTimeout(function () { finish(false); }, 12000);   // give up cleanly if the CDN is blocked/hung
        document.head.appendChild(s);
      });
      return tesseractPromise;
    }
    function runImageOCR(file) {
      var ocrStatusEl = document.getElementById('mol-ocr-status');
      var ocrTextEl = document.getElementById('mol-ocr-text');
      var statusEl = document.getElementById('mol-status');
      if (ocrTextEl) { ocrTextEl.hidden = true; ocrTextEl.textContent = ''; }
      // Route through the decoders first so PDFs and HEICs get rasterised to a
      // canvas Tesseract can eat, and unsupported/oversized files are rejected
      // BEFORE the ~15 MB Tesseract download starts.
      var decoders = window.OcrDecoders;
      var prep = decoders ? decoders.prepareForOcr(file) : Promise.resolve({ kind: 'jpeg', canvas: null });
      if (ocrStatusEl) ocrStatusEl.textContent = 'Checking file…';
      prep.then(function (res) {
        if (res.error) { if (ocrStatusEl) ocrStatusEl.textContent = res.message; return; }
        if (ocrStatusEl) ocrStatusEl.textContent = 'Loading the text reader…';
        return ensureTesseract().then(function (loaded) {
          if (!loaded || typeof Tesseract === 'undefined') {
            if (ocrStatusEl) ocrStatusEl.textContent = 'The in-browser text reader could not load. It is fetched from a public CDN (cdn.jsdelivr.net) that some secure networks block. Type the polymer name in the search box instead.';
            return;
          }
          if (ocrStatusEl) ocrStatusEl.textContent = 'Reading ' + (res.kind === 'pdf' ? 'PDF' : res.kind === 'heic' ? 'HEIC image' : 'image') + '…';
          var input = res.canvas || file;
          return Tesseract.recognize(input, 'eng').then(function (result) {
        var text = ((result && result.data && result.data.text) || '').trim();
        if (!text) {
          if (ocrStatusEl) ocrStatusEl.textContent = 'No readable text found in that image.';
          return;
        }
        if (ocrTextEl) { ocrTextEl.hidden = false; ocrTextEl.textContent = text; }
        var db = window.POLYMER_DB || [];
        var lower = text.toLowerCase();
        var matches = db.filter(function (p) {
          if (lower.indexOf(p.name.toLowerCase()) !== -1) return true;
          if (p.cas && lower.indexOf(p.cas.toLowerCase()) !== -1) return true;
          return (p.aka || []).some(function (a) { return lower.indexOf(a.toLowerCase()) !== -1; });
        });
        if (ocrStatusEl) {
          ocrStatusEl.textContent = matches.length
            ? ('Found ' + matches.length + ' known polymer name' + (matches.length === 1 ? '' : 's') + ' in the image.')
            : 'Read the image, but none of the text matched a polymer in this library.';
        }
        if (matches.length) {
          if (statusEl) statusEl.textContent = matches.length + ' match' + (matches.length === 1 ? '' : 'es') + ' from the image:';
          renderResults(matches);
          scrollResultsIntoView();
        }
        }).catch(function () {
          if (ocrStatusEl) ocrStatusEl.textContent = 'Could not read that image.';
        });
        });
      }).catch(function (err) {
        // PDF/HEIC decoder failures land here. errorMessage maps our internal
        // tags ("pdf-load-failed", "heic-unsupported") to user-facing prose.
        if (ocrStatusEl) ocrStatusEl.textContent = decoders ? decoders.errorMessage(err) : 'Could not read that file.';
      });
    }

    // ---------- Worked examples ----------
    // Positions are built with zigzagPos so every bond lands on the same
    // 30-degree grid the live editor snaps to, giving a proper skeletal-formula
    // zigzag instead of arbitrary hand-picked coordinates.
    function zigzagPos(anchor, angleDeg) {
      var rad = angleDeg * Math.PI / 180;
      return { x: anchor.x + BOND_LEN * Math.cos(rad), y: anchor.y + BOND_LEN * Math.sin(rad) };
    }
    // Whatever loadExample does after drawing - history, redraw, fit - the
    // fragment branches need too, so they call this instead of duplicating it.
    function finishExample() {
      resetView();
      fitViewToDrawing();
      draw();
      var statusEl = document.getElementById('mol-status');
      if (statusEl) statusEl.textContent =
        'Fragment loaded. Click "Contains fragment" to find every polymer whose repeat unit has it.';
      renderResults([]);
    }

    function loadExample(key) {
      snapshot();
      atoms = []; bonds = []; brackets = []; selectedAtom = null; selectedGroup = []; nextAtomId = 1; nextBondId = 1;
      var cx = canvas.width / 2, cy = canvas.height / 2;
      // Each example draws a stub atom just outside the bracket on both ends,
      // standing in for the neighboring repeat units, so the two bonds that
      // cross the bracket edge are real (matching what the extractor needs).
      // Fragment examples: no stubs, no bracket. These pair with "Contains
      // fragment", where a whole repeat unit is the wrong question to ask.
      if (key === 'frag-ester') {
        var e0 = addAtom('C', cx - 90, cy + 20);
        var e1 = addAtom('C', cx - 30, cy - 10);          // the carbonyl carbon
        var eO = addAtom('O', cx - 30, cy - 75);          // =O, straight up
        var eE = addAtom('O', cx + 30, cy + 20);          // the ester oxygen
        var e2 = addAtom('C', cx + 90, cy - 10);
        addBond(e0.id, e1.id, 1);
        addBond(e1.id, eO.id, 2);
        addBond(e1.id, eE.id, 1);
        addBond(eE.id, e2.id, 1);
        return finishExample();
      }
      if (key === 'frag-amide') {
        var a0 = addAtom('C', cx - 90, cy + 20);
        var a1 = addAtom('C', cx - 30, cy - 10);
        var aO = addAtom('O', cx - 30, cy - 75);
        var aN = addAtom('N', cx + 30, cy + 20);
        var a2 = addAtom('C', cx + 90, cy - 10);
        addBond(a0.id, a1.id, 1);
        addBond(a1.id, aO.id, 2);
        addBond(a1.id, aN.id, 1);
        addBond(aN.id, a2.id, 1);
        return finishExample();
      }
      if (key === 'frag-benzene') {
        // A plain Kekule hexagon. Either alternation finds the same rings,
        // because the matcher is free to rotate the mapping round the ring.
        var ring = [], k;
        for (k = 0; k < 6; k++) {
          var ang = (Math.PI / 180) * (60 * k - 90);
          ring.push(addAtom('C', cx + Math.cos(ang) * BOND_LEN, cy + Math.sin(ang) * BOND_LEN));
        }
        for (k = 0; k < 6; k++) addBond(ring[k].id, ring[(k + 1) % 6].id, k % 2 === 0 ? 2 : 1);
        return finishExample();
      }
      if (key === 'mono-sb') {
        // Two monomers side by side, no bracket: the monomer route, which
        // names what they make together (SBR and the SBS/SB block copolymers).
        var rc = { x: cx - 130, y: cy + 35 }, sr = [], m;
        for (m = 0; m < 6; m++) {
          var ra = (Math.PI / 180) * (60 * m - 90);
          sr.push(addAtom('C', rc.x + Math.cos(ra) * BOND_LEN, rc.y + Math.sin(ra) * BOND_LEN));
        }
        for (m = 0; m < 6; m++) addBond(sr[m].id, sr[(m + 1) % 6].id, m % 2 === 0 ? 2 : 1, rc);
        var v1p = { x: sr[0].x, y: sr[0].y - BOND_LEN }, v1 = addAtom('C', v1p.x, v1p.y);
        var v2p = zigzagPos(v1p, -30), v2 = addAtom('C', v2p.x, v2p.y);
        addBond(sr[0].id, v1.id, 1);
        addBond(v1.id, v2.id, 2);
        var bp = { x: cx + 40, y: cy + 10 }, prevB = addAtom('C', bp.x, bp.y);
        [-30, 30, -30].forEach(function (ang, i) {
          bp = zigzagPos(bp, ang);
          var nb = addAtom('C', bp.x, bp.y);
          addBond(prevB.id, nb.id, i === 1 ? 1 : 2);
          prevB = nb;
        });
        resetView();
        fitViewToDrawing();
        draw();
        var monoStatus = document.getElementById('mol-status');
        if (monoStatus) monoStatus.textContent = 'Monomers loaded: styrene and 1,3-butadiene. Click "Search this structure" to see what they make together.';
        renderResults([]);
        return;
      }
      if (key === 'pe') {
        var p0 = { x: cx - 130, y: cy + 10 };
        var stubA = addAtom('C', p0.x, p0.y);
        var p1 = zigzagPos(p0, -30); var c1 = addAtom('C', p1.x, p1.y);
        var p2 = zigzagPos(p1, 30); var c2 = addAtom('C', p2.x, p2.y);
        var p3 = zigzagPos(p2, -30); var stubB = addAtom('C', p3.x, p3.y);
        addBond(stubA.id, c1.id, 1);
        addBond(c1.id, c2.id, 1);
        addBond(c2.id, stubB.id, 1);
        brackets = [{ x1: c1.x - 20, y1: Math.min(c1.y, c2.y) - 20, x2: c2.x + 20, y2: Math.max(c1.y, c2.y) + 20 }];
      } else if (key === 'ps') {
        // b1 and b2 sit on the usual 30 degree zigzag; the stubs then step OUT
        // horizontally (180 and 0 degrees) so they are guaranteed to sit far
        // enough clear of the pendant phenyl for the bracket to enclose the
        // whole ring without swallowing a stub. A pure zigzag would put stubD
        // only ~36 px past b2 - narrower than the ring is wide - and the
        // extractor would then see either 4 open ends (clipped ring) or 0
        // (engulfed stub).
        var q1 = { x: cx - 40, y: cy + 25 };  var b1 = addAtom('C', q1.x, q1.y);
        var q0 = { x: q1.x - BOND_LEN, y: q1.y }; var stubC = addAtom('C', q0.x, q0.y);
        var q2 = zigzagPos(q1, 30); var b2 = addAtom('C', q2.x, q2.y);
        var q3 = { x: q2.x + BOND_LEN, y: q2.y }; var stubD = addAtom('C', q3.x, q3.y);
        addBond(stubC.id, b1.id, 1);
        addBond(b1.id, b2.id, 1);
        addBond(b2.id, stubD.id, 1);
        // Phenyl hangs straight down from b2; the wider backbone stubs above
        // give it room to fit inside the bracket.
        var psAngle = Math.PI / 2;
        var ringPositions = ringVertexPositions(b2, psAngle, 6);
        var ringR = ringRadius(6);
        var ringIpso = { x: b2.x + BOND_LEN * Math.cos(psAngle), y: b2.y + BOND_LEN * Math.sin(psAngle) };
        var psRingCenter = { x: ringIpso.x + ringR * Math.cos(psAngle), y: ringIpso.y + ringR * Math.sin(psAngle) };
        var ids = ringPositions.map(function (p) { return addAtom('C', p.x, p.y).id; });
        addBond(b2.id, ids[0], 1);
        for (var j = 0; j < 6; j++) addBond(ids[j], ids[(j + 1) % 6], j % 2 === 0 ? 2 : 1, psRingCenter);
        var ringXs = ringPositions.map(function (p) { return p.x; });
        var ringYs = ringPositions.map(function (p) { return p.y; });
        // Bracket has to enclose both backbone carbons AND every phenyl atom
        // without touching stubC or stubD. With phenyl at 120 degrees the ring
        // extends further left than b1 and further right than b2 by different
        // amounts, so anchor to the actual atom positions rather than to b1/b2
        // alone - the earlier "b1.x - 20, b2.x + 20" clipped the ring on the
        // right and the extractor saw four open ends instead of two. The 8 px
        // margin sits inside the stub margins (stubs are BOND_LEN * cos(30)
        // = 36 px past b1/b2, so an 8 px ring margin leaves 28 px of clear
        // canvas between the bracket and the stub, plus the stub's own R).
        brackets = [{
          x1: Math.min(b1.x, Math.min.apply(null, ringXs)) - 8,
          x2: Math.max(b2.x, Math.max.apply(null, ringXs)) + 8,
          y1: Math.min(b1.y, b2.y, Math.min.apply(null, ringYs)) - 15,
          y2: Math.max(b1.y, b2.y, Math.max.apply(null, ringYs)) + 15
        }];
      } else if (key === 'nylon6') {
        // Nylon 6 is -[NH-(CH2)5-CO]-: seven chain atoms after the stub
        // (the N, five CH2, and the carbonyl carbon).
        var s0 = { x: cx - 210, y: cy + 10 };
        var stubE = addAtom('C', s0.x, s0.y);
        var angles = [-30, 30, -30, 30, -30, 30, -30];
        var prevPos = s0, prevAtom = stubE, chain = [];
        for (var k = 0; k < angles.length; k++) {
          var nextPos = zigzagPos(prevPos, angles[k]);
          var el = k === 0 ? 'N' : 'C';
          var nextAtom = addAtom(el, nextPos.x, nextPos.y);
          addBond(prevAtom.id, nextAtom.id, 1);
          chain.push(nextAtom);
          prevPos = nextPos; prevAtom = nextAtom;
        }
        var n1 = chain[0];
        var carbonyl = chain[chain.length - 1];
        // Continue the zigzag into the stub by alternating off the last chain
        // angle. Reusing a fixed -30 leaves the stub collinear with the final
        // chain bond for odd chain lengths, which erases the carbonyl's
        // trigonal gap and sends its oxygen off along the backbone.
        var stubFPos = zigzagPos(prevPos, -angles[angles.length - 1]);
        var stubF = addAtom('C', stubFPos.x, stubFPos.y);
        addBond(carbonyl.id, stubF.id, 1);
        // Compute the carbonyl oxygen's position only after both of its
        // backbone bonds exist, so it lands in the open trigonal gap between
        // them (the same rule the editor uses for a one-click substituent)
        // instead of a hardcoded side that can end up crossing the backbone.
        var oAngle = defaultExtendAngle(carbonyl);
        var oSnapped = Math.round(oAngle / SNAP_STEP) * SNAP_STEP;
        var oPos = { x: carbonyl.x + BOND_LEN * Math.cos(oSnapped), y: carbonyl.y + BOND_LEN * Math.sin(oSnapped) };
        var oAtom = addAtom('O', oPos.x, oPos.y);
        addBond(carbonyl.id, oAtom.id, 2);
        var chainYs = chain.map(function (a) { return a.y; }).concat([oAtom.y]);
        brackets = [{ x1: n1.x - 20, y1: Math.min.apply(null, chainYs) - 15, x2: carbonyl.x + 20, y2: Math.max.apply(null, chainYs) + 15 }];
      }
      // The example is laid out at fixed coordinates around the canvas centre,
      // so a zoom or pan left from the previous drawing crops it - the same
      // reason the SMILES import resets the view before placing its atoms.
      resetView();
      fitViewToDrawing();
      draw();
      var statusEl = document.getElementById('mol-status');
      if (statusEl) statusEl.textContent = 'Example loaded. Click "Search this structure" to see it matched.';
      renderResults([]);
    }
    document.querySelectorAll('.mol-example-btn').forEach(function (btn) {
      btn.addEventListener('click', function () { prefetchRDKit(); loadExample(btn.getAttribute('data-example')); });
    });

    new MutationObserver(draw).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

    var firstElBtn = document.querySelector('.mol-el-btn[data-el="C"]');
    if (firstElBtn) firstElBtn.classList.add('active');
    syncPressed('.mol-el-btn');
    // ---------- folding the drawing editor away ----------
    //
    // It is the tallest thing on the page - 1156 pixels on a desktop - and it
    // sits between the search box and the answer. Someone who came to type a
    // name scrolls past all of it. On a phone the canvas is 275 pixels wide,
    // too small to draw a repeat unit in, so there it is pure cost and starts
    // folded. On a desktop it stays open: drawing is what this page is for.
    (function () {
      var card = document.getElementById('mol-editor-card');
      var btn = document.getElementById('mol-editor-fold');
      if (!card || !btn) return;
      var KEY = 'pt-editor-folded';
      function apply(folded, remember) {
        card.classList.toggle('is-folded', folded);
        btn.textContent = folded ? 'Draw a structure' : 'Hide the canvas';
        btn.setAttribute('aria-expanded', folded ? 'false' : 'true');
        if (remember) { try { localStorage.setItem(KEY, folded ? '1' : '0'); } catch (e) {} }
      }
      var stored = null;
      try { stored = localStorage.getItem(KEY); } catch (e) {}
      // A remembered choice wins; otherwise fold only where the canvas is too
      // small to be worth its height.
      apply(stored != null ? stored === '1' : window.innerWidth < 768, false);
      btn.addEventListener('click', function () {
        var nowFolded = !card.classList.contains('is-folded');
        apply(nowFolded, true);
        // Unfolding mid-page should bring the canvas into view rather than
        // leaving the reader looking at whatever was below it.
        if (!nowFolded) card.scrollIntoView({ behavior: (matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'), block: 'start' });
      });
    })();

    var firstModeBtn = document.querySelector('.mol-mode-btn[data-mode="draw"]');
    if (firstModeBtn) firstModeBtn.classList.add('active');
    syncPressed('.mol-mode-btn');

    // Structure fingerprints come from the build-time search index (a lookup)
    // instead of hashing every entry on load. fingerprintOf falls back to
    // computing with the exact functions the editor uses, so a missing, stale,
    // or mismatched index only costs speed, never correctness. The index is
    // adopted only if its name list matches the loaded library exactly, which
    // rejects any stale cached copy whose entry set or order has drifted.
    var SEARCH_INDEX = null;
    (function loadSearchIndex() {
      var db = window.POLYMER_DB || [];
      if (typeof fetch !== "function") return;
      fetch("search-index.json")
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (idx) {
          if (!idx || !idx.fingerprints || !Array.isArray(idx.names)) return;
          if (idx.names.length !== db.length) return;
          for (var i = 0; i < db.length; i++) {
            if (idx.names[i] !== db[i].name) return;
          }
          SEARCH_INDEX = idx;
        })
        .catch(function () { /* offline or blocked: compute on demand */ });
    })();

    function fingerprintOf(p) {
      if (p._hash === undefined) {
        // Named copolymer entries carry no drawable repeat unit, so they get
        // null hashes: they never match a single-unit structure search (only
        // name search and the copolymer component matcher use them). A
        // bottlebrush is the exception - it does have one drawable unit, with the
        // side chain nested inside it - so what disqualifies an entry is having
        // no structure, not being a copolymer.
        if (!p.atoms || !p.atoms.length) {
          p._hash = null; p._chash = null; p._bhash = null; p._profile = {};
          return p;
        }
        var fp = SEARCH_INDEX && SEARCH_INDEX.fingerprints[p.name];
        if (fp) { p._hash = fp.hash; p._profile = fp.profile; }
        else { p._hash = wlHash(p.atoms, p.bonds); p._profile = elementProfile(p.atoms); }
        // Framing-invariant key: hash of the closed (cyclic-quotient) graph.
        // An index built before this field existed simply lacks it, so compute
        // on demand rather than trusting fp.chash to be present.
        p._chash = (fp && fp.chash != null) ? fp.chash : closedHash(p.atoms, p.bonds);
        // Stereo-blind key, same reasoning: an older index simply lacks it.
        p._bhash = (fp && fp.bhash != null) ? fp.bhash : blindHash(p.atoms, p.bonds);
      }
      return p;
    }

    draw();
  });
})();

// ---------- Photo -> structure (AI recognition) ----------
// Sends a photographed or screenshotted structure to /api/recognize (a
// Cloudflare Pages Function backed by a vision model) and loads the returned
// SMILES through the existing Load SMILES flow, so the user always sees the
// drawn structure and confirms it before searching. The button only appears
// when /api/health reports the endpoint is deployed and configured, so on a
// static-only host (or local dev) the feature simply isn't offered.
(function () {
  "use strict";

  function init() {
    var btn = document.getElementById("mol-photo-btn");
    var input = document.getElementById("mol-photo-input");
    var status = document.getElementById("mol-photo-status");
    if (!btn || !input || !status) return;

    function note(msg) {
      status.textContent = msg;
      status.hidden = !msg;
    }

    fetch("api/health")
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (h) { if (h && h.ok && h.keyConfigured) btn.hidden = false; })
      .catch(function () { /* static host: leave the button hidden */ });

    btn.addEventListener("click", function () { input.click(); });

    input.addEventListener("change", function () {
      var file = input.files && input.files[0];
      input.value = "";
      if (!file) return;
      var url = URL.createObjectURL(file);
      var img = new Image();
      img.onload = function () {
        URL.revokeObjectURL(url);
        // Downscale to a 1400px long edge on a white background: photos are
        // where the payload and token cost live, and line art survives this
        // easily. JPEG because photographs dominate this path.
        var scale = Math.min(1, 1400 / Math.max(img.width, img.height));
        var c = document.createElement("canvas");
        c.width = Math.max(1, Math.round(img.width * scale));
        c.height = Math.max(1, Math.round(img.height * scale));
        var cx = c.getContext("2d");
        cx.fillStyle = "#ffffff";
        cx.fillRect(0, 0, c.width, c.height);
        cx.drawImage(img, 0, 0, c.width, c.height);
        recognize(c.toDataURL("image/jpeg", 0.9).split(",")[1]);
      };
      img.onerror = function () {
        URL.revokeObjectURL(url);
        note("That file could not be read as an image.");
      };
      img.src = url;
    });

    function recognize(b64) {
      btn.disabled = true;
      note("Reading the structure from your image… this takes a few seconds.");
      fetch("api/recognize", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ media_type: "image/jpeg", data: b64 }),
      })
        .then(function (r) { return r.json(); })
        .then(function (res) {
          btn.disabled = false;
          if (!res || !res.ok) {
            note((res && res.error) || "Recognition failed. Try again.");
            return;
          }
          if (!res.smiles && !res.repeat_unit) {
            note("No structure could be read. " + (res.reason || "Try a sharper, closer photo."));
            return;
          }
          // An end-capped oligomer - brackets plus real end groups, like an
          // amine-terminated polyether - is not a repeat unit and is not a
          // plain molecule. The canvas can only search a repeat unit, so load
          // the backbone and say plainly that the ends were set aside, rather
          // than loading a structure that silently drops them.
          var telechelic = res.kind === "telechelic" && res.repeat_unit;
          var toLoad = telechelic ? res.repeat_unit : res.smiles;
          var smilesInput = document.getElementById("mol-smiles-input");
          var loadBtn = document.getElementById("mol-smiles-load");
          if (smilesInput && loadBtn && toLoad) {
            smilesInput.value = toLoad;
            loadBtn.click();
          }
          if (telechelic) {
            note("Read with " + (res.confidence || "unknown") + " confidence as an end-capped oligomer" +
              (res.repeat_count ? " (" + res.repeat_count + ")" : "") + ", not a plain repeat unit. " +
              "The canvas holds the repeating backbone, which is what a structure search can match; " +
              "the end groups" + (res.end_groups ? " (" + res.end_groups + ")" : "") +
              " are real chemistry and are NOT part of the search." +
              (res.smiles ? " Whole molecule as read: " + res.smiles : "") +
              " Check the drawing against your original first.");
            return;
          }
          note("Read with " + (res.confidence || "unknown") + " confidence: " +
            (res.reason || "") + " Check the drawing carefully before searching.");
        })
        .catch(function () {
          btn.disabled = false;
          note("Recognition is unreachable right now. Try again in a minute.");
        });
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
