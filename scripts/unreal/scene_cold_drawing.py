# a flat tensile bar with a stable neck, and two round windows into it: folded lamellae where it has not drawn yet, microfibrils where it has
NDR = 6.0; Z0 = 6.6; W, T_ = 3.3, 1.5      # drawn six times its length: each side of the cross-section shrinks by sqrt(6), so the volume stays
sm = lambda x: x * x * (3 - 2 * x) if 0 < x < 1 else float(x >= 1); x0, x1, sh = -3.6, 11.6, 2.2
def scale(x): return 1 - (1 - NDR ** -.5) * sm((x - x0 + sh / 2) / sh) * sm((x1 + sh / 2 - x) / sh)
def half(x): k = scale(x); return k * (W / 2 + 1.35 * sm((abs(x) - 14.6) / 2.2)), k * T_ / 2       # widens into the tabs
th = np.linspace(0, 2 * np.pi, 64, endpoint=False); ce, se = np.cos(th), np.sin(th); sq = lambda v, p: np.sign(v) * np.abs(v) ** p
def ring(x, g=0): h, t = half(x); return np.stack([np.full(64, x), (t + g) * sq(se, .35), Z0 + (h + g) * sq(ce, .35)], -1)
xs = np.linspace(-20, 20, 321); add("bar", np.concatenate([ring(x) for x in xs]), grid(None, len(xs), 64))
xf = np.linspace(-14.4, 14.4, 4001); m_ = np.concatenate([[0], np.cumsum([scale((p + q) / 2) ** 2 * (q - p) for p, q in zip(xf, xf[1:])])]); step = .62       # ink lines drawn at even spacing before the test: the neck carries them apart
for c in np.arange(step / 2, m_[-1], step): x = np.interp(c, m_, xf); w = .05 / scale(x) ** 2; w = min(w, .13); add("ink", np.concatenate([ring(x - w, -.05), ring(x - w, .025), ring(x + w, .025), ring(x + w, -.05)]), grid(None, 4, 64))
def block(m, lo, hi, b=.18):               # a box with rounded edges
    lo, hi = V3(*lo), V3(*hi); c, h = (lo + hi) / 2, (hi - lo) / 2; t = np.linspace(0, np.pi, 26)[:, None]; u = np.linspace(0, 2 * np.pi, 52, endpoint=False)[None]; d = np.stack([np.sin(t) * np.cos(u), np.sin(t) * np.sin(u), np.cos(t) * np.ones_like(u)], -1).reshape(-1, 3); add(m, c + np.sign(np.round(d, 9)) * (h - b) + d * b, grid(None, 26, 52))
for s in (-1, 1):
    for f in (-1, 1):
        y = f * (T_ / 2 + .55); block("steel", (min(s * 17.0, s * 20.6), y - .5, Z0 - 3.4), (max(s * 17.0, s * 20.6), y + .5, Z0 + 3.4))
        for k in range(7): x = s * (17.35 + .48 * k); tube("dark", np.linspace(V3(x, y + f * .47, Z0 - 3.0), V3(x, y + f * .47, Z0 + 3.0), 4), .07, 8)
    block("steel2", (min(s * 20.3, s * 22.4), -1.2, Z0 - 1.5), (max(s * 20.3, s * 22.4), 1.2, Z0 + 1.5)); tube("steel", np.linspace(V3(s * 22, 0, Z0), V3(s * 30, 0, Z0), 4), .8, 48)
R = 6.1; CL, CR = V3(-9.6, 0, -5.0), V3(9.6, 0, -5.0); ln = lambda P: np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
def window(m, P, C, r, n=12):              # keep the parts of a chain that lie in the round window
    ok = np.hypot(P[:, 0], P[:, 2]) < R - .42; i = 0
    while i < len(P):
        if ok[i]:
            j = i
            while j < len(P) and ok[j]: j += 1
            if j - i > 3: tube(m, P[i:j] + C, r, n)
            i = j
        i += 1
def fold(stems, a_, H, x, z, k=5, first=1, y=0):       # stems along z, turning back at both faces
    P = []; s = first
    for i in range(stems):
        X = x + i * a_; P += [(X, y, z - s * H / 2 + s * H * q) for q in np.linspace(0, 1, 5)]
        if i < stems - 1: P += [(X + a_ * .16, y, z + s * (H / 2 + abs(a_) * .42)), (X + a_ * .5, y, z + s * (H / 2 + abs(a_) * .6)), (X + a_ * .84, y, z + s * (H / 2 + abs(a_) * .42))]
        s = -s
    return P
A_, r_ = .50, .15; q_ = math.radians(38); rot = lambda P: np.asarray(P, float) @ np.array([[math.cos(q_), 0, math.sin(q_)], [0, 1, 0], [-math.sin(q_), 0, math.cos(q_)]])
H, G = 2.6, 1.5; ys = (-1.05, -.45, .15, .75); zc = -(H + G) / 2
g = fold(5, A_, H, -.6, zc, y=ys[0]); e = V3(*g[-1]); g += [tuple(e + V3(*d)) for d in ((.35, -.1, .42), (-.15, -.15, .8), (.35, -.05, 1.15))] + fold(2, -A_, H, e[0], zc + H + G, y=ys[0]); gold = spline(g, 6)      # five stems in one crystal, across the gap as a tie chain, two in the next
used = {0: (-.6 - .1, e[0] + .1), 1: (e[0] - A_ - .1, e[0] + .1)}
for k in range(-2, 3):
    for iy, y in enumerate(ys):
        for x in np.arange(-7.4 + .25 * (iy % 2) - .0, 7.4, A_ * 6):      # neighbours along a face: chains of six stems each
            n_ = 6; off = (-.6 + 40 * A_ - x) % A_ if iy == 0 else 0; P = fold(n_, A_, H, x + off, zc + k * (H + G), y=y)
            if iy == 0 and k in used:      # leave out the stems whose places the gold chain takes
                lo, hi = used[k]; X = [x + off + i * A_ for i in range(n_)]; keep = [i for i in range(n_) if not lo - .3 < X[i] < hi + .3]
                if not keep: continue
                P = fold(len(keep), A_, H, X[keep[0]], zc + k * (H + G), y=y, first=1 if keep[0] % 2 == 0 else -1)
            window(("stem", "stem2")[iy % 2], rot(spline(P, 5)), CL, r_)
    for _ in range(46):                    # the disordered layer between crystals
        x, y = rng.uniform(-6.5, 6.5), rng.uniform(-.6, 1.0); z = zc + k * (H + G) + H / 2 + .32; zz = np.array([0, .3, .55, .5, .25, 0]) * rng.uniform(.8, 1.5) + z
        if rng.random() < .35: zz = np.linspace(z, z + G - .64, 6)
        P = np.stack([x + np.cumsum(rng.normal(size=6) * .28), y + np.cumsum(rng.normal(size=6) * .14), zz], -1); window("amor", rot(spline(P, 6)), CL, .115, 9)
window("gold", rot(gold), CL, r_ * 1.2, 16); assert (np.hypot(*rot(gold)[:, [0, 2]].T) < R - .42).all(), "gold chain leaves the window"
# after the neck: crystal blocks strung along the draw direction by taut, partly unfolded chains
B_, GP = 1.6, 1.5; lay = lambda P: np.asarray(P, float)[:, [2, 1, 0]]
def pearls(y, z, x0, n, nf=3):             # one chain: nf stems in a block, then straight on to the next block; nf odd, folded the other way each time so the link runs along the draw
    P = []
    for i in range(n): s = (-1) ** i; P += fold(nf, s * .42, B_, z - s * (nf - 1) * .21, x0 + i * (B_ + GP), y=y)
    return lay(P)
dz = 1.72
for j, z in enumerate(np.arange(-3, 4) * dz):
    x0 = -8.4 + (j * 1.37) % (B_ + GP)
    for iy, y in enumerate((-.95, -.45, .05, .55)):
        zz = z + rng.uniform(-.05, .05); m = ("stem", "stem2")[iy % 2]
        if j == 3 and iy == 0: gx, gz, gy = x0, zz, y; continue
        window(m, spline(pearls(y, zz, x0, 6, 3), 5), CR, r_)
    for iy, y in enumerate((-.7, -.2, .3)):      # chains pulled right out: straight through block after block
        P = np.stack([np.linspace(-7, 7, 30), np.full(30, y), z + (.72 if iy % 2 else -.72) + .05 * np.sin(np.linspace(0, 9, 30) + j)], -1); window("amor", P, CR, .115, 9)
Lg = ln(gold); P = spline(pearls(gy, gz, gx, 6), 5); i0 = np.argmax(P[:, 0] > -5.35); s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); inn = s_ - s_[i0]
print("GOLD before %.1f, span before %.1f" % (Lg, np.linalg.norm(gold[-1] - gold[0]))); i1 = np.searchsorted(inn, Lg); P2 = P[i0:i1 + 1]; print("GOLD after %.1f, span %.1f, ends x %.1f %.1f" % (ln(P2), np.ptp(P2[:, 0]), P2[0, 0], P2[-1, 0]))
window("gold", P2, CR, r_ * 1.2, 16); window("stem", P[:max(i0 - 6, 1)], CR, r_); window("stem", P[i1 + 6:], CR, r_)
for C, xb in ((CL, CL[0]), (CR, 6.6)):
    a = np.linspace(0, 2 * np.pi, 181); tube("rim", C + R * np.stack([np.cos(a), 0 * a, np.sin(a)], -1), .20, 20, False); lathe("disc", [(0, 1.75), (R, 1.75), (R, 2.0), (0, 2.0)], C, "y", 96)
    zb = Z0 - half(xb)[0]; a = np.linspace(0, 2 * np.pi, 61); rr = .62; tube("rim", V3(xb, -T_ / 2 * scale(xb) - .12, Z0) + rr * np.stack([np.cos(a), 0 * a, np.sin(a)], -1), .07, 12, False)
    for s in (-1, 1): p0 = V3(xb + s * rr * .97, -T_ / 2 * scale(xb) - .12, Z0 - .15); q0 = C + R * V3(s * math.sin(.62), 0, math.cos(.62)); tube("rim", np.linspace(p0, q0, 8), .05, 8)
mat("bar", (.52, .57, .60), .4, .5); mat("ink", (.02, .06, .20), .5, .2); mat("steel", (.42, .46, .52), .32, .3, 0, 1); mat("steel2", (.22, .26, .32), .4, .3, 0, 1); mat("dark", (.05, .06, .08), .5, .2)
mat("stem", (.05, .27, .95), .32, .8, .07); mat("stem2", (.09, .42, 1.0), .32, .8, .07); mat("amor", (.10, .55, .60), .4, .5, .06); mat("gold", (1.0, .50, .06), .3, .8, .28); mat("rim", (.62, .78, .95), .35, .8, .10); mat("disc", (.006, .022, .05), .7, .1)
frame(62, -.4); cam.update(at=(0, -62, 2.5), to=(0, 0, -.4), fstop=5.6); STUDIO(.6)
for n_, p in (("left", CL), ("right", CR), ("left_low", CL - V3(0, 0, R)), ("right_R", CR + V3(R, 0, 0)), ("left_L", CL - V3(R, 0, 0)), ("neck", (4, 0, Z0)), ("neck_top", (4, 0, Z0 + .7)), ("shoulder", (x0, 0, Z0 + 1.2)), ("bar_top", (-9.6, 0, Z0 + W / 2)), ("grip", (-18.8, -1.8, Z0 - 3.4)), ("gold_L", CL + rot(gold)[len(gold) // 3]), ("gold_R", CR + P2[len(P2) // 2])): mark(n_, p)
