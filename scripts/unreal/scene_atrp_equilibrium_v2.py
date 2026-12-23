# ATRP, redrawn in depth: R-Br + Cu(I)/L <=> radical + Br-Cu(II)/L. One chain awake up front, seven capped by bromine behind and beside it; every chain the same length to within 6 %
r, st = .15, .30
def grow(end, d, c, R, n, seed):           # self-avoiding coil grown back from its live end into a ball at c, so the end always reaches out
    q = np.random.default_rng(seed); end, c = V3(*end), V3(*c); d = V3(*d) / np.linalg.norm(d); P = [end]; u = -d; tries = 0
    while len(P) < n:
        far = c - P[-1]; L = np.linalg.norm(far); pull = far / L * (.5 if len(P) < 12 else .05 * (L / R) ** 2 * R)
        v = .92 * u + q.normal(size=3) * .27 + pull * (1 if len(P) > 4 else .2); v /= np.linalg.norm(v); w = P[-1] + v * st; tries += 1
        if len(P) < 6 or np.linalg.norm(np.array(P[:-5]) - w, axis=1).min() > .52: P.append(w); u = v
        elif tries % 12 == 0: P = P[:-8] if len(P) > 16 else P; u = P[-1] - P[-2] if len(P) > 1 else -d
    return np.array(P)[::-1]
chains = []
def chain(m, end, d, c, n, seed, R=2.6, sfx=""):
    P = spline(grow(end, d, c, R, n, seed), 4); chains.append(P); tube(m, P, r, 16 if not sfx else 10); a = P[0] - P[4]; sphere("init" + sfx, P[0] + a / np.linalg.norm(a) * .15, .30, 28); return P
def dormant(end, d, c, n, seed, sfx="", R=2.6):
    P = chain("chain" + sfx, end, d, c, n, seed, R, sfx); u = V3(*d) / np.linalg.norm(d); sphere("br" + sfx, P[-1] + u * .5, .52, 36); return P[-1] + u * .5
def copper(p, ax, br, g=1.2):              # tripodal N4 ligand: one axial N, three equatorial; the fifth site, opposite the axial N, takes the bromine (trigonal bipyramid)
    p = V3(*p); ax = V3(*ax) / np.linalg.norm(ax); x = np.cross(ax, V3(0, 1, .25)); x /= np.linalg.norm(x); y = np.cross(ax, x)
    sphere("cu", p, .62 * g, 48); Na = p - ax * 1.55 * g; sphere("n", Na, .27 * g, 30); tube("lig", np.linspace(p, Na, 6), .09 * g, 14)
    for k in range(3):
        a = 2 * math.pi * k / 3 + .95; e = x * math.cos(a) + y * math.sin(a); Ne = p + 1.62 * g * (e * math.cos(math.radians(9)) - ax * math.sin(math.radians(9)))
        sphere("n", Ne, .27 * g, 30); tube("lig", np.linspace(p, Ne, 6), .09 * g, 14); tube("lig", spline([Na, p + g * (e * .85 - ax * 2.05), p + g * (e * 1.75 - ax * 1.35), Ne], 10), .10 * g, 16)
    if br: b = p + ax * 1.8 * g; sphere("br", b, .52, 40); tube("lig", np.linspace(p, b, 6), .09 * g, 14); return b
    return p + ax * .8
A = chain("active", (-1.2, -1.2, 1.0), (1, -.1, .05), (-6.6, 0, 1.2), 190, 11, 2.7); rad = A[-1] + V3(.32, -.03, .01); sphere("radical", rad, .5, 44)
cu2 = V3(4.6, -.6, 1.3); b2 = copper(cu2, (-1, -.30, -.05), True)
cu1 = V3(2.6, -3.0, -4.6); copper(cu1, (1, -.2, .12), False); d1 = dormant((6.0, -3.2, -4.2), (-1, 0, -.1), (10.2, -2.0, -3.2), 188, 5)
D_ = [dormant((-3.6, 5, -5.0), (1, -.1, .1), (-8.6, 6, -4.8), 191, 21), dormant((10.0, 8, 3.8), (-1, -.2, -.1), (14.6, 9, 3.8), 192, 8)]
for e, d, c, n, s_ in [((-9.0, 20, 5.0), (1, 0, .2), (-14.0, 20, 5.0), 189, 40), ((5.6, 24, 5.4), (1, 0, .1), (.4, 24, 5.4), 191, 41), ((-17.0, 27, -4.6), (1, 0, .2), (-22, 27, -4.6), 192, 47), ((3.2, 32, -8.4), (-1, 0, .2), (8.4, 32, -8.8), 190, 45)]: dormant(e, d, c, n, s_, "_far", 2.5)
EYE, TO, F_, LENS = (-4, -34, 5), (.8, 0, -.4), 34, 41
cam = dict(at=EYE, to=TO, lens=LENS, focus=F_, fstop=.45); EYE = V3(*EYE)
scr = lambda p: (lambda d: d / np.linalg.norm(d) * 34)(V3(*p) - EYE); keep = [scr(p) for P in chains for p in (P[0], P[-1])] + [scr(p) for p in (rad, b2, cu1, cu2, d1)]
got = [rad, cu2, cu1, b2]; q_ = np.random.default_rng(3); allp = np.vstack([P[::4] for P in chains])
while len(got) < 4 + 90:                   # monomer fills the solution, never in front of a chain end or a complex
    p = q_.uniform((-19, -6, -11), (21, 32, 11))
    if np.linalg.norm(allp - p, axis=1).min() > 1.0 and min(np.linalg.norm(p - g) for g in got) > 1.9 and min(np.linalg.norm(scr(p) - k) for k in keep) > (1.6 if p[1] < 6 else 1.1) and min(np.linalg.norm(scr(p) - scr(g)) for g in (cu1, cu2, (rad + b2) / 2)) > 3.0: got.append(p); sphere("mono", p, .19, 18)
for v in ((.5, -.5, 1.4), (-.1, -.7, 2.1), (.9, -.3, 2.6)): sphere("mono", rad + V3(*v), .19, 24)      # the next units, close to the awake end
LEN = [np.linalg.norm(np.diff(P, axis=0), axis=1).sum() for P in chains]; print("LENGTHS", len(LEN), np.round(LEN, 1)); assert len(LEN) == 8 and max(LEN) / min(LEN) < 1.06
for i in range(len(chains)):
    for j in range(i): g_ = min(np.linalg.norm(chains[i] - p, axis=1).min() for p in chains[j][::3]); assert g_ > .35, ("chains touch", i, j, g_)
mat("chain", (.05, .22, .72), .34, .8, .04); mat("chain_far", (.04, .17, .55), .5, .4); mat("active", (.06, .34, 1.0), .28, 1, .16); mat("init", (.85, .92, 1.0), .3, 1, .05); mat("init_far", (.45, .55, .68), .5, .3); mat("br", (.50, .045, .02), .3, 1, .08); mat("br_far", (.36, .035, .02), .5, .4)
mat("cu", (1.0, .42, .10), .3, .8, .06, .55); mat("n", (.80, .90, 1.0), .3, 1, .04); mat("lig", (.42, .55, .70), .4, .7); mat("radical", (1.0, .02, .55), .3, .8, .9); mat("mono", (.20, .62, 1.0), .3, 1, .12); STUDIO(.6)
for n_, p in (("radical", rad), ("br2", b2), ("cu2", cu2), ("cu1", cu1), ("br_d1", d1), ("br_a", D_[0]), ("br_b", D_[1]), ("init", A[0]), ("active", V3(-6.6, 0, 1.2)), ("mono", rad + V3(-.1, -.7, 2.1))): mark(n_, p)
