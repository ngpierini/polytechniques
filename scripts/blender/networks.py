# Polymer networks, rendered headless in Blender.
#
#   blender -b -P scripts/blender/networks.py -- --model swell --out <path>   (network-dry-vs-swollen)
#   blender -b -P scripts/blender/networks.py -- --model mesh --dof 0.015 --out <path>   (hydrogel-mesh)
#   (finals: --samples 160; drafts: --samples 48)
#
# Coarse-grained, so schematic in the chemistry but faithful in the physics:
#   * Topology: tetrafunctional (f = 4) junctions on a diamond lattice, the
#     standard ideal model network (Duering, Kremer & Grest, J. Chem. Phys. 101,
#     8169, 1994; Everaers & Kremer, Phys. Rev. E 53, R37, 1996), with every
#     junction displaced at random so it reads as amorphous, not crystalline.
#     Junctions on a jittered lattice make strand end-to-end distances narrower
#     than Gaussian (relative sd ~0.3 against 0.82); the mean is the target.
#   * Strands: Gaussian bead chains of fixed bond length b (Rubinstein & Colby,
#     Polymer Physics, 2003, ch. 2), NOT freely jointed: hairpin floors and the
#     tube exclusion stiffen them locally, so a bead is a sub-Kuhn unit. The
#     characteristic ratio C_N = <R^2> / (N b^2) of N-bond strands is measured
#     (swell: C(5) ~1.6, C(16) ~1.75) and the junction spacing is set to the
#     strands' natural size, d^2 (1 + 6 jitter^2) = C_N N b^2, i.e. N_K b_K^2 with
#     Kuhn length b_K = C_N b and N_K = N / C_N Kuhn segments per strand.
#   * Swelling is affine and isotropic: every junction moves by
#     lambda = Q^(1/3), where Q = V_swollen / V_dry is the volumetric swelling
#     ratio (Flory & Rehner, J. Chem. Phys. 11, 521, 1943; Flory, Principles of
#     Polymer Chemistry, 1953, ch. XIII). Contour length is conserved: each
#     strand keeps its N bonds of length b and only straightens.
#   * Excluded volume: no two beads overlap and no two non-adjacent bonds come
#     closer than 2 tube radii + 0.12 b (segment-segment, position-based
#     relaxation), so no tube passes through another. Tubes are drawn through
#     control points at bond thirds, so the drawn spline stays within ~0.05 b of
#     the bead polyline. Strands leave a junction >= 74 deg apart, and the
#     junction ball covers the crotch where its four tubes meet.
#   * Real-network defects (Flory 1953; Rubinstein & Colby 2003, ch. 7), drawn in
#     violet. swell: one primary loop (a strand whose two ends joined the same
#     junction) near the excerpt centre, and two dangling ends (strands attached
#     at one end only) on junctions near +/-0.35 R, each at least two strands
#     from the loop and three from each other, all toward the viewer. To keep
#     f = 4 at every junction, the arms freed by the loop (on D, E) and by the
#     dangling ends (on A', B') pair up into two longer strands, each of
#     n = |J_p - J_q|^2 / (C_N b^2) bonds so it too sits at its natural size
#     (real networks are polydisperse in strand length). A dangling end is a
#     free coil: of 200 draws of typical size, the one pointing away from the
#     loop and staying inside 0.75 R is kept. mesh: see below.
#   * Excerpt fade: alpha 1 out to 0.70 R (dry) / 0.75 R (swollen, hydrogel), then
#     a smoothstep to 0 at R, so the core strands are fully opaque on both cards.
#     Where alpha < 1 back faces are dropped (no double-wall ghost stripes) and
#     shadow rays see alpha^4 (faint edges cast next to no shadow).
#   * Colours: strands #8892a2, violet #a776d6, junctions accent_dark, lighter
#     than PALETTE's slate/violet so the opaque strands hold >= 3:1 on both the
#     #ffffff and the #1f1e24 card (rendered relative luminance ~0.2).
#
#   swell  Q = 8, lambda = Q^(1/3) = 2.00. N = 16 bonds per strand, junction
#          spacing d = 5.0 b dry and 10.0 b swollen. Junctions move affinely; each
#          strand keeps its own wiggle about its end-to-end line and relaxes back
#          to N bonds of b (phantom-network picture). Tube and junction sizes are
#          the same in both panels (molecules do not swell; the space between
#          them does). SCHEMATIC DENSITY: the dry panel is drawn at polymer volume
#          fraction ~0.07, not the true ~1 of a dry rubber, so its strands stay
#          visible; the dry : swollen density ratio is exactly Q. A few faint
#          pale-slate solvent spheres (alpha 0.35) sit in the swollen panel.
#          Seeds a.seed .. a.seed+15 are built; the one kept is the seed whose
#          three violet features are each the most visible in the dry panel
#          (fraction of tube not behind slate and inside 0.8 R), among those
#          with no tube overlap whose features stay >= 1.5 d apart when swollen.
#   mesh   A tetra-PEG-type (f = 4) hydrogel close up (Sakai et al., Macromolecules
#          41, 5379, 2008). Kuhn length b = 1.1 nm, Kuhn monomer 137 g/mol (PEO,
#          Rubinstein & Colby Table 2.1). N = 80 Kuhn segments per strand
#          (11 kg/mol, i.e. tetra-PEG 20k: two 5 kg/mol arms per strand), contour
#          88 nm. Each strand is drawn as n = N CM sub-Kuhn beads of bm = b / CM,
#          CM the bead chain's measured characteristic ratio, so its Kuhn length
#          CM bm is PEO's 1.1 nm and it holds exactly N Kuhn segments. Swelling is counted from the as-prepared, relaxed state
#          (Peppas & Merrill, J. Polym. Sci. Polym. Phys. 14, 441, 1976; Canal &
#          Peppas, J. Biomed. Mater. Res. 23, 1183, 1989), where the strands are
#          unperturbed: r0 = b sqrt(N) = 9.8 nm. Q_rel = 2 (tetra-PEG is made near
#          c* and swells modestly), lambda = 1.26, junction spacing
#          xi = lambda r0 = 12.4 nm. Mass balance (two strands per junction,
#          1.54 xi^3 per diamond-lattice junction) gives phi = 0.011 swollen, so
#          Q against dry polymer = 1 / phi = 91, and 0.022 (~25 g/L) as
#          prepared; the free good-solvent coil b N^0.6 = 15 nm is a little
#          larger than xi. Strands are built directly in the swollen state as
#          Gaussian bridges between the junctions with only the hairpin floors
#          (DRY) and tube exclusion, so C(k) rises to CM and then, from the affine
#          stretch, toward lambda^2 CM at k = n (no good-solvent floors: enforced
#          on every subchain they made the chain ~2.5x too stiff). The bridges
#          start with Kuhn statistics (step variance CM bm^2), so C(k) has no
#          dip between the local and the long-range scale. Tubes are 0.24 nm in
#          radius, a PEO chain's own sqrt(v0 / (pi b)); junction balls 1.2 nm.
#          Defect: one unreacted A-B arm pair, i.e. two dangling n/2-bead arms,
#          each regrown as a free coil (tetra-PEG couples to ~90-95 %), on junctions
#          >= 1.5 xi from the probe ring's centre. No primary loop: A4 + B4
#          coupling cannot form one (an A arm couples only to a B arm), so the
#          mesh shows none (the loop is in swell).
#          The view is ~20 deg off <111>, so deeper strands partly fill the
#          channel and the visible opening is about xi, not the open <111>
#          see-through. The probe is a globular protein the size of serum albumin
#          (hydrodynamic radius ~3.5 nm), at the clearest point of a six-junction
#          mesh ring near the front, and the excerpt is centred on the camera ray
#          through it. It is primary blue, not the accent green the brief
#          named, so it separates from the green junctions. Units are nm.
#
# Site WebP: the semi-transparent fade makes common.render's WebP ~300 KB, so
# re-encode the PNG with scripts/blender/networks_webp.py (<= 200 KB).

import sys, os, math, random, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as pt
import bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.kdtree import KDTree

a = pt.args(lambda ap: (ap.add_argument("--model", default="swell"), ap.add_argument("--dof", type=float, default=0.0)))
rng = np.random.default_rng(a.seed)

# ---- network geometry ----------------------------------------------------------

def diamond(d, radius):
    """Diamond-lattice sites within radius, nearest-neighbour spacing d, and their bonds."""
    c = 4 * d / math.sqrt(3)
    basis = np.array([[0, 0, 0], [0, .5, .5], [.5, 0, .5], [.5, .5, 0]])
    basis = np.vstack([basis, basis + .25])
    n = int(radius / c) + 2
    g = np.array([[i, j, k] for i in range(-n, n + 1) for j in range(-n, n + 1) for k in range(-n, n + 1)])
    P = ((g[:, None, :] + basis[None]) .reshape(-1, 3) - .125) * c
    P = P[np.linalg.norm(P, axis=1) <= radius]
    D = np.linalg.norm(P[:, None] - P[None], axis=2)
    E = np.argwhere(np.triu(np.abs(D - d) < 1e-6 * d + 1e-9))
    return P, E

def bridge(p, q, N, b):
    """Gaussian random walk of N steps from p to q (Brownian bridge), interior points."""
    s = rng.normal(0, b / math.sqrt(3), (N, 3))
    w = np.cumsum(s, axis=0)
    t = np.arange(1, N + 1)[:, None] / N
    w = w - t * w[-1]
    return (p + t * (q - p) + w)[:-1]

def walk(p, N, b):
    return p + np.cumsum(rng.normal(0, b / math.sqrt(3), (N, 3)), axis=0)

DRY = {2: 1.5, 3: 1.8, 4: 2.0}                                  # Gaussian melt strand
SWELL = {2: 1.65, 3: 2.0, 4: 2.3}                              # swollen, local stiffness only

GAP = 0.12   # tube-tube clearance in b: covers the drawn spline's <= 0.06 b corner cut on each tube

def seg_closest(p1, q1, p2, q2):
    """Closest points of segment pairs: (s, t) along each and the separation vector."""
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2
    a, e = (d1 * d1).sum(1), (d2 * d2).sum(1)
    f, c, bb = (d2 * r).sum(1), (d1 * r).sum(1), (d1 * d2).sum(1)
    den = a * e - bb * bb
    s = np.clip(np.where(den > 1e-12, (bb * f - c * e) / np.maximum(den, 1e-12), 0), 0, 1)
    t = np.clip((bb * s + f) / e, 0, 1); s = np.clip((bb * t - c) / a, 0, 1)
    return s, t, p1 + d1 * s[:, None] - (p2 + d2 * t[:, None])

def seg_overlaps(X, chains, tube_r):
    """Separations of every pair of non-adjacent bonds closer than 2 tube_r + one bond, as
    (bond pairs, centreline distance) - the tube-tube interpenetration audit."""
    bonds = np.array([(c[i], c[i + 1]) for c in chains for i in range(len(c) - 1)])
    M = (X[bonds[:, 0]] + X[bonds[:, 1]]) / 2
    cut = 2 * tube_r + 1.4 * np.linalg.norm(X[bonds[:, 1]] - X[bonds[:, 0]], axis=1).max()
    kd = KDTree(len(M))
    for n, p in enumerate(M): kd.insert(p, n)
    kd.balance()
    sp = np.array([(n, m) for n, p in enumerate(M) for _, m, _ in kd.find_range(p, cut) if m > n]
                  or np.zeros((0, 2), int)).reshape(-1, 2)
    i, j = bonds[sp[:, 0]], bonds[sp[:, 1]]
    share = (i[:, :, None] == j[:, None, :]).any(axis=(1, 2))
    sp = sp[~share]
    i, j = bonds[sp[:, 0]], bonds[sp[:, 1]]
    return bonds, sp, np.linalg.norm(seg_closest(X[i[:, 0]], X[i[:, 1]], X[j[:, 0]], X[j[:, 1]])[2], axis=1)

def relax(X, fixed, chains, b, sigma, sigma_j, iters=600, reach=DRY, tube_r=None):
    """Position-based relaxation: bonds of length b, no hairpins, no overlaps.
    X: particles, fixed: bool mask (junctions), chains: lists of particle indices.
    With tube_r, every non-adjacent pair of bonds is also held 2 tube_r + GAP b
    apart (segment-segment, so no tube passes through another)."""
    w = (~fixed).astype(float)
    bonds = np.array([(c[i], c[i + 1]) for c in chains for i in range(len(c) - 1)])
    # minimum i..i+k spacings: no hairpins or tight curls; in good solvent the
    # chain is locally self-avoiding (Flory exponent 0.6)
    reach = [(k, np.array([(c[i], c[i + k]) for c in chains for i in range(len(c) - k)]), lo * b)
             for k, lo in reach.items()]
    # strands leave a junction splayed (first beads >= 1.2 b apart, >= 74 deg), so
    # their tubes part just outside the junction ball instead of fusing there
    first = {}
    for c in chains:
        first.setdefault(c[0], []).append(c[1])
        if fixed[c[-1]]: first.setdefault(c[-1], []).append(c[-2])
    exits = np.array([(u, v) for f in first.values() for k, u in enumerate(f) for v in f[k + 1:]]
                     or np.zeros((0, 2), int)).reshape(-1, 2)
    P = len(X)
    excl = set()
    for c in chains:
        for i in range(len(c)):
            for k in (1, 2, 3):
                if i + k < len(c): excl.add((min(c[i], c[i + k]), max(c[i], c[i + k])))
    excl = np.array(sorted(excl)); ekey = excl[:, 0] * P + excl[:, 1]

    def project(pairs, lo, hi):
        i, j = pairs[:, 0], pairs[:, 1]
        d = X[j] - X[i]; L = np.linalg.norm(d, axis=1) + 1e-12
        tgt = np.clip(L, lo, hi)
        m = tgt != L
        if not m.any(): return 0
        i, j, d, L, tgt = i[m], j[m], d[m], L[m], (tgt[m] if np.ndim(tgt) else tgt)
        wi, wj = w[i], w[j]; ws = wi + wj; ok = ws > 0
        corr = ((L - tgt) / L)[:, None] * d
        dx = np.zeros_like(X); cnt = np.zeros(P)
        np.add.at(dx, i[ok], (wi[ok] / ws[ok])[:, None] * corr[ok]); np.add.at(cnt, i[ok], 1)
        np.add.at(dx, j[ok], -(wj[ok] / ws[ok])[:, None] * corr[ok]); np.add.at(cnt, j[ok], 1)
        X[:] += dx / np.maximum(cnt, 1)[:, None] * 1.2
        return m.sum()

    pairs = np.zeros((0, 2), int); sig = np.zeros(0); t0 = time.time()
    for it in range(iters):
        if it % 8 == 0:
            kd = KDTree(P)
            for n, p in enumerate(X): kd.insert(p, n)
            kd.balance()
            cut = 1.8 * sigma_j
            pairs = np.array([(n, m) for n, p in enumerate(X) for _, m, _ in kd.find_range(p, cut) if m > n]
                             or np.zeros((0, 2), int)).reshape(-1, 2)
            pairs = pairs[~(fixed[pairs[:, 0]] & fixed[pairs[:, 1]])]
            pairs = pairs[~np.isin(pairs[:, 0] * P + pairs[:, 1], ekey)]
            sig = np.where(fixed[pairs[:, 0]] | fixed[pairs[:, 1]], sigma_j, sigma)
            if tube_r: _, sp, _ = seg_overlaps(X, chains, tube_r)
        project(bonds, b, b)
        if tube_r and len(sp):
            # push each too-close bond pair apart at its closest points, shared out to
            # the four ends by their weights along the bonds (s, t) and mobility
            e = np.concatenate([bonds[sp[:, 0]], bonds[sp[:, 1]]], 1)      # p1 q1 p2 q2
            s, t, v = seg_closest(X[e[:, 0]], X[e[:, 1]], X[e[:, 2]], X[e[:, 3]])
            L = np.linalg.norm(v, axis=1); m = (L < 2 * tube_r + GAP * b) & (L > 1e-9)
            if m.any():
                e, s, t, v, L = e[m], s[m], t[m], v[m], L[m]
                g = np.stack([1 - s, s, -(1 - t), -t], 1) * w[e]
                lam_ = (2 * tube_r + GAP * b - L) / np.maximum((g * g).sum(1), 1e-9)
                dx = np.zeros_like(X); cnt = np.zeros(P)
                for k in range(4):
                    np.add.at(dx, e[:, k], (g[:, k] * lam_)[:, None] * v / L[:, None])
                    np.add.at(cnt, e[:, k], g[:, k] != 0)
                X[:] += dx / np.maximum(cnt, 1)[:, None] * 1.2
        for k, pr, lo in reach: project(pr, lo, k * b)
        if tube_r and len(exits): project(exits, 1.2 * b, 1e9)
        i, j = pairs[:, 0], pairs[:, 1]
        if len(pairs):
            d = X[j] - X[i]; L = np.linalg.norm(d, axis=1) + 1e-12
            m = L < sig
            if m.any():
                project_pairs = pairs[m]
                # per-pair minimum distance: run the projector once per sigma class
                for s in np.unique(sig[m]):
                    project(project_pairs[sig[m] == s], s, 1e9)
    # report what is left
    d = np.linalg.norm(X[bonds[:, 1]] - X[bonds[:, 0]], axis=1)
    i, j = pairs[:, 0], pairs[:, 1]
    L = np.linalg.norm(X[j] - X[i], axis=1)
    print("relax: %.0f s," % (time.time() - t0), end=" ")
    print("relax: bond length %.3f..%.3f (b=%.3f), worst overlap %.3f of sigma" %
          (d.min(), d.max(), b, (L / sig).min() if len(L) else 1))
    if tube_r:
        _, _, Ls = seg_overlaps(X, chains, tube_r)
        print("relax: tube-tube gaps < -0.02 b: %d, worst %.3f b" %
              ((Ls < 2 * tube_r - 0.02 * b).sum(), (Ls.min() - 2 * tube_r) / b if len(Ls) else 0))
    return X

def network(d, N, b, radius, rot, jitter, defects=None, Cn=1.0, Cb=1.0):
    """Junctions (diamond lattice, jittered) and Gaussian strands between them.
    defects = (view, R): a primary loop on the junction at the excerpt centre and
    two dangling ends near +/-0.35 R, all inside the opaque core and at least two
    strands apart, with f = 4 kept at every junction (see header).
    Cn: the strands' measured characteristic ratio, so a rewired strand spanning
    |J_p - J_q| gets n = |J_p - J_q|^2 / (Cn b^2) bonds (at least 1.5 N).
    Cb: the bridges start with <R^2(k)> = Cb k b^2 at long range, so a chain whose
    local floors give characteristic ratio Cb keeps it at every scale.
    Returns (X, fixed mask, chains, kinds, nJ)."""
    ell = np.broadcast_to(np.asarray(radius, float), (3,))      # sphere or ellipsoid
    J, E = diamond(d, ell.max())
    J = J @ rot.T + rng.normal(0, jitter * d, J.shape)
    keep = np.linalg.norm(J / ell, axis=1) <= 1
    remap = np.cumsum(keep) - 1
    J = J[keep]; E = [(remap[i], remap[j]) for i, j in E if keep[i] and keep[j]]
    ends = [(p, q, N, "normal") for p, q in E]
    if defects is not None:
        v, Rx = defects; v = v / np.linalg.norm(v)
        right = np.cross([0, 0, 1], v); right /= np.linalg.norm(right); up = np.cross(v, right)
        proj = np.stack([J @ right, J @ up], 1); depth = J @ v
        nb = {i: set() for i in range(len(J))}
        for i, j in E: nb[i].add(j); nb[j].add(i)
        def hops(s):
            dist, front = {s: 0}, [s]
            while front:
                nxt = []
                for n in front:
                    for m in nb[n]:
                        if m not in dist: dist[m] = dist[n] + 1; nxt.append(m)
                front = nxt
            return dist
        core = {i for i in range(len(J)) if len(nb[i]) == 4 and np.linalg.norm(J[i]) < 0.75 * Rx}
        C = min(core, key=lambda i: np.sum((proj[i] - [0, 0.15 * Rx]) ** 2) + (depth[i] - 1.6 * d) ** 2)
        D, Ee = sorted(nb[C], key=lambda i: depth[i])[:2]      # the two rear arms close the loop
        hC = hops(C); bad = {C, D, Ee}
        tA, tB = np.array([-0.35 * Rx, -0.25 * Rx]), np.array([0.35 * Rx, -0.25 * Rx])
        best = None
        for X in range(len(J)):
            for A1 in nb[X]:
                for B1 in nb[X]:
                    if B1 <= A1: continue
                    for A in nb[A1] - {X}:
                        for B in nb[B1] - {X}:
                            grp = {X, A1, B1, A, B}
                            if grp & bad or not {A, B} <= core or min(len(nb[i]) for i in grp) < 4: continue
                            if min(hC[A], hC[B]) < 2: continue
                            if hops(A)[B] < 3: continue
                            s = min(np.sum((proj[A] - tA) ** 2) + np.sum((proj[B] - tB) ** 2),
                                    np.sum((proj[A] - tB) ** 2) + np.sum((proj[B] - tA) ** 2))
                            s += 4 * (min(0, depth[A] - 1.3 * d) ** 2 + min(0, depth[B] - 1.3 * d) ** 2)
                            if best is None or s < best[0]: best = (s, A1, B1, A, B)
        _, A1, B1, A, B = best
        cut = {frozenset(e) for e in ((C, D), (C, Ee), (A, A1), (B, B1))}
        ends = [e for e in ends if frozenset(e[:2]) not in cut]
        # the freed arms of D, E and of A', B' pair up into two longer strands
        # (1.5 N: real networks are polydisperse), so every junction keeps f = 4
        nlong = lambda p, q: max(3 * N // 2, int(round(np.sum((J[p] - J[q]) ** 2) / (Cn * b * b))))
        ends += [(D, Ee, nlong(D, Ee), "normal"), (A1, B1, nlong(A1, B1), "normal"),
                 (C, C, N, "defect"), (A, None, N, "defect"), (B, None, N, "defect")]
        print("defects: loop on %d, dangling ends on %d and %d (%d and %d strands from the loop)"
              % (C, A, B, hC[A], hC[B]))
    nJ = len(J)
    X = [J]; chains = []; kinds = []; off = nJ
    for (p, q, n, kind) in ends:
        if p == q:   # primary loop, opened out facing the viewer so it reads as a ring
            others = [J[e[0] + e[1] - p] - J[p] for e in ends if p in e[:2] and e[0] != e[1]]
            e1 = -np.sum(others, axis=0); e1 -= v * e1.dot(v); e1 /= np.linalg.norm(e1)
            e2 = np.cross(v, e1); r0 = 0.8 * n * b / (2 * math.pi)
            th = math.pi + 2 * math.pi * np.arange(1, n) / n
            beads = J[p] + e1 * r0 + r0 * (np.cos(th)[:, None] * e1 + np.sin(th)[:, None] * e2)
            beads += rng.normal(0, 0.25 * b, beads.shape)
        elif q is None:
            # a free coil; of 200 typical-sized draws keep the one pointing away from
            # the loop in the image and staying inside the opaque core, r < 0.75 R
            # (a choice of realisation, not a bias on the statistics)
            out = J[p] - J[C]; out -= v * out.dot(v); out = out / np.linalg.norm(out) + 0.3 * v
            spill = lambda w: max(0, np.linalg.norm(w, axis=1).max() / Rx - 0.75)
            ws = [walk(J[p], n, b) for _ in range(200)]
            ws = [w for w in ws if 0.9 < np.linalg.norm(w[-1] - J[p]) / (b * math.sqrt(n)) < 1.4] or ws
            beads = max(ws, key=lambda w: (w[-1] - J[p]) @ out / np.linalg.norm(w[-1] - J[p]) / np.linalg.norm(out)
                        - 10 * spill(w))
        else:
            beads = bridge(J[p], J[q], n, b * math.sqrt(Cb))
        X.append(beads); kinds.append(kind)
        idx = list(range(off, off + len(beads))); off += len(beads)
        chains.append([p] + idx + ([] if q is None else [q]))
    X = np.vstack(X)
    fixed = np.zeros(len(X), bool); fixed[:nJ] = True
    return X, fixed, chains, kinds, nJ

def random_rotation():
    q = rng.normal(size=4); q /= np.linalg.norm(q)
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])

def swell(Xd, chains, nJ, lam):
    """Affine junctions (about the origin); each strand keeps its own wiggle about
    the junction-to-junction line (phantom-network picture: only end-to-end
    vectors deform). Bond lengths are restored afterwards by relax()."""
    Xs = Xd.copy(); Xs[:nJ] *= lam
    for ch in chains:
        bridged = ch[-1] < nJ
        p0, q0 = ch[0], (ch[-1] if bridged else ch[0])
        for k, i in enumerate(ch[1:-1] if bridged else ch[1:], 1):
            t = k / (len(ch) - 1) if bridged else 0.0
            Xs[i] = Xs[p0] + t * (Xs[q0] - Xs[p0]) + Xd[i] - (Xd[p0] + t * (Xd[q0] - Xd[p0]))
    return Xs

def sphere_dirs(n):
    """n roughly even unit vectors (Fibonacci sphere), for framing a spherical excerpt."""
    k = np.arange(n) + 0.5; z = 1 - 2 * k / n; t = math.pi * (3 - math.sqrt(5)) * k
    return np.stack([np.sqrt(1 - z * z) * np.cos(t), np.sqrt(1 - z * z) * np.sin(t), z], 1)

# ---- materials -----------------------------------------------------------------

def fade_mat(name, hexcol, centre, radii, inner, rough=0.35, coat=0.3, alpha=1.0):
    """Principled material whose alpha falls from 1 to 0 between inner*radii and
    radii around centre (an ellipsoid), so the excerpt reads as part of a larger
    network rather than a cut block."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*pt.srgb(hexcol), 1)
    b.inputs["Roughness"].default_value = rough
    if "Coat Weight" in b.inputs: b.inputs["Coat Weight"].default_value = coat
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sub = nt.nodes.new("ShaderNodeVectorMath"); sub.operation = "SUBTRACT"
    sub.inputs[1].default_value = tuple(centre)
    mul = nt.nodes.new("ShaderNodeVectorMath"); mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = tuple(1 / r for r in radii)
    ln = nt.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.clamp = True
    mr.interpolation_type = "SMOOTHSTEP"   # opaque core, then a soft edge
    mr.inputs["From Min"].default_value = inner; mr.inputs["From Max"].default_value = 1.0
    mr.inputs["To Min"].default_value = alpha; mr.inputs["To Max"].default_value = 0.0
    nt.links.new(geo.outputs["Position"], sub.inputs[0])
    nt.links.new(sub.outputs[0], mul.inputs[0])
    nt.links.new(mul.outputs[0], ln.inputs[0])
    nt.links.new(ln.outputs["Value"], mr.inputs["Value"])
    # Faded tube walls: a translucent tube seen through its front wall shows its
    # back wall too, a ghost double stripe; so where alpha < 1 back faces are
    # dropped (floor(alpha) = 0), and shadow rays see alpha^4, so faint edge
    # geometry casts next to no shadow onto the opaque core.
    def op(kind, *xs):
        n = nt.nodes.new("ShaderNodeMath"); n.operation = kind
        for k, v in enumerate(xs):
            if isinstance(v, (int, float)): n.inputs[k].default_value = v
            else: nt.links.new(v, n.inputs[k])
        return n.outputs[0]
    lp = nt.nodes.new("ShaderNodeLightPath")
    al = op("POWER", mr.outputs["Result"], op("MULTIPLY_ADD", lp.outputs["Is Shadow Ray"], 3.0, 1.0))
    drop = op("MULTIPLY", geo.outputs["Backfacing"], op("SUBTRACT", 1.0, op("FLOOR", al)))
    nt.links.new(op("MULTIPLY", al, op("SUBTRACT", 1.0, drop)), b.inputs["Alpha"])
    return m

STRAND, VIOLET, JUNC = "#8892a2", "#a776d6", pt.PALETTE["accent_dark"]

def draw(coll, X, chains, kinds, nJ, centre, radii, inner, tube_r, junc_r, tag):
    c = Vector(centre)
    # set colours, lighter than PALETTE's slate/violet: shaded tubes render at about
    # half their base luminance, and the opaque strands must hold >= 3:1 on the
    # dark #1f1e24 card as well as on white (rendered Y ~0.14-0.30)
    strand = fade_mat("strand" + tag, STRAND, c, radii, inner, 0.32, 0.35)
    defect = fade_mat("defect" + tag, VIOLET, c, radii, inner, 0.30, 0.35)
    junc = fade_mat("junc" + tag, JUNC, c, radii, inner, 0.25, 0.5)
    shown = lambda p: np.linalg.norm((p - centre) / radii) < 1.02
    drawn = []
    for n, (ch, k) in enumerate(zip(chains, kinds)):
        pts = X[ch]
        if not any(shown(p) for p in pts): continue
        drawn.append(n)
        m = defect if k == "defect" else strand
        # control points at bond thirds, so the order-4 NURBS tube stays within
        # ~0.05 b of the bead polyline (on the beads alone it cuts corners by ~0.15 b)
        dense = [pts[0]] + [p + (q - p) * f for p, q in zip(pts, pts[1:]) for f in (1 / 3, 2 / 3, 1)]
        pt.tube(coll, [Vector(p) for p in dense], tube_r, m, resolution=10)
        if ch[-1] >= nJ:  # free chain end: round it off
            pt.sphere(coll, Vector(pts[-1]), tube_r, m)
    js = [j for j in range(nJ) if shown(X[j])]
    for j in js: pt.sphere(coll, Vector(X[j]), junc_r, junc)
    return X, chains, kinds, nJ, drawn, js

def dump(out, panels, meta):
    """<out>.geom.json of exactly what draw() drew: J = junction, C = strand
    bead, V = defect (loop / dangling-end) bead. meta.panels maps each panel's
    atoms back to the network's own indices, so dry and swollen junctions pair."""
    atoms, bonds, chs, meta["panels"] = [], [], [], []
    for name, (X, chains, kinds, nJ, drawn, js) in panels:
        el = {i: "V" for c in drawn if kinds[c] == "defect" for i in chains[c][1:] if i >= nJ}
        keep = sorted(int(i) for i in set(js) | {i for c in drawn for i in chains[c]})
        idx = {i: len(atoms) + n for n, i in enumerate(keep)}
        meta["panels"].append({"name": name, "atom_start": len(atoms), "orig": keep, "chain_start": len(chs),
                               "chain_kinds": [kinds[c] for c in drawn], "n_junctions": nJ})
        atoms += [("J" if i < nJ else el.get(i, "C"), Vector(X[i])) for i in keep]
        for c in drawn:
            ch = [idx[i] for i in chains[c]]; chs.append(ch); bonds += zip(ch, ch[1:])
    pt.dump_geometry(out, atoms, bonds, "coarse", chs, None, meta)

def setup(a):
    sc = pt.scene(a)
    sc.cycles.transparent_max_bounces = 64
    sc.cycles.max_bounces = 8
    return sc

# ---- models --------------------------------------------------------------------

if a.model == "swell":
    b, N, Q = 1.0, 16, 8.0
    lam = Q ** (1 / 3)
    # The bead is a sub-Kuhn unit: the hairpin floors (DRY) and the tube-tube
    # exclusion stiffen the chain locally, so a free strand of N bonds has
    # <R^2> = C_N N b^2 with C_N measured (not assumed 1). Junctions sit at that
    # natural strand size, so strands are neither compressed nor stretched.
    CN, JIT = 1.7, 0.12
    d = b * math.sqrt(CN * N / (1 + 6 * JIT ** 2))   # junction jitter (sd JIT d per axis) adds 6 JIT^2 d^2
    R = 2.25 * d                       # visible excerpt radius, dry
    view = np.array([0.0, -1.0, 0.28]); view /= np.linalg.norm(view)
    right = np.cross([0, 0, 1], view); right /= np.linalg.norm(right); up = np.cross(view, right)
    tube_r, junc_r = 0.36 * b, 0.80 * b   # junction ball covers the 4-tube crotch (2 tube_r / sin 74 deg = 0.75 b)
    sigma, sigma_j = 2 * tube_r + 0.2 * b, tube_r + junc_r + 0.2 * b

    def visible(Xd, chains, kinds, nJ):
        """Per violet feature, the fraction of its tube the dry panel shows (not
        behind slate within the opaque core, and not out in the fade beyond 0.8 R),
        sampled at beads and bond midpoints."""
        segs = lambda ch: np.vstack([Xd[ch], (Xd[ch][1:] + Xd[ch][:-1]) / 2])
        other = np.vstack([segs(ch) for ch, k in zip(chains, kinds) if k != "defect"] + [Xd[:nJ]])
        other = other[np.linalg.norm(other, axis=1) < 0.85 * R]
        P2, dep = other @ np.stack([right, up], 1), other @ view
        fr = []
        for ch, k in zip(chains, kinds):
            if k != "defect": continue
            f = segs(ch); q2, qd = f @ np.stack([right, up], 1), f @ view
            hid = [np.any((dep > z + 0.3 * b) & (np.linalg.norm(P2 - p, axis=1) < 2 * tube_r)) for p, z in zip(q2, qd)]
            hid = np.array(hid) | (np.linalg.norm(f, axis=1) > 0.8 * R)
            fr.append(1 - np.mean(hid))
        return fr

    # reseed until all three defects show in the dry panel and stay apart when swollen
    best = None
    for seed in range(a.seed, a.seed + 16):
        rng = np.random.default_rng(seed)
        rot = random_rotation()
        X, fixed, chains, kinds, nJ = network(d, N, b, R + 1.2 * d, rot, JIT, defects=(view, R), Cn=CN)
        Xd = relax(X.copy(), fixed, chains, b, sigma, sigma_j, iters=1500, tube_r=tube_r)
        Xs = swell(Xd, chains, nJ, lam)
        Xs = relax(Xs, fixed, chains, b, sigma, sigma_j, iters=1500, reach=SWELL, tube_r=tube_r)
        feats = [Xs[ch] @ np.stack([right, up], 1) for ch, k in zip(chains, kinds) if k == "defect"]
        sep = min(np.min(np.linalg.norm(f[:, None] - g[None], axis=2))
                  for i, f in enumerate(feats) for g in feats[i + 1:]) / d
        vis = visible(Xd, chains, kinds, nJ)
        ov = sum((seg_overlaps(Y, chains, tube_r)[2] < 2 * tube_r - 0.02 * b).sum() for Y in (Xd, Xs))
        score = min(vis) if sep >= 1.5 and ov == 0 else -1
        print("seed %d: violet separation (swollen) %.2f d, dry visibility loop %.2f, ends %.2f %.2f, tube overlaps %d"
              % (seed, sep, *vis, ov))
        if best is None or score > best[0]: best = (score, seed, Xd, Xs, chains, kinds, nJ)
    score, seed, Xd, Xs, chains, kinds, nJ = best
    print("using seed %d" % seed)
    # measured stiffness of the dry strands: C(k) = <R^2(k)> / (k b^2) inside strands
    Ck = {k: float(np.mean([np.sum((Xd[c[i + k]] - Xd[c[i]]) ** 2) for c, t in zip(chains, kinds)
                            if t == "normal" and len(c) == N + 1 for i in range(len(c) - k)]) / (k * b * b))
          for k in (5, 10, N)}   # over the N-bond strands
    nlong = sorted({len(c) - 1 for c, t in zip(chains, kinds) if t == "normal" and len(c) - 1 != N})
    print("dry C(k): " + ", ".join("C(%d) = %.2f" % kv for kv in Ck.items()), "; long strands", nlong)

    # panels far enough apart that the (invisible, alpha 0) strand tails beyond each
    # excerpt cannot meet in space: gap >= both overhangs along x plus a tube diameter
    drawn_x = lambda Y, Rr: np.concatenate([Y[ch][:, 0] for ch in chains if (np.linalg.norm(Y[ch], axis=1) < 1.02 * Rr).any()])
    gap = max(0.6 * d, drawn_x(Xd, R).max() - R - drawn_x(Xs, lam * R).min() - lam * R + 2 * tube_r + 0.2 * b)
    W = 2 * R + gap + 2 * lam * R
    cd = np.array([-W / 2 + R, 0, 0])      # dry panel centre
    cs = np.array([W / 2 - lam * R, 0, 0])  # swollen panel centre
    sc = setup(a); coll = pt.collection()
    inner = 0.75
    pd = draw(coll, Xd + cd, chains, kinds, nJ, cd, np.array([R] * 3), 0.70, tube_r, junc_r, "d")
    ps = draw(coll, Xs + cs, chains, kinds, nJ, cs, np.array([lam * R] * 3), inner, tube_r, junc_r, "s")

    # a few faint solvent molecules in the swollen network's pores
    solv = fade_mat("solvent", pt.PALETTE["bond"], Vector(cs), [lam * R] * 3, inner, 0.15, 0.6, alpha=0.35)
    placed, solvent = 0, []
    while placed < 28:
        p = rng.uniform(-1, 1, 3) * lam * R * 0.8
        if np.linalg.norm(p) > lam * R * 0.8: continue
        if np.min(np.linalg.norm(Xs - p, axis=1)) < 1.5 * b: continue
        pt.sphere(coll, Vector(p + cs), 0.42 * b, solv); placed += 1; solvent.append((p + cs).round(4).tolist())

    pts = [Vector(c + v * r) for c, r in ((cd, R), (cs, lam * R)) for v in sphere_dirs(300)]
    cam, centre, dist = pt.camera(pts, tuple(view), lens=120, margin=1.03)
    pt.three_point(centre, W * 0.6, key=1.5)
    pt.render(a.out)
    dump(a.out, [("dry", pd), ("swollen", ps)], {
        "units": "one bead = one sub-Kuhn segment of bond length b = 1 (dimensionless); one model strand = N bonds",
        "model": "locally stiff bead strands (hairpin floors + tube exclusion) between f = 4 junctions on a "
                 "jittered diamond lattice (Duering, Kremer & Grest 1994); not freely jointed",
        "b": b, "N": N, "N_long": nlong, "Q": Q, "lambda": lam, "seed": int(seed),
        "C_measured": Ck, "C_N_used": CN,
        "kuhn": "Kuhn length b_K = C_N b, N_K = N / C_N per strand, so N_K b_K^2 = C_N N b^2 = d^2",
        "dry_junction_spacing": d, "jitter_sd_over_d": JIT,
        "targets": {"dry <R_jj^2>": "C_N N b^2 = N_K b_K^2 (Gaussian strand, Rubinstein & Colby 2003 ch. 2); "
                                    "long rewired strands n = |J_p - J_q|^2 / (C_N b^2)",
                    "swollen": "junctions x Q^(1/3) about each panel centre (Flory & Rehner 1943)",
                    "defects": "1 primary loop + 2 dangling ends (V beads)"},
        "panel_centres": {"dry": cd.tolist(), "swollen": cs.tolist()}, "panel_gap": gap, "excerpt_R_dry": R,
        "tube_r": tube_r, "junction_r": junc_r, "sigma": sigma, "sigma_j": sigma_j,
        "solvent_r": 0.42 * b, "solvent": solvent,
        "schematic": "dry panel drawn at polymer (tube) volume fraction %.3f, not ~1"
                     % (2 * N * math.pi * tube_r ** 2 * b / (1.54 * d ** 3))})

elif a.model == "mesh":
    b, N, Q = 1.1, 80, 2.0               # PEO Kuhn length (nm), Kuhn segments per strand
    lam = Q ** (1 / 3)
    d = b * math.sqrt(N)                 # r0, unperturbed strand size in the as-prepared gel
    # Beads are sub-Kuhn units: hairpin floors (DRY) and tube exclusion give the bead
    # chain a measured characteristic ratio CM, so each strand is drawn as n = N CM
    # beads of bm = b / CM. Then the strand's Kuhn length is CM bm = b and its Kuhn
    # count n / CM = N, so contour (88 nm) and r0 are exactly PEO's.
    CM = 1.95   # fixed point: bridges built at Cb = CM relax to a fitted CM within a few %
    bm = b / CM; n = int(round(N * CM))
    xi = lam * d
    v0 = 137 / (1.13 * 602.2)            # PEO Kuhn segment volume, nm^3 (M0 = 137 g/mol, 1.13 g/cm3)
    phi = 2 * N * v0 / (1.54 * xi ** 3)  # two strands per junction, diamond cell 1.54 xi^3 per junction
    print("junction spacing xi = %.2f nm (r0 = %.2f nm, lambda = %.3f), contour %.0f nm, "
          "phi swollen = %.4f (phi prepared = %.4f)" % (xi, d, lam, N * b, phi, phi * Q))
    # Strands are built directly in the swollen state (equilibrium conformations of
    # N-segment chains spanning one mesh), on a jittered diamond lattice of spacing
    # xi viewed along <111>, so six-membered mesh rings face the camera.
    phi = math.radians(12)
    src = np.array([[1, 1, 1], [1, -1, 0], [1, 1, -2]], float); src /= np.linalg.norm(src, axis=1)[:, None]
    dst = np.array([[0, 1, 0], [math.cos(phi), 0, math.sin(phi)], [0, 0, 0]])
    dst[2] = np.cross(dst[0], dst[1]) * np.sign(np.dot(np.cross(src[0], src[1]), src[2]))
    rot = dst.T @ src
    radii = np.array([2.4 * xi, 1.6 * xi, 1.7 * xi])     # visible excerpt (x, depth, z)
    tube_r, junc_r, probe_r = 0.24, 1.2, 3.5    # PEO chain radius sqrt(v0 / (pi b)) = 0.24 nm
    # bead spacing >= 0.85 bm (geometry_check's coarse clash limit is 0.8 x bond length)
    sigma, sigma_j = max(2 * tube_r + 0.2 * bm, 0.85 * bm), tube_r + junc_r + 0.2 * bm
    # built 1.9 xi past the excerpt, so every junction the excerpt shows keeps all 4 strands
    X, fixed, chains, kinds, nJ = network(xi, n, bm, radii + 1.9 * xi, rot, 0.07, Cb=CM)
    Xs = relax(X, fixed, chains, bm, sigma, sigma_j, iters=2500, tube_r=tube_r)
    view = np.array([0.28, -1.0, 0.22]); view /= np.linalg.norm(view)   # ~20 deg off <111>

    # the six-junction mesh ring nearest the front-centre holds the probe
    J = Xs[:nJ]
    nbr = {i: set() for i in range(nJ)}
    for ch in chains:
        if ch[-1] < nJ: nbr[ch[0]].add(ch[-1]); nbr[ch[-1]].add(ch[0])
    rings = set()
    def dfs(path):
        if len(path) == 6:
            if path[0] in nbr[path[-1]]: rings.add(frozenset(path))
            return
        for n in nbr[path[-1]]:
            if n not in path: dfs(path + [n])
    for i in range(nJ): dfs([i])
    FRONT = 0.9
    target = FRONT * xi * view   # so the excerpt centre, FRONT xi behind the probe, is near the origin
    def score(r):
        P = J[list(r)]; nrm = np.linalg.svd(P - P.mean(0))[2][2]
        return np.linalg.norm(P.mean(0) - target) + 3 * xi * (1 - abs(nrm @ view))  # facing the camera
    rad = np.where(np.arange(len(Xs)) < nJ, junc_r, tube_r)
    clear = lambda c: np.min(np.linalg.norm(Xs - c, axis=1) - rad)
    # centre the probe on the clearest point of an opening (strands wander into it);
    # of the five best-placed, camera-facing rings take the one with the widest opening
    # and no opaque strand passing between the probe and the camera; the probe sits
    # FRONT xi in front of the excerpt centre, near the front of the opaque core
    def opening(ring):
        cand = J[list(ring)].mean(0) + rng.uniform(-0.3, 0.3, (4000, 3)) * xi
        p = max(cand, key=clear); v = Xs - p; t = v @ view
        opaque = np.linalg.norm((v + FRONT * xi * view) / radii, axis=1) < 0.85
        hidden = np.sum((t > 0) & opaque & (np.linalg.norm(v - t[:, None] * view, axis=1) < probe_r + rad))
        return clear(p) - 100 * hidden, p
    ring, (_, probe) = max(((r, opening(r)) for r in sorted(rings, key=score)[:5]), key=lambda t: t[1][0])
    centre = probe - FRONT * xi * view   # on the camera ray through the probe (so it sits mid-frame), behind it
    # One unreacted A-B arm pair (tetra-PEG couples to ~90-95 %): of the strands whose
    # junctions are >= 1.5 xi from the probe ring's centre and whose beads all stay
    # >= 1 xi from the probe, the one that shows most (beads inside the opaque core
    # and not behind an opaque strand or the probe) is cut at its middle bond into two n/2-bead arms
    # dangling from their junctions (f = 4 kept, counting the arms); they then relax.
    rexc = lambda ch: np.linalg.norm((Xs[ch] - centre) / radii, axis=1)
    rc = J[list(ring)].mean(0)
    rgt = np.cross([0, 0, 1], view); rgt /= np.linalg.norm(rgt); P2 = Xs @ np.stack([rgt, np.cross(view, rgt)], 1)
    dep, opq = Xs @ view, rexc(np.arange(len(Xs))) < 0.85
    def shows(ch):
        seen = [not np.any(opq & (dep > dep[i] + 2 * tube_r) & (np.linalg.norm(P2 - P2[i], axis=1) < 2 * tube_r)) for i in ch]
        pp = probe @ np.stack([rgt, np.cross(view, rgt)], 1)   # nor behind the probe
        seen = [v and not (dep[i] < probe @ view and np.linalg.norm(P2[i] - pp) < probe_r + tube_r) for v, i in zip(seen, ch)]
        return np.mean(np.array(seen) & (rexc(ch) < 0.75))
    k = max((k for k, ch in enumerate(chains) if min(np.linalg.norm(Xs[[ch[0], ch[-1]]] - rc, axis=1)) >= 1.5 * xi
             and np.linalg.norm(Xs[ch] - probe, axis=1).min() >= xi and np.median(rexc(ch)) < 0.9),
            key=lambda k: shows(chains[k]))
    print("unreacted strand shows %.2f of its beads" % shows(chains[k]))
    ch = chains[k]; h = len(ch) // 2
    chains[k], kinds[k] = ch[:h], "defect"; chains.append(ch[:h - 1:-1]); kinds.append("defect")
    # each freed arm is a free coil (Kuhn statistics CM), not the two halves of a
    # bridge: of 200 typical-sized draws keep the one pointing away from the other
    # arm's junction, clear of the probe and inside the opaque core
    for arm, other in ((chains[k], ch[-1]), (chains[-1], ch[0])):
        p0, m_ = Xs[arm[0]], len(arm) - 1
        away = (p0 - Xs[other]) / np.linalg.norm(p0 - Xs[other])
        ws = [walk(p0, m_, bm * math.sqrt(CM)) for _ in range(200)]
        ws = [w for w in ws if 0.9 < np.linalg.norm(w[-1] - p0) / (bm * math.sqrt(CM * m_)) < 1.4] or ws
        fit = lambda w: ((w[-1] - p0) @ away / np.linalg.norm(w[-1] - p0)
                         - 10 * max(0, np.linalg.norm((w - centre) / radii, axis=1).max() - 0.75)
                         - 10 * max(0, xi - np.linalg.norm(w - probe, axis=1).min()) / xi)
        Xs[arm[1:]] = max(ws, key=fit)
    Xs = relax(Xs, fixed, chains, bm, sigma, sigma_j, iters=1200, tube_r=tube_r)
    rad = np.where(np.arange(len(Xs)) < nJ, junc_r, tube_r)
    # measured stiffness: C(k) = <R^2(k)> / (k bm^2) inside the junction-to-junction
    # strands, and CM from the bridge form C(k) = CM (1 - k/n) + k <R^2> / (n bm)^2
    full = [c for c, t in zip(chains, kinds) if t == "normal" and len(c) == n + 1]
    R2k = lambda k: np.mean([np.sum((Xs[c[k:]] - Xs[c[:-k]]) ** 2, 1).mean() for c in full])
    Ck = {k: float(R2k(k) / (k * bm * bm)) for k in (2, 5, 10, 20, 40, n // 2, n)}
    CMfit = float(np.mean([(Ck[k] - k * R2k(n) / (n * bm) ** 2) / (1 - k / n) for k in (10, 20, 40)]))
    Rg = np.mean([np.sum((Xs[c] - Xs[c].mean(0)) ** 2, 1).mean() / np.sum((Xs[c[-1]] - Xs[c[0]]) ** 2) for c in full])
    print("C(k): " + ", ".join("C(%d) = %.2f" % kv for kv in Ck.items()),
          "; CM fit %.2f (used %.2f); <R_jj^2>/xi^2 = %.3f, <Rg^2/R^2> = %.3f" % (CMfit, CM, R2k(n) / xi ** 2, Rg))
    gap = clear(probe) - probe_r
    rJ = np.linalg.norm((Xs[:nJ] - centre) / radii, axis=1)
    degJ = np.bincount([e for c in chains for e in (c[0], c[-1]) if e < nJ], minlength=nJ)
    print("junctions at excerpt r < 0.75: %d, degrees %s" % ((rJ < 0.75).sum(), np.bincount(degJ[rJ < 0.75]).tolist()))
    print("rings %d, probe radius %.2f nm, closest surface gap %.2f nm" % (len(rings), probe_r, gap))
    assert gap > 0, "probe intersects a strand"
    dang = np.vstack([Xs[c] for c, t in zip(chains, kinds) if t == "defect"])
    dgap = np.min(np.linalg.norm(dang - probe, axis=1)) / xi
    rr = rexc(np.concatenate([chains[k], chains[-1]])); dj = np.linalg.norm(Xs[[ch[0], ch[-1]]] - rc, axis=1) / xi
    print("unreacted pair on junctions %d, %d (%.2f, %.2f xi from the ring centre); arms %.2f xi from the probe "
          "centre, excerpt r %.2f..%.2f, median %.2f" % (ch[0], ch[-1], *dj, dgap, rr.min(), rr.max(), np.median(rr)))
    sc = setup(a); coll = pt.collection()
    pm = draw(coll, Xs, chains, kinds, nJ, centre, radii, 0.75, tube_r, junc_r, "m")
    pt.sphere(coll, Vector(probe), probe_r, pt.material("probe", pt.PALETTE["primary"], 0.3, 0.5))
    pts = [Vector(centre + v * radii) for v in sphere_dirs(400)]
    cam, c, dist = pt.camera(pts, tuple(view), lens=50, margin=1.0)
    if a.dof:
        cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = a.dof
        cam.data.dof.focus_distance = (Vector(probe) - cam.location).length
    pt.three_point(c, 2 * radii.max(), key=1.5)
    pt.render(a.out)
    dump(a.out, [("swollen", pm)], {
        "units": "nm; one bead = one sub-Kuhn unit of bm = b / C_M; PEO Kuhn length b_K = 1.1 nm, "
                 "M0 = 137 g/mol (Rubinstein & Colby Table 2.1); N_K = n / C_M = 80 per strand",
        "model": "tetra-PEG-type f = 4 gel (Sakai et al. 2008), built directly in the swollen state; Gaussian "
                 "sub-Kuhn bead strands (hairpin floors + tube exclusion), affinely stretched by lambda",
        "b": bm, "b_Kuhn": b, "N_K": N, "n_beads_per_strand": n, "C_M_used": CM, "C_M_fit": CMfit,
        "C_measured": Ck, "Rg2_over_R2_strands": float(Rg), "R_jj2_over_xi2": float(R2k(n) / xi ** 2), "N": N, "Q_rel_prepared": Q, "lambda": lam, "r0_bsqrtN": d, "xi_junction_spacing": xi,
        "phi_swollen": 2 * N * v0 / (1.54 * xi ** 3), "Q_dry": 1.54 * xi ** 3 / (2 * N * v0),
        "phi_prepared": Q * 2 * N * v0 / (1.54 * xi ** 3),
        "defects": "one unreacted A-B arm pair: two dangling n/2-bead arms (V beads); no primary loop, "
                   "which A4 + B4 coupling cannot form (an A arm only couples to a B arm)",
        "dangling_min_dist_to_probe_over_xi": float(dgap),
        "dangling_junctions_dist_to_ring_centre_over_xi": dj.tolist(),
        "excerpt_centre": centre.tolist(), "excerpt_radii": radii.tolist(),
        "jitter_sd_over_xi": 0.07, "seed": a.seed,
        "targets": {"<R_jj^2> swollen": "xi^2 = lambda^2 N_K b_K^2 = lambda^2 C_M n bm^2",
                    "probe": "radius < mesh opening (serum albumin R_h ~ 3.5 nm)"},
        "tube_r": tube_r, "junction_r": junc_r, "sigma": sigma, "sigma_j": sigma_j,
        "probe_centre": probe.round(4).tolist(), "probe_r": probe_r, "probe_surface_gap": float(gap),
        "probe_ring_junctions": sorted(int(i) for i in ring), "view": view.tolist()})
