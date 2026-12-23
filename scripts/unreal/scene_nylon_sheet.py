# nylon 6,6, alpha form (1 unit = 1 angstrom): two hydrogen-bonded sheets, four flat extended chains each
# cell: a 4.9, b 5.4, c 17.2; 48.5, 77, 63.5 deg (Bunn and Garner 1947); planar trans chain, zigzag plane = hydrogen-bond plane
un = lambda v: v / np.linalg.norm(v); dist = lambda a, b: float(np.linalg.norm(a - b)); rad = math.radians
angle = lambda a, b, c: math.degrees(math.acos(un(a - b) @ un(c - b)))
KIND = ["N"] + ["C"] * 6 + ["N", "K"] + ["C"] * 4 + ["K"]      # one repeat unit; K = carbonyl carbon
LEN = {"CC": 1.53, "CN": 1.46, "KN": 1.33, "CK": 1.52}; ANG = dict(C=112, N=122, K=115.5)      # standard amide and alkane values
NR = 5; el = KIND * NR; P = [V3(0, 0, 0)]; h = 0.
for i in range(1, len(el)):                # planar zigzag: turns alternate left and right
    if i > 1: h += (-1) ** (i - 1) * rad(180 - ANG[el[i - 1]])
    P.append(P[-1] + LEN["".join(sorted(el[i - 1] + el[i]))] * V3(math.cos(h), 0, math.sin(h)))
P = np.array(P); c_ = un(P[28] - P[14]); P = P @ np.array([[c_[0], 0, -c_[2]], [0, 1, 0], [c_[2], 0, c_[0]]])      # chain axis onto x
C_ = P[28][0] - P[14][0]; assert abs(P[28][2] - P[14][2]) < 1e-9
atoms, bonds, ids = [], [], {}            # (element, position, backbone index)
for i in range(1, len(el) - 1):
    atoms.append((el[i], P[i], i)); me = ids[i] = len(atoms) - 1; o = un(2 * P[i] - P[i - 1] - P[i + 1])
    if i > 1: bonds.append((ids[i - 1], me))
    if el[i] == "C":
        for s in (1, -1): atoms.append(("H", P[i] + 1.09 * (math.cos(rad(54.75)) * o + s * math.sin(rad(54.75)) * V3(0, 1, 0)), i)); bonds.append((me, len(atoms) - 1))
    elif el[i] == "N": atoms.append(("HN", P[i] + 1.01 * o, i)); bonds.append((me, len(atoms) - 1))
    else: atoms.append(("O", P[i] + 1.23 * o, i)); bonds.append((me, len(atoms) - 1))
mid = P[28:42].mean(0); atoms = [(e, p - mid, i) for e, p, i in atoms]
a_ = V3(0, 0, 4.9 * math.sin(rad(77))); a_[0] = 4.9 * math.cos(rad(77)); bx = 5.4 * math.cos(rad(48.5)); bz = (4.9 * 5.4 * math.cos(rad(63.5)) - a_[0] * bx) / a_[2]; b_ = V3(bx, math.sqrt(5.4 ** 2 - bx ** 2 - bz ** 2), bz)
def hb(a):                                 # each N-H takes the nearest O of the two neighbors in the sheet: (N, O, neighbor, N...O, H...O, N-H...O, C=O...H)
    out = []
    for e, p, i in atoms:
        if e == "HN": _, s, k, q = min(((dist(p, q + s * a), s, k, q + s * a) for f, q, k in atoms if f == "O" for s in (1, -1)), key=lambda z: z[0]); n = atoms[ids[i]][1]; out.append((i, k, s, dist(n, q), dist(p, q), angle(n, p, q), angle(atoms[ids[k]][1] + s * a, q, p), p, q))
    return out
# the picture's x may run along +c or -c: only one sense lets the shear bring H to O
best = min((1, -1), key=lambda s: np.mean([r[3] for r in hb(a_ * V3(s, 1, 1))])); a_ = a_ * V3(best, 1, 1); b_ = b_ * V3(best, 1, 1)
rows = [r for r in hb(a_) if 6 < r[0] < len(el) - 7]; up = [r for r in rows if r[2] == 1]      # the ends lack partners only because the drawing stops
print("CELL repeat %.2f A, sheet spacing %.2f, shear per chain %.2f" % (C_, b_[1], a_[0]))
for r in rows: print("HBOND N%d-H -> O%d chain %+d  N...O %.2f  H...O %.2f  N-H...O %.0f  C=O...H %.0f" % r[:7])
assert all(2.8 <= r[3] <= 3.0 and r[5] > 165 for r in rows) and len({(r[1], r[2]) for r in rows}) == len(rows)      # every N-H points at an O of its own
def turn(a, k): c, s = math.cos(rad(a)), math.sin(rad(a)); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]] if k == "x" else [[c, -s, 0], [s, c, 0], [0, 0, 1]])
R_ = turn(9, "x") @ turn(-13, "z"); NC = 4; put = lambda p, r, s: R_ @ (p + (r - (NC - 1) / 2) * a_ + s * b_)
SIZE = dict(C=(.36, 20), K=(.36, 20), N=(.40, 22), O=(.42, 22), H=(.20, 12), HN=(.24, 16)); NAME = dict(C="carbon", K="carbon", N="nitrogen", O="oxygen", H="hydrogen", HN="hydrogen")
for s in (0, 1):
    m = lambda n: n if s == 0 else n + "_back"
    for r in range(NC):
        W = [put(p, r, s) for e, p, i in atoms]; seen = [abs(w[0]) < 23 for w in W]
        for (e, p, i), w, ok in zip(atoms, W, seen):
            if ok: sphere(m(NAME[e]), w, *SIZE[e])
        for i, j in bonds:
            if seen[i] and seen[j]: light_ = "H" in atoms[j][0]; tube(m("link" if light_ else "carbon"), np.linspace(W[i], W[j], 3), .085 if light_ else .15, 12, False)
        for q in hb(a_):
            r2 = r + q[2]
            if not 0 <= r2 < NC: continue
            A_, B_ = put(q[7], r, s), put(q[8], r, s)
            if abs(A_[0]) < 23:
                for u in np.linspace(.23, .73, 5): sphere(m("hbond"), A_ + u * (B_ - A_), .112, 14)
mat("carbon", (.13, .145, .17), .3, 1); mat("nitrogen", (.03, .16, .95), .28, 1, .1); mat("oxygen", (.85, .03, .02), .28, 1, .06); mat("hydrogen", (.80, .86, .95), .35, .8); mat("link", (.55, .62, .74), .35, .8); mat("hbond", (1.0, .50, .06), .4, .3, 1.6)
for n_, c in (("carbon", (.02, .045, .09)), ("nitrogen", (.015, .05, .24)), ("oxygen", (.17, .015, .03)), ("hydrogen", (.05, .10, .18)), ("link", (.04, .08, .15))): mat(n_ + "_back", c, .5, .3)
mat("hbond_back", (.55, .25, .03), .5, .2, .3)
frame(62, 0, f=64); cam["fstop"] = 1.6; STUDIO(.6)
for r in range(NC):
    for q in up:
        if q[0] in (35, 21, 49) and r < NC - 1: mark("hb_r%d_N%d" % (r, q[0]), put((q[7] + q[8]) / 2, r, 0)); mark("N", put(q[7], r, 0)); mark("O", put(q[8], r, 0))
    mark("chain%d" % r, put(V3(0, 0, 0), r, 0)); mark("back%d" % r, put(V3(0, 0, 0), r, 1))
