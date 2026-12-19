# Bottlebrush polymer, coarse-grained, rendered headless in Blender.
#
#   blender -b -P scripts/blender/bottlebrush.py -- --model brush   --height 600 --out <path>/bottlebrush
#   blender -b -P scripts/blender/bottlebrush.py -- --model compare --height 450 --out <path>/brush-vs-linear
#
# SCHEMATIC, bead-spring level: one backbone bead = one backbone repeat unit
# (2.5 A along a vinyl backbone); every length below is in repeat units, b.
# What is physical, and where it comes from:
#   * Grafting density: one side chain on every backbone bead (z = 1), the
#     densely grafted limit of Sheiko, Sumerlin & Matyjaszewski, Prog. Polym.
#     Sci. 33, 759 (2008).
#   * Backbone stiffening: Lecommandoux, Checot, Borsali, Schappacher,
#     Deffieux, Brulet & Cotton, Macromolecules 35, 8878 (2002),
#     DOI 10.1021/ma0203344: SANS on PCEVE-g-PS in good solvent, backbone
#     persistence length "from 12 to 110 A" on dense grafting.  At 2.5 A per
#     repeat unit that is lp0 = 5 b for the bare backbone and lp = 44 b for
#     the brush (LP_BARE, LP_BRUSH).
#   * Backbone contour: discrete worm-like chain, each bond turned by a
#     Gaussian kick sized so that <cos theta> = exp(-b/lp) exactly (checked
#     and printed).  The stiffness is IMPOSED on the backbone at the measured
#     value; it is not emergent from the side chains in this model.
#   * Lengths: backbone NB = 200 beads; side chains NSC = 12 beads of 1.8 b
#     (first bond 1.35 b).  The side chains end ~8-9 b from the backbone, so
#     the brush is ~18 b across, a tenth of the backbone length shown, and
#     lp = 44 b is ~5 side-chain radii (~2.4 brush diameters).  Paturej,
#     Sheiko, Panyukov & Rubinstein, Sci. Adv. 2, e1601478 (2016) find
#     lp ~ R_sc in the melt; Hsu, Paul, Rathgeber & Binder, Macromolecules
#     43, 1592 (2010) find larger values in good solvent, so this is the
#     good-solvent picture, matching the SANS experiment above.
#   * Excluded volume: non-bonded backbone beads >= 1.35 b apart; every other
#     non-bonded bead pair >= 1.4 b, just above geometry_check's clash cutoff
#     (0.8 x mean bond = 1.36 b); beads i and i+2 of one side chain >= 1.0 b.
#   * Side chains: grown bead by bead, all chains one layer at a time, as
#     self-avoiding walks with no angle rule; only the first step is held
#     outward (cos >= 0.55 to the graft direction).  The script also grows
#     the same 200 chains ISOLATED (same backbone, same rules, no neighbours)
#     and prints, for both, <R^2>/(N b^2) and <Rg^2>/<R^2> over the side-chain
#     beads, and the mean end distance from the backbone.  At seed 7:
#     <R^2>/(N b^2) 1.57 crowded, 1.52 isolated; <Rg^2>/<R^2> 0.157 / 0.160
#     (Gaussian 0.167); end distance 6.77 / 5.76 b = 1.18.  So the side chains
#     are locally random-walk-like but SWOLLEN, not Gaussian: a free 11-bond
#     chain with this bead floor measures 1.49 with no backbone at all (good-
#     solvent excluded volume), and any floor that passes the clash check gives
#     about that.  Crowding adds a further ~18 % to the end distance.
#   * Drawn radii (backbone 0.65, side chains 0.38, chain ends 0.5) are
#     checked against the polylines and asserted not to intersect.
#   * Which conformation is drawn: of 40 backbone seeds, the 6 whose
#     end-to-end distance is nearest the WLC rms value, and of those the one
#     lying flattest (smallest out-of-plane spread).  It is ~8 % longer end to
#     end than the rms (R ~126 b vs 117 b); the script prints both.  frame()
#     then turns the chain so its plane of curvature faces the camera, which
#     maximises its projected extent; the camera is then tilted 45 deg off
#     that normal about the end-to-end axis, so the bend foreshortens into a
#     shallow arc with real depth, and the model is rolled about the view axis
#     to lay its on-screen long axis horizontal.
#   * Compare view: the same 200-bead backbone with lp0 = 5 b and the same
#     excluded volume, no side chains, at the same camera scale.  Of 24 seeds
#     the one nearest the WLC rms end-to-end distance is drawn (no filtering
#     on conformation: filtering for loop-free projections was tried and
#     passes only stretched outliers).  A free coil is isotropic, so its
#     ORIENTATION is free: of 300 random rotations, the one whose projection
#     draws the fewest small closed loops (crossings or touches within 12
#     bonds, which read as lattice artefacts), then whose on-screen height is
#     nearest 0.6x the brush's, is used, set level with the brush.
#   * Depth cue: side-chain opacity falls from 0.95 (nearest) to 0.75
#     (farthest) with camera depth; the first two bonds of each side chain
#     are drawn faint (0.45-0.25) so the backbone reads through its sleeve.
#   * Seeds: --seed 7 drives the side chains; the brush backbone conformation
#     picked from seeds 7..46 is seed 34, the bare one from 107..130 is 129
#     (all three are written to the geom meta).

import sys, os, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as pt
from mathutils import Vector, Quaternion

a = pt.args(lambda ap: ap.add_argument("--model", default="brush"))

NB, NSC = 200, 12              # backbone beads (repeat units), beads per side chain
LP_BRUSH, LP_BARE = 44.0, 5.0  # Lecommandoux 2002: 110 A and 12 A at 2.5 A per repeat unit
BS = 1.8                       # side-chain bead diameter = bond, in backbone repeat lengths
# Non-bonded bead floor 1.4 b: just above geometry_check's clash cutoff (0.8 x mean bond = 1.36 b).
DMIN = {("b", "b"): 1.35, ("b", "s"): 1.4, ("s", "b"): 1.4, ("s", "s"): 1.4}
D_I2 = 1.0                     # bead i to i+2 of one side chain (sets the sharpest bond angle allowed)
R_BB, R_SC, R_END = 0.65, 0.38, 0.5   # drawn radii: backbone tube, side-chain tube, chain-end bead
VIEW = Vector((0.085, -0.707, 0.702)).normalized()   # 45 deg off the curvature-plane normal (-Y)

class Grid:
    """Spatial hash for the excluded-volume test."""
    def __init__(s): s.cells = {}
    def key(s, p): return (math.floor(p.x / 2), math.floor(p.y / 2), math.floor(p.z / 2))
    def add(s, p, tag): s.cells.setdefault(s.key(p), []).append((p, tag))
    def clear(s, p, skip=(), kind="b", near=()):
        kx, ky, kz = s.key(p)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for q, tag in s.cells.get((kx + dx, ky + dy, kz + dz), ()):
                        if tag not in skip and (q - p).length < (D_I2 if tag in near else DMIN[kind, tag[0]]): return False
        return True

def rand_unit(rng):
    while True:
        v = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)))
        if v.length > 1e-6: return v.normalized()

def wlc(n, lp, rng):
    """Self-avoiding discrete worm-like chain. Each bond turns by a Gaussian
    perpendicular kick k (sd s per component, tan theta = |k|), with s solved
    so that <cos theta> = exp(-b/lp) exactly, not just in the small-angle limit."""
    def mean_cos_for(s, n=4000):
        h = 8 * s / n   # E[1/sqrt(1+r^2)] over the Rayleigh(s) density
        return sum((r := (j + 0.5) * h) / s / s * math.exp(-r * r / 2 / s / s) / math.sqrt(1 + r * r) * h for j in range(n))
    lo, hi, target = 1e-3, 5.0, math.exp(-1.0 / lp)
    for _ in range(50):
        s = (lo + hi) / 2
        lo, hi = (s, hi) if mean_cos_for(s) > target else (lo, s)
    while True:
        P, t, g, ok = [Vector()], Vector((1, 0, 0)), Grid(), True
        g.add(P[0], ("b", 0))
        for i in range(1, n):
            for _ in range(200):
                k = Vector((rng.gauss(0, s), rng.gauss(0, s), rng.gauss(0, s)))
                nt = (t + k - t * k.dot(t)).normalized()
                q = P[-1] + nt
                if g.clear(q, skip=(("b", i - 1),)): break
            else:
                ok = False; break
            P.append(q); g.add(q, ("b", i)); t = nt
        if ok: return P

def mean_cos(P):
    b = [(P[i + 1] - P[i]).normalized() for i in range(len(P) - 1)]
    return sum(b[i].dot(b[i + 1]) for i in range(len(b) - 1)) / (len(b) - 1)

def typical(n, lp, seeds, flat=True):
    """Of the seeds, take the 6 whose end-to-end
    distance is nearest the WLC rms value; with flat=True return the one lying
    flattest of those, otherwise the nearest."""
    L = n - 1
    r_rms = math.sqrt(2 * lp * L * (1 - lp / L * (1 - math.exp(-L / lp))))
    cands = []
    for sd in seeds:
        P = wlc(n, lp, random.Random(sd))
        cands.append((abs((P[-1] - P[0]).length - r_rms), sd, P))
    cands.sort(key=lambda c: c[0])
    near = cands[:6]
    def thickness(P):
        import numpy as np
        X = np.array([list(p) for p in P]); X -= X.mean(0)
        sv = np.linalg.svd(X, compute_uv=False)
        return sv[1] + 2 * sv[2]
    best = min(near, key=lambda c: thickness(c[2])) if flat else cands[0]
    typical.seed = best[1]
    print("lp", lp, "target R", round(r_rms, 1), "chosen R", round((best[2][-1] - best[2][0]).length, 1),
          "seed", best[1], "<cos>", round(mean_cos(best[2]), 3), "expected", round(math.exp(-1 / lp), 3))
    return best[2]

def grow_side_chains(B, rng, isolated=False):
    """All side chains grown together, one bead layer at a time.  isolated=True
    gives each chain its own world holding only the backbone: same rules, no
    neighbours (the control for how much crowding stretches them)."""
    def backbone_grid():
        g = Grid()
        for i, p in enumerate(B): g.add(p, ("b", i))
        return g
    shared = None if isolated else backbone_grid()
    tang = [(B[min(i + 1, len(B) - 1)] - B[max(i - 1, 0)]).normalized() for i in range(len(B))]
    # Successive grafts turn by the golden angle about the local tangent, the
    # way crowded grafts spread around the backbone.
    ref = tang[0].orthogonal().normalized()
    chains = []
    for i, p in enumerate(B):
        t = tang[i]; ref = (ref - t * ref.dot(t)).normalized()
        phi = i * math.radians(137.5)
        chains.append(dict(P=[p], d=(ref * math.cos(phi) + t.cross(ref) * math.sin(phi)), i=i,
                           g=backbone_grid() if isolated else shared))
    for layer in range(1, NSC + 1):
        order = list(range(len(chains))); rng.shuffle(order)
        for ci in order:
            c = chains[ci]
            if len(c["P"]) < layer: continue
            last, prev_d = c["P"][-1], c["d"]
            own = {("s", ci, layer - 1)} | ({("b", c["i"])} if layer == 1 else set())
            ok = []
            for _ in range(160):
                d = rand_unit(rng)
                if layer == 1 and d.dot(prev_d) < 0.55: continue    # graft leaves outward
                q = last + d * (1.35 if layer == 1 else BS)
                if c["g"].clear(q, skip=own, kind="s", near={("s", ci, layer - 2)}): ok.append((q, d))
            if not ok: continue
            q, d = rng.choice(ok)
            c["P"].append(q); c["d"] = d; c["g"].add(q, ("s", ci, layer))
    return [c["P"] for c in chains]

def full_brush(B, rng, isolated=False):
    for _ in range(40):    # monodisperse side chains: regrow until no chain dead-ends
        S = grow_side_chains(B, rng, isolated)
        short = sum(len(c) < NSC + 1 for c in S)
        if not short: return S
        print("regrow:", short, "chains dead-ended", "isolated" if isolated else "crowded")
    raise SystemExit("side chains kept dead-ending")

def coil_stats(S):
    """Side-chain beads only (graft bond excluded, NSC-1 bonds of BS):
    <R^2>/(N b^2) (ideal chain 1) and <Rg^2>/<R^2> (Gaussian 1/6, rod 1/12)."""
    R2 = Rg2 = 0.0
    for s in S:
        P = s[1:]; c = sum(P, Vector()) / len(P)
        R2 += (P[-1] - P[0]).length_squared; Rg2 += sum((p - c).length_squared for p in P) / len(P)
    return R2 / len(S) / ((NSC - 1) * BS * BS), Rg2 / R2

def axis_dist(q, B):
    return min((q - p).length for p in B)

def frame(points, B):
    """Rotate so the backbone end-to-end vector is horizontal (X) and its
    plane of curvature faces the camera (normal along -Y)."""
    import numpy as np
    X = np.array([list(p) for p in B]); c = X.mean(0)
    _, _, vt = np.linalg.svd(X - c)
    e1, e3 = Vector(vt[0]), Vector(vt[2])
    if e1.dot(B[-1] - B[0]) < 0: e1 = -e1
    e2 = e3.cross(e1)
    cv = Vector(c)
    return [Vector(((p - cv).dot(e1), (p - cv).dot(e3), (p - cv).dot(e2))) for p in points]

def min_clearance(S, B):
    """Smallest gap between drawn tubes that are not bonded neighbours, from
    the polylines sampled every ~0.2 b (the NURBS tube runs inside these)."""
    from mathutils.kdtree import KDTree
    samples = []   # (point, chain, segment); chain -1 = backbone
    for ci, P in [(-1, B)] + list(enumerate(S)):
        for k in range(len(P) - 1):
            m = max(2, int((P[k + 1] - P[k]).length / 0.2))
            samples += [(P[k].lerp(P[k + 1], j / m), ci, k) for j in range(m)]
    kd = KDTree(len(samples))
    for n, (p, _, _) in enumerate(samples): kd.insert(p, n)
    kd.balance()
    best = {"ss": 9.0, "bs": 9.0}
    for p, ci, k in samples:
        for q, n, dist in kd.find_range(p, 2.0):
            _, cj, kj = samples[n]
            if ci == cj and abs(k - kj) <= 1: continue           # same tube, bonded
            if -1 in (ci, cj):
                if ci == cj: continue                            # backbone with itself
                sc, bk, kk = (cj, k, kj) if ci == -1 else (ci, kj, k)
                if kk == 0 and abs(bk - sc) <= 2: continue       # the graft junction
                best["bs"] = min(best["bs"], dist)
            elif k == kj == 0 and abs(ci - cj) <= 1:
                continue                                         # neighbouring roots, inside the backbone tube
            else:
                best["ss"] = min(best["ss"], dist)
    return best

rng = random.Random(a.seed)
B = typical(NB, LP_BRUSH, range(a.seed, a.seed + 40)); brush_seed = typical.seed
S = full_brush(B, rng)
S_iso = full_brush(B, random.Random(a.seed + 999), isolated=True)
r1 = sum(axis_dist(s[1], B) for s in S) / len(S)
rend = sum(axis_dist(s[-1], B) for s in S) / len(S)
rend_iso = sum(axis_dist(s[-1], B) for s in S_iso) / len(S_iso)
ratio = rend / rend_iso
print("side-chain end distance from backbone: crowded %.2f, isolated %.2f, ratio %.3f (bead 1 %.2f, fully stretched %.1f)"
      % (rend, rend_iso, ratio, r1, 1.35 + (NSC - 1) * BS))
cs, cs_iso = coil_stats(S), coil_stats(S_iso)
print("side-chain <R^2>/(N b^2): crowded %.2f, isolated %.2f; <Rg^2>/<R^2>: crowded %.3f, isolated %.3f"
      % (cs[0], cs_iso[0], cs[1], cs_iso[1]))
assert 0.9 < ratio < 2.0, "crowded/isolated ratio outside any physical range"
print("CROWDING STRETCH", "%.0f %% beyond the isolated control" % (100 * (ratio - 1)), "(captions may claim it)" if ratio >= 1.15 else "- below 15 %, captions must not claim crowding stretches them")
gap = min_clearance(S, B)
print("min centre-line gaps: side-side %.2f (tubes need %.2f, end beads %.2f), backbone-side %.2f (needs %.2f)"
      % (gap["ss"], 2 * R_SC, R_SC + R_END, gap["bs"], R_BB + R_SC))
assert gap["ss"] >= 2 * R_SC and gap["bs"] >= R_BB + R_SC, "drawn tubes would intersect; thin them"

sc = pt.scene(a)
sc.cycles.transparent_max_bounces = 64
coll = pt.collection()
bb_mat = pt.material("backbone", pt.PALETTE["accent"], 0.3, 0.45, emission=(pt.PALETTE["accent_dark"], 0.4))
SIDE = "#768194"   # mid slate, lighter than PALETTE["C"] so the sleeve reads on the dark card too
sc_mat = pt.material("side", SIDE, 0.42, 0.25, emission=(SIDE, 0.2))
root_mat = pt.material("side_root", SIDE, 0.42, 0.25, emission=(SIDE, 0.2), alpha=0.99)   # first 2 bonds, see-through

allpts = [p for s in S for p in s] + B
moved = frame(allpts, B)
n_side = sum(len(s) for s in S)
it = iter(moved[:n_side]); S2 = [[next(it) for _ in s] for s in S]
B2 = moved[n_side:]

def roll(P, ang):
    q = Quaternion(VIEW, ang)
    return [q @ p for p in P]

def level_angle(P):
    """Roll about the view axis that lays the on-screen long axis horizontal."""
    rot = (-VIEW).to_track_quat("-Z", "Y").to_matrix()
    def spread(ang):
        Q = roll(P, ang)
        ys = [p.dot(rot.col[1]) for p in Q]
        return max(ys) - min(ys)
    return min((math.radians(d / 2) for d in range(-180, 181)), key=spread)

CAM = (-VIEW).to_track_quat("-Z", "Y").to_matrix()   # camera basis: col[0] right, col[1] up

def small_loops(P, span=12, touch=0.9):
    """On-screen small loops: the drawn line crossing itself, or beads 5+
    bonds apart drawn closer than touch, within span bonds."""
    Q = [(p.dot(CAM.col[0]), p.dot(CAM.col[1])) for p in P]
    def cross(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    n = 0
    for i in range(len(Q) - 1):
        for j in range(i + 2, min(i + span + 1, len(Q) - 1)):
            a, b, c, d = Q[i], Q[i + 1], Q[j], Q[j + 1]
            if (j >= i + 5 and math.dist(a, c) < touch) or                (cross(a, b, c) * cross(a, b, d) < 0 and cross(c, d, a) * cross(c, d, b) < 0): n += 1
    return n

def coil_orientation(P, rng, h_target, tries=300):
    """A free coil is isotropic, so its orientation is arbitrary: of random
    rotations, take the one with fewest on-screen small loops, then the
    on-screen height nearest h_target (a compact coil, not a flat scribble)."""
    c = sum(P, Vector()) / len(P)
    best = None
    for _ in range(tries):
        q = Quaternion([rng.gauss(0, 1) for _ in range(4)]).normalized()
        Q = [q @ (p - c) for p in P]
        ys = [p.dot(CAM.col[1]) for p in Q]
        key = (small_loops(Q), abs(max(ys) - min(ys) - h_target), max(ys) - min(ys))
        if best is None or key < best[0]: best = (key, Q)
    print("coil orientation: small loops on screen", best[0][0], "height %.1f (target %.1f)" % (best[0][2], h_target))
    return best[1]

def centre_on_screen(cam, pts, margin):
    """common.camera centres the 3D bounding box; with a tilted view that is not
    the centre of the picture.  Slide the camera to centre the projected
    extent, then dolly so the limiting side fits with the margin."""
    sc = pt.bpy.context.scene
    rot = cam.rotation_quaternion.to_matrix(); right, up, back = rot.col[0], rot.col[1], rot.col[2]
    tan_h = 18 / cam.data.lens; tan_v = tan_h * sc.render.resolution_y / sc.render.resolution_x
    for _ in range(4):
        rel = [p - cam.location for p in pts]
        u = [v.dot(right) / -v.dot(back) for v in rel]; w = [v.dot(up) / -v.dot(back) for v in rel]
        D = -(sum(pts, Vector()) / len(pts) - cam.location).dot(back)
        cam.location += right * (max(u) + min(u)) / 2 * D + up * (max(w) + min(w)) / 2 * D
        fill = max((max(u) - min(u)) / 2 / tan_h, (max(w) - min(w)) / 2 / tan_v) * margin
        cam.location += back * D * (fill - 1)

ang = level_angle(B2 + [p for s in S2 for p in s])
print("roll about view axis %.1f deg" % math.degrees(ang))
B2 = roll(B2, ang); S2 = [roll(s, ang) for s in S2]

if a.model == "compare":
    C = typical(NB, LP_BARE, range(a.seed + 100, a.seed + 124), flat=False)
    up = CAM.col[1]
    ys = [p.dot(up) for p in B2 + [p for s in S2 for p in s]]
    C2 = coil_orientation(C, random.Random(a.seed), 0.6 * (max(ys) - min(ys)))
    lo, hi = pt.bounds(B2 + [p for s in S2 for p in s])
    clo, chi = pt.bounds(C2)
    # coil on the left, brush on the right, a clear gap between
    shift_b = Vector((-lo.x + 6, 0, 0)); shift_c = Vector((-chi.x - 6, 0, 0))
    B2 = [p + shift_b for p in B2]; S2 = [[p + shift_b for p in s] for s in S2]
    C2 = [p + shift_c for p in C2]
    # then put the coil's on-screen vertical centre level with the brush's (the x shifts move both a little)
    ys = [p.dot(up) for p in B2 + [p for s in S2 for p in s]]; cy = [p.dot(up) for p in C2]
    C2 = [p + up * ((max(ys) + min(ys)) / 2 - (max(cy) + min(cy)) / 2) for p in C2]
    pt.tube(coll, C2, R_BB, bb_mat)
    for end in (C2[0], C2[-1]): pt.sphere(coll, end, 0.75, bb_mat)

pt.tube(coll, B2, R_BB, bb_mat)
for end in (B2[0], B2[-1]): pt.sphere(coll, end, 0.75, bb_mat)
for s in S2:
    pt.tube(coll, s[:3], R_SC, root_mat, resolution=8)   # graft bond + first bond: faint, so the backbone reads through
    pt.tube(coll, s[2:], R_SC, sc_mat, resolution=8)
    pt.sphere(coll, s[2], R_SC, sc_mat)                 # covers the joint between the two tubes
    pt.sphere(coll, s[-1], R_END, sc_mat)

pts = B2 + [p for s in S2 for p in s] + (C2 if a.model == "compare" else [])
cam, c, dist = pt.camera(pts, VIEW, lens=85, margin=1.04)
centre_on_screen(cam, pts, 1.06)

# depth cue: side-chain opacity falls with camera depth, across the brush's own depth range
fwd = -VIEW
depths = [(p - cam.location).dot(fwd) for s in S2 for p in s]
for mat, near, far in ((sc_mat, 0.95, 0.75), (root_mat, 0.45, 0.25)):
    nt = mat.node_tree
    cd, mr = nt.nodes.new("ShaderNodeCameraData"), nt.nodes.new("ShaderNodeMapRange")
    mr.clamp = True
    for k, v in (("From Min", min(depths)), ("From Max", max(depths)), ("To Min", near), ("To Max", far)):
        mr.inputs[k].default_value = v
    nt.links.new(cd.outputs["View Z Depth"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], nt.nodes["Principled BSDF"].inputs["Alpha"])

lo, hi = pt.bounds(pts)
pt.three_point(c, (hi - lo).length)

# Geometry audit: the exact drawn centre-lines. Chain 0 = brush backbone,
# chain 1 = bare coil (compare only), then one chain per side chain (its own
# beads, graft bond excluded, so every listed bond is b_sc = 1.8).
atoms = [("BB", p) for p in B2]
bonds = [(i, i + 1) for i in range(len(B2) - 1)]
chains = [list(range(len(B2)))]
if a.model == "compare":
    o = len(atoms); atoms += [("CL", p) for p in C2]
    bonds += [(o + i, o + i + 1) for i in range(len(C2) - 1)]
    chains.append(list(range(o, o + len(C2))))
for gi, s in enumerate(S2):
    o = len(atoms); atoms += [("SC", p) for p in s[1:]]
    bonds += [(gi, o)] + [(o + k, o + k + 1) for k in range(len(s) - 2)]
    chains.append(list(range(o, o + len(s) - 1)))
pt.dump_geometry(a.out, atoms, bonds, kind="coarse", chains=chains, meta={
    "units": "backbone repeat length b = 2.5 A (one BB/CL bead = one repeat unit)",
    "beads": "BB brush backbone, CL bare linear backbone, SC side-chain bead (bond 1.8 b, graft bond 1.35 b)",
    "chain_order": "0 brush backbone" + (", 1 bare coil" if a.model == "compare" else "") + ", then side chains in graft order",
    "grafting": "z = 1 side chain per backbone repeat unit (Sheiko, Sumerlin & Matyjaszewski 2008)",
    "lp_brush_b": LP_BRUSH, "lp_bare_b": LP_BARE,
    "lp_source": "Lecommandoux et al., Macromolecules 35, 8878 (2002): 110 A brush, 12 A bare, /2.5 A",
    "lp_imposed": "stiffness imposed on the backbone (discrete WLC), not emergent from side chains",
    "side_chain": {"beads": NSC, "bond_b": BS, "graft_bond_b": 1.35,
                   "walk": "self-avoiding growth walk, no angle rule: non-bonded beads >= 1.4 b apart (i to i+2: >= 1.0 b), first step cos >= 0.55 outward",
                   "R2_over_Nb2": {"crowded": round(cs[0], 3), "isolated_control": round(cs_iso[0], 3), "ideal_chain": 1.0},
                   "Rg2_over_R2": {"crowded": round(cs[1], 3), "isolated_control": round(cs_iso[1], 3), "gaussian": 0.167},
                   "measured_over": "side-chain beads only, N = %d bonds of %.1f b" % (NSC - 1, BS)},
    "end_dist_from_backbone_b": {"crowded": round(rend, 3), "isolated_control": round(rend_iso, 3), "ratio": round(ratio, 3)},
    "drawn_radii_b": {"backbone": R_BB, "side_chain": R_SC, "chain_end": R_END},
    "seed": a.seed, "brush_backbone_seed": brush_seed,
    "bare_backbone_seed": typical.seed if a.model == "compare" else None})
pt.render(a.out)
