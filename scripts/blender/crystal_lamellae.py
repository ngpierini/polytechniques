# Semicrystalline polyethylene: a stack of chain-folded lamellae, rendered headless.
#
#   blender -b -P scripts/blender/crystal_lamellae.py -- --view stack --out <path>/semicrystalline-lamellae
#   blender -b -P scripts/blender/crystal_lamellae.py -- --view fold  --out <path>/lamella-fold-surface
#
# Coarse-grained: one tube = one PE chain (no atoms). What is exact and what is schematic:
#   * Stem positions are the real orthorhombic PE sub-lattice, a = 7.42 A, b = 4.95 A,
#     c = 2.55 A per two CH2 (Bunn, Trans. Faraday Soc. 35, 482, 1939). Stems sit at
#     (0,0) and (a/2,b/2); the stack is viewed with {110} fold planes running across the
#     image: stems 4.46 A apart within a {110} sheet, sheets d110 = 4.12 A apart, each
#     sheet shifted 1.71 A along the sheet - all derived from a and b, not drawn by eye.
#   * Stems are straight (all-trans; the 110 A stem is ~43 c repeats, ~86 CH2) and run
#     perpendicular to the fold surface. Chain tilt (~30-40 deg in melt-crystallized PE;
#     Bassett & Hodge, Proc. R. Soc. A 377, 25, 1981) is omitted for clarity.
#   * Tight folds connect nearest-neighbour stems along {110}, the fold plane of PE
#     (Keller, Phil. Mag. 2, 1171, 1957 - used here only for the {110} fold plane).
#     Stack view (measured at seed 7; P_TIGHT 0.70 is only the per-fold draw): of 777 fold
#     connections 55 % are tight hairpins, 80 % re-enter an adjacent stem (counting loose
#     adjacent loops) and 20 % are switchboard loops (lateral offset 5-22 A), plus 14 tie
#     molecules, all joining different lamellae. For melt-crystallized PE the
#     gambler's-ruin / density argument requires about 2/3 tight or near-adjacent folds,
#     or the amorphous layer would be denser than the melt (Guttman, DiMarzio & Hoffman,
#     Polymer 22, 1466, 1981; Mansfield, Macromolecules 16, 914, 1983), while SANS on
#     melt-crystallized PE rules out strictly regular adjacent re-entry (Sadler & Keller,
#     Polymer 17, 37, 1976; Yoon & Flory, Polymer 18, 509, 1977). The rest are loose loops,
#     non-adjacent (switchboard) re-entry, cilia and tie molecules (Flory, JACS 84, 2857,
#     1962; Mandelkern, Crystallization of Polymers, 2nd ed., 2002; Strobl, The Physics of
#     Polymers, 3rd ed., 2007, ch. 7). Fold close-up (P_TIGHT 0.94 is the generator's
#     per-fold probability, not the outcome; measured at seed 7): 120 of 141 fold
#     connections are tight hairpins (85 %), 91 % re-enter an adjacent stem counting loose
#     adjacent loops, 9 % are switchboard loops - the solution-grown single-crystal case
#     (Keller 1957), NOT melt-crystallized PE.
#   * Length scales: crystal thickness Lc = 110 A (11 nm) and amorphous layer La = 45 A
#     (4.5 nm), long period L = 15.5 nm, linear crystallinity Lc/L = 0.71 - within the
#     range of melt-crystallized HDPE (Strobl ch. 7; SAXS long periods 15-30 nm). Lateral
#     extent is compressed to 20 nm (real lamellae are micrometres wide); depth is a thin
#     slice of a few {110} sheets so the interior stays visible. Ratios along the stack are
#     real.
#   * The amorphous chains are stiff random walks relaxed until no two tube-axis SEGMENTS come
#     closer than 2R - 0.6 A (the script asserts 0 such pairs, and at most 1 % of movable
#     points just touching, < 2R; same-chain contacts within 2*pi*R of contour excluded).
#     Bending limit (asserted on the written control points): every amorphous/tie joint keeps
#     a local curvature radius >= R (needs interior angle >= 120 deg at R 1.9, 105 deg at
#     R 1.6, for 2 A beads; both views use 120 deg), and no same-chain beads 3-8 apart come closer than 2R,
#     so no tube folds into itself. This is also PE: C-C-C 112 deg, one 2 A bead ~ 1.6
#     bonds, Kuhn length ~14 A. Cilia are walks kept inside their band, weakly tethered to
#     their drawn coil (asserted: end-to-end/contour median <= 0.6, max <= 0.75; a worm-like
#     chain with lp ~7 A and 42-46 A contour gives ~0.52). A weak pull spreads interior-layer
#     coils across the whole gap instead of hugging their own fold surface.
#     Measured at seed 7: stack 33 segment pairs just touch (closest axes 3.63 A vs 2R =
#     3.8 A), none deeper than 0.6 A; min angle A-A-A 122.7, T-T-T 123.1 deg; cilia
#     end-to-end/contour median 0.44, max 0.66. Fold close-up: none touch; A-A-A >= 125.1
#     deg; cilia median 0.46, max 0.50. Neither has a fold-back pair.
#     Real amorphous PE is 0.85 g/cm3 vs 1.00
#     crystalline, so the layer must not look porous: an opaque 3 A thick slate slab sits
#     behind each interior gap (inset 11 A from the lateral faces, where the coil thins and
#     an edge would show), so any residual chink reads as coil in shadow, not background.
#     A translucent slab (alpha 0.35) still let ~40 % of the background through.
#   * Tube radius (one radius per image, since one curve carries a chain through both
#     phases): stack 1.9 A, fold close-up 1.6 A so each hairpin keeps an open arch. The
#     nearest stem-stem distance is |(a/2, b/2)| = 4.457 A, so the largest radius that
#     fits the crystal is 2.23 A; 1.9 A leaves 0.66 A between stems.
#   * Colour marks phase, not molecule: crystalline stems blue (primary_dark), tie
#     molecules (amorphous bridges joining two lamellae) amber. Deliberate palette
#     deviation: amorphous chains are #8a93a6, a lighter slate than carbon #5d6679,
#     because #5d6679 tubes sink into the dark card at this scale. Later sets should
#     reuse #8a93a6 for "amorphous phase".

import sys, os, math, random, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as pt
import bpy
import numpy as np
from mathutils import Vector, Matrix, kdtree

a = pt.args(lambda ap: (
    ap.add_argument("--view", default="stack"),
    ap.add_argument("--r", type=float, default=None),
))
random.seed(a.seed); np.random.seed(a.seed)

# ---- lattice (Bunn 1939) ----------------------------------------------------
A_, B_ = 7.42, 4.95
S = math.hypot(A_ / 2, B_ / 2)              # 4.457 A, stem spacing within a {110} sheet
D110 = A_ * B_ / math.hypot(A_, B_)         # 4.118 A, spacing of {110} sheets
OFF = (A_ ** 2 - B_ ** 2) / 4 / S           # 1.714 A, shift of each sheet along the sheet

# stack: 1.9 A packs the crystal densely; close-up: 1.6 A keeps each hairpin open so it reads as an arch
R = a.r or (1.9 if a.view == "stack" else 1.6)
if a.view == "stack":
    LC, LA, K, W, J, FUZZ = 110.0, 45.0, 3, 200.0, 6, 22.0
    P_TIGHT, SEGMEAN, N_TIE, P_LOOP, CIL, LOOPN, BRN = 0.70, 3.5, 7, 0.85, (12, 24), (12, 20), (10, 24)
else:   # close-up of one fold surface: mostly regular adjacent re-entry
    LC, LA, K, W, J, FUZZ = 110.0, 45.0, 1, 72.0, 9, 22.0
    P_TIGHT, SEGMEAN, N_TIE, P_LOOP, CIL, LOOPN, BRN = 0.94, 14.0, 0, 0.8, (16, 26), (6, 10), (6, 12)
L = LC + LA
centres = [(k - (K - 1) / 2) * L for k in range(K)]
top = [c + LC / 2 for c in centres]
bot = [c - LC / 2 for c in centres]
GAP = 2 * R + 0.2                           # movable chain centres stay this far outside the crystal
ylo, yhi = -2.0, (J - 1) * D110 + 2.0       # lateral box for amorphous points
xlo, xhi = -2.0, W + 2.0
if a.view != "stack":   # close-up: no loop may overhang the lateral faces of the crystal
    ylo, yhi, xlo, xhi = 0.0, (J - 1) * D110, 0.0, W - S / 2

def zband(k, sign):
    """Allowed z range for amorphous points next to surface (k, sign)."""
    if sign > 0:
        lo = top[k] + GAP
        hi = bot[k + 1] - GAP if k + 1 < K else top[k] + FUZZ
    else:
        hi = bot[k] - GAP
        lo = top[k - 1] + GAP if k > 0 else bot[k] - FUZZ
    return lo, hi

# ---- containers for the relaxation ------------------------------------------
# Every amorphous piece is a list of points with a per-point "movable" flag. Fixed
# geometry near the surfaces (tight folds, anchors) is registered so loops avoid it.
pieces = []        # dict(pts=[Vector], mov=[bool], band=(lo,hi))
fixed_pts = []     # Vectors of fold arcs (crystal-side geometry above the surface)

def anchor(P, s):
    return [P, P + Vector((0, 0, s * GAP / 2)), P + Vector((0, 0, s * GAP))]

# Bending limit for amorphous/tie beads: with 2 A beads the tube's local curvature radius is
# b / (2 cos(theta/2)) and must stay >= R or the tube folds into itself, so the interior angle
# must be >= 120 deg (R 1.9) / 105 deg (R 1.6). Both views use 120 deg (each step turns at
# most 60 deg): at 105 deg the close-up's cilium tips curled into tight knobs a tube wide.
# This is also PE: C-C-C 112 deg, one 2 A bead ~ 1.6 bonds, Kuhn length ~14 A.
THETA_MIN = 120.0
COS_TURN = math.cos(math.radians(180.0 - THETA_MIN))

wrng = random.Random(a.seed + 1)   # redraws come from their own stream, so the fold topology
                                   # (drawn from `random`, one proposal per step) is unchanged
KAPPA = 0.55 if a.view == "stack" else 0.4   # close-up: smoother coils, they are the hero element
def turn(d, kappa=KAPPA):
    """Persistent random step direction, turning at most 180 - THETA_MIN from d."""
    g = random.gauss
    while True:
        e = (d + Vector([g(0, kappa) for _ in range(3)])).normalized()
        if e.dot(d) >= COS_TURN: return e
        g = wrng.gauss

def pwalk(start, d0, n, h=2.0):
    pts, d = [start], d0.normalized()
    for _ in range(n):
        d = turn(d)
        pts.append(pts[-1] + d * h)
    return pts

def smoothstep(t): return t * t * (3 - 2 * t)

def bridge(P, sP, Q, sQ, n, band):
    """Amorphous path from surface point P to surface point Q, leaving and entering
    along the stem axis: two persistent walks joined smoothly in the middle."""
    a1, a2 = anchor(P, sP), anchor(Q, sQ)
    n1 = max(2, n // 2); n2 = max(2, n - n1)
    w1 = pwalk(a1[-1], Vector((0, 0, sP)), n1)
    w2 = pwalk(a2[-1], Vector((0, 0, sQ)), n2)
    gap = w2[-1] - w1[-1]
    w1 = [p + gap * 0.5 * smoothstep(i / n1) for i, p in enumerate(w1)]
    w2 = [p - gap * 0.5 * smoothstep(i / n2) for i, p in enumerate(w2)]
    mid = w1[1:] + list(reversed(w2[1:-1]))
    pts = a1 + mid + list(reversed(a2))
    mov = [False] * 3 + [True] * len(mid) + [False] * 3
    pc = dict(pts=pts, mov=mov, band=band); pieces.append(pc); return pc

def cilium(P, s, n, band):
    """Free chain end: a stiff persistent walk kept inside its band and the lateral box (steps
    leaving it are redrawn within the bending limit), so it bends back at the walls instead of
    standing up as a rod; the most coiled of up to 40 draws is kept, stopping at the first <= 0.5."""
    a1 = anchor(P, s)
    lo3, hi3 = (xlo, ylo, band[0]), (xhi, yhi, band[1])
    out = lambda q, ax: max(lo3[ax] - q[ax], q[ax] - hi3[ax], 0)
    # a stem end can sit just outside the box (close-up x edge): only forbid moving further out
    inside = lambda q, p: all(out(q, ax) <= out(p, ax) for ax in range(3))
    best = None
    for _ in range(40):
        pts, d = [a1[-1]], Vector((0, 0, s))
        for _ in range(n):
            for _ in range(200):
                e = turn(d)
                if inside(pts[-1] + e * 2.0, pts[-1]): break
            else: break                     # cornered: discard this draw
            d = e; pts.append(pts[-1] + d * 2.0)
        if len(pts) < n + 1: continue
        r = (pts[-1] - a1[0]).length / (2.0 * n + GAP)
        if best is None or r < best[0]: best = (r, pts)
        if r < 0.5: break
    assert best, "cilium could not be placed"
    w = best[1][1:]
    pc = dict(pts=a1 + w, mov=[False] * 3 + [True] * len(w), band=band, cil=True); pieces.append(pc); return pc

FOLD_PTS, STEM_PTS, STEM_ENDS = [], [], []   # for the geometry audit

def tight_fold(P, Q, s):
    """Hairpin between nearest-neighbour stems in one {110} sheet."""
    m, r = (P + Q) / 2, (Q - P).length / 2
    u = (Q - P).normalized()
    pts = [m - u * r * math.cos(t) + Vector((0, 0, s * r * math.sin(t)))
           for t in np.linspace(0, math.pi, 13)]
    fixed_pts.extend(pts); FOLD_PTS.extend(pts)
    return pts

def stem(x, y, k, up):
    zs = [bot[k], bot[k] + 1.0, bot[k] + 3.0] + list(np.arange(bot[k] + 10, top[k] - 5, 10.0)) + [top[k] - 3.0, top[k] - 1.0, top[k]]
    pts = [Vector((x, y, z)) for z in zs]
    STEM_PTS.extend(pts); STEM_ENDS.append((pts[0], pts[-1]))
    return pts if up else pts[::-1]

# ---- crystal segments ---------------------------------------------------------
# A segment is a run of stems in one {110} sheet joined by folds; its two loose ends
# exit at a fold surface and are later joined into loops, ties or left as cilia.
segs = []          # dict(parts=[("fixed", pts) | ("piece", pc)], ends=[(P, sign, k), (P, sign, k)])
for k in range(K):
    for j in range(J):
        y = j * D110
        x0 = (j * OFF) % S
        xs = list(np.arange(x0, W, S))
        i = 0
        while i < len(xs):
            m = min(len(xs) - i, max(1, int(round(random.expovariate(1 / SEGMEAN))) + 1))
            up = random.random() < 0.5
            parts, first = [], None
            for q in range(m):
                st = stem(xs[i + q], y, k, up)
                parts.append(("fixed", st))
                if q == 0: first = (st[0], -1 if up else 1, k)
                if q < m - 1:
                    P, Q = st[-1], Vector((xs[i + q + 1], y, st[-1].z))
                    s = 1 if up else -1
                    if random.random() < P_TIGHT:
                        parts.append(("fixed", tight_fold(P, Q, s)))
                    else:
                        parts.append(("piece", bridge(P, s, Q, s, random.randint(*BRN), zband(k, s))))
                    up = not up
            last = (st[-1], 1 if up else -1, k)
            segs.append(dict(parts=parts, ends=[first, last]))
            i += m

# ---- connect loose ends: tie molecules, switchboard loops, cilia ------------------
parent = list(range(len(segs)))
def find(u):
    while parent[u] != u: parent[u] = parent[parent[u]]; u = parent[u]
    return u
links = {}   # (seg, end) -> (other seg, other end, piece, is_tie)
def link(e1, e2, pc, tie):
    links[e1] = (e2, pc, tie, False); links[e2] = (e1, pc, tie, True)
    parent[find(e1[0])] = find(e2[0])

def ends_at(k, sign):
    return [(si, ei) for si, sg in enumerate(segs) for ei, e in enumerate(sg["ends"]) if e[2] == k and e[1] == sign]

def lat(e): p = segs[e[0]]["ends"][e[1]][0]; return Vector((p.x, p.y, 0))
def endp(e): return segs[e[0]]["ends"][e[1]]

for k in range(K - 1):          # ties across each interior amorphous layer
    T, U = ends_at(k, 1), ends_at(k + 1, -1)
    made, tries, tie_x = 0, 0, []
    while made < N_TIE and tries < 500:
        tries += 1
        t, u = random.choice(T), random.choice(U)
        if t in links or u in links or find(t[0]) == find(u[0]): continue
        # spread ties across the width; lateral offset up to ~ the layer thickness
        if (lat(t) - lat(u)).length > 30: continue
        xt = lat(t).x
        if any(abs(xt - x_) < W / (N_TIE + 3) for x_ in tie_x): continue
        tie_x.append(xt)
        P, sP, _ = endp(t); Q, sQ, _ = endp(u)
        n = int((Q - P).length * 1.8 / 2.0) + random.randint(4, 10)
        link(t, u, bridge(P, sP, Q, sQ, n, (top[k] + GAP, bot[k + 1] - GAP)), True)
        made += 1
    print("ties in layer", k, made)

for k in range(K):              # non-adjacent re-entry loops on each surface
    for sign in (1, -1):
        E = [e for e in ends_at(k, sign) if e not in links]
        random.shuffle(E)
        for e in E:
            if e in links or random.random() > P_LOOP: continue
            cand = [o for o in E if o not in links and o != e and find(o[0]) != find(e[0])
                    and 5.0 < (lat(o) - lat(e)).length < 22.0]
            if not cand: continue
            o = random.choice(cand)
            P, sP, _ = endp(e); Q, _, _ = endp(o)
            n = int((Q - P).length * 1.3 / 2.0) + random.randint(*LOOPN)
            link(e, o, bridge(P, sP, Q, sP, n, zband(k, sP)), False)

cilia = {}
for si, sg in enumerate(segs):
    for ei, (P, s, k) in enumerate(sg["ends"]):
        if (si, ei) not in links:
            cilia[(si, ei)] = cilium(P, s, random.randint(*CIL), zband(k, s))

# ---- relax amorphous points so no tubes interpenetrate ----------------------------
pos, movable, owner, idx_in, lo_z, hi_z = [], [], [], [], [], []
for pi, pc in enumerate(pieces):
    for qi, (p, mv) in enumerate(zip(pc["pts"], pc["mov"])):
        pos.append(tuple(p)); movable.append(mv); owner.append(pi); idx_in.append(qi)
        lo_z.append(pc["band"][0]); hi_z.append(pc["band"][1])
nf0 = len(pos)
for p in fixed_pts:
    pos.append(tuple(p)); movable.append(False); owner.append(-1); idx_in.append(0); lo_z.append(-1e9); hi_z.append(1e9)
pos = np.array(pos); movable = np.array(movable); owner = np.array(owner); idx_in = np.array(idx_in)
lo_z = np.array(lo_z); hi_z = np.array(hi_z)
mov_idx = np.nonzero(movable)[0]
cil_pt = np.array([pieces[o].get("cil", False) if o >= 0 else False for o in owner])
# interior gaps: loops and cilia otherwise hug their own fold surface and leave an empty
# midplane that reads as a crack; a weak pull toward the midplane, balanced by the
# repulsion, spreads the coil evenly across the layer. Only points outside the central
# half of the layer are pulled, so the coil cannot collapse onto the midplane.
mid_z = (lo_z + hi_z) / 2
pull = movable & ((hi_z - lo_z) > FUZZ) & (hi_z - lo_z < 1e8)
# consecutive pairs inside each piece (for the bond springs)
pairs = np.array([(i, i + 1) for i in range(nf0 - 1) if owner[i] == owner[i + 1]])
# Overlap is judged between tube-axis SEGMENTS (beads 2 A apart can hide a crossing):
# piece segments plus the fixed fold-arc chords (13 points per arc).
nfold = len(fixed_pts) // 13
sg = np.concatenate([pairs, np.array([(nf0 + 13 * g + q, nf0 + 13 * g + q + 1) for g in range(nfold) for q in range(12)]).reshape(-1, 2)])
sg_own = np.concatenate([owner[pairs[:, 0]], -1 - np.repeat(np.arange(nfold), 12)])
sg_mov = movable[sg].any(1)
starts = np.r_[0, np.nonzero(np.diff(sg_own))[0] + 1]
sg_first = np.repeat(starts, np.diff(np.r_[starts, len(sg)]))
EXCL = 2 * math.pi * R      # a tube cannot touch itself within one turn of its own radius

def contacts(rad):
    """Segment pairs (at least one movable) whose axes come closer than rad; same-piece
    pairs within EXCL of contour are skipped. Returns i, j, s, t, distance, unit normal."""
    P, Q = pos[sg[:, 0]], pos[sg[:, 1]]
    M = (P + Q) / 2; ln = np.linalg.norm(Q - P, axis=1)
    s0 = np.cumsum(ln) - ln; s0 = s0 - s0[sg_first]
    kd = kdtree.KDTree(len(M))
    for i, m in enumerate(M): kd.insert(m, i)
    kd.balance()
    hm = ln.max() / 2
    I, Jn = [], []
    for i in np.nonzero(sg_mov)[0]:
        for _, j, _ in kd.find_range(M[i], rad + ln[i] / 2 + hm):
            if j > i or not sg_mov[j]: I.append(i); Jn.append(j)
    I, Jn = np.array(I, int), np.array(Jn, int)
    keep = ~((sg_own[I] == sg_own[Jn]) & (np.abs(s0[I] - s0[Jn]) < EXCL))   # stricter than the 2*pi*R + half-lengths cut-off used by external checks
    I, Jn = I[keep], Jn[keep]
    d1, d2, r = Q[I] - P[I], Q[Jn] - P[Jn], P[I] - P[Jn]
    A2, E2, F = (d1 * d1).sum(1), (d2 * d2).sum(1), (d2 * r).sum(1)
    C, B = (d1 * r).sum(1), (d1 * d2).sum(1)
    den = A2 * E2 - B * B
    s = np.where(den > 1e-9, np.clip((B * F - C * E2) / np.maximum(den, 1e-9), 0, 1), 0.0)
    t = (B * s + F) / np.maximum(E2, 1e-9)
    s = np.where(t < 0, np.clip(-C / np.maximum(A2, 1e-9), 0, 1), np.where(t > 1, np.clip((B - C) / np.maximum(A2, 1e-9), 0, 1), s))
    t = np.clip(t, 0, 1)
    v = (P[I] + d1 * s[:, None]) - (P[Jn] + d2 * t[:, None])
    d = np.linalg.norm(v, axis=1)
    v = np.where(d[:, None] > 1e-6, v, np.random.normal(size=v.shape))
    k = d < rad
    return I[k], Jn[k], s[k], t[k], d[k], (v / np.linalg.norm(v, axis=1, keepdims=True))[k]

DMIN, H, PULL = 2 * R + 0.5, 2.0, 0.05
NMAX = 2500
# bending: beads i-1 and i+1 of every amorphous/tie triple are pushed apart to the chord of
# the limit angle plus 5 deg (for the current bond lengths); near-contour beads (3-9 apart) are kept >= 2R + 0.3, which the
# segment check above skips (within 2*pi*R of contour) and the angle limit alone cannot stop
# (a 60-deg-per-step coil closes on itself after 6 beads)
tri = np.array([(i - 1, i, i + 1) for i in range(1, nf0 - 1) if owner[i - 1] == owner[i] == owner[i + 1]])
tri = tri[movable[tri].any(1)]
tri_m = tri[movable[tri[:, [0, 2]]].any(1)]   # at least one outer bead movable
# limit + 5 deg; + 20 deg where the joint bead is the fixed anchor end, whose short anchor bond
# (GAP/2 = 1.7 A in the close-up) puts the curvature radius at R already near the angle limit
COS_T = np.where(movable[tri_m[:, 1]], math.cos(math.radians(THETA_MIN + 5)), math.cos(math.radians(THETA_MIN + 20)))
def chord():
    """i-1 to i+1 distance at the limit angle plus 5 deg, for the current bond lengths."""
    l1 = np.linalg.norm(pos[tri_m[:, 0]] - pos[tri_m[:, 1]], axis=1); l2 = np.linalg.norm(pos[tri_m[:, 2]] - pos[tri_m[:, 1]], axis=1)
    return np.sqrt(l1 * l1 + l2 * l2 - 2 * l1 * l2 * COS_T)
near = np.array([(i, i + m) for m in range(3, 10) for i in range(nf0 - m) if owner[i] == owner[i + m]])
near = near[movable[near].any(1)]
NEAR = 2 * R + 0.3

def bend_state():
    u, v = pos[tri[:, 0]] - pos[tri[:, 1]], pos[tri[:, 2]] - pos[tri[:, 1]]
    c = np.clip((u * v).sum(1) / np.linalg.norm(u, axis=1) / np.linalg.norm(v, axis=1), -1, 1)
    rc = np.linalg.norm(v - u, axis=1) / (2 * np.maximum(np.sqrt(1 - c * c), 1e-9))   # local curvature radius
    dn = np.linalg.norm(pos[near[:, 1]] - pos[near[:, 0]], axis=1)
    return np.degrees(np.arccos(c)), rc, dn

def spread(P, Q, target, w=0.5):
    """Push index pairs (P, Q) apart to at least target; a fixed partner leaves it all to the other."""
    v = pos[Q] - pos[P]; d = np.linalg.norm(v, axis=1)
    target = np.broadcast_to(target, d.shape)
    k = d < target
    if not k.any(): return
    P, Q, v, d, target = P[k], Q[k], v[k], d[k], target[k]
    u = v / np.maximum(d, 1e-6)[:, None] * ((target - d) * w)[:, None]
    mp, mq = movable[P].astype(float), movable[Q].astype(float)
    dd = np.zeros_like(pos)
    np.add.at(dd, P, -u * (mp / (mp + mq))[:, None]); np.add.at(dd, Q, u * (mq / (mp + mq))[:, None])
    pos[:] += dd
CLOSE_MAX = int(0.01 * len(mov_idx))   # residual just-touching pairs allowed: 1 % of movable points
pos0, TETHER = pos.copy(), 0.01   # cilia: weak pull back to the drawn coil, which crowding otherwise stretches taut
print("relaxing", len(mov_idx), "movable points of", len(pos))
t0 = time.time()
for it in range(NMAX):
    I, Jn, s, t, d, nv = contacts(DMIN)
    close, deep = int((d < 2 * R).sum()), int((d < 2 * R - 0.6).sum())
    if it % 50 == 0: print("relax it", it, round(time.time() - t0, 1), "s  close", close, "deep", deep, flush=True)
    ang, rc, dn = bend_state()
    kinks, folds = int(((ang < THETA_MIN) | (rc < R)).sum()), int((dn < 2 * R).sum())
    if it % 50 == 0: print("   bend: min angle", round(float(ang.min()), 1), "kinks", kinks, "fold-backs", folds, flush=True)
    if it >= 300 and deep == 0 and close <= CLOSE_MAX and kinks == 0 and folds == 0: break
    # under-relax after the first 300 iterations: full Jacobi corrections from many overlapping
    # constraints overshoot, and the stack then oscillates instead of settling
    gain = 1.0 if it < 300 else max(0.35, 1.0 - (it - 300) / 800)
    push = nv * ((DMIN - d) * np.where(sg_mov[Jn], 0.5, 1.0) * gain)[:, None]
    disp = np.zeros_like(pos)
    np.add.at(disp, sg[I, 0], push * (1 - s)[:, None]); np.add.at(disp, sg[I, 1], push * s[:, None])
    np.add.at(disp, sg[Jn, 0], -push * (1 - t)[:, None]); np.add.at(disp, sg[Jn, 1], -push * t[:, None])
    pos += disp * movable[:, None]
    # bond springs
    v = pos[pairs[:, 1]] - pos[pairs[:, 0]]
    ln = np.linalg.norm(v, axis=1, keepdims=True)
    corr = v * (1 - H / np.maximum(ln, 1e-6)) * 0.5
    dd = np.zeros_like(pos)
    np.add.at(dd, pairs[:, 0], corr); np.add.at(dd, pairs[:, 1], -corr)
    pos += dd * movable[:, None]
    # light smoothing keeps the coil chain-like rather than jagged; only for the first 300
    # iterations (longer runs pull every loop toward a taut arc) and never on cilia, whose
    # free end lets smoothing plus the bond springs straighten them into rods
    if it < 300:
        lap = np.zeros_like(pos); cnt = np.zeros(len(pos))
        np.add.at(lap, pairs[:, 0], pos[pairs[:, 1]]); np.add.at(lap, pairs[:, 1], pos[pairs[:, 0]])
        np.add.at(cnt, pairs[:, 0], 1); np.add.at(cnt, pairs[:, 1], 1)
        ok = movable & (cnt == 2) & ~cil_pt
        pos[ok] += 0.15 * (lap[ok] / 2 - pos[ok])
    dz = pos[pull, 2] - mid_z[pull]; q = (hi_z[pull] - lo_z[pull]) / 4
    pos[pull, 2] -= PULL * np.sign(dz) * np.maximum(np.abs(dz) - q, 0)
    pos[cil_pt] += TETHER * (pos0[cil_pt] - pos[cil_pt])
    pos[:, 2] = np.where(movable, np.clip(pos[:, 2], lo_z, hi_z), pos[:, 2])
    pos[:, 0] = np.where(movable, np.clip(pos[:, 0], xlo, xhi), pos[:, 0])
    pos[:, 1] = np.where(movable, np.clip(pos[:, 1], ylo, yhi), pos[:, 1])
    # bending last, at full strength: local and small, it must not be outvoted by the crowd.
    # A kinked joint is opened from both sides: its bead moves toward the chord midpoint and
    # the outer beads are pushed apart.
    for _ in range(2):
        u, v = pos[tri_m[:, 0]] - pos[tri_m[:, 1]], pos[tri_m[:, 2]] - pos[tri_m[:, 1]]
        kk = (u * v).sum(1) > COS_T * np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1)
        T = tri_m[kk]
        dd = np.zeros_like(pos)
        np.add.at(dd, T[:, 1], 0.3 * ((pos[T[:, 0]] + pos[T[:, 2]]) / 2 - pos[T[:, 1]]))
        pos += dd * movable[:, None]
        spread(tri_m[:, 0], tri_m[:, 2], chord(), 0.3); spread(near[:, 0], near[:, 1], NEAR, 0.6)
    pos[:, 2] = np.where(movable, np.clip(pos[:, 2], lo_z, hi_z), pos[:, 2])
    pos[:, 0] = np.where(movable, np.clip(pos[:, 0], xlo, xhi), pos[:, 0])
    pos[:, 1] = np.where(movable, np.clip(pos[:, 1], ylo, yhi), pos[:, 1])

# residual overlap check: tube-axis segments closer than 2R
I, Jn, s, t, d, nv = contacts(2 * R)
bad, deep = len(d), int((d < 2 * R - 0.6).sum())
print("after", it, "iterations: residual close segment pairs (< 2R):", bad, "of which deeper than 0.6 A:", deep,
      "min axis distance", round(float(d.min()), 2) if bad else None)
assert deep == 0 and bad <= CLOSE_MAX, "tubes still interpenetrate"
# cilia must coil, not stand up as rods: end-to-end / contour from the stem end
cr = sorted(np.linalg.norm(pos[np.nonzero(owner == pi)[0][-1]] - pos[np.nonzero(owner == pi)[0][0]]) /
            np.linalg.norm(np.diff(pos[owner == pi], axis=0), axis=1).sum() for pi, pc in enumerate(pieces) if pc.get("cil"))
print("cilia end-to-end/contour: median", round(float(np.median(cr)), 2), "max", round(cr[-1], 2))
assert np.median(cr) <= 0.6 and cr[-1] <= 0.75, "cilia too straight"   # WLC, lp ~7 A, 42-46 A contour: ~0.52
c = 0
for pc in pieces:
    pc["pts"] = [Vector(pos[c + q]) for q in range(len(pc["pts"]))]; c += len(pc["pts"])

# ---- assemble whole chains -------------------------------------------------------
def seg_points(si, forward):
    out = []
    parts = segs[si]["parts"] if forward else segs[si]["parts"][::-1]
    for kind, obj in parts:
        p = obj if kind == "fixed" else obj["pts"]
        if not forward: p = p[::-1]
        out.extend(p if not out else p[1:])
    return out

chains = []   # list of list of (points, kind) runs, kind "crys" or "tie"
seen = set()
for si in range(len(segs)):
    if si in seen: continue
    # find a chain end: walk from this segment toward one end that is a cilium
    cur, ce = si, 0
    guard = 0
    while (cur, ce) in links and guard < 10000:
        (ns, ne), pc, tie, _ = links[(cur, ce)]
        cur, ce = ns, 1 - ne
        guard += 1
    # (cur, ce) is a free end: start there, run through the chain
    p = cilia[(cur, ce)]["pts"][::-1]
    seq = [(p, "crys")]
    e = (cur, ce)
    while True:
        si2 = e[0]; seen.add(si2)
        fwd = e[1] == 0
        seq.append((seg_points(si2, fwd), "crys"))
        out_end = (si2, 1 if fwd else 0)
        if out_end in links:
            (ns, ne), pc, tie, rev = links[out_end]
            pts = pc["pts"][::-1] if rev else pc["pts"]
            seq.append((pts, "tie" if tie else "crys"))
            e = (ns, ne)
        else:
            seq.append((cilia[out_end]["pts"], "crys"))
            break
    # merge consecutive runs of the same kind
    merged = []
    for pts, kind in seq:
        if merged and merged[-1][1] == kind:
            merged[-1][0].extend(pts[1:])
        else:
            merged.append((list(pts), kind))
    chains.append(merged)
print("chains", len(chains), "segments", len(segs), "ties", sum(1 for v in links.values() if v[2]) // 2,
      "cilia", len(cilia))

# ---- scene ------------------------------------------------------------------------
sc = pt.scene(a)
coll = pt.collection()

def phase_material():
    """Blue inside a lamella, slate outside, blended over the fold layer."""
    m = bpy.data.materials.new("phase"); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Ln = nt.links
    bs = N["Principled BSDF"]
    bs.inputs["Roughness"].default_value = 0.34
    if "Coat Weight" in bs.inputs: bs.inputs["Coat Weight"].default_value = 0.3
    tc = N.new("ShaderNodeTexCoord"); sx = N.new("ShaderNodeSeparateXYZ")
    Ln.new(tc.outputs["Object"], sx.inputs[0])
    def math_(op, a_, b_=None):
        n = N.new("ShaderNodeMath"); n.operation = op
        for k_, v in enumerate((a_, b_)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[k_].default_value = v
            else: Ln.new(v, n.inputs[k_])
        return n.outputs[0]
    z = sx.outputs["Z"]
    off = (K - 1) / 2 * L if K % 2 == 0 else 0.0
    zr = math_("ADD", z, off)
    d = math_("ABSOLUTE", math_("SUBTRACT", zr, math_("MULTIPLY", math_("ROUND", math_("DIVIDE", zr, L)), L)))
    mr = N.new("ShaderNodeMapRange")
    Ln.new(d, mr.inputs["Value"])
    # tight folds stay crystal-coloured; blue ends at the top of the fold arc (S/2 + R)
    mr.inputs["From Min"].default_value = LC / 2 + 2.5
    mr.inputs["From Max"].default_value = LC / 2 + S / 2 + R
    mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"
    Ln.new(mr.outputs[0], mix.inputs["Factor"])
    mix.inputs["A"].default_value = (*pt.srgb(CRYS), 1)
    mix.inputs["B"].default_value = (*pt.srgb(AMOR), 1)
    Ln.new(mix.outputs["Result"], bs.inputs["Base Color"])
    return m

CRYS, AMOR, TIE = pt.PALETTE["primary_dark"], "#8a93a6", pt.PALETTE["amber"]
mat_phase = phase_material()
mat_tie = pt.material("tie", TIE, 0.32, 0.3)

ROT = Matrix.Rotation(math.radians(90), 4, "Y") if a.view == "stack" else Matrix.Identity(4)

def make_tube(pts, mat):
    cu = bpy.data.curves.new("chain", "CURVE"); cu.dimensions = "3D"
    cu.bevel_depth = R; cu.bevel_resolution = 4; cu.use_fill_caps = True
    sp = cu.splines.new("BEZIER"); sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p; bp.handle_left_type = bp.handle_right_type = "AUTO"
    sp.resolution_u = 6
    ob = bpy.data.objects.new("chain", cu); ob.data.materials.append(mat)
    ob.matrix_world = ROT
    coll.objects.link(ob)

allp = []
mat_end = pt.material("chain_end", AMOR, 0.34, 0.3)
for ch in chains:
    for p_ in (ch[0][0][0], ch[-1][0][-1]):     # round off the two chain ends
        pt.sphere(coll, ROT @ p_, R, mat_end)
    for pts, kind in ch:
        if len(pts) < 2: continue
        make_tube(pts, mat_tie if kind == "tie" else mat_phase)
        allp.extend(pts)

if a.view == "stack":   # opaque slate backing so no gap between coils reads as a void
    mat_slab = pt.material("amorphous_backing", AMOR, 0.6, 0.0)
    yb = (J - 1) * D110 + R + 2.0   # 3 A thick slab, front face clear of the back sheet
    for k in range(K - 1):
        bpy.ops.mesh.primitive_cube_add(size=1)
        ob = bpy.context.object; ob.data.materials.append(mat_slab)
        # inset 11 A from each lateral face (image top/bottom), where the coil thins out and the slab edge showed
        ob.matrix_world = ROT @ Matrix.LocRotScale(Vector((W / 2, yb, (top[k] + bot[k + 1]) / 2)), None, Vector((W - 22, 3.0, LA)))

world = [ROT @ p for p in allp]
if a.view == "stack":
    cam, cen, dist = pt.camera(world, (0.25, -1.0, 0.25), lens=80, margin=1.05)
else:
    # look down onto the top fold surface; frame only the top of the lamella
    sel = [p for p in world if p.z > top[0] - 18]
    cam, cen, dist = pt.camera(sel, (0.15, -1.0, 0.6), lens=110, margin=1.06, dof=5.6)
    cam.data.dof.focus_distance = (Vector((W / 2, (J - 1) * D110 / 2, top[0])) - cam.location).length
cam.data.clip_start, cam.data.clip_end = 1.0, dist * 4   # scene is in angstroms
lo, hi = pt.bounds(world)
pt.three_point(cen, (hi - lo).length * 0.8)

# ---- geometry audit: the exact Bezier control points the tubes pass through ------
# Bead "elements" mark phase: S stem, F tight fold, A amorphous (loop/cilium), T tie.
key = lambda p: (round(p.x, 3), round(p.y, 3), round(p.z, 3))
tag = {key(p): "F" for p in FOLD_PTS}
tag.update({key(p): "S" for p in STEM_PTS})
atoms, bonds, gchains, gidx = [], [], [], {}
for ch in chains:
    idx = []
    for pts, kind in ch:
        for p in pts:
            kp = key(p)
            if idx and gidx.get(kp) == idx[-1]: continue      # run boundaries repeat a point
            gidx[kp] = len(atoms)
            atoms.append((tag.get(kp) or ("T" if kind == "tie" else "A"), ROT @ p))
            if idx: bonds.append((idx[-1], len(atoms) - 1))
            idx.append(len(atoms) - 1)
    gchains.append(idx)
# amorphous paths: every maximal non-stem run (fold, loop, tie, cilium), stem end to stem end
amorph = []
for idx in gchains:
    run = []
    for i in idx:
        run.append(i)
        if atoms[i][0] == "S":
            if any(atoms[j][0] != "S" for j in run): amorph.append(run)
            run = [i]
    if any(atoms[j][0] != "S" for j in run): amorph.append(run)
pt.dump_geometry(a.out, atoms, bonds, kind="coarse", chains=gchains,
                 stems=[(gidx[key(p)], gidx[key(q)]) for p, q in STEM_ENDS], meta={
    "units": "angstrom", "frame": "world (after the view rotation)",
    "stem_axis": "x" if a.view == "stack" else "z",
    "lamella_centres": centres, "Lc": LC, "La": LA, "long_period": L, "lateral_width": W,
    "tube_radius": R, "sheets_110": J,
    "beads": "Bezier control points of the rendered tubes, not atoms; elements are phase tags: "
             "S stem (points at 0,1,3,10,20...A along the stem), F tight-fold arc (13 points), "
             "A amorphous loop/cilium, T tie; amorphous bead spacing relaxed toward 2.0 A",
    "kuhn_note": "real PE Kuhn length ~14 A (C_inf 6.7-7.4 at 140 C, Fetters 1994), so a coil traced with "
                 "2 A beads should reach C(k) ~ 7 at large k; stems are straight (C(k) -> k)",
    "targets": {"a": 7.42, "b": 4.95, "c_per_2CH2": 2.55, "source": "Bunn, Trans. Faraday Soc. 35, 482 (1939)",
                "stem_nn_spacing": [4.457, 4.95], "d110": round(D110, 3),
                "Lc_nm": [10, 20], "La_nm": [2, 8]},
    "scaling": "along the stack real (Lc 11 nm, La 4.5 nm, stem spacing 4.46 A); lateral extent compressed "
               "to 20 nm (real lamellae are micrometres wide); stem tilt omitted",
    "p_tight": P_TIGHT, "amorphous_paths": amorph})
# bending audit on the exact control points written above: (a) no amorphous/tie joint has a
# curvature radius below R, (b) A-A-A and T-T-T angles >= THETA_MIN, (c) no same-chain A/T
# beads 3-8 apart closer than 2R (fold-backs the segment check skips)
X = np.array([tuple(p) for _, p in atoms]); el = [e for e, _ in atoms]
rmin, amin, nfb = 1e9, {"A": 180.0, "T": 180.0}, 0
for idx in gchains:
    for i, j, k in zip(idx, idx[1:], idx[2:]):
        if el[j] not in "AT": continue
        u, v = X[i] - X[j], X[k] - X[j]
        c = u @ v / np.linalg.norm(u) / np.linalg.norm(v); sn = math.sqrt(max(1 - c * c, 0))
        if sn > 1e-9: rmin = min(rmin, np.linalg.norm(X[k] - X[i]) / (2 * sn))
        if el[i] == el[j] == el[k]: amin[el[j]] = min(amin[el[j]], math.degrees(math.acos(max(-1, min(1, c)))))
    for m in range(3, 9):
        for i, j in zip(idx, idx[m:]):
            if el[i] in "AT" and el[j] in "AT" and np.linalg.norm(X[i] - X[j]) < 2 * R: nfb += 1
print("bending audit: min A/T curvature radius", round(rmin, 2), "(R", R, ") min angle A-A-A", round(amin["A"], 1),
      "T-T-T", round(amin["T"], 1), "(limit", THETA_MIN, ") fold-back pairs", nfb)
assert rmin >= R and min(amin.values()) >= THETA_MIN and nfb == 0, "amorphous chain bends tighter than the tube"
pt.render(a.out)
