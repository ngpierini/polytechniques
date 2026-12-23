# bottlebrush-architecture, second design: one great brush with hundreds of fine side chains, the linear chain and the comb smaller beside it.
# One backbone contour length and one side-chain length throughout; only the number of grafts changes. After Paturej et al., Sci. Adv. 2016, e1601478. COMP=A or B picks the layout
COMP = os.environ.get("COMP", "B"); st_, LB, LS, NG = .25, 84, 20, 560; q_ = np.random.default_rng(8); un = lambda v: v / np.linalg.norm(v); clen = lambda P: np.linalg.norm(np.diff(P, axis=0), axis=1).sum(); ends = lambda P: np.linalg.norm(P[-1] - P[0])
frame(54, 0.); cam["fstop"] = .5; gc = .5
class Cells:                               # points already taken, by cubes of side gc
    d = {}
    def put(s, P): [s.d.setdefault(tuple(np.floor(p / gc).astype(int)), []).append(p) for p in P]
    def free(s, p, gap):
        i, j, k = np.floor(p / gc).astype(int); return all((o[0] - p[0]) ** 2 + (o[1] - p[1]) ** 2 + (o[2] - p[2]) ** 2 > gap * gap for a in (i - 1, i, i + 1) for b in (j - 1, j, j + 1) for c in (k - 1, k, k + 1) for o in s.d.get((a, b, c), ()))
old = Cells()
def grow(p0, u0, n, pull, gap, noise, root=0, turn=.72, tries=300):      # smooth self-avoiding walk; the first `root` steps may touch what is there
    P = [V3(*p0)]; u = un(V3(*u0)); bad = 0
    while len(P) < n + 1:
        v = un(u + q_.normal(size=3) * noise + pull(P[-1])); p = P[-1] + v * st_
        if v @ u > turn and (len(P) <= root or old.free(p, gap)) and (len(P) < 6 or ((np.array(P[:-4]) - p) ** 2).sum(1).min() > gap ** 2): P.append(p); u = v
        else:
            bad += 1
            if bad > tries: return None
            if bad % 25 == 0 and len(P) > 9: P = P[:-6]; u = un(P[-1] - P[-2])
    P = np.array(P)
    for _ in range(3): P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
    return P
def backbone(m, c, s, wide, r):
    while True:
        P = grow(c + q_.normal(size=3) * s * .4, q_.normal(size=3), LB, lambda p: -(p - c) / s * .16 * np.linalg.norm((p - c) / s) ** 2, .48, .32, turn=.80)
        if P is not None and (not wide or (4.5 < ends(P) < 7 and np.linalg.svd((P - P.mean(0))[:, ::2], compute_uv=0)[1] > 9.5 and np.ptp(P[:, 0]) < 7.5)): tube(m, spline(P, 5), r, 16); old.put(P); return P
def comb(mb, ms, c, s, hero):
    B = backbone(mb, c, s, hero, .16 if hero else .09); L_ = []
    for i in np.linspace(4, LB - 4, 8).astype(int):
        P = None
        while P is None: P = grow(B[i], un(np.cross(B[i + 1] - B[i - 1], q_.normal(size=3) * (.35, 1, .35))), LS, lambda p: 0, .22, .36, 2)
        old.put(P[2:]); tube(ms, spline(P, 3), .075 if hero else .055, 8); L_.append(clen(P))
    if hero: print("COUNT comb contour %.1f end to end %.1f grafts 8 side chain %.1f" % (clen(B), ends(B), np.mean(L_)))
if COMP == "A": pl, pc, pb, ax, near_ = V3(-13.6, 0, 0), V3(-4.6, 0, 0), V3(7.6, 0, 0), V3(0, 0, 1), ((V3(17.6, 5.5, 0), .2), (V3(2.4, 13, .8), -.06))
else: pl, pc, pb, ax, near_ = V3(-13.0, 0, 4.7), V3(-9.2, 0, -5.0), V3(6.4, 0, 0), un(V3(.60, .25, .80)), ((V3(15.5, 7, -3.5), 0), (V3(-1.0, 15, 6.5), 0))
SZ = V3(3.9, .9, 3.9) if COMP == "A" else V3(3.7, .9, 3.3); P = backbone("gold", pl + V3(0, -1, 0), SZ, True, .16); print("COUNT linear contour %.1f end to end %.1f grafts 0" % (clen(P), ends(P)))
for k in range(11): c = pl + (V3(q_.uniform(-3, 3), q_.uniform(-.5, 4.5), (k - 4) * 1.35 + q_.uniform(-.8, .8)) if COMP == "A" else V3(q_.uniform(-2.2, 2.2), -1.6 + .5 * k, q_.uniform(-1.6, 1.2))); backbone(("dim", "dim2")[k % 2], c, V3(3.4, 1.8, 3.4 if COMP == "A" else 2.6), False, .085)
comb("gold", "blue", pc + V3(0, -.9, 0), SZ, True)
for k in range(4): comb("dimgold", ("dim", "dim2")[k % 2], pc + V3(q_.uniform(-1.5, 1.5), 2.2 + .8 * k, (k - 1.5) * (2.6 if COMP == "A" else .9)), V3(3.4, 1.4, 3.4 if COMP == "A" else 2.8), False)
def brush(c, ax, mb, ms, n, hero, ph=0):   # the crowd leaves the side chains only one way to go, outward, and pulls the backbone out straight
    t = np.linspace(0, 1, LB + 1); e1 = un(np.cross(ax, V3(0, 1, 0))); e2 = np.cross(ax, e1); w = np.outer(.8 * np.sin(t * 5.2 + ph), e1) + np.outer(.35 * np.sin(t * 4 + ph), e2); dz = np.sqrt((st_ * .955) ** 2 - (np.diff(w, axis=0) ** 2).sum(1)); z = np.r_[0, np.cumsum(dz)]; B = c + w + np.outer(z - z[-1] / 2, ax)
    tube(mb, spline(B, 5), .17 if hero else .1, 16); old.put(B); L_, out_, miss = [], [], 0; view = un(V3(*cam["at"]) - c); view = un(view - ax * (view @ ax)); side_ = np.cross(ax, view)
    for i in range(n):
        j = (i + .5) / n * LB; a = i * 2.39996 % (2 * np.pi); b0 = B[int(j)]
        if hero and np.cos(a) > .80: continue      # the narrow sector facing the camera is left open, so the backbone shows
        end = (j / LB - .5) * 2; d = un(view * np.cos(a) + side_ * np.sin(a) + ax * np.sign(end) * max(0, abs(end) - .86) * 5); P = None
        for push in (.06, .10, .2, .4):
            P = grow(b0, d, LS, lambda p: d * push, .13, .22, 3, tries=60)
            if P is not None: break
        if P is None: miss += 1; continue
        old.put(P[3:]); L_.append(clen(P)); out_.append(np.linalg.norm((P[-1] - b0) - ax * ((P[-1] - b0) @ ax))); sp = spline(P, 2 if hero else 1); tube(ms[i % len(ms)], sp, np.linspace(.062, .038, len(sp)) if hero else .05, 7 if hero else 5, hero)
    print("COUNT brush contour %.1f end to end %.1f grafts drawn %d missed %d side chain %.1f reach %.1f" % (clen(B), ends(B), len(L_), miss, np.mean(L_), np.mean(out_)))
    if hero: [mark("brush_" + n_, p) for n_, p in (("mid", c), ("top", B[-1]), ("low", B[0]), ("left", c - side_ * 4.4), ("right", c + side_ * 4.4))]
brush(pb, ax, "gold", ("blue", "blue2"), NG, True)
for k, (c, ph) in enumerate(near_): brush(c, ax, "dimgold", ("dim", "dim2"), 260, False, 2.2 + k)
mark("linear", pl); mark("comb", pc)
mat("gold", (1.0, .50, .06), .28, 1, .16); mat("blue", (.06, .30, 1.0), .28, 1, .14); mat("blue2", (.10, .42, 1.0), .28, 1, .14); mat("dimgold", (.30, .16, .05), .45, .5); mat("dim", (.045, .10, .24), .45, .5); mat("dim2", (.03, .13, .23), .45, .5); STUDIO(1.0)
