# self-healing, second design: one crack seen close, open on the left, touching in the middle, healed on the right, so the three stages read along it like a zip.
# after Stukalin et al., Macromolecules 2013, 46, 7525. Each stage has the same sixteen cut chains, one gold group on each. Not to scale. COMP=A or B picks the camera
COMP = os.environ.get("COMP", "A"); DX, DZ, rs, LEN, r_ = 2.75, 2.9, .31, 5.9, .11; frame(46, 0); q0 = np.random.default_rng(11); tilt = 0 if COMP == "A" else math.radians(-11)
def orbit(az, el, D, to, lens, fstop): q, e = math.radians(az), math.radians(el); w = V3(math.sin(q) * math.cos(e), -math.cos(q) * math.cos(e), math.sin(e)); cam.update(at=tuple(V3(*to) + w * D), to=tuple(to), lens=lens, focus=D, fstop=fstop)
orbit(-19, 6, 47.5, (-2.2, 0, 0), 46, .42) if COMP == "A" else orbit(16, 9, 38, (-.2, 0, .1), 46, .32)
turn = np.array([[math.cos(tilt), 0, math.sin(tilt)], [0, 1, 0], [-math.sin(tilt), 0, math.cos(tilt)]]); V = lambda x, y, z: turn @ V3(x, y, z)
xj = lambda i: (i - 5.5) * DX; g = lambda x: 3.1 + 2.5 * np.clip((-3.9 - x) / 9, 0, 2) ** .8       # half the distance between the two faces' junctions
def strand(m, a, b, L, seed, r=r_, n=40, k=14):      # a wavy chain of set length L from a to b
    q = np.random.default_rng(seed); u = np.linspace(0, 1, n)[:, None]; w = sum(np.sin(np.pi * h * u) * q.normal(size=3) * (1, .8, .5) / h for h in (1, 2, 3, 4)); lo, hi = 0, 9
    f = lambda s: a + (b - a) * u + w * s; ln = lambda P: np.linalg.norm(np.diff(P, axis=0), axis=1).sum(); assert ln(f(0)) < L < ln(f(hi)), (ln(f(0)), L, ln(f(hi)))
    for _ in range(40): s = (lo + hi) / 2; lo, hi = (s, hi) if ln(f(s)) < L else (lo, s)
    P = f(lo); tube(m, P, r, k, False); return ln(P)
def pair(c, d): sphere("shut", c - d * rs * .92, rs, 28); sphere("shut", c + d * rs * .92, rs, 28); tube("ring", np.linspace(c - d * .08, c + d * .08, 3), rs * .72, 24, False)
face = {}
for ly, y0 in enumerate((0, 4.2, 8.6, 13.5)):      # the front sheet of the network, then more of the same material falling out of focus
    far = ly > 0
    for sg, m in ((1, "up"), (-1, "low")):
        lo_, hi_ = -3 - ly, 15 + 2 * ly; rows = {(i, j): V(xj(i + .5 * (j % 2)) + q0.uniform(-.4, .4), y0 + q0.uniform(-1, 1) * (.35 if not far else 1.2), sg * (g(xj(i + .5 * (j % 2))) + j * DZ + q0.uniform(-.35, .35))) for i in range(lo_, hi_) for j in range(4 + ly)}
        for (i, j), p in rows.items():
            sphere("node_back" if far else "node", p, .22 if far else .27, 12 if far else 24)
            if not far and j == 0: face[i, sg] = p
            for i2 in ((i - 1, i) if j % 2 == 0 else (i, i + 1)):
                if (i2, j + 1) in rows:
                    b = rows[i2, j + 1]; L = np.linalg.norm(b - p); s_ = 100000 * ly + 5000 * (sg > 0) + 100 * j + 10 * (i + 9) + i2
                    if far: strand(m + "_back", p, b, L * 1.14, s_, r_, 20, 7)
                    elif (3 * i + 5 * j + i2 + (sg > 0)) % 7 == 0:      # reversible bonds are found all through the material
                        c = (p + b) / 2 + V3(.2, -.2, 0); d = (b - p) / L; strand(m, p, c - d * rs * 1.5, np.linalg.norm(c - p) * 1.06, s_, n=24); strand(m, c + d * rs * 1.5, b, np.linalg.norm(c - b) * 1.06, s_ + 1, n=24); pair(c, d)
                    else: strand(m, p, b, L * 1.15, s_)
count = [[0, 0.] for _ in range(3)]
for k in range(24):                        # two sticky chains on each junction of each face; eight pairs of chains to a stage
    i = k // 2; stage = i // 4; ja, jb = face[i, 1], face[i, -1]; q = np.random.default_rng(40 + k); x = xj(i) + (-.65, .7)[k % 2]; h = g(x)
    if stage == 0: a, b = V(x, q.uniform(-.8, .3), h - 2.2 + q.uniform(-.5, .6)), V(x + .2, q.uniform(-.8, .3), -h + 2.2 + q.uniform(-.6, .5))
    elif stage == 1: z = (.55, -.75, -1.2, .35, -.9, .7, -1.15, -.3)[k % 8]; a, b = V(x - .25, (-.6, .5)[k % 2], z), V(x + .45, (.5, -.7)[k % 2], -z + (.35 if z > 0 else -.1))
    else: c = V(x, q.uniform(-.8, .4), (.55, -.6, -.15, .7, -.7, .2, -.45, .6)[k % 8]); d = turn @ V3(q.uniform(-.5, .5), 0, 1); d /= np.linalg.norm(d); a, b = c + d * rs * .92, c - d * rs * .92; pair(c, d)
    if stage < 2: sphere("open", a, rs * 1.12, 32); sphere("open", b, rs * 1.12, 32)
    count[stage][0] += 2; count[stage][1] += strand("up", ja, a, LEN, 300 + k) + strand("low", jb, b, LEN, 400 + k)
print("COUNT chains and length per stage", count); assert all(c[0] == 16 and abs(c[1] - 16 * LEN) < 1e-3 for c in count)
for s in range(3): x = xj(4 * s + 1.5); mark("stage%d" % (s + 1), V(x, 0, 0)); mark("face_up%d" % (s + 1), V(x, 0, g(x))); mark("face_low%d" % (s + 1), V(x, 0, -g(x)))
mat("up", (.06, .30, 1.0), .28, 1, .12); mat("low", (.05, .75, .42), .28, 1, .1); mat("node", (.75, .85, 1.0), .3, 1, .06); mat("node_back", (.2, .25, .35), .5, 0); mat("open", (1.0, .50, .06), .3, .8, .9); mat("shut", (.80, .36, .04), .3, 1, .12); mat("ring", (.95, .97, 1.0), .3, 1, .3); mat("up_back", (.02, .08, .27), .7, 0); mat("low_back", (.015, .16, .11), .7, 0); STUDIO(.6)
