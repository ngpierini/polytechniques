# Site hero candidate: one polyethylene chain that is an all-trans crystalline
# stem at one end and relaxes into an amorphous random coil at the other.
#
#   blender -b -P scripts/blender/hero.py -- --out assets/renders/hero-structure-property \
#       --width 2400 --height 1000 --samples 160 --seed 6762901 --roll=60
#   (--scan N [--scan0 M] scores seeds M..M+N-1 x rolls for composition and
#   exits. Seeds must first pass transition_ok(), the Rg window, shape_ok(),
#   contact() and hmin(), about 1 in 10,000; seed 6762901, roll 60 was
#   picked from a 4M-seed scan (379 passes) by score and by eye: coil Rg 24.1 A,
#   drawn coil C_n 4.92, Rg^2/R^2 0.167; transition
#   ttt-tttttt-t+t+t-t--tt--t+t--ttt+, i.e. 2 / 5 / 6 gauche in the three
#   thirds (1,1,3,4,3 per 6 bonds, then 1 in the last 4).)
#
# Geometry (angstroms), built from internal coordinates exactly as in
# chain_models.py (natural-extension reference frame):
#   * C-C 1.54 A, C-C-C 112 deg, C-H 1.09 A, H placed tetrahedrally.
#     Bunn, Trans. Faraday Soc. 35, 482 (1939), orthorhombic PE;
#     Rubinstein & Colby, Polymer Physics (2003), Table 2.1.
#   * Crystalline stem: every backbone torsion trans (180 deg), the planar
#     zigzag of the PE crystal (Bunn 1939).
#   * Coil: rotational isomeric states t / g+ / g- at 180 / +-60 deg, gauche
#     statistical weight sigma = 0.43 at 413 K (Abe, Jernigan & Flory, JACS
#     88, 631 (1966); Flory, Statistical Mechanics of Chain Molecules (1969),
#     ch. V table of PE RIS parameters). sigma is the fitted RIS weight, not
#     exp(-E_g/RT) alone (that gives 0.54 for E_g ~ 2.1 kJ/mol). The second-
#     order weight omega for g+g- / g-g+ pairs (~0.03, the pentane effect) is
#     set to 0: those pairs are forbidden outright. Torsions scatter +-8 deg
#     about each state (libration in the well). Gauche positions in the
#     literature run 60 deg (staggered) to 67.5 deg (AJF's refined value, used
#     with omega 0.034); with omega = 0 the +-65 deg used earlier gave this
#     sampler C_inf = 8.03, above the measured 6.7-7.4 (Flory 1969; Rubinstein
#     & Colby Table 2.1), and +-60 deg gives 7.29. c_inf() computes this exactly
#     (Flory generator matrices) and the value goes into the geom.json meta.
#   * Transition: the same RIS rules with the gauche weight ramped from 15% of
#     0.43 at the stem end to 0.43 (melt) over the first 80% of 34 bonds, so
#     gauche defects appear one at a time, then more often - never an
#     impossible torsion. (The 15% floor matters: a ramp from 0 keeps the first
#     ~9 torsions all-trans, so the stem reads ~10 C longer than it is.) The
#     seed is chosen (transition_ok) so the drawn transition has exactly one
#     gauche in its first 6 bonds, a gauche count rising strictly third by
#     third (<= 2, then more, then >= 4; the ramp expects ~1.7 / 3.6 / 4.4), no
#     all-trans run longer than 6 bonds after the first gauche (which would
#     read as a second crystalline stem), no run of 3+ gauche, and the first
#     defect is not a g+tg- kink. score() then picks a view where the chain
#     drifts progressively off the stem axis on screen and its kinks are not
#     piled up by projection. This is a choice of which typical chain to draw,
#     not a change to the statistics.
#   * Excluded volume: none in the statistics beyond the pentane rule. In a melt
#     long-range excluded volume is screened and chains follow ideal statistics
#     (Flory theorem; Rubinstein & Colby ch. 5), so grow() is plain RIS and its
#     C(k) heads to c_inf(): over 6000 seeds C(100) = 6.90 +- 0.04, C(250) =
#     7.23 +- 0.07, trans 0.602. (A 3.4 A hard core between all carbons > 3
#     bonds apart, tried earlier, swells a lone 300-bond chain measurably:
#     C(250) 7.54 +- 0.08 vs 7.27 +- 0.08 without it, 5000 seeds each.) The
#     drawn chain is instead chosen (contact) so no two carbons more than three
#     bonds apart come closer than 3.4 A (C...C van der Waals contact,
#     2 x 1.70 A; Bondi, J. Phys. Chem. 68, 441 (1964)), about 8% of chains,
#     so the image never shows the chain passing through itself.
# Schematic choices (stated so nobody reads them as physics):
#   * The coil is drawn as a smooth tube through the backbone carbons (a
#     coarse-grained representation); hydrogens are omitted there. The tube
#     grows from bond thickness at the hand-off so the two representations
#     join without a seam. The colour drift slate -> blue only marks the
#     change of representation.
#   * Coil tube radius 0.75 A is a drawing choice (thinner than the ~2.4 A
#     radius of the 18.3 A^2 chain cross-section in the orthorhombic crystal,
#     a*b/2 with a = 7.41, b = 4.94 A, Bunn 1939) so the tangle stays legible.
#   * Lengths: 18-C stem, 34-bond transition (52 C drawn atomistically), then
#     300 C of coil - 352 C, M ~ 4.9 kg/mol. The seed's coil radius of
#     gyration is required to lie within one SD of the model's mean (27.9 +-
#     6.7 A over 6000 seeds) so the coil is not shown as a near-globule, and
#     the drawn coil's own shape must be typical (shape_ok: C_n <= 7.4,
#     Rg^2/R^2 0.14-0.19 around the ideal 1/6).
#     A real lamellar stem is ~80-150 C (10-20 nm lamellae) and a real chain
#     much longer; the image shows a short segment so atoms stay legible.
#   * Depth of field and perspective (camera 60 A from the stem) are
#     photographic; the coil sits ~2x further from the camera than the stem.

import sys, os, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as pt
import bpy
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view

def extra(ap):
    ap.add_argument("--stem", type=int, default=18)      # all-trans carbons
    ap.add_argument("--ramp", type=int, default=34)      # transition bonds
    ap.add_argument("--coil", type=int, default=300)     # coarse-grained carbons
    ap.add_argument("--roll", type=float, default=-45.0)   # extra spin about the stem axis, deg
    ap.add_argument("--scan", type=int, default=0)       # score this many seeds and exit
    ap.add_argument("--scan0", type=int, default=0)      # first seed of the scan
    ap.add_argument("--view", default="0.6,-1.0,0.15")
    ap.add_argument("--dist", type=float, default=60.0)  # camera to stem middle, A
    ap.add_argument("--fstop", type=float, default=0.025)
    ap.add_argument("--box", default="0.42,0.90,0.12,0.88")  # target x0,x1,y0,y1 (frame fractions)
a = pt.args(extra)

BOND, ANGLE, CH = 1.54, 112.0, 1.09
SIGMA, GAUCHE, JITTER, DMIN = 0.43, 60.0, 8.0, 3.4
CGLOW = 0.5      # carbon self-glow; see the ball_and_stick call

def place(p1, p2, p3, bond, angle_deg, torsion_deg):
    ang, tor = math.radians(angle_deg), math.radians(torsion_deg)
    bc = (p3 - p2).normalized()
    n = (p2 - p1).cross(bc).normalized()
    m = n.cross(bc)
    d = Vector((-bond * math.cos(ang), bond * math.sin(ang) * math.cos(tor), bond * math.sin(ang) * math.sin(tor)))
    return p3 + bc * d.x + m * d.y + n * d.z

def substituents(prev, cur, nxt, length):
    u1, u2 = (prev - cur).normalized(), (nxt - cur).normalized()
    d = -(u1 + u2).normalized(); nrm = u1.cross(u2).normalized()
    h = math.radians(54.75)
    return [cur + (d * math.cos(h) + nrm * math.sin(h)) * length,
            cur + (d * math.cos(h) - nrm * math.sin(h)) * length]

def smooth(t):
    t = min(max(t, 0.0), 1.0); return t * t * (3 - 2 * t)

NS, NR = a.stem, a.ramp
N = NS + NR + a.coil                       # real carbons
K = NS + NR                                # carbons drawn atomistically
def weights(i):
    """Gauche weight and torsion scatter for the bond whose torsion places atom i."""
    if i <= NS + 1: return 0.0, 0.0              # crystalline stem: all-trans
    # 15% floor so defects can start at the stem end (a bare smoothstep keeps the
    # first ~9 torsions effectively trans, which reads as a longer stem);
    # melt statistics reached 80% of the way in
    t = 0.15 + 0.85 * smooth((i - NS - 1) / (0.8 * NR))
    return SIGMA * t, JITTER * t

def draws(seed):
    """The RIS torsion sequence: (state, torsion) for atoms P[3], P[4], ..."""
    rnd = random.Random(seed); prev = None; i = 3
    while True:
        sg, jit = weights(i)
        # pentane effect: a gauche never follows a gauche of the opposite sign
        st = rnd.choices([180.0, GAUCHE, -GAUCHE], weights=[1.0, 0 if prev == -GAUCHE else sg, 0 if prev == GAUCHE else sg])[0]
        yield st, st + rnd.uniform(-jit, jit); prev = st; i += 1

def grow(seed):
    """RIS growth (no excluded volume beyond the pentane rule; see the header).
    P[0] is a virtual atom (it becomes the methyl H at the stem end); P[1..N]
    are the carbons; P[N+1] is virtual. Returns P and every torsion's state."""
    ang = math.radians(ANGLE)
    P = [Vector((0, 0, 0)), Vector((BOND, 0, 0)), Vector((BOND, 0, 0)) + Vector((-math.cos(ang), math.sin(ang), 0)) * BOND]
    state = [None, None, None]
    for st, tau in draws(seed):
        if len(P) == N + 2: break
        i = len(P); P.append(place(P[i - 3], P[i - 2], P[i - 1], BOND, ANGLE, tau)); state.append(st)
    return P, state

def states(seed):
    """grow()'s states up to the end of the transition, without coordinates
    (same draws): the scan's cheap prefilter."""
    import itertools
    return [None] * 3 + [st for st, _ in itertools.islice(draws(seed), K - 2)]

def contact(P):
    """Closest approach of two carbons more than three bonds apart (A)."""
    import numpy as np
    A = np.array([p[:] for p in P[1:N + 1]]); D = ((A[:, None] - A[None]) ** 2).sum(-1)
    return float(np.sqrt(D[np.triu_indices(len(A), 4)].min()))

def transition_ok(state):
    """Which typical chain to draw: the visible transition torsions (those that
    place atoms P[NS+2..K]) must show order loosening progressively. Returns
    (ok, gauche count per third)."""
    T = [s != 180.0 for s in state[NS + 2:K + 1]]
    n = len(T); a3, b3 = round(n / 3), round(2 * n / 3)
    thirds = (sum(T[:a3]), sum(T[a3:b3]), sum(T[b3:]))
    g = [j for j, x in enumerate(T) if x]
    if not g: return False, thirds
    iso = lambda j: not any(0 < abs(j - k) <= 2 for k in g)      # no gauche within two bonds
    run, longest, grun, gmax = 0, 0, 0, 0
    for x in T[g[0]:]:
        run = 0 if x else run + 1; longest = max(longest, run)
        grun = grun + 1 if x else 0; gmax = max(gmax, grun)
    # gauche count rising third by third (the generator's ramp expects ~1.7 /
    # 3.6 / 4.4), one gauche in the first 6 bonds so the crystal face is not
    # already disordered; gmax: a run of 3+ gauche coils into a tight helix
    # that reads as a knot
    ok = (thirds[0] <= 2 and thirds[0] < thirds[1] < thirds[2] and thirds[2] >= 4 and sum(T[:6]) <= 1
          and longest <= 6 and iso(g[0]) and g[0] <= 5 and gmax <= 2)
    return ok, thirds

def hmin(P):
    """Closest H...H on different carbons in the atomistic part (A). The
    closest legal pairs are the 1,4 H...H of a gauche bond (~2.0-2.1 A with
    rigid 112 deg angles - the repulsion that makes gauche cost ~2.1 kJ/mol);
    anything under 1.9 A would be a drawn clash."""
    Hs = [(h, i) for i in range(1, K + 1) for h in substituents(P[i - 1], P[i], P[i + 1], CH)]
    return min((p - q).length for j, (p, ci) in enumerate(Hs) for (q, cj) in Hs[j + 1:] if ci != cj)

def rg(P):
    C = P[K + 1:N + 1]; m = sum(C, Vector()) / len(C)
    return math.sqrt(sum((c - m).length_squared for c in C) / len(C))

RG_LO, RG_HI = 21.2, 34.6          # 27.9 +- 6.7 A, mean +- 1 SD of grow() over 6000 seeds

def coil_shape(P):
    """C_n = R^2/(n l^2) and Rg^2/R^2 of the drawn coil (the carbons
    geometry_check calls chain 3: the last 3 transition carbons + the coil)."""
    C = P[K - 2:N + 1]; m = sum(C, Vector()) / len(C)
    R2 = (C[-1] - C[0]).length_squared
    return R2 / ((len(C) - 1) * BOND ** 2), sum((c - m).length_squared for c in C) / len(C) / R2

def shape_ok(P):
    """Draw a typical coil, not a stretched or a doubled-back one: C_n no higher
    than the target C_inf and Rg^2/R^2 near the ideal 1/6."""
    cn, ratio = coil_shape(P)
    return cn <= 7.4 and 0.14 <= ratio <= 0.19

def c_inf():
    """Exact C_inf of the coil sampler as written: sequential RIS weights
    (1, sigma, sigma) with g+g- forbidden, uniform +-JITTER libration (which
    scales cos/sin of the torsion by sin(J)/J), by Flory's generator matrices."""
    import numpy as np
    th = math.radians(180 - ANGLE); c, s = math.cos(th), math.sin(th)
    f = math.sin(math.radians(JITTER)) / math.radians(JITTER) if JITTER else 1.0
    def T(tau):
        p = math.radians(tau - 180.0); cp, sp = f * math.cos(p), f * math.sin(p)
        return np.array([[c, s, 0], [s * cp, -c * cp, sp], [s * sp, -c * sp, -cp]])
    U = np.array([[1, SIGMA, SIGMA], [1, SIGMA, 0], [1, 0, SIGMA]]); Pc = U / U.sum(1, keepdims=True)
    G = np.block([[Pc[x, y] * T((180.0, GAUCHE, -GAUCHE)[y]) for y in range(3)] for x in range(3)])
    w, V = np.linalg.eig(Pc.T); pi = np.abs(V[:, np.argmax(w.real)].real); pi /= pi.sum()
    S = np.linalg.solve(np.eye(9) - G, G)           # sum of G^k, k >= 1
    return 1 + 2 * sum(pi[x] * S[3 * x, 3 * y] for x in range(3) for y in range(3)), pi[0]

def frame(P):
    """Rotation putting the stem axis along -X (methyl end on the right) and the
    zigzag plane in XZ, facing the camera; plus where the coil lies."""
    C = P[1:N + 1]
    axis = (C[NS - 1] - C[0]).normalized()
    R1 = axis.rotation_difference(Vector((-1, 0, 0))).to_matrix()
    v = R1 @ ((C[1] - C[0]) - axis * (C[1] - C[0]).dot(axis))
    R = Matrix.Rotation(math.atan2(v.y, v.z), 3, Vector((1, 0, 0))) @ R1
    return R

VIEW = Vector(tuple(float(x) for x in a.view.split(","))).normalized()

def basis(Q):
    """Pinhole camera shared by the scorer and the render: it sits a.dist A from
    the middle of the stem along VIEW and looks at the middle of the model."""
    lo, hi = pt.bounds(Q)
    eye = sum(Q[:NS], Vector()) / NS + VIEW * a.dist
    f = ((lo + hi) / 2 - eye).normalized(); r = f.cross(Vector((0, 0, 1))).normalized(); u = r.cross(f)
    return eye, f, r, u

def project(Q):
    eye, f, r, u = basis(Q)
    out = []
    for q in Q:
        v = q - eye; z = v.dot(f)
        out.append((v.dot(r) / z, v.dot(u) / z, z))
    return out

def score(P, roll):
    """Composition score, judged through the camera: the stem, the transition
    and the coil must not cross one another on screen, the stem must stay the
    right-most part and take a good share of the width, the coil must lie well
    behind the stem (so depth of field softens it), the zigzag must be seen
    20-45 deg off face-on, and the whole should match the target box aspect."""
    R = Matrix.Rotation(math.radians(roll), 3, Vector((1, 0, 0))) @ frame(P); o = P[1]
    Q = [R @ (p - o) for p in P[1:N + 1]]
    S = project(Q)
    if min(p[2] for p in S) < 8: return -99, {}
    stem, ramp, coil = S[:NS], S[NS:K], S[K + 8:]
    def hits(A, B, d):
        return sum(1 for p in A for q in B if (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 < (d / min(p[2], q[2])) ** 2)
    h1 = hits(stem, S[NS + 4:], 4.5)
    h2 = hits(ramp, coil, 3.5)
    xs = [p[0] for p in S]; ys = [p[1] for p in S]
    w = max(xs) - min(xs)
    aspect = w / (max(ys) - min(ys))
    share = (stem[0][0] - stem[-1][0]) / w
    depth = (sum(p[2] for p in coil) / len(coil)) / (sum(p[2] for p in stem) / NS)
    tilt = abs((roll + 90) % 180 - 90)
    right = all(p[0] < stem[0][0] for p in S[NS:])
    front = sum(1 for p in S[K:] if p[2] < max(q[2] for q in stem))   # coil must stay behind the stem
    slope = abs(math.degrees(math.atan2(stem[0][1] - stem[-1][1], stem[0][0] - stem[-1][0])))
    cx = [p[0] for p in coil]; cy = [p[1] for p in coil]
    tangle = max(max(cx) - min(cx), max(cy) - min(cy)) / w       # the coil should read as one tangle
    # on screen the transition must drift progressively off the stem axis (not
    # run on collinear as a second stem, then turn abruptly): angle between the
    # stem direction and the chord of the first 10 transition bonds, of half the
    # transition, of all of it, and of its last 8 bonds
    def ang(p, q):
        u = (stem[-1][0] - stem[0][0], stem[-1][1] - stem[0][1]); v = (q[0] - p[0], q[1] - p[1])
        return math.degrees(abs(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])))
    a10, amid, aall = ang(S[NS - 1], S[NS + 9]), ang(S[NS - 1], S[NS + NR // 2]), ang(S[NS - 1], S[K - 1])
    alast = ang(S[K - 9], S[K - 1])
    # projected crowding: closest screen approach of transition carbons 3+ bonds
    # apart, in units of an unforeshortened C-C bond at their depth
    d2 = lambda p, q: math.hypot(p[0] - q[0], p[1] - q[1])
    tr = S[NS - 1:K]
    crowd = min(d2(tr[i], tr[j]) * (tr[i][2] + tr[j][2]) / 2 / BOND for i in range(len(tr)) for j in range(i + 3, len(tr)))
    # stem height within the drawing (0 bottom, 1 top): near the middle, so it
    # lands on the frame's horizontal centreline
    ys0 = min(ys); mid = (sum(p[1] for p in stem) / NS - ys0) / (max(ys) - ys0)
    # the transition must lie near the stem's focal plane, or its kinks are
    # foreshortened and blurred into a squiggle; only the coil recedes
    zt = max(p[2] for p in ramp) / stem[-1][2]
    span = d2(S[NS - 1], S[K - 1]) / d2(S[0], S[NS - 1])        # transition's screen reach vs the stem's
    sc = (-h1 * 0.5 - h2 * 0.05 - abs(math.log(aspect / ASPECT)) * 3 - abs(tilt - 32) / 25
          - abs(share - 0.45) * 6 + min(depth, 2.2) * 1.5 - (0 if right else 5) - front * 0.05
          - max(0, slope - 10) / 5 - max(0, tangle - 0.45) * 8
          - (0 if a10 <= 20 and 15 <= amid <= 40 and 30 <= aall <= 70 else 50) - max(0, alast - 60) / 5
          - (0 if crowd >= 0.6 else 50) - abs(mid - 0.47) * 8
          - max(0, zt - 1.25) * 15 + min(span, 1.1) * 4)
    return sc, dict(h1=h1, h2=h2, aspect=round(aspect, 2), share=round(share, 2), depth=round(depth, 2),
                    tilt=round(tilt), front=front, slope=round(slope), tangle=round(tangle, 2),
                    a10=round(a10), amid=round(amid), aall=round(aall), alast=round(alast), crowd=round(crowd, 2), mid=round(mid, 2), zt=round(zt, 2), span=round(span, 2))

bx = [float(x) for x in a.box.split(",")]
ASPECT = (bx[1] - bx[0]) * a.width / ((bx[3] - bx[2]) * a.height)

if a.scan:
    res = []
    assert states(a.scan0) == grow(a.scan0)[1][:K + 1], "prefilter must replay grow()"
    for sd in range(a.scan0, a.scan0 + a.scan):
        if not transition_ok(states(sd))[0]: continue
        P, st = grow(sd)
        ok, thirds = transition_ok(st)
        if not ok or not RG_LO <= rg(P) <= RG_HI or not shape_ok(P) or contact(P) < DMIN or hmin(P) <= 1.9: continue
        print("PASS", sd, thirds, round(rg(P), 1), [round(x, 3) for x in coil_shape(P)], flush=True)
        for roll in range(-180, 180, 5):
            sc_, info = score(P, roll)
            res.append((round(sc_, 2), sd, roll, info))
    for r in sorted(res, key=lambda r: r[0], reverse=True)[:25]: print("SEED", r)
    sys.exit(0)

P, state = grow(a.seed)
roll = a.roll
print("seed", a.seed, "roll", roll, score(P, roll))
C = P[1:N + 1]
gauche = sum(1 for s in state[3:N + 1] if s not in (None, 180.0))
print("gauche bonds", gauche, "of", N - 3, "| in transition", sum(1 for s in state[NS + 2:K + 1] if s != 180.0),
      "| per third, ok", transition_ok(state), "| coil Rg", round(rg(P), 1),
      "| transition", "".join("t" if s == 180.0 else ("+" if s > 0 else "-") for s in state[NS + 2:K + 1]),
      "| coil C_n, Rg2/R2", [round(x, 3) for x in coil_shape(P)], "| closest C...C", round(contact(P), 2),
      "| generator C_inf, trans", [round(float(x), 3) for x in c_inf()])
CINF, TRANS = (float(x) for x in c_inf())
assert 6.7 <= CINF <= 7.4, "generator C_inf outside the measured PE range"
assert all(s == 180.0 for s in state[3:NS + 2]), "stem must be all-trans"
assert contact(P) >= DMIN, "drawn chain overlaps itself"

# Self-check of the geometry the image claims.
for i in range(N - 1):
    assert abs((C[i + 1] - C[i]).length - BOND) < 1e-4
for i in range(1, N - 1):
    assert abs(math.degrees((C[i - 1] - C[i]).angle(C[i + 1] - C[i])) - ANGLE) < 1e-3

R = Matrix.Rotation(math.radians(roll), 3, Vector((1, 0, 0))) @ frame(P)
origin = C[0].copy()
P = [R @ (p - origin) for p in P]; C = P[1:N + 1]

atoms = [("C", p) for p in C[:K]]
bonds = [(i, i + 1) for i in range(K - 1)]
def add(el, pos, to):
    atoms.append((el, pos)); bonds.append((to, len(atoms) - 1))
for i in range(K):
    prev, nxt = P[i], P[i + 2]
    if i == 0: add("H", C[0] + (prev - C[0]).normalized() * CH, 0)   # methyl end
    for s in substituents(prev, C[i], nxt, CH): add("H", s, i)

# Self-check: no steric overlap among hydrogens on different carbons (see
# hmin; this pass also covers the methyl H).
parent = {j: i for i, j in bonds}
Hs = [(p, parent[k]) for k, (el, p) in enumerate(atoms) if el == "H"]
hh = min((p - q).length for i, (p, ci) in enumerate(Hs) for (q, cj) in Hs[i + 1:] if ci != cj)
print("closest H...H on different carbons", round(hh, 2))
assert hh > 1.9, "hydrogen clash"

sc = pt.scene(a)
coll = pt.collection("hero")
pt.ball_and_stick(coll, atoms, bonds)
# carbon shadow sides measured 1.45-1.87:1 against the dark card (#1f1e24):
# a faint glow in their own slate lifts them without changing the lit side much
cb = pt.atom_material("C").node_tree.nodes["Principled BSDF"]
cb.inputs["Emission Color"].default_value = (*pt.srgb(pt.PALETTE["C"]), 1)
cb.inputs["Emission Strength"].default_value = CGLOW

# ---- coarse tube from the last atomistic carbon on, radius growing from bond
# thickness, colour drifting slate -> blue along the contour.
TUBE_R, BOND_R = 0.75, 0.12
GROW = 6                        # carbons over which the tube thickens and smooths
raw = C[K - 1:]
# [1,2,1]/4 running mean cancels the zigzag, leaving the chain contour; blended
# in from the raw carbon positions so the tube leaves the last atom exactly.
pts = []
for j, p in enumerate(raw):
    q = (raw[max(j - 1, 0)] + p * 2 + raw[min(j + 1, len(raw) - 1)]) / 4
    w = smooth(j / GROW); pts.append(p * (1 - w) + q * w)
# ---- geometry audit files (rendered frame, angstroms). Main file: the drawn
# atoms plus the coil's backbone carbons (the RIS chain the tube is built from,
# H omitted as in the image). Second file: the tube's NURBS control points.
gatoms = atoms + [("C", p) for p in C[K:]]
cidx = list(range(K)) + list(range(len(atoms), len(gatoms)))
REFS = {"C-C": "1.54 A, Bunn 1939; Rubinstein & Colby 2003 Table 2.1", "C-C-C": "112 deg",
        "C-H": "1.09 A", "RIS": "t/g+/g- at 180/+-%g deg, sigma %g (413 K), g+g- forbidden, +-%g deg libration; Abe, Jernigan & Flory 1966" % (GAUCHE, SIGMA, JITTER),
        "C_inf_generator": "%.2f, exact for this sampler (Flory generator matrices, c_inf()); trans fraction %.3f" % (CINF, TRANS),
        "C_inf_PE_measured": "6.7-7.4 (Flory 1969; Rubinstein & Colby Table 2.1): the target, not a model output",
        "excluded_volume": "none in the statistics (ideal melt chain); the drawn seed has no C...C < 3.4 A beyond 1,4 (Bondi 1964)"}
pt.dump_geometry(a.out, gatoms, bonds + [(cidx[i], cidx[i + 1]) for i in range(K - 1, N - 1)], kind="atomistic",
                 chains=[cidx, cidx[:NS], cidx[NS - 3:K], cidx[K - 3:]], stems=[(0, NS - 1)],
                 meta={"units": "angstrom", "chains": ["whole backbone", f"stem C0-C{NS - 1} (all-trans)",
                       f"transition: the {NR} torsions placing C{NS}-C{K - 1}", f"coil: the {N - K} torsions placing C{K}-C{N - 1}"],
                       "atomistic_carbons": K, "coil_carbons": N - K, "coil_drawn_as": f"tube r {TUBE_R} A through smoothed carbons (see .tube.geom.json)",
                       "built_to": REFS, "torsion_jitter_deg": JITTER, "seed": a.seed, "roll": roll})
pt.dump_geometry(a.out + ".tube", [("C", p) for p in pts], [(j, j + 1) for j in range(len(pts) - 1)], kind="coarse",
                 chains=[list(range(len(pts)))],
                 meta={"units": "angstrom", "what": "NURBS control points of the coil tube (order 4, so the drawn axis "
                       "passes near, not through, interior points); point 0 = last atomistic carbon C%d" % (K - 1),
                       "bead": "one point per backbone carbon, [1,2,1]/4 running mean blended in over %d carbons" % GROW,
                       "tube_radius_A": TUBE_R, "start_radius_A": BOND_R})
cu = bpy.data.curves.new("coil", "CURVE"); cu.dimensions = "3D"
cu.bevel_depth = TUBE_R; cu.bevel_resolution = 6; cu.use_fill_caps = True
sp = cu.splines.new("NURBS"); sp.points.add(len(pts) - 1)
for j, p in enumerate(pts):
    sp.points[j].co = (p.x, p.y, p.z, 1)
    sp.points[j].radius = (BOND_R + (TUBE_R - BOND_R) * smooth(j / GROW)) / TUBE_R
sp.order_u = 4; sp.use_endpoint_u = True; sp.resolution_u = 10
ob = bpy.data.objects.new("coil", cu); coll.objects.link(ob)
dg = bpy.context.evaluated_depsgraph_get()
me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
mo = bpy.data.objects.new("coil", me); coll.objects.link(mo)
for f in me.polygons: f.use_smooth = True
# colour by position along the contour: nearest backbone index of each vertex
import numpy as np
V = np.array([v.co[:] for v in me.vertices]); B = np.array([p[:] for p in pts])
idx = np.argmin(((V[:, None, :] - B[None, :, :]) ** 2).sum(-1), axis=1) / (len(pts) - 1)
# starts at the lit carbon tone (the slate base reads near-black in shadow on
# the dark card) and ends on a low-chroma site blue, so the soft coil does not
# outweigh the sharp crystal
c0, c1 = np.array(pt.srgb("#7a849a")), np.array(pt.srgb("#7f95cc"))
attr = me.color_attributes.new("grad", "FLOAT_COLOR", "POINT")
for k, t in enumerate(idx):
    u = smooth(t * 5.0)
    attr.data[k].color = (*(c0 * (1 - u) + c1 * u), 1)
m = bpy.data.materials.new("coil"); m.use_nodes = True
nt = m.node_tree; bsdf = nt.nodes["Principled BSDF"]
an = nt.nodes.new("ShaderNodeAttribute"); an.attribute_name = "grad"
nt.links.new(an.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.32
bsdf.inputs["Coat Weight"].default_value = 0.15
me.materials.append(m)

# ---- camera: fit the projected model into the target box (right side of a
# wide frame), leaving the left for page text.
allpts = [p for _, p in atoms] + list(pts)
eye, f, r, u = basis(C)
cd = bpy.data.cameras.new("cam"); cd.lens = 35; cd.sensor_fit = "HORIZONTAL"; cd.sensor_width = 36
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
cam.location = eye; cam.rotation_mode = "QUATERNION"
cam.rotation_quaternion = Matrix((r, u, -f)).transposed().to_quaternion()
lo, hi = pt.bounds(allpts); centre = (lo + hi) / 2
bx0, bx1, by0, by1 = (float(x) for x in a.box.split(","))
W, H = a.width, a.height
for _ in range(4):
    bpy.context.view_layer.update()
    pr = [world_to_camera_view(sc, cam, p) for p in allpts]
    x0, x1 = min(q.x for q in pr), max(q.x for q in pr)
    y0, y1 = min(q.y for q in pr), max(q.y for q in pr)
    s = min((bx1 - bx0) / (x1 - x0), (by1 - by0) / (y1 - y0))
    cd.lens *= s
    bpy.context.view_layer.update()
    pr = [world_to_camera_view(sc, cam, p) for p in allpts]
    x0, x1 = min(q.x for q in pr), max(q.x for q in pr)
    y0, y1 = min(q.y for q in pr), max(q.y for q in pr)
    cd.shift_x += ((x0 + x1) / 2 - (bx0 + bx1) / 2)
    cd.shift_y += ((y0 + y1) / 2 - (by0 + by1) / 2) * H / W
print("box", round(x0, 3), round(x1, 3), round(y0, 3), round(y1, 3), "lens", round(cd.lens, 1))

# focus a third of the way along the stem from its near end: the crystal is
# crisp and sharpness falls away with order, through the kinks into the coil
cd.dof.use_dof = True
cd.dof.focus_distance = (C[NS // 3] - cam.location).dot(f)
cd.dof.aperture_fstop = a.fstop

lo, hi = pt.bounds(allpts)
pt.three_point(centre, (hi - lo).length)
pt.render(a.out)
