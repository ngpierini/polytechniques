# Polymer chain conformations, rendered headless in Blender.
#
#   blender -b -P scripts/blender/chain_models.py -- --model pe --out <path-without-ext> [--check]
#
# --check prints the derived geometry (fibre repeats, helix symmetry, coil
# statistics) and asserts it against the literature, without rendering.
#
# Every model is built from internal coordinates - bond length, bond angle and
# backbone torsion - with the natural-extension reference frame (Parsons et
# al., J. Comput. Chem. 2005, 26, 1063), so shapes are crystallographic, not
# drawn by eye. Torsions use the IUPAC convention (trans = 180 deg).
#
#   pe    Polyethylene planar zigzag, all trans. C-C 1.54 A, C-C-C 112 deg,
#         C-H 1.09 A. Bunn, Trans. Faraday Soc. 1939, 35, 482 (orthorhombic PE,
#         fibre repeat c = 2.55 A; the model gives 2.553 A, measured over five
#         repeats so it tests the torsions, not just the bond angle). C14 with
#         CH3 ends, viewed ~56 deg off the zigzag-plane normal so both H of
#         every CH2 show.
#   ipp   Isotactic polypropylene, alpha form: 3_1 helix (TG)3, identity period
#         6.50 A. Natta & Corradini, Nuovo Cimento Suppl. 1960, 15, 40.
#         C-C-C 114 deg, trans torsion 180 deg; the gauche torsion is solved
#         (not guessed) so the screw is exactly 3-fold - it lands near the
#         textbook 60 deg - and the resulting identity period is asserted
#         against 6.50 +/- 0.1 A (model: 6.499 A). Methyls on alternate
#         backbone carbons, all with the same configuration (isotactic), on the
#         outside of the helix (methyl C 2.20 A from the axis; the inward site
#         would sit at 1.67 A). The idealised (180, 60) geometry leaves a 1.98 A
#         methine-H...methyl-H contact, asserted > 1.9 A. Rendered heavy-atom
#         only (H omitted, methyl carbons enlarged and violet), 9 monomers =
#         3 turns: side view (left; turned 48 deg about the helix axis and
#         24 deg about the vertical so no two spheres eclipse, worst projected
#         overlap 0.23 of a diameter) and a view down the axis (right),
#         orthographic at one scale, joined by an unlabelled axis line/dot.
#         Rendered 1600x600: the pair is ~4.5:1, so 16:9 would be half empty.
#   ptfe  PTFE below 19 C: 13_6 helix (13 CF2 in 6 turns, repeat 16.8 A).
#         Bunn & Howells, Nature 1954, 174, 549; Clark & Muus, Z. Kristallogr.
#         1962, 117, 119. C-C 1.54 A, C-C-C 116 deg, C-F 1.35 A; one uniform
#         torsion solved so the screw is exactly 13/6 (~17 deg off trans), and
#         the repeat asserted against 16.8 A. Drawn space-filling with van der
#         Waals radii C 1.70, F 1.47 A (Bondi, J. Phys. Chem. 1964, 68, 441),
#         26 CF2 = two 13_6 repeats (one full turn of the slow F stripes).
#         Matte F with an AO-darkened base colour, low ambient and a raking key
#         (upper left, ~57 deg elevation, fill ~1:3) so the helical grooves shade.
#   coil  Unperturbed polyethylene from the rotational isomeric state model of
#         Jernigan & Flory, J. Chem. Phys. 1969, 50, 4165/4178 (after Abe,
#         Jernigan & Flory, JACS 1966, 88, 631): C-C 1.53 A, C-C-C 112 deg,
#         states t (180) and g+/g- (+/-60 from cis, i.e. +/-120 from trans),
#         sigma = 0.543 at 140 C, with the pentane g+g-/g-g+ pairs EXCLUDED
#         (omega = 0 instead of JF's 0.087): those pairs put C(i)...C(i+4) at
#         ~2.5 A, a steric clash in any drawing. Sampled as an exact first-order
#         Markov chain from the statistical-weight matrix U (conditional
#         probabilities from its dominant eigenvector), plus a uniform +/-8 deg
#         libration about each state. The C_inf this sampler gives, by the
#         exact transfer-matrix sum over the same Markov chain and libration,
#         is 7.38 (trans fraction 0.61; omega = 0.087 would give 6.84), inside
#         the experimental range 6.7 (Flory, 413 K) to 7.4 (Rubinstein & Colby
#         Table 2.1); --check confirms it by Monte Carlo. C(k) = <R^2(k)>/(k l^2)
#         approaches C_inf like 1/k, so it is NOT flat from k = 50: the ideal
#         ensemble gives C(50) 6.56, C(100) 6.97, C(200) 7.17, C(300) 7.24,
#         C(2999) 7.36. C(50) < 6.7 is that finite-k approach, not a defect.
#         Atoms more than 4 bonds apart are kept >= 3.0 A apart (the drawn tube
#         diameter 2.8 A + 0.2), with backtracking, so the tube never passes
#         through itself. That hard core is a drawing constraint (excluded
#         volume, as in a good solvent) and swells C(k) a few % beyond k ~ 100:
#         60 hard-core chains give C(50) 6.72, C(100) 7.20, C(200) 7.39, C(300)
#         7.45 (--check prints it). The displayed chain is therefore selected:
#         the seed is the first whose OWN C(k) lies in 6.7-7.6 at k = 100, 200, 300, 500
#         (>= 6.5 at k = 50), whose R^2 and Rg^2 sit within 10 % of the ideal
#         means (C_n 7.36), whose gyration-tensor ratios l1/l3, l2/l3 are within
#         25 % of the random-walk averages 11.7 : 2.7 : 1 (Solc, J. Chem. Phys.
#         1971, 55, 335) and l1/l2 within 15 % of 4.3: a typical theta/melt coil
#         in size, shape and internal scaling (seed 12870: C(k) 6.70, 6.89, 7.22,
#         6.91, 7.36 at k = 50-500; C_n 7.44, R 228 A, Rg 97 A, Rg^2/R^2 0.18;
#         10.7 : 2.6 : 1; also in the geom.json meta).
#         The camera looks ~37 deg
#         between the shortest and middle principal axes (projected aspect
#         ~1.6-2:1), not down the shortest, which would overstate the elongation;
#         of the four (arbitrary) PCA axis-sign choices it takes the one that
#         hides the end beads least, then shifts and zooms the lens so the
#         projected chain is centred and fills ~86 % of the frame.
#         3000 C atoms ~ 280 Kuhn segments (b = C_inf l / cos(theta/2) = 13.6 A).
#         Drawn as a tube (radius 1.4 A) along the bond-averaged backbone,
#         coloured green -> blue -> violet along the contour (schematic in
#         thickness and colour only); amber beads mark the two chain ends and a
#         thin amber line joins them (the end-to-end vector R).
#
# Final renders (1600x900, iPP 1600x600, 160 samples; --search prints the next passing coil seed):
#   blender -b -P chain_models.py -- --model <m> --samples 160 --out <dir>/<name>
#   pe -> chain-pe-zigzag, ipp -> chain-ipp-helix, ptfe -> chain-ptfe-helix,
#   coil -> chain-random-coil; copy only the .webp to assets/renders/.
# Every render also writes <out>.geom.json (common.dump_geometry) for geometry_check.py:
# the rendered coordinates (iPP: side view, heavy atoms; coil: the atomistic chain in the tube's frame).
# Substituents (H, F, CH3) are placed tetrahedrally on every backbone carbon,
# end carbons included (ends are CH3 / CF3).

import sys, os, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as pt
import bpy
from mathutils import Vector, Matrix

a = pt.args(lambda ap: (ap.add_argument("--model", default="pe"), ap.add_argument("--n", type=int, default=0),
                        ap.add_argument("--check", action="store_true"),
                        ap.add_argument("--search", action="store_true"),
                        ap.add_argument("--phase", type=float, default=48.0), ap.add_argument("--yaw", type=float, default=24.0)))
if a.model == "ipp" and a.height == 900: a.height = 600   # the side + axial pair is ~4.5:1; 16:9 would be half empty
if a.model == "coil" and a.seed == 7: a.seed = 12870    # first seed from 1 passing the coil checks below (--search --seed 1, ~1 in 13000)

def place(p1, p2, p3, bond, angle_deg, torsion_deg):
    """Atom bonded to p3 at `bond`, angle p2-p3-new, torsion p1-p2-p3-new."""
    ang, tor = math.radians(angle_deg), math.radians(torsion_deg)
    bc = (p3 - p2).normalized()
    n = (p2 - p1).cross(bc).normalized()
    m = n.cross(bc)
    d = Vector((-bond * math.cos(ang), bond * math.sin(ang) * math.cos(tor), bond * math.sin(ang) * math.sin(tor)))
    return p3 + bc * d.x + m * d.y + n * d.z

def dihedral(p1, p2, p3, p4):
    b1, b2, b3 = p2 - p1, p3 - p2, p4 - p3
    n1, n2 = b1.cross(b2), b2.cross(b3)
    return math.degrees(math.atan2(b2.normalized().dot(n1.cross(n2)), n1.dot(n2)))

def substituents(prev, cur, nxt, length):
    """The two tetrahedral positions left on cur once prev and nxt are bonded."""
    u1, u2 = (prev - cur).normalized(), (nxt - cur).normalized()
    d = -(u1 + u2).normalized(); nrm = u1.cross(u2).normalized()
    h = math.radians(54.75)
    return [cur + (d * math.cos(h) + nrm * math.sin(h)) * length,
            cur + (d * math.cos(h) - nrm * math.sin(h)) * length]

def backbone(n, angle, tors, bond):
    """n real atoms plus one virtual atom at each end (P[0], P[n+1])."""
    ang = math.radians(angle)
    P = [Vector((0, 0, 0)), Vector((bond, 0, 0)), Vector((bond, 0, 0)) + Vector((-math.cos(ang), math.sin(ang), 0)) * bond]
    for i in range(3, n + 2):
        P.append(place(P[i - 3], P[i - 2], P[i - 1], bond, angle, tors(i)))
    return P

def screw(P, i, k):
    """Screw relating atoms i..i+2 to i+k..i+k+2: (rotation deg, rise A)."""
    def frame(a, b, c):
        e1 = (c - b).normalized(); e2 = (a - b); e2 = (e2 - e1 * e2.dot(e1)).normalized()
        return Matrix((e1, e2, e1.cross(e2))).transposed()
    R = frame(*P[i + k:i + k + 3]) @ frame(*P[i:i + 3]).transposed()
    q = R.to_quaternion()
    t = P[i + k + 1] - R @ P[i + 1]
    ang = math.degrees(q.angle)
    return min(ang, 360 - ang), abs(t.dot(q.axis))

def solve(f, lo, hi, target):
    flo = f(lo) - target
    for _ in range(60):
        mid = (lo + hi) / 2; fm = f(mid) - target
        if (fm > 0) == (flo > 0): lo, flo = mid, fm
        else: hi = mid
    return (lo + hi) / 2

# ---- PE coil: Jernigan-Flory RIS as an exact Markov chain -------------------
SIGMA, OMEGA = 0.543, 0.0                # omega 0: no g+g- pentane pairs (JF 0.087), see header
STATES = [180.0, 60.0, -60.0]           # t, g+, g-
def ris_conditional():
    U = [[1, SIGMA, SIGMA], [1, SIGMA, SIGMA * OMEGA], [1, SIGMA * OMEGA, SIGMA]]
    v = [1.0, 1.0, 1.0]                  # dominant right eigenvector by power iteration
    for _ in range(500):
        w = [sum(U[i][j] * v[j] for j in range(3)) for i in range(3)]
        lam = max(w); v = [x / lam for x in w]
    return [[U[i][j] * v[j] / (lam * v[i]) for j in range(3)] for i in range(3)]
PCOND = ris_conditional()

def coil(n, rng, avoid=None):
    """RIS chain of n atoms (C-C 1.53, 112 deg). avoid=d rejects any atom
    within d of an atom more than 4 bonds back (grid hash), with backtracking."""
    P = backbone(3, 112.0, lambda i: 180.0, 1.53)[1:4]   # three real atoms to start
    S = [0, 0]                                         # state of each torsion placed so far
    grid = {}
    def key(p): return (int(p.x // 5), int(p.y // 5), int(p.z // 5))
    if avoid:
        for i, p in enumerate(P): grid.setdefault(key(p), []).append(i)   # seed atoms too, or the chain can regrow through them
    def clash(p, idx):
        kx, ky, kz = key(p)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for j in grid.get((kx + dx, ky + dy, kz + dz), ()):
                        if j < idx - 4 and (P[j] - p).length < avoid: return True
        return False
    tries = 0
    while len(P) < n:
        s = rng.choices((0, 1, 2), weights=PCOND[S[-1]])[0]
        p = place(P[-3], P[-2], P[-1], 1.53, 112.0, STATES[s] + rng.uniform(-8, 8))
        if avoid and clash(p, len(P)):
            tries += 1
            if tries > 30:                                 # back off a few atoms and regrow
                for _ in range(min(6, len(P) - 3)):
                    q = P.pop(); S.pop(); grid[key(q)].remove(len(P))
                tries = 0
            continue
        tries = 0
        P.append(p); S.append(s)
        if avoid: grid.setdefault(key(p), []).append(len(P) - 1)
    return P

def shape(P):
    """Principal moments of the gyration tensor, largest first."""
    import numpy as np
    X = np.array([tuple(p) for p in P]); X -= X.mean(0)
    return sorted(np.linalg.eigvalsh(X.T @ X / len(X)), reverse=True)

def r2_rg2(P):
    c = sum(P, Vector()) / len(P)
    return (P[-1] - P[0]).length_squared, sum((p - c).length_squared for p in P) / len(P)

# ---- build ------------------------------------------------------------------
M = a.model
chk = []
if M == "pe":
    N = a.n or 14; ANG, BOND = 112.0, 1.54
    tors = lambda i: 180.0
    P = backbone(N, ANG, tors, BOND)
    chk += [("C-C-C-C torsion", dihedral(*P[1:5]), 180.0, 0.01),
            # over 5 repeats (10 bonds), so it tests every torsion, not just the bond angle
            ("fibre repeat c / A (Bunn 2.55), |P11-P1|/5", (P[11] - P[1]).length / 5, 2.55, 0.02)]
elif M == "ipp":
    N = a.n or 19; ANG, BOND = 114.0, 1.54          # 9 CH(CH3) = 3 turns (CH3 caps at both ends)
    g = solve(lambda x: screw(backbone(8, ANG, lambda i: 180.0 if i % 2 else x, BOND), 2, 2)[0], 40.0, 80.0, 120.0)
    tors = lambda i: 180.0 if i % 2 else g
    P = backbone(N, ANG, tors, BOND)
    rot, rise = screw(P, 2, 2)
    print(f"iPP: solved gauche torsion {g:.2f} deg")
    chk += [("screw per monomer / deg", rot, 120.0, 0.01),
            ("identity period / A (Natta 6.50)", 3 * rise, 6.50, 0.12),
            ("gauche torsion / deg (textbook 60)", g, 60.0, 6.0)]
elif M == "ptfe":
    N = a.n or 26; ANG, BOND = 116.0, 1.54           # 2 x 13 CF2
    target = 360.0 - 2 * 360.0 * 6 / 13              # per two atoms, 332.3 deg == -27.7 deg
    t = solve(lambda x: screw(backbone(8, ANG, lambda i: x, BOND), 2, 2)[0], 175.0, 150.0, target)
    tors = lambda i: t
    P = backbone(N, ANG, tors, BOND)
    rot, rise = screw(P, 2, 2)
    print(f"PTFE: solved torsion {t:.2f} deg ({180 - t:.2f} off trans)")
    chk += [("rotation per CF2 / deg (13_6: 166.15)", (360 - rot) / 2, 360 * 6 / 13, 0.01),
            ("repeat 13 CF2 / A (Clark 16.8)", 13 * rise / 2, 16.8, 0.25)]
elif M == "coil":
    N = a.n or 3000
    import numpy as np
    RAD = 1.4                                          # drawn tube radius, A
    # ideal C_n at n = 2999 for this sampler (sigma 0.543, omega 0, +/-8 deg libration),
    # from the exact transfer-matrix sum (C_inf 7.38); --check confirms it by Monte Carlo.
    CN = 7.36
    def ck(P, k):                                      # <R^2(k)>/(k l^2) over every window of k bonds
        X = np.array([tuple(p) for p in P]); d = X[k:] - X[:-k]
        return float((d * d).sum(1).mean()) / (k * 1.53 ** 2)
    KS = (50, 100, 200, 300, 500)
    if a.check:
        ens = lambda n, m, avoid=None: sum(r2_rg2(coil(n, random.Random(9000 + k), avoid))[0] for k in range(m)) / m / ((n - 1) * 1.53 ** 2)
        chk += [("ideal C_n, n=%d, 800 chains (exact 7.36; MC error ~3%%)" % (N - 1), ens(N, 800), CN, 0.5)]
        hc = [coil(N, random.Random(9000 + k), 2 * RAD + 0.2) for k in range(60)]
        print("coil: hard-core (3.0 A) ensemble, 60 chains: " + ", ".join(f"C({k}) {sum(ck(q, k) for q in hc) / len(hc):.2f}" for k in KS)
              + f", C_n {sum(r2_rg2(q)[0] for q in hc) / len(hc) / ((N - 1) * 1.53 ** 2):.2f}  (ideal 6.56, 6.97, 7.17, 7.24, 7.36)")
    R2m = CN * (N - 1) * 1.53 ** 2; Rg2m = R2m / 6
    seed = a.seed
    while True:
        P = coil(N, random.Random(seed), avoid=2 * RAD + 0.2)
        R2, Rg2 = r2_rg2(P)
        lam = shape(P)
        if (abs(R2 / R2m - 1) < 0.10 and abs(Rg2 / Rg2m - 1) < 0.10
                and abs(lam[0] / lam[2] / 11.7 - 1) < 0.25 and abs(lam[1] / lam[2] / 2.7 - 1) < 0.25
                and abs(lam[0] / lam[1] / 4.3 - 1) < 0.15):
            CK = {k: ck(P, k) for k in KS}
            if CK[50] >= 6.5 and all(6.7 <= CK[k] <= 7.6 for k in KS[1:]): break
        if a.search: print("reject", seed, flush=True)
        seed += 1
    print(f"coil: gyration-tensor ratios {lam[0] / lam[2]:.1f} : {lam[1] / lam[2]:.1f} : 1 (random-walk mean 11.7 : 2.7 : 1)")
    if a.search: print("FOUND", seed, flush=True); sys.exit(0)
    print("coil: this chain's C(k): " + ", ".join(f"C({k}) {v:.2f}" for k, v in CK.items()))
    print(f"coil: seed {seed}, R = {R2 ** .5:.0f} A (ideal rms {R2m ** .5:.0f}), Rg = {Rg2 ** .5:.1f} A (ideal rms {Rg2m ** .5:.1f}), R^2/Rg^2 = {R2 / Rg2:.2f} (ideal 6)")

for name, val, want, tol in chk:
    print(f"CHECK {name}: {val:.3f} (want {want} +/- {tol})")
    assert abs(val - want) <= tol, name
if a.check: sys.exit(0)

# ---- atoms ------------------------------------------------------------------
atoms, bonds = [], []
def add(el, pos, to=None):
    atoms.append((el, pos))
    if to is not None: bonds.append((to, len(atoms) - 1))
    return len(atoms) - 1

if M != "coil":
    C = P[1:N + 1]
    for p in C: add("C", p)
    bonds += [(i, i + 1) for i in range(N - 1)]
    # helix axis: centroids of the first and last full repeats lie on it
    rep = {"pe": 2, "ipp": 6, "ptfe": 13}[M]
    c0 = sum(C[:rep], Vector()) / rep; c1 = sum(C[-rep:], Vector()) / rep
    ax = (c1 - c0).normalized()
    def radius(p): v = p - c0; return (v - ax * v.dot(ax)).length
    sub_el, L = ("F", 1.35) if M == "ptfe" else ("H", 1.09)
    # iPP: of the two tetrahedral sites, the methyl takes the one outside the
    # helix (the other clashes); the same choice on every unit = isotactic.
    out = 0
    if M == "ipp":
        s = substituents(P[1], C[1], P[3], 1.53)
        out = 0 if radius(s[0]) > radius(s[1]) else 1
        print(f"iPP: candidate methyl radii {radius(s[0]):.2f} / {radius(s[1]):.2f} A; backbone {radius(C[1]):.2f} A")
    for i in range(N):
        prev, nxt = P[i], P[i + 2]
        s = substituents(prev, C[i], nxt, L)
        for e in ([prev] if i == 0 else []) + ([nxt] if i == N - 1 else []):
            add(sub_el, C[i] + (e - C[i]).normalized() * L, i)      # CH3 / CF3 ends
        if M == "ipp" and i % 2 and 0 < i < N - 1:
            sm = substituents(prev, C[i], nxt, 1.53)
            me = add("Cm", sm[out], i)
            add("H", s[1 - out], i)
            for tor in (60.0, 180.0, 300.0):                          # staggered methyl H
                add("H", place(prev, C[i], atoms[me][1], 1.09, 109.5, tor), me)
        else:
            for p in s: add(sub_el, p, i)
    pts0 = [p for _, p in atoms]
    q = ax.rotation_difference(Vector((1, 0, 0)))
    mid = (c0 + c1) / 2
    atoms = [(e, q @ (p - mid)) for e, p in atoms]
    if M == "ipp":
        mr = min(radius(pts0[i]) for i, (e, _) in enumerate(atoms) if e == "Cm")
        print(f"iPP: methyl C radius from axis {mr:.2f} A")
        owner = {j: i for i, j in bonds}
        H = [k for k, (e, _) in enumerate(atoms) if e == "H"]
        hh = min((atoms[i][1] - atoms[j][1]).length for i in H for j in H if i < j and owner[i] != owner[j])
        print(f"CHECK closest non-geminal H...H: {hh:.2f} A (vdW contact 2.4)")
        assert hh > 1.9      # idealised (180, 60) model: 1.98 A methine-H...methyl-H; real crystals relax this

# ---- scene ------------------------------------------------------------------
sc = pt.scene(a)
coll = pt.collection()

def turn(points, axis, deg):
    R = Matrix.Rotation(math.radians(deg), 3, axis)
    return [R @ p for p in points]

def draw(atoms, bonds, radii=None, colours=None, bond_r=0.12):
    """Ball-and-stick (or space-filling when bonds is empty) with per-element
    colour/radius overrides, e.g. the iPP methyl carbon 'Cm'."""
    radii, colours = radii or {}, colours or {}
    for el, p in atoms:
        r = radii.get(el, pt.RADIUS.get(el, 0.4))
        m = pt.material("atom_" + el, colours[el], 0.30, 0.3) if el in colours else pt.atom_material(el)
        pt.sphere(coll, p, r, m)
    bm = pt.material("bond", pt.PALETTE["bond"], 0.45, 0.1)
    for i, j in bonds:
        pt.cylinder(coll, atoms[i][1], atoms[j][1], bond_r, bm)

def ortho_camera(points, direction, margin=1.08, pad=0.8):
    """Orthographic camera framing points padded by `pad` (the largest drawn atom radius)."""
    lo, hi = pt.bounds(points); centre = (lo + hi) / 2
    d = Vector(direction).normalized()
    cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"
    cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
    cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = (-d).to_track_quat("-Z", "Y")
    rot = cam.rotation_quaternion.to_matrix(); right, up = rot.col[0], rot.col[1]
    xs = [(p - centre).dot(right) for p in points]; ys = [(p - centre).dot(up) for p in points]
    aspect = sc.render.resolution_x / sc.render.resolution_y
    w = max(max(xs) - min(xs) + 2 * pad, (max(ys) - min(ys) + 2 * pad) * aspect) * margin
    cd.ortho_scale = w
    cd.shift_x = (max(xs) + min(xs)) / 2 / w; cd.shift_y = (max(ys) + min(ys)) / 2 / w
    cam.location = centre + d * 200; cd.clip_end = 1000
    return centre

els = [e for e, _ in atoms] if M != "coil" else []
if M == "pe":
    pts = turn([p for _, p in atoms], "Z", 18)           # rising diagonal across the frame
    atoms = list(zip(els, pts))
    draw(atoms, bonds)
    geom = (atoms, bonds, {"model": "PE planar zigzag, all trans, C14 with CH3 ends", "units": "angstrom",
            "built_to": {"C-C": 1.54, "C-H": 1.09, "C-C-C": 112.0, "torsion": 180.0, "fibre_repeat_c": 2.55},
            "source": "Bunn, Trans. Faraday Soc. 1939, 35, 482"})
    # ~56 deg off the zigzag-plane normal: both H of every CH2 clear their carbon
    cam, c, dist = pt.camera(pts, (0.0, -1.5, 1.0), lens=85, margin=1.10)
    lo, hi = pt.bounds(pts); pt.three_point(c, (hi - lo).length)
elif M == "ipp":
    # Hydrogens omitted so the 3-fold symmetry is not lost in clutter; methyl
    # carbons drawn larger (violet) as united-atom CH3 markers.
    keep = [k for k, (e, _) in enumerate(atoms) if e != "H"]
    idx = {k: n for n, k in enumerate(keep)}
    hv = [atoms[k] for k in keep]; hb = [(idx[i], idx[j]) for i, j in bonds if i in idx and j in idx]
    els = [e for e, _ in hv]; base = [p for _, p in hv]
    R = {"C": 0.52, "Cm": 0.78}; COL = {"Cm": pt.PALETTE["violet"]}
    # Side view (left) and view down the helix axis (right), orthographic, same
    # scale. The side view is turned PHASE about the helix axis and YAW about
    # the vertical so no two spheres eclipse (overlap printed below).
    PHASE, YAW = a.phase, a.yaw
    side = turn(turn(base, "X", PHASE), "Z", YAW)
    def overlap(pts):          # worst projected sphere overlap, as a fraction of the smaller diameter
        w = 0
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                ri, rj = R[els[i]], R[els[j]]
                d = math.hypot(pts[i].x - pts[j].x, pts[i].z - pts[j].z)
                w = max(w, (ri + rj - d) / (2 * min(ri, rj)))
        return w
    print(f"iPP: side view worst sphere overlap {overlap(side):.2f} of a diameter (phase {PHASE}, yaw {YAW})")
    end = turn(base, "Z", -90)                      # helix axis now along the line of sight (+Y)
    pad = R["Cm"]
    sx = [p.x for p in side]; W = (max(sx) - min(sx) + 2 * pad) / 0.58     # side view spans 4-62 % of the width
    left = min(sx) - pad - 0.04 * W
    ex = [p.x for p in end]; dx = left + 0.825 * W - (max(ex) + min(ex)) / 2   # axial view centred at 82.5 %
    zc = lambda q: (max(p.z for p in q) + min(p.z for p in q)) / 2
    zs, ze = zc(side), zc(end)
    side = [p - Vector((0, 0, zs)) for p in side]; end = [p + Vector((dx, 0, -ze)) for p in end]
    print(f"iPP: axial view spans {(min(ex) + dx - pad - left) / W:.2f}-{(max(ex) + dx + pad - left) / W:.2f} of the width; "
          f"side view height {(max(p.z for p in side) - min(p.z for p in side) + 2 * pad) / (W * a.height / a.width):.2f} of the frame")
    nb = len(hv)
    geom = (list(zip(els, side)), hb, {"model": "iPP alpha form 3_1 helix (TG)3, 9 monomers, side view as rendered",
            "units": "angstrom", "note": "heavy atoms only, as rendered (H built but omitted); 'Cm' = methyl carbon; "
            "the axial view is the same coordinates turned -90 deg about Z and shifted",
            "built_to": {"C-C": BOND, "C-H": 1.09, "C-C-C": ANG, "torsions": [180.0, round(g, 3)], "identity_period": 6.50},
            "source": "Natta & Corradini, Nuovo Cimento Suppl. 1960, 15, 40"})
    draw(list(zip(els, side)) + list(zip(els, end)), hb + [(i + nb, j + nb) for i, j in hb], radii=R, colours=COL, bond_r=0.17)
    # unlabelled link between the views: the helix axis through the side view, its end-on dot in the axial view
    axm = pt.material("axis", pt.PALETTE["bond"], 0.5, 0.0, alpha=0.5)
    u = Matrix.Rotation(math.radians(YAW), 3, "Z") @ Vector((1, 0, 0)); L = (max(sx) - min(sx)) / 2 / u.x + 0.6
    pt.cylinder(coll, u * -L - Vector((0, 0, zs)), u * L - Vector((0, 0, zs)), 0.05, axm)
    pt.sphere(coll, Vector((dx, min(p.y for p in end) - 1.0, -ze)), 0.16, axm)
    c = ortho_camera([Vector((left, 0, 0)), Vector((left + W, 0, 0))], (0.0, -1.0, 0.0), margin=1.0, pad=0.0)
    pt.three_point(Vector((left + W / 2, 0, 0)), W * 0.6)
elif M == "ptfe":
    pts = turn([p for _, p in atoms], "Y", -24)
    atoms = list(zip(els, pts))
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.18   # low ambient so the grooves shade
    def ao_material(name, hexcol, rough, spec):
        """Matte-ish surface whose colour darkens in contact crevices (AO), so
        the helical grooves between F rows read without a caption."""
        m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = spec
        b.inputs["Coat Weight"].default_value = 0.0
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 1.6
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = 0.22
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1.0; mix.inputs[6].default_value = (*pt.srgb(hexcol), 1)
        nt.links.new(ao.outputs["AO"], mr.inputs["Value"]); nt.links.new(mr.outputs["Result"], mix.inputs[7])
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
        return m
    MAT = {"F": ao_material("F_ao", pt.PALETTE["F"], 0.55, 0.2), "C": ao_material("C_ao", pt.PALETTE["C"], 0.45, 0.3)}
    geom = (atoms, bonds, {"model": "PTFE 13_6 helix, 26 CF2 (two repeats), space-filling (bonds not drawn)",
            "units": "angstrom", "vdw_radii_drawn": {"C": 1.70, "F": 1.47},
            "built_to": {"C-C": BOND, "C-F": 1.35, "C-C-C": ANG, "torsion": round(t, 3), "repeat_13_CF2": 16.8},
            "source": "Bunn & Howells, Nature 1954, 174, 549; Clark & Muus, Z. Kristallogr. 1962, 117, 119"})
    for el, p in atoms: pt.sphere(coll, p, {"C": 1.70, "F": 1.47}[el], MAT[el])
    c = ortho_camera(pts, (0.0, -1.0, 0.12), margin=1.18, pad=1.47)
    lo, hi = pt.bounds(pts); s_ = (hi - lo).length
    def area(name, off, energy, size, rgb=(1, 1, 1)):
        Lt = bpy.data.lights.new(name, "AREA"); Lt.energy = energy * s_ * s_; Lt.size = size * s_; Lt.color = rgb
        o = bpy.data.objects.new(name, Lt); o.location = c + Vector(off) * s_
        o.rotation_mode = "QUATERNION"; o.rotation_quaternion = (-Vector(off)).normalized().to_track_quat("-Z", "Y")
        sc.collection.objects.link(o)
    # key rakes along the rod from the upper left at ~57 deg elevation; fill ~1:3; rim from behind
    area("key", (-0.6, -0.5, 1.2), 16.0, 0.35, (1.0, 0.97, 0.93))
    area("fill", (1.2, -1.0, -0.1), 3.5, 1.0, (0.86, 0.91, 1.0))
    area("rim", (0.2, 1.4, 0.8), 6.0, 0.6, (1.0, 0.95, 0.9))
elif M == "coil":
    import numpy as np
    S = [(P[i] + 2 * P[i + 1] + P[i + 2]) / 4 for i in range(0, len(P) - 2, 2)]   # chain path, zigzag averaged out
    S = [P[0]] + S + [P[-1]]
    X = np.array([tuple(p) for p in S]); c0 = X.mean(0); X -= c0
    w, V = np.linalg.eigh(X.T @ X)                     # principal axes, ascending
    X = X @ V[:, [2, 0, 1]]                            # longest -> x, shortest -> y (depth), middle -> z
    S = [Vector(r) for r in X]
    # the atomistic chain in the same frame as the drawn tube (tube = its bond-averaged path)
    PA = (np.array([tuple(p) for p in P]) - c0) @ V[:, [2, 0, 1]]
    geom = ([("C", Vector(r)) for r in PA], [(i, i + 1) for i in range(len(P) - 1)],
            {"model": "unperturbed PE, RIS first-order Markov chain, united-atom backbone C (no H)", "units": "angstrom",
             "seed": seed, "drawn_as": "tube radius %.1f A along (P[i]+2P[i+1]+P[i+2])/4, every 2nd atom; same frame" % RAD,
             "built_to": {"C-C": 1.53, "C-C-C": 112.0, "states": STATES, "libration_deg": 8.0, "sigma": SIGMA,
                          "omega": OMEGA, "C_inf": 7.38, "hard_core_A": 2 * RAD + 0.2},
             "note": "omega 0: pentane g+g- pairs excluded (JF 0.087 gives C_inf 6.84). C_inf 7.38 is this sampler's "
                     "exact transfer-matrix value; ideal C(k) rises as 1/k towards it: C(50) 6.56, C(100) 6.97, "
                     "C(200) 7.17, C(300) 7.24. The 3.0 A hard core (no tube self-intersection) swells the ensemble, "
                     "so the seed was selected for its own C(k) in 6.7-7.6 at k = 100-500 (>= 6.5 at k = 50) and R^2, Rg^2 within 10 % of ideal.",
             "chain_C_k": {str(k): round(v, 3) for k, v in CK.items()},
             "kuhn_length_A": 13.6, "kuhn_segments": 280,
             "source": "Jernigan & Flory, J. Chem. Phys. 1969, 50, 4165; Abe, Jernigan & Flory, JACS 1966, 88, 631"})
    ob = pt.tube(coll, S, RAD, pt.material("coil", pt.PALETTE["primary"]), resolution=6)
    ob.data.use_fill_caps = False
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.convert(target="MESH")
    ob = bpy.context.object; me = ob.data
    at = me.attributes.new("cf", "FLOAT", "POINT")
    nv = len(me.vertices); at.data.foreach_set("value", [i / (nv - 1) for i in range(nv)])
    m = bpy.data.materials.new("coilgrad"); m.use_nodes = True
    nt = m.node_tree; bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.32; bsdf.inputs["Coat Weight"].default_value = 0.35
    attr = nt.nodes.new("ShaderNodeAttribute"); attr.attribute_name = "cf"
    ramp = nt.nodes.new("ShaderNodeValToRGB"); el = ramp.color_ramp.elements
    el[0].color = (*pt.srgb(pt.PALETTE["accent_dark"]), 1); el[1].color = (*pt.srgb(pt.PALETTE["violet"]), 1)
    mid = el.new(0.5); mid.color = (*pt.srgb(pt.PALETTE["primary"]), 1)
    nt.links.new(attr.outputs["Fac"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    me.materials.clear(); me.materials.append(m)
    em = pt.material("ends", pt.PALETTE["amber"], 0.3, 0.3)
    pt.sphere(coll, S[0], 3.6, em); pt.sphere(coll, S[-1], 3.6, em)
    pt.cylinder(coll, S[0], S[-1], 0.6, em)
    # view ~37 deg between the shortest (y) and middle (z) principal axes, not
    # straight down the shortest one, which would exaggerate the elongation
    # PCA axis signs are arbitrary, so of the four sign choices take the one that hides the end beads least
    def hidden(v):                                     # tube points in front of either bead, within bead + tube radius
        return sum(1 for B in (S[0], S[-1]) for p in S if (p - B).dot(v) > 0 and ((p - B) - v * (p - B).dot(v)).length < 3.6 + RAD)
    VIEW = min((Vector((0.25 * sx, -1.0 * sy, 0.75 * sy)).normalized() for sx in (1, -1) for sy in (1, -1)), key=hidden)
    print(f"coil: view {tuple(round(x, 2) for x in VIEW)}, {hidden(VIEW)} tube points in front of the end beads")
    rgt, upv = (lambda m: (m.col[0], m.col[1]))((-VIEW).to_track_quat("-Z", "Y").to_matrix())   # camera right/up, as pt.camera
    px = [p.dot(rgt) for p in S]; py = [p.dot(upv) for p in S]
    print(f"coil: projected aspect {(max(px) - min(px)) / (max(py) - min(py)):.2f} : 1")
    cam, c, dist = pt.camera(S, VIEW, lens=85, margin=1.07, dof=0.01)     # f-stop in A-scaled scene; shallow enough to keep the ends and core sharp
    cam.data.dof.focus_distance = dist
    cam.data.clip_end = 2 * dist                        # a big coil sits > 1000 A away; the default clip cut it off
    # pt.camera centres the 3-D bounding box; centre the PROJECTED extent instead (lens shift, in units of the frame width)
    tan_h = 36 / 2 / 85
    pr = [((p - cam.location).dot(rgt), (p - cam.location).dot(upv), (p - cam.location).dot(-VIEW)) for p in S]
    fx = [x / z / (2 * tan_h) for x, _, z in pr]; fy = [y / z / (2 * tan_h) for _, y, z in pr]
    zoom = 0.86 / max(max(fx) - min(fx), (max(fy) - min(fy)) * a.width / a.height)   # fill 86 % of the tighter dimension
    cam.data.lens = 85 * zoom                          # same viewpoint, so perspective and focus are unchanged
    cam.data.shift_x, cam.data.shift_y = zoom * (max(fx) + min(fx)) / 2, zoom * (max(fy) + min(fy)) / 2
    print(f"coil: lens {cam.data.lens:.1f} mm, shift {cam.data.shift_x:.3f}, {cam.data.shift_y:.3f}; projected extent "
          f"{zoom * (max(fx) - min(fx)):.2f} x {zoom * (max(fy) - min(fy)) * a.width / a.height:.2f} of the frame")
    lo, hi = pt.bounds(S); pt.three_point(c, (hi - lo).length)
atoms_g, bonds_g, meta_g = geom
pt.dump_geometry(a.out, atoms_g, bonds_g, "atomistic", chains=[list(range(N))], meta=meta_g)   # backbone C come first
pt.render(a.out)
