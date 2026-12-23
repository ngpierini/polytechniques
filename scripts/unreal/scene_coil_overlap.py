# coil-overlap: the same chain at c*/3, at c* and at 3c*. Equal contour length everywhere; 4, 12 and 36 chains in three equal boxes, one coil deep
R, st_, n_, gap = 2.6, .3, 150, .40; W, H = 3 * 2 * R, 4 * 2 * R; q_ = np.random.default_rng(12); xs = (-W - 3.2, 0, W + 3.2)
frame(81, 0.); cam["fstop"] = 2.8; STUDIO(.6)
def grow(c, pull, taken, box):              # self-avoiding coil round c that keeps clear of every chain already there and inside its box
    old = np.vstack(taken) if taken else np.full((1, 3), 1e3); old = old[np.linalg.norm(old - c, axis=1) < 3 * R]; old = old if len(old) else np.full((1, 3), 1e3)
    while True:
        P = [c + q_.normal(size=3) * R * .45]; u = q_.normal(size=3); u /= np.linalg.norm(u); bad = 0
        if np.linalg.norm(old - P[0], axis=1).min() < gap or (abs(P[0] - box[0]) > box[1]).any(): continue
        while len(P) < n_ and bad < 1500:
            d = P[-1] - c; v = u + q_.normal(size=3) * .40 - d * pull * (np.linalg.norm(d) / R) ** 2; v /= np.linalg.norm(v); p = P[-1] + v * st_
            if v @ u > .72 and (abs(p - box[0]) < box[1]).all() and np.linalg.norm(old - p, axis=1).min() > gap and (len(P) < 6 or np.linalg.norm(np.array(P[:-4]) - p, axis=1).min() > gap): P.append(p); u = v
            else:
                bad += 1
                if bad % 25 == 0 and len(P) > 14: P = P[:-10]; u = (P[-1] - P[-2]) / st_
        if len(P) == n_:
            P = np.array(P)
            for _ in range(3): P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4      # takes the small wobble out of the walk
            return P
lat = [V3((i - 1) * 2 * R, 0, (j - 1.5) * 2 * R) for j in range(4) for i in range(3)]
A_ = [V3(-W * .24, 0, H * .30), V3(W * .25, 0, H * .10), V3(-W * .20, 0, -H * .13), V3(W * .22, 0, -H * .33)]
C_ = [V3(x, y, z) for x, y, z in zip(*[a.ravel() for a in np.meshgrid(np.linspace(-1, 1, 4) * (W / 2 - 1.7), (-.8, .9), np.linspace(-1, 1, 5) * (H / 2 - 1.8), indexing="ij")])]; C_ = [c for k, c in enumerate(C_) if k not in (0, 9, 30, 39)]
def rg(P): return math.sqrt(((P - P.mean(0)) ** 2).sum(1).mean())
hero = ("blue", "green", "gold", "violet")
for name, x, cs in (("dilute", xs[0], A_), ("touch", xs[1], lat), ("semi", xs[2], C_)):
    box = (V3(x, 0, 0), V3(W / 2 - .2, R, H / 2 - .2)); got = []
    pick = [0, 1, 2, 3] if name == "dilute" else ([int(np.argmin([np.linalg.norm(c - V3(*t)) for c in cs])) for t in (((-5.2, 0, 2.6), (0, 0, 2.6), (0, 0, -2.6), (5.2, 0, -2.6)) if name == "touch" else ((-2.0, -1, 4.2), (2.0, -1, 4.2), (-2.0, -1, 0), (2.0, -1, -.1)))])
    for k in pick + [k for k in range(len(cs)) if k not in pick]:
        P = grow((cs[k] if name != 'semi' or k not in pick else V3(*((-1.4, -.9, 1.5), (1.4, -.9, 1.7), (-1.3, -.9, -1.5), (1.5, -.9, -1.2))[pick.index(k)])) + V3(x, 0, 0), .16 if name != "semi" else .06 if k in pick else .13, got, box); got.append(P); m = hero[pick.index(k)] if k in pick else ("dim", "dim2", "dim3")[k % 3]; tube(m, spline(P, 5 if k in pick else 3), .16, 14 if k in pick else 9)
    print("PANEL", name, "chains", len(got), "contour", round(np.mean([np.linalg.norm(np.diff(P, axis=0), axis=1).sum() for P in got]), 1), "Rg", round(np.mean([rg(P) for P in got]), 2), "closest", round(min(np.linalg.norm(a[:, None] - b[None], axis=2).min() for i, a in enumerate(got) for b in got[:i]), 2))
    a = np.linspace(0, 2 * np.pi, 200, endpoint=False); s4 = lambda t: np.sign(t) * abs(t) ** .12        # thin rounded frame round each box
    ring = np.stack([x + (W / 2 + 1.2) * s4(np.cos(a)), 0 * a, (H / 2 + 1.2) * s4(np.sin(a))], -1); tube("frame", np.vstack([ring, ring[:1]]), .09, 10)
    for k, P in enumerate(got[:4]): mark("%s_%s" % (name, hero[k]), P.mean(0))
    mark(name + "_top", V3(x, 0, H / 2 + 1.2)); mark(name + "_low", V3(x, 0, -H / 2 - 1.2)); mark(name + "_right", V3(x + W / 2, 0, 0))
mat("blue", (.06, .30, 1.0), .28, 1, .16); mat("green", (.05, .75, .42), .28, 1, .12); mat("gold", (1.0, .50, .06), .28, 1, .10); mat("violet", (.50, .28, 1.0), .28, 1, .12)
for m, c in (("dim", (.045, .09, .21)), ("dim2", (.03, .12, .21)), ("dim3", (.075, .085, .23))): mat(m, c, .45, .5)
mat("frame", (.09, .18, .29), .4, .5)
for L_ in lights: L_["cd"] *= 1.7           # the lamps stand further off: this scene is wider
