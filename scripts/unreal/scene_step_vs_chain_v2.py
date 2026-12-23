# v2: six shallow dishes on one table seen at a slant, chains as fine cords. Step growth (top, behind) and chain growth (bottom) at the same three conversions, 120 monomer units in every box; units 1 = 18.9 px on the page
NU, CONV, BEAD, STEP = 120, (.30, .70, .95), .27, .50
q = np.random.default_rng(11)
def step_run():                            # one batch followed through time: bonds close in random order, so every earlier box is a real past of the later ones
    order = q.permutation(NU - 1)          # a cut line of units has Flory's statistics (Odian eq. 2-88) without rings
    return [np.diff(np.concatenate([[-1], np.setdiff1d(np.arange(NU - 1), order[:round(p * NU)]), [NU - 1]])) for p in CONV]
want = [[NU * (1 - p) ** 2 * p ** (x - 1) for x in (1, 2, 3)] for p in CONV]      # expected monomers, dimers, trimers
step = min((step_run() for _ in range(4000)), key=lambda B: sum(abs((b == x).sum() - w[x - 1]) for b, w in zip(B, want) for x in (1, 2, 3)) + .15 * abs(B[2].max() - 46))      # a typical draw, not a freak one; 46 = mean longest of six
def couple(total, n):                      # n chains ended by coupling, each two geometric halves (Odian eq. 3-189), average 20
    while True:
        c = q.geometric(.1, (n, 2)).sum(1)
        if c.sum() == total: return c
dead = [couple(36, 2), couple(48, 2), couple(30, 2)]; chain = [np.concatenate(dead[:k + 1]) for k in range(3)]
chain = [np.concatenate([c, np.ones(NU - c.sum(), int)]) for c in chain]
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rope.py"), encoding="utf-8").read())
W, H, UNIT = 11.0, 11.0, .47
xs, ys = (-12.0, 0, 12.0), (6.9, -6.9)      # table coordinates: x right, y away, z up
w = V3(1, .3, 1)
def place(sizes, seed):
    q = np.random.default_rng(seed); hx, hz = W / 2 - .75, H / 2 - .75; taken = np.zeros((0, 3)); out = []
    inside = lambda p: (p[0] / hx) ** 2 + (p[2] / hz) ** 2 < 1 and 0 < p[1] < 1.3
    for n in sorted(sizes, reverse=True):
        for t_ in range(6000):
            P = [V3(q.uniform(-hx, hx), q.uniform(0, 1.3), q.uniform(-hz, hz))]; d = q.normal(size=3) * (1, .4, 1); d /= np.linalg.norm(d); gap = .95 if t_ < 1500 else .8 if t_ < 3500 else .62
            clear = lambda p, own: (not len(taken) or (np.linalg.norm((taken - p) * w, axis=1) > gap).all()) and all(np.linalg.norm((o - p) * w) > .66 for o in own)
            if not (inside(P[0]) and clear(P[0], [])): continue
            while len(P) < n:
                for _ in range(30):
                    e = d + q.normal(size=3) * .38 * V3(1, .3, 1) - (P[-1] / V3(hx, 9, hz)) ** 3 * .5; e /= np.linalg.norm(e); p = P[-1] + e * UNIT
                    if e @ d > .5 and inside(p) and clear(p, P[:-2]): P.append(p); d = e; break
                else: break
            if len(P) == n: break
        else: return None
        P = np.array(P); taken = np.vstack([taken, P]); out.append(P)
    return out
def dish(c, sizes, seed):                  # laid out flat (x, height, y), then set on the table
    out = next(o for o in (place(sizes, seed + 1000 * k) for k in range(60)) if o); lay = lambda P: c + np.asarray(P)[:, [0, 2, 1]] + V3(0, 0, .30)
    for i, P in enumerate(out):
        if len(P) == 1: p = lay(P)[0]; bean("mono", p, V3(math.cos(i), math.sin(i), 0), .23, 1.2, 12)
        else: P = lay(P); e = lambda a, b: a + (a - b) * .5; rope(spline(np.vstack([e(P[0], P[1]), P[1:-1], e(P[-1], P[-2])]) if len(P) > 2 else np.array([e(P[0], P[1]), P.mean(0), e(P[1], P[0])]), 8), ["best" if i == 0 else "chain"] * len(P), .25 if i == 0 else .215, .45, 6, 10)
    lathe("dish", [(0, -.16), (5.35, -.16), (5.55, -.05), (5.62, .62), (5.55, .70), (5.46, .62), (5.34, .04), (0, 0.0)], c, n=128)
view((0, -23, 43), (0, -.5, 0), 44, 2.8, (0, 0, .4))
PT = []
for k, (x, p) in enumerate(zip(xs, CONV)):
    for nm, y, S_ in (("step", ys[0], step[k]), ("chain", ys[1], chain[k])):
        S_ = np.sort(S_)[::-1]; assert S_.sum() == NU; assert nm == "chain" or len(S_) == round(NU * (1 - p)); c = S_[S_ > 1]; assert nm == "step" or c.sum() == round(p * NU); assert S_[0] == dict(step=(6, 13, 49), chain=(19, 27, 27))[nm][k]
        dish(V3(x, y, 0), S_, 100 * k + (nm == "step")); print("COUNT", nm, p, S_[:8].tolist(), "molecules", len(S_), "monomer", (S_ == 1).sum()); PT += [("%s%d_back" % (nm, k), V3(x, y + 5.6, .5)), ("%s%d_front" % (nm, k), V3(x, y - 5.6, 0)), ("%s%d_left" % (nm, k), V3(x - 5.6, y, .5)), ("%s%d_right" % (nm, k), V3(x + 5.6, y, .5))]
fit(18, 32, 662, 376); [mark(k, p) for k, p in PT]
add("table", [(-400, -60, -.17), (400, -60, -.17), (400, 400, -.17), (-400, 400, -.17)], [(0, 1, 2), (0, 2, 3)])
mat("mono", GREEN, .3, .9, .10); mat("chain", BLUE, .3, .9, .14); mat("best", GOLD, .3, .9, .16); mat("dish", (.10, .22, .42), .4, .8); mat("table", (.010, .022, .050), .6, .2); STUDIO(.6)
