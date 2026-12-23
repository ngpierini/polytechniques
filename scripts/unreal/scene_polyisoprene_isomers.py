# trans-1,4-polyisoprene crystal beside loose cis-1,4-polyisoprene chains (1 unit = 1 angstrom); six repeat units in every chain
# trans: carbon positions and cell of beta gutta-percha, Bunn, Proc. R. Soc. A 180 (1942) 40: P2(1)2(1)2(1), a 7.78, b 11.78, c 4.72, four chains
# cis: bonds, angles and torsion states of Faller's polyisoprene force field (arXiv cond-mat/0012391); its two C=C-C angles at the branched carbon trade places, the wider one facing the chain CH2
NU = 6; rad = math.radians; un = lambda v: v / np.linalg.norm(v); dist = lambda a, b: float(np.linalg.norm(a - b))
def tors(a, b, c, d): p, q, r = b - a, c - b, d - c; return math.degrees(math.atan2(np.linalg.norm(q) * p @ np.cross(q, r), np.cross(p, q) @ np.cross(q, r)))
def put(a, b, c, L, th, ph): p, q = un(b - a), un(c - b); n = un(np.cross(p, q)); return c + L * (-math.cos(rad(th)) * q + math.sin(rad(th)) * (math.cos(rad(ph)) * np.cross(n, q) + math.sin(rad(ph)) * n))
def turn(yaw, pitch): c, s, d, t = *(f(rad(yaw)) for f in (math.cos, math.sin)), *(f(rad(pitch)) for f in (math.cos, math.sin)); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, d, -t], [0, t, d]])
# a chain is a list of units [C1 (CH2), C2 (carries the methyl), C3 (CH), C4 (CH2), C5 (CH3)]; C4 joins C1 of the next unit, so every unit points the same way
def hydrogens(U):
    H, B = [], [u[i] for u in U for i in range(4)]
    for k, u in enumerate(U):
        for i in (0, 2, 3):
            j = 4 * k + i; c = u[i]; a = B[j - 1] if j else put(u[2], u[1], c, 1.54, 112, 180); b = B[j + 1] if j + 1 < len(B) else put(u[1], u[2], c, 1.54, 112, 180); w = un(un(c - a) + un(c - b))
            if i == 2: H.append((c, c + 1.09 * w))
            else: q = un(np.cross(c - a, b - c)); H += [(c, c + 1.09 * (math.cos(rad(54)) * w + s * math.sin(rad(54)) * q)) for s in (1, -1)]
        H += [(u[4], put(u[2], u[1], u[4], 1.09, 110.5, p)) for p in (0, 120, 240)]
    return H
def cis(q):
    P = [V3(0, 0, 0), V3(1.515, 0, 0)]; P.append(P[1] + 1.338 * V3(-math.cos(rad(124.4)), math.sin(rad(124.4)), 0)); skew = lambda: q.choice([-1, 1]) * q.normal(110, 8)
    P.append(put(*P[-3:], 1.50, 128.7, 0))
    for k in range(NU - 1):
        P.append(put(*P[-3:], 1.55, 112.7, skew())); P.append(put(*P[-3:], 1.515, 114.5, q.choice([180, 63, -63]) + q.normal(0, 7))); P.append(put(*P[-3:], 1.338, 124.4, skew())); P.append(put(*P[-3:], 1.50, 128.7, 0))
    P = np.array(P); return [np.vstack([u, put(u[3], u[2], u[1], 1.51, 120.2, 180)]) for u in P.reshape(NU, 4, 3)]
def tight(U):                              # closest approach of carbons five or more bonds apart
    A = np.vstack(U); n = np.array([[4 * k, 4 * k + 1, 4 * k + 2, 4 * k + 3, 4 * k + 2] for k in range(NU)]).ravel(); return min(dist(A[i], A[j]) for i in range(len(A)) for j in range(i) if abs(n[i] - n[j]) > 4)
a_, b_, c_ = 7.78, 11.78, 4.72; F = np.array([[-.074, .110, .676], [0, .146, .960], [0, .074, 1.177], [.074, .110, 1.462]])
SYM = [lambda p: p, lambda p: V3(.5, 0, .5) + p * (-1, -1, 1), lambda p: V3(.5, .5, 0) + p * (1, -1, -1), lambda p: V3(0, .5, .5) + p * (-1, 1, -1)]
bundle = []; M = turn(-15, 10); MID = V3(-13.6, 0, 0)
for s in range(4):
    for i in range(-1, 3):
        for j in range(-2, 3):
            f = np.array([SYM[s](p) for p in F]) + (i, j, 0); m = f.mean(0); x, y = m[0] * a_, m[1] * b_
            if not (-1 < x < 5 and abs(y - 5.9) < 8.5): continue
            f = f - (0, 0, round(m[2])); up = 1 if s < 2 else -1; U = [np.array([[p[2] * c_, -p[0] * a_, p[1] * b_] for p in f + (0, 0, up * (k - (NU - 1) / 2))]) for k in range(NU)]
            U = [np.vstack([u, put(u[3], u[2], u[1], 1.51, 124.4, 0)]) for u in U]      # methyl set in the plane of its double bond; Bunn's own position is a little off it
            bundle.append([(u - (0, -1.9, 5.9)) @ M.T + MID for u in U])
def clear(U, others): A = np.vstack(U); return min([np.linalg.norm(A[:, None] - np.vstack(o)[None], axis=2).min() for o in others] or [9])
coils = []; q = np.random.default_rng(5); SPOT = [V3(14, -2, 5.5), V3(17, 0, -6.5), V3(21, 6, 2)]
for spot in SPOT:
    while True:
        U = cis(q); A = np.vstack(U); w = np.linalg.svd(A - A.mean(0), full_matrices=False)[2]; w[2] *= np.sign(np.linalg.det(w)); g = q.uniform(0, 360); G = np.array([[math.cos(g), 0, math.sin(g)], [0, 1, 0], [-math.sin(g), 0, math.cos(g)]]) @ w[[0, 2, 1]] * (1, 1, 1)
        if np.linalg.det(G) < 0: G = np.diag([1, -1, 1]) @ G
        U = [(u - A.mean(0)) @ G.T + spot for u in U]; A = np.vstack(U); e = dist(U[0][0], U[-1][3])
        if tight(U) > 3.7 and e < 14 and np.ptp(A[:, 0]) < 19 and np.ptp(A[:, 2]) < 14 and clear(U, coils) > 3.7 and A[:, 0].min() > 4.5 and A[:, 0].max() < 30 and abs(A[:, 2]).max() < 13.5: coils.append(U); break
stick = lambda m, a, b, r, n=12: tube(m, np.linspace(a, b, 3), r, n, False)
def draw(U):
    for k, u in enumerate(U):
        for i in range(5): sphere("carbon", u[i], .44, 18)
        w = un(np.cross(u[0] - u[1], u[2] - u[1])); w = un(np.cross(w, u[2] - u[1]))      # the two lines of the double bond lie in its plane
        for s in (1, -1): stick("double", u[1] + .28 * s * w, u[2] + .28 * s * w, .23, 16)
        for i, j in ((0, 1), (2, 3)): stick("bond", u[i], u[j], .19)
        stick("bond", u[1], u[4], .19)
        if k: stick("bond", U[k - 1][3], u[0], .19)
    for c, h in hydrogens(U): stick("hydrogen", c, h, .09, 8); sphere("hydrogen", h, .25, 12)
    for e, d in ((U[0][0], put(U[0][2], U[0][1], U[0][0], 1.0, 112, 180)), (U[-1][3], put(U[-1][1], U[-1][2], U[-1][3], 1.0, 112, 180))): tube("bond", np.linspace(e, d, 5), np.linspace(.19, .1, 5), 10)      # the chain goes on
for name, group, want in (("trans", bundle, 180), ("cis", coils, 0)):
    for U in group: draw(U)
    D = [tors(*u[:4]) for U in group for u in U]; ME_ = [tors(u[4], u[1], u[2], u[3]) for U in group for u in U]; bad = max(abs((d - want + 180) % 360 - 180) for d in D); assert bad < 6 and all(abs((m - want) % 360 - 180) < 12 for m in ME_), (name, bad, ME_[:3])
    ang = lambda a, b, c: math.degrees(math.acos(un(a - b) @ un(c - b))); u, v = group[0][0], group[0][1]
    print("CHECK %s: %d chains x %d units; C1-C2=C3-C4 dihedral %s; off %.1f at most; methyl to C4 %s" % (name, len(group), NU, sorted({round(abs(d)) for d in D}), bad, sorted({round(abs(m)) for m in ME_})))
    print("  bonds 1-2 %.2f 2=3 %.2f 3-4 %.2f 4-1' %.2f 2-5 %.2f; angles 1-2-3 %.0f 2-3-4 %.0f 3-4-1' %.0f 4-1'-2' %.0f; end to end %s" % (dist(u[0], u[1]), dist(u[1], u[2]), dist(u[2], u[3]), dist(u[3], v[0]), dist(u[1], u[4]), ang(u[0], u[1], u[2]), ang(*u[1:4]), ang(u[2], u[3], v[0]), ang(u[3], v[0], v[1]), sorted({round(dist(U[0][0], U[-1][3]), 1) for U in group})))
    links = [dist(U[k][3], U[k + 1][0]) for U in group for k in range(NU - 1)]; assert all(1.45 < l < 1.62 for l in links); print("  head to tail: all %d links join C4 to the next C1, methyl always on C2; closest carbons of two chains %.2f" % (len(links), min(clear(U, [o for o in group if o is not U]) for U in group)))
frame(88, 0, dx=-2.6); cam["fstop"] = 2.0
for n, U in (("trans", bundle[0]), ("cis", coils[0])): A = np.vstack(U); mark(n + "_x0", A[A[:, 0].argmin()]); mark(n + "_x1", A[A[:, 0].argmax()])
for n, g in (("bundle", bundle), ("coils", coils)): A = np.vstack([np.vstack(U) for U in g]); mark(n + "_low", A[A[:, 2].argmin()]); mark(n + "_top", A[A[:, 2].argmax()])
for n, g in (("T", bundle), ("C", coils)):
    for i, U in enumerate(g):
        for k, u in enumerate(U): u[1][1] < 0 and mark("dbl_%s%d_%d" % (n, i, k), (u[1] + u[2]) / 2)
mat("carbon", (.10, .11, .13), .3, 1); mat("bond", (.30, .33, .38), .35, .8); mat("double", (1.0, .50, .06), .28, 1, .3); mat("hydrogen", (.82, .88, 1.0), .35, .8, .03); STUDIO(.8)
