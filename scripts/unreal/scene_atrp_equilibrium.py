# ATRP: R-Br + Cu(I)/L <=> radical + Br-Cu(II)/L. One chain awake, the rest capped by bromine; every chain the same length to within 5 %
r, st = .24, .42
def grow(end, d, c, R, n, seed):           # self-avoiding coil grown back from its live end into a ball at c, so the end always reaches out
    q = np.random.default_rng(seed); end, c = V3(*end), V3(*c); d = V3(*d) / np.linalg.norm(d); P = [end]; u = -d; tries = 0
    while len(P) < n:
        far = c - P[-1]; L = np.linalg.norm(far); pull = far / L * (.75 if len(P) < 9 else .07 * (L / R) ** 2 * R)
        v = .9 * u + q.normal(size=3) * .36 + pull * (1 if len(P) > 3 else .2); v /= np.linalg.norm(v); w = P[-1] + v * st; tries += 1
        if len(P) < 4 or np.linalg.norm(np.array(P[:-3]) - w, axis=1).min() > .74: P.append(w); u = v
        elif tries % 12 == 0: P = P[:-6] if len(P) > 12 else P; u = P[-1] - P[-2] if len(P) > 1 else -d
    return np.array(P)[::-1]
chains = []
def chain(m, end, d, c, n, seed, R=2.5, sfx=""):
    P = spline(grow(end, d, c, R, n, seed), 5); chains.append(P); tube(m, P, r, 18 if not sfx else 12); a = P[0] - P[4]; sphere("init" + sfx, P[0] + a / np.linalg.norm(a) * .2, .36, 28); return P
def dormant(end, d, c, n, seed, sfx="", R=2.5):
    P = chain("chain" + sfx, end, d, c, n, seed, R, sfx); u = V3(*d) / np.linalg.norm(d); sphere("br" + sfx, P[-1] + u * .6, .6, 36); return P[-1] + u * .6
def copper(p, ax, br, g=1.3):              # tripodal N4 ligand: one axial N, three equatorial; the fifth site, opposite the axial N, takes the bromine (trigonal bipyramid)
    p = V3(*p); ax = V3(*ax) / np.linalg.norm(ax); x = np.cross(ax, V3(0, 1, .25)); x /= np.linalg.norm(x); y = np.cross(ax, x)
    sphere("cu", p, .66 * g, 48); Na = p - ax * 1.55 * g; sphere("n", Na, .30 * g, 30); tube("lig", np.linspace(p, Na, 6), .11 * g, 14)
    for k in range(3):
        a = 2 * math.pi * k / 3 + .95; e = x * math.cos(a) + y * math.sin(a); Ne = p + 1.62 * g * (e * math.cos(math.radians(9)) - ax * math.sin(math.radians(9)))
        sphere("n", Ne, .30 * g, 30); tube("lig", np.linspace(p, Ne, 6), .11 * g, 14); tube("lig", spline([Na, p + g * (e * .85 - ax * 2.05), p + g * (e * 1.75 - ax * 1.35), Ne], 10), .13 * g, 16)
    if br: b = p + ax * 1.8 * g; sphere("br", b, .6, 40); tube("lig", np.linspace(p, b, 6), .11 * g, 14); return b
    return p + ax * .8
# the one awake: chain end, gap, and the complex that has just taken its bromine
A = chain("active", (-1.0, -.4, .9), (1, 0, .02), (-7.0, 0, 1.5), 90, 11, 2.8); rad = A[-1] + V3(.36, 0, .01); sphere("radical", rad, .5, 44)
cu2 = V3(4.6, .5, 1.1); b2 = copper(cu2, (-1, -.32, -.03), True)
# the activator, its open site facing a sleeping chain's bromine
cu1 = V3(3.2, -.2, -5.3); copper(cu1, (1, -.25, .12), False); d1 = dormant((7.4, -.8, -4.75), (-1, 0, -.1), (11.8, .4, -3.9), 88, 5)
D_ = [dormant((-5.2, 1.0, -4.9), (1, .1, -.1), (-9.8, 1.5, -5.2), 92, 21), dormant((9.0, 3, 5.6), (-1, 0, -.25), (13.2, 3.5, 6.0), 91, 8)]
for i, (e, d, c, n) in enumerate([((-12.6, 14, 8.6), (1, 0, .2), (-17.0, 14, 9.0), 89), ((-1.2, 14, 8.6), (1, 0, .2), (-5.6, 14, 9.0), 91), ((15.4, 16, .4), (-1, 0, .3), (19.4, 16, .4), 92), ((-15.0, 15, .6), (1, 0, -.4), (-19.0, 15, 1.2), 90)]): dormant(e, d, c, n, (40, 41, 47, 45)[i], "_far", 2.2)
near = lambda p, k: min([np.linalg.norm(P - p, axis=1).min() for P in chains] + [np.linalg.norm(o - p) for o in k])
got = [rad, cu2, cu1, b2, cu2 - V3(1.5, 0, 0) * -1]; q_ = np.random.default_rng(3)
scr = lambda p: V3(p[0], p[2]) * 46 / (46 + p[1]); caps = [scr(P[-1]) for P in chains] + [scr(P[0]) for P in chains]      # as seen: no monomer in front of a chain end
while len(got) < 5 + 40:                   # monomer fills the solution
    p = q_.uniform((-16, 0, -8.4), (16, 9, 8.4))
    if near(p, got) > 1.7 and min(np.linalg.norm(scr(p) - q) for q in caps + [scr(g) for g in got[5:]]) > 1.15 and min(abs(p[0] - q[0]) + abs(p[2] - q[2]) for q in (cu1 - (1, 0, 0), cu2 + (1, 0, 0))) > 5.2 and np.linalg.norm(p - cu2) > 3.8 and np.linalg.norm(p - cu1) > 3.8 and np.linalg.norm(p - (rad + b2) / 2) > 2.4: got.append(p); sphere("mono", p, .24, 20)
for i in range(3): sphere("mono", rad + V3((.35, -.5, .9)[i], -.5, (1.5, 2.2, 2.7)[i]), .24, 24)      # the next units, close to the awake end
LEN = [np.linalg.norm(np.diff(P, axis=0), axis=1).sum() for P in chains]; print("LENGTHS", np.round(LEN, 1)); assert max(LEN) / min(LEN) < 1.06
for i in range(len(chains)):
    for j in range(i): g_ = min(np.linalg.norm(chains[i] - p, axis=1).min() for p in chains[j][::3]); assert g_ > .5, ("chains touch", i, j, g_)
mat("chain", (.05, .22, .72), .34, .8, .04); mat("chain_far", (.04, .17, .55), .5, .4); mat("active", (.06, .34, 1.0), .28, 1, .16)
mat("init", (.85, .92, 1.0), .3, 1, .05); mat("init_far", (.45, .55, .68), .5, .3); mat("br", (.50, .045, .02), .3, 1, .08); mat("br_far", (.36, .035, .02), .5, .4)
mat("cu", (1.0, .42, .10), .3, .8, .06, .55); mat("n", (.80, .90, 1.0), .3, 1, .04); mat("lig", (.42, .55, .70), .4, .7); mat("radical", (1.0, .02, .55), .3, .8, .9); mat("mono", (.20, .62, 1.0), .3, 1, .12)
frame(46, 0); cam["fstop"] = 1.6; STUDIO(.6)
for n_, p in (("radical", rad), ("br2", b2), ("cu2", cu2), ("cu1", cu1), ("br_d1", d1), ("br_a", D_[0]), ("br_b", D_[1]), ("init", A[0]), ("active", V3(-7.0, 0, 1.5))): mark(n_, p)
