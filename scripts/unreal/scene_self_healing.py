# after Stukalin et al., Macromolecules 2013, 46, 7525: a cut opens the reversible bonds, open stickers collect at the faces, contact lets chains cross and pair up again.
# the two halves are one material; they differ in color only so that a chain which has crossed can be recognized. Not to scale
frame(62, 0); PX, DX, DZ = 14.6, 2.9, 3.3; rs = .36; q0 = np.random.default_rng(11); tot = []
def strand(m, a, b, L, seed, r=.17, n=40):  # a wavy chain of set length L from a to b: the wave is made larger or smaller until the length is right
    q = np.random.default_rng(seed); a, b = V3(*a), V3(*b); u = np.linspace(0, 1, n)[:, None]; w = sum(np.sin(np.pi * h * u) * q.normal(size=3) * (1, .8, .5) / h for h in (1, 2, 3, 4)); lo, hi = 0, 9
    f = lambda s: a + (b - a) * u + w * s; ln = lambda P: np.linalg.norm(np.diff(P, axis=0), axis=1).sum(); assert ln(f(0)) < L < ln(f(hi)), (ln(f(0)), L, ln(f(hi)))
    for _ in range(40): s = (lo + hi) / 2; lo, hi = (s, hi) if ln(f(s)) < L else (lo, s)
    P = f(lo); tube(m, P, r, 16, False); return ln(P)
rows = [[V3((i - 1.5 + .5 * (j % 2)) * DX - .7, 0, j * DZ) + q0.uniform(-.4, .4, 3) for i in range(4)] for j in range(5)]      # permanent junctions of one half, seen from the crack
def half(sg, x, z, m):
    T = lambda p: V3(x + p[0], p[1], sg * (z + p[2]))
    for j, R in enumerate(rows):
        for i, p in enumerate(R):
            sphere("node", T(p), .33, 24)
            for i2 in ((i - 1, i) if j % 2 == 0 else (i, i + 1)):
                if j < 4 and 0 <= i2 < 4:
                    a, b = T(p), T(rows[j + 1][i2]); L = np.linalg.norm(b - a) * 1.12; g = 100 * j + 10 * i + i2
                    if (j, i, i2) in ((0, 1, 1), (1, 2, 2), (2, 1, 0), (1, 0, 1)):      # reversible bonds are found all through the material
                        c = (a + b) / 2 + V3(.3, -.2, 0); d = (b - a) / np.linalg.norm(b - a); strand(m, a, c - d * rs * 1.5, np.linalg.norm(c - a) * 1.06, g, n=24); strand(m, c + d * rs * 1.5, b, np.linalg.norm(c - b) * 1.06, g + 1, n=24); pair(c, d)
                    else: strand(m, a, b, L, g)
n_open = n_shut = 0
def pair(c, d):
    global n_shut; n_shut += 2; sphere("shut", c - d * rs * .92, rs, 28); sphere("shut", c + d * rs * .92, rs, 28); tube("ring", np.linspace(c - d * .09, c + d * .09, 3), rs * .72, 24, False)
def opened(p): global n_open; n_open += 1; sphere("open", p, rs, 32)
XS = [(i - 3.5) * 1.42 for i in range(8)]; LEN = 5.9
top_mid = [V3(x + dx, y, z) for x, dx, y, z in zip(XS, (.2, -.1, .25, 0, .2, -.2, .1, -.1), (-.6, .5, -.8, .4, -.5, .7, -.7, .3), (-.9, .75, -1.25, -.2, .9, -1.1, -.35, .8))]
low_mid = [V3(x + dx, y, z) for x, dx, y, z in zip(XS, (.75, .5, .85, .6, .8, .55, .75, .6), (.6, -.6, .5, -.7, .8, -.5, .4, -.6), (.8, -.7, .6, 1.15, -.75, .9, .75, -.95))]
for pn, x in enumerate((-PX, 0, PX)):
    z = (5.0, 3.1, 3.1)[pn]; before = (n_open, n_shut); half(1, x, z, "up"); half(-1, x, z, "low"); lens = []
    for i, X in enumerate(XS):             # eight sticky chains hang from each face, two to a junction
        J = rows[0][i // 2]; r2 = np.random.default_rng(40 + i); ja, jb = V3(x + J[0], J[1], z + J[2]), V3(x + J[0], J[1], -z - J[2])
        if pn == 0: a, b = V3(x + X, r2.uniform(-.8, .5), z - 2.1 + r2.uniform(-.6, .7)), V3(x + X + .2, r2.uniform(-.8, .5), -z + 2.1 + r2.uniform(-.7, .6))
        elif pn == 1: a, b = top_mid[i] + V3(x, 0, 0), low_mid[i] + V3(x, 0, 0)
        else: c = V3(x + X, r2.uniform(-.7, .5), (.55, -.6, -.15, .7, -.7, .2, -.45, .6)[i]); d = V3(r2.uniform(-.5, .5), 0, 1); d /= np.linalg.norm(d); a, b = c + d * rs * .92, c - d * rs * .92; pair(c, d)
        if pn < 2: opened(a); opened(b)
        lens += [strand("up", ja, a, LEN, 300 + i), strand("low", jb, b, LEN, 400 + i)]
    tot.append((len(lens), sum(lens), n_open - before[0] + n_shut - before[1])); mark("panel%d" % pn, (x, 0, 0)); mark("face%d" % pn, (x, 0, z))
print("CHAINS, LENGTH, STICKERS per panel", tot); assert all(t[0] == tot[0][0] and abs(t[1] - tot[0][1]) < 1e-3 and t[2] == tot[0][2] for t in tot)
for pn in range(3):                       # the same material further back, out of focus, open at the crack like the front
    for k in range(18):
        q = np.random.default_rng(200 + k); sg = 1 if k % 2 else -1; W = wander(15, .8, .25, (1, 0, q.uniform(-.25, .25)), .86, k); W -= W.mean(0); tube("up_back" if sg > 0 else "low_back", spline(W + V3((pn - 1) * PX * 1.12 + q.uniform(-1.5, 1.5), q.uniform(6, 13), sg * ((5.0, 3.1, 3.1)[pn] + .8 + k * .55)), 5), .2, 8)
mat("up", (.06, .30, 1.0), .28, 1, .12); mat("low", (.05, .75, .42), .28, 1, .1); mat("node", (.75, .85, 1.0), .3, 1, .06); mat("open", (1.0, .50, .06), .3, .8, .9); mat("shut", (.80, .36, .04), .3, 1, .12); mat("ring", (.95, .97, 1.0), .3, 1, .3); mat("up_back", (.02, .08, .27), .7, 0); mat("low_back", (.015, .16, .11), .7, 0)
cam["fstop"] = .5; STUDIO(.6)
