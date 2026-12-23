# v2: fine tapering branches, small ends and a near camera, so the inside has depth. A dendrimer from generation 0 to 4: four arms at the core, every end becomes a branch point with two new ends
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
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rope.py"), encoding="utf-8").read())
K = 2.75; ZL = (-3.6, -2.9, -2.0, -1.0, 0); gap = .9; ends = []; PT = []
wid = 2 * RAD * K + .5; tot = wid.sum() + 4 * gap; x = -tot / 2; D_ = 46; view((3, -D_, 2.4), (0, 0, -.9), D_ * 36 / (tot + 3.2), 1.2, (0, -2.0, 0), .44)
TH = (.19, .15, .115, .09, .07)            # each generation finer than the one it grows from
for g in range(5):
    c = V3(x + wid[g] / 2, 0, ZL[g]); x += wid[g] + gap; D, par = tree(g); P = [c + turn(d, .5 + g * .4, .35) * RAD[s] * K for s, d in enumerate(D)]
    sphere("core", c, .30, 30)
    for s in range(g + 1):
        for i, p in enumerate(P[s]):
            a = P[s - 1][par[s][i]] if s else c; m_ = (a + p) / 2; u = a - c if s else p - c; bend = m_ + (unit(u) * np.linalg.norm(p - a) * .20 if s else 0) + q.normal(size=3) * .08
            w = spline([a, bend, p], 10); tube("shell%d" % s, w, np.linspace(TH[s - 1] if s else .22, TH[s], len(w)), 14)
            if s == g: sphere("end", p, .27, 26)
        if s < g: assert (np.bincount(par[s + 1]) == 2).all()
    E_ = P[-1]; n = len(E_); ends.append(n); assert n == 4 * 2 ** g and len(np.unique(E_.round(4), axis=0)) == n
    PT += [("G%d" % g, c), ("G%d low" % g, c - V3(0, 0, RAD[g] * K + .3))]
print("ENDS", ends); fit(16, 12, 664, 232); [mark(k, p) for k, p in PT]
mat("core", (.88, .93, 1.0), .3, 1, .05); mat("end", GOLD, .28, .9, .14)
for s, col in enumerate(((.04, .16, .95), (.05, .42, 1.0), (.04, .62, .78), (.05, .75, .42), (.55, .72, .10))): mat("shell%d" % s, col, .3, .9, .10)
STUDIO(.6)
