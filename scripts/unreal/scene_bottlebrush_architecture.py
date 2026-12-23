# bottlebrush-architecture: one backbone length and one side-chain length throughout; only the number of grafts changes (0, 8, 160).
# Paturej et al., Sci. Adv. 2016, e1601478: linear and comb backbones are coils whose neighbors interpenetrate; crowded side chains stretch the backbone and keep neighbors out.
st_, LB, LS = .25, 74, 19; q_ = np.random.default_rng(8); un = lambda v: v / np.linalg.norm(v)      # steps per backbone and per side chain
frame(61, 0.); cam["fstop"] = 1.8; STUDIO(1.0)
def grow(p0, u0, n, pull, old, gap, noise=.42, root=0, turn=.72, tries=1200):      # smooth self-avoiding walk; pull(p, k) steers it, `old` holds everything already placed, the first `root` steps may touch it
    P = [V3(*p0)]; u = un(V3(*u0)); bad = 0
    while len(P) < n + 1:
        v = un(u + q_.normal(size=3) * noise + pull(P[-1], len(P))); p = P[-1] + v * st_
        if v @ u > turn and (len(P) <= root or np.linalg.norm(old - p, axis=1).min() > gap) and (len(P) < 6 or np.linalg.norm(np.array(P[:-4]) - p, axis=1).min() > gap): P.append(p); u = v
        else:
            bad += 1
            if bad > tries: return None
            if bad % 25 == 0 and len(P) > 9: P = P[:-6]; u = un(P[-1] - P[-2])
    P = np.array(P)
    for _ in range(3): P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
    return P
def must(f):
    while True:
        P = f()
        if P is not None: return P
FAR = np.full((1, 3), 1e3); clen = lambda P: np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
home = lambda c, s: (lambda p, k: -(p - c) / s * .16 * (np.linalg.norm((p - c) / s)) ** 2)      # keeps a coil round c, inside half-widths s
ok = lambda P, wide: P is not None and (not wide or (4.2 < np.linalg.norm(P[-1] - P[0]) < 6 and np.linalg.svd((P - P.mean(0))[:, ::2], compute_uv=0)[1] > 8.5 and np.ptp(P[:, 0]) < 7))      # the gold coil lies open to the viewer and has an ordinary end-to-end distance
def backbone(m, c, s, old, wide=False):
    while True:
        P = grow(c + q_.normal(size=3) * s * .4, q_.normal(size=3), LB, home(c, s), old, .50, .34, turn=.80, tries=300)
        if ok(P, wide): tube(m, spline(P, 5), .20, 16); return P
def side(m, B, k, d, old, noise, push):
    P = grow(B[k], d, LS, lambda p, j: d * push, old, .25, noise, 2)
    if P is not None: tube(m, spline(P, 3), .11, 8)
    return P
ends = lambda P: np.linalg.norm(P[-1] - P[0])
# linear: coils threaded through one another
xl = -15.5; old = FAR; S_ = V3(3.8, 1.6, 3.6)
for k, (c, m) in enumerate((((0, -1.2, 0), "gold"), ((.6, 0, 5.2), "dim"), ((-.8, 0, -5.0), "dim2"), ((1.6, -1.9, .6), "dim2"), ((-1.6, -.4, 1.4), "dim"), ((-1.5, 1.2, 4.4), "dim2"), ((1.2, -.2, -3.2), "dim"), ((0, 2.0, -1.0), "dim"), ((.4, 2.4, 2.6), "dim2"))):
    P = backbone(m, V3(xl, 0, 0) + V3(*c), V3(3.8, .9, 3.8) if k == 0 else S_, old, k == 0); old = np.vstack([old, P])
    if k == 0: print("LINEAR contour %.1f end to end %.1f" % (clen(P), ends(P)))
# comb: still a coil; its few side chains and those of the neighbors overlap
xc = -5.8
for k, (c, mb, ms) in enumerate((((0, -.9, .2), "gold", "blue"), ((.4, 1.6, 5.2), "dimgold", "dim"), ((-.4, 1.6, -5.0), "dimgold", "dim2"), ((1.2, 2.6, 1.4), "dimgold", "dim2"), ((-1.2, 2.8, -1.2), "dimgold", "dim"))):
    B = backbone(mb, V3(xc, 0, 0) + V3(*c), V3(3.8, .9, 3.8) if k == 0 else S_, old, k == 0); old = np.vstack([old, B]); n = 0
    for i in np.linspace(3, LB - 3, 8).astype(int):
        P = must(lambda: side(ms, B, i, un(np.cross(B[i + 1] - B[i - 1], q_.normal(size=3) * (.35, 1, .35))), old, .42, .02)); old = np.vstack([old, P[2:]]); n += 1
        if k == 0: comb_len = clen(P)
    if k == 0: print("COMB contour %.1f end to end %.1f grafts %d side chain %.1f" % (clen(B), ends(B), n, comb_len)); mark("comb_low", V3(xc, 0, B[:, 2].min()))
# bottlebrush: the crowd leaves the side chains only one way to go, outward, and pulls the backbone out straight
for k, (x, y, mb, ms, ph) in enumerate(((6.7, -.9, "gold", ("blue", "blue2"), 0), (15.6, .6, "dimgold", ("dim", "dim2"), 2.2))):
    t = np.linspace(0, 1, LB + 1); B = np.stack([x + .75 * np.sin(t * 5.2 + ph), y + .35 * np.sin(t * 4 + ph), 0 * t], -1); dz = np.sqrt((st_ * .93) ** 2 - (np.diff(B[:, :2], axis=0) ** 2).sum(1)); B[1:, 2] = np.cumsum(dz); B[:, 2] -= B[-1, 2] / 2      # same contour length as the smoothed coils
    tube(mb, spline(B, 5), .20, 16); old = np.vstack([old, B]); n = miss = 0; L_, out_ = [], []
    for i in range(160):
        j = (i + .5) / 160 * LB; a = i * 2.39996 % (2 * np.pi)            # golden angle round the backbone
        if k == 0 and np.cos(a - 1.5 * np.pi) > .74: continue              # the sector facing the camera is left open, so the backbone shows
        end = (j / LB - .5) * 2; d = un(V3(np.cos(a), np.sin(a), np.sign(end) * max(0, abs(end) - .86) * 4)); b0 = B[int(j)]
        for push in (.10, .14, .2, .3, .5):
            P = side(ms[i % 2], B, int(j), d, old, .30, push)
            if P is not None: break
        if P is None: miss += 1; continue
        old = np.vstack([old, P[2:]]); n += 1; L_.append(clen(P)); out_.append(np.linalg.norm((P[-1] - b0)[:2]))
    print("BRUSH contour %.1f end to end %.1f grafts drawn %d missed %d side chain %.1f reach %.1f" % (clen(B), ends(B), n, miss, np.mean(L_), np.mean(out_)))
    if k == 0: [mark("brush_" + n_, V3(x + dx, y, dz_)) for n_, dx, dz_ in (("mid", 0, 0), ("left", -3.6, 0), ("top", 0, 9), ("low", 0, -9), ("right", 3.6, 0))]
mark("linear", V3(xl, 0, 0)); mark("comb", V3(xc, 0, 0)); mark("neighbor", V3(15.6, .6, 0))
mat("gold", (1.0, .50, .06), .28, 1, .16); mat("blue", (.06, .30, 1.0), .28, 1, .14); mat("blue2", (.10, .42, 1.0), .28, 1, .14)
mat("dimgold", (.30, .16, .05), .45, .5); mat("dim", (.045, .10, .24), .45, .5); mat("dim2", (.03, .13, .23), .45, .5)
