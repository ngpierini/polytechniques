# One nucleus makes one spherulite: a seed crystal, the sheaf it fans into, the filled sphere, and two neighbours that met. All cut in half so the nucleus shows.
def ribbon(m, a, d, r0, r1, ph, hw=.17, bend=.02):
    a, d = V3(*a), V3(*d); d = d / np.linalg.norm(d); n_ = max(6, int((r1 - r0) * 9)); s = np.linspace(r0, r1, n_); side = np.cross(d, V3(.3, .2, .93)); side /= np.linalg.norm(side); nn = np.cross(d, side); b = rng.normal(size=2) * bend
    c = a + np.outer(s, d) + np.outer((s - r0) ** 2 * b[0], side) + np.outer((s - r0) ** 2 * b[1], nn); th = 2 * np.pi * s / 2.2 + ph; w = np.cos(th)[:, None] * side + np.sin(th)[:, None] * nn; t_ = np.cross(d, w); ht = .045
    v = np.stack([c + w * hw + t_ * ht, c - w * hw + t_ * ht, c - w * hw - t_ * ht, c + w * hw - t_ * ht], 1).reshape(-1, 3); f = np.vstack([np.asarray(grid(None, n_, 4)), [(0, 2, 1), (0, 3, 2), (4 * n_ - 4, 4 * n_ - 3, 4 * n_ - 2), (4 * n_ - 4, 4 * n_ - 2, 4 * n_ - 1)]]); add(m, v, f)
F3 = ("fib1", "fib2", "fib3")
def ball(c, R, wall=0, n=520, sheaf=None):      # wall: x distance (signed) of the flat boundary with a neighbour; sheaf: half-angle of the bundle, None for a full sphere
    D_ = fib(n); D_ = D_[D_[:, 1] > -.02]; ring = [V3(math.cos(q), .015 * rng.normal(), math.sin(q)) for q in np.linspace(0, 2 * np.pi, 150, endpoint=False)]
    for k, d in enumerate(list(D_) + ring):
        if sheaf is not None and math.acos(min(1, abs(d[0]))) > sheaf: continue
        lvl = k % 12; r0 = .25 if lvl == 0 else R * .22 if lvl < 3 else R * .42 if lvl < 7 else R * .62; r1 = R * rng.uniform(.96, 1.0)      # branches start further out, so the filling stays even
        if wall and d[0] * np.sign(wall) > 1e-6: r1 = min(r1, abs(wall) / abs(d[0]) - .06)
        if r1 - r0 > .35: ribbon(F3[k % 3], V3(*c), V3(*d) + rng.normal(size=3) * .02, r0, r1, rng.uniform(-.35, .35), bend=.0 if wall else .015)
    sphere("nucleus", V3(*c) + V3(0, -.12, 0), .42, 32)
X = (-18.4, -11.4, -1.9)
for k in range(5): ribbon(F3[k % 3], (X[0], 0, (k - 2) * .16), (1, 0, 0), -1.25, 1.25, .2 * k, .26, 0)      # the seed: a small stack of lamellae
sphere("nucleus", (X[0], -.12, 0), .42, 32)
ball((X[1], 0, 0), 3.1, sheaf=math.radians(40), n=1500); ball((X[2], 0, 0), 4.5, n=1100)
G = 3.05; C4 = 12.6; ball((C4 - G, 0, 0), 4.7, wall=G, n=1000); ball((C4 + G, 0, 0), 4.7, wall=-G, n=1000)
mat("fib1", (.05, .30, .95), .36, .7, .05); mat("fib2", (.12, .50, 1.0), .36, .7, .05); mat("fib3", (.35, .70, 1.0), .36, .7, .05); mat("nucleus", (1.0, .50, .06), .3, .8, .7)
frame(62, .4); cam.update(at=(0, -62, 7), to=(0, 0, .2)); cam.update(fstop=4, aspect=.45); STUDIO(.6)
for n_, p_ in (("seed", (X[0], 0, 0)), ("sheaf", (X[1], 0, 0)), ("sphere", (X[2], 0, 0)), ("pair", (C4, 0, 0)), ("wall_top", (C4, 0, 3.6)), ("low", (X[2], 0, -4.5)), ("top", (X[2], 0, 4.5)), ("n4a", (C4 - G, 0, 0)), ("n4b", (C4 + G, 0, 0))): mark(n_, p_)
