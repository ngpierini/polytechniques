# a dendrimer from generation 0 to 4: four arms at the core, every end becomes a branch point with two new ends
# radii are half the measured widths of PAMAM dendrimers with an ethylenediamine core: 15, 22, 29, 36, 45 angstrom, so the five are to scale with each other
RAD = np.array([15, 22, 29, 36, 45]) / 20; K = 2.62; q = np.random.default_rng(5); gap = 1.15       # nm -> units
unit = lambda v: v / np.linalg.norm(v, axis=-1, keepdims=True)
def tree(g):                               # directions of every node, shell by shell, pushed apart while each stays near its parent
    D, par = [unit(np.array([[1, 1, 1], [-1, -1, 1], [-1, 1, -1], [1, -1, -1]], float))], [np.zeros(4, int)]
    for _ in range(g): n = len(D[-1]); par.append(np.repeat(np.arange(n), 2)); D.append(unit(np.repeat(D[-1], 2, 0) + q.normal(size=(2 * n, 3)) * .12))
    for _ in range(900):
        for s in range(g + 1):
            d = D[s][:, None] - D[s][None]; F = (d / (np.linalg.norm(d, axis=2)[..., None] ** 3 + 1e-3)).sum(1) / len(D[s]) ** 1.5 * 7
            if s: F += 1.2 * (D[s - 1][par[s]] - D[s])
            if s < g: F += .6 * (D[s + 1].reshape(-1, 2, 3).mean(1) - D[s])
            D[s] = unit(D[s] + .05 * F)
    return D, par
def turn(v, a, b): ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b); v = v @ np.array([[ca, sa, 0], [-sa, ca, 0], [0, 0, 1]]); return v @ np.array([[1, 0, 0], [0, cb, sb], [0, -sb, cb]])
wid = 2 * RAD * K + .84; tot = wid.sum() + 4 * gap; x = -tot / 2; ends = []; frame(70, -.7); cam.update(lens=70 * 36 / (tot + 3), aspect=.44, fstop=3.0)
for g in range(5):
    c = V3(x + wid[g] / 2, 0, 0); x += wid[g] + gap; D, par = tree(g); P = [c + turn(d, .5 + g * .4, .35) * RAD[s] * K for s, d in enumerate(D)]
    sphere("core", c, .46, 30)
    for s in range(g + 1):
        for i, p in enumerate(P[s]):
            a = P[s - 1][par[s][i]] if s else c; m_ = (a + p) / 2; o = m_ - c; o = o + q.normal(size=3) * .16
            u = a - c if s else p - c; bend = m_ + (unit(u) * np.linalg.norm(p - a) * .16 if s else 0) + q.normal(size=3) * .09
            tube("shell%d" % s, spline([a, bend, p], 9), .17 if s else .20, 14, False)
            sphere("end" if s == g else "shell%d" % s, p, .42 if s == g else .23, 26 if s == g else 16)
        if s < g: assert (np.bincount(par[s + 1]) == 2).all()
    E_ = P[-1]; n = len(E_); ends.append(n); assert n == 4 * 2 ** g and len(np.unique(E_.round(4), axis=0)) == n
    dd = np.linalg.norm(E_[:, None] - E_[None], axis=2) + 99 * np.eye(n); print("G%d ends %d branch points %d radius %.2f nm, area per end %.2f nm2, closest ends %.2f units" % (g, n, sum(len(p) for p in P[:-1]), RAD[g], 4 * np.pi * RAD[g] ** 2 / n, dd.min()))
    mark("G%d" % g, c); mark("G%d low" % g, c - V3(0, 0, RAD[g] * K + .42))
print("ENDS", ends)
mat("core", (.88, .93, 1.0), .3, 1, .05); mat("end", (1.0, .50, .06), .28, .9, .14)
for s, col in enumerate(((.04, .16, .95), (.05, .42, 1.0), (.04, .62, .78), (.05, .75, .42), (.55, .72, .10))): mat("shell%d" % s, col, .3, .9, .10)
STUDIO(.6)
