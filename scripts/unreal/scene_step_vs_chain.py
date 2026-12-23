# step growth (top) and chain growth (bottom) at the same three conversions, 120 monomer units in every box; units 1 = 18.9 px on the page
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
W, H, xs, zs = 11.0, 8.0, (-11.75, 0, 11.75), (4.45, -5.25); w = V3(1, .3, 1)      # depth counts for less, so little hides behind something else
def place(sizes, seed):
    q = np.random.default_rng(seed); hx, hz = W / 2 - .95, H / 2 - .8; taken = np.zeros((0, 3)); out = []
    inside = lambda p: abs(p[0]) < hx and abs(p[2]) < hz and 0 < p[1] < 2.6
    for n in sorted(sizes, reverse=True):
        for t_ in range(6000):
            P = [V3(q.uniform(-hx, hx), q.uniform(0, 2.6), q.uniform(-hz, hz))]; d = q.normal(size=3) * (1, .4, 1); d /= np.linalg.norm(d); gap = .95 if t_ < 1500 else .8 if t_ < 3500 else .62
            clear = lambda p, own: (not len(taken) or (np.linalg.norm((taken - p) * w, axis=1) > gap).all()) and all(np.linalg.norm((o - p) * w) > .66 for o in own)
            if not clear(P[0], []): continue
            while len(P) < n:
                for _ in range(30):
                    e = d + q.normal(size=3) * .5 * V3(1, .5, 1) - (P[-1] / V3(hx, 9, hz)) ** 3 * .5; e /= np.linalg.norm(e); p = P[-1] + e * STEP
                    if e @ d > .5 and inside(p) and clear(p, P[:-2]): P.append(p); d = e; break
                else: break
            if len(P) == n: break
        else: return None
        P = np.array(P); taken = np.vstack([taken, P]); out.append(P)
    return out
def hidden(out):                           # how many units of the chains lie in front of one another as seen by the camera
    A = np.vstack([P[:, [0, 2]] for P in out if len(P) > 4]); i = np.concatenate([np.arange(len(P)) + 1000 * k for k, P in enumerate(out) if len(P) > 4]); return ((np.linalg.norm(A[:, None] - A[None], axis=2) < .75) & (abs(i[:, None] - i[None]) > 2)).sum()
def box(c, sizes, seed):
    out = min((o for o in (place(sizes, seed + 1000 * k) for k in range(14)) if o), key=hidden); print("HIDDEN", hidden(out))
    for i, P in enumerate(out):
        m = "mono" if len(P) == 1 else "best" if i == 0 else "chain"
        for p in P: sphere(m, c + p, BEAD, 15 if m != "chain" else 13)
        if len(P) > 1: tube(m, c + spline(P, 4), .19, 8, False)
    a = np.linspace(0, 2 * np.pi, 48, endpoint=False); s_ = lambda v: np.sign(v) * np.abs(v) ** .18      # rounded slab behind and its rim
    R_ = np.stack([W / 2 * s_(np.cos(a)), 0 * a, H / 2 * s_(np.sin(a))], -1); R_ = np.vstack([R_, R_[:1]]) + c + V3(0, 3.2, 0)
    tube("rim", spline(R_, 4), .07, 8, False); t = np.array([[0, i, (i + 1) % 48] for i in range(1, 48)]); add("plate", R_[:48] + V3(0, .05, 0), t)
for k, (x, p) in enumerate(zip(xs, CONV)):
    for nm, z, S_ in (("step", zs[0], step[k]), ("chain", zs[1], chain[k])):
        S_ = np.sort(S_)[::-1]; assert S_.sum() == NU; assert nm == "chain" or len(S_) == round(NU * (1 - p)); c = S_[S_ > 1]
        assert nm == "step" or c.sum() == round(p * NU)
        print("COUNT %s p=%.2f units %d molecules %d (1/(1-p)=%.2f, mean %.2f) monomer %d longest %d polymer mean %.1f sizes %s" % (nm, p, S_.sum(), len(S_), 1 / (1 - p), S_.mean(), (S_ == 1).sum(), S_[0], c.mean(), c.tolist()))
        box(V3(x, 0, z), S_, 100 * k + (nm == "step"))
mat("mono", (.05, .75, .42), .3, .9, .10); mat("chain", (.06, .30, 1.0), .3, .9, .14); mat("best", (1.0, .50, .06), .3, .9, .16); mat("rim", (.10, .22, .42), .4, .8); mat("plate", (.010, .022, .050), .6, .2)
frame(72, 0, dx=0); cam["lens"] = 72; cam["fstop"] = 4; STUDIO(.6)
for x in xs: [mark("%s %.0f" % (n, x), (x - W / 2, 0, z + H / 2)) for n, z in (("step", zs[0]), ("chain", zs[1]))]
mark("low", (0, 0, zs[1] - H / 2))
