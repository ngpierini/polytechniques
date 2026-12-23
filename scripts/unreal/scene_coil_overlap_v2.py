# coil-overlap, second design: the same solution at c*/3, c* and 3c*, side by side without walls: each third of the picture is an equal volume two coils wide, three high and two deep.
# 4, 12 and 36 chains of one contour length; the same four hero chains stand in front in every third, the crowd falls out of focus
R, st_, n_, gap, r_ = 2.6, .24, 230, .27, .09; BX = V3(2, 2, 3) * 2 * R; q_ = np.random.default_rng(12); un = lambda v: v / np.linalg.norm(v)
frame(50, 0); XG = BX[0] + 1.3
def orbit(az, el, D, to, lens, fstop): q, e = math.radians(az), math.radians(el); w = V3(math.sin(q) * math.cos(e), -math.cos(q) * math.cos(e), math.sin(e)); cam.update(at=tuple(V3(*to) + w * D), to=tuple(to), lens=lens, focus=D - BX[1] / 2 * math.cos(q) + .8, fstop=fstop)
orbit(-9, 5, 56, (0, 0, 0), 50, .4)
class Cells:                               # points already taken, by cubes of side `gap`
    def __init__(s): s.d = {}
    def key(s, p): return tuple(np.floor(p / gap).astype(int))
    def put(s, P): [s.d.setdefault(s.key(p), []).append(p) for p in P]
    def free(s, p):
        i, j, k = s.key(p)
        for a in (i - 1, i, i + 1):
            for b in (j - 1, j, j + 1):
                for c in (k - 1, k, k + 1):
                    for o in s.d.get((a, b, c), ()):
                        if (o[0] - p[0]) ** 2 + (o[1] - p[1]) ** 2 + (o[2] - p[2]) ** 2 < gap * gap: return False
        return True
def grow(c, pull, taken, box):             # self-avoiding coil round c, clear of every chain already there and inside its block
    for attempt in range(400):
        P = [c + q_.normal(size=3) * R * .4]; u = un(q_.normal(size=3)); bad = 0
        if not taken.free(P[0]) or (abs(P[0] - box[0]) > box[1]).any(): continue
        while len(P) < n_ and bad < 1500:
            d = P[-1] - c; v = un(u + q_.normal(size=3) * .36 - d * pull * (np.linalg.norm(d) / R) ** 2); p = P[-1] + v * st_
            if v @ u > .74 and (abs(p - box[0]) < box[1]).all() and taken.free(p) and (len(P) < 6 or ((np.array(P[:-4]) - p) ** 2).sum(1).min() > gap ** 2): P.append(p); u = v
            else:
                bad += 1
                if bad % 25 == 0 and len(P) > 14: P = P[:-10]; u = (P[-1] - P[-2]) / st_
        if len(P) == n_:
            P = np.array(P)
            for _ in range(3): P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
            return P
    raise RuntimeError("no room for a chain")
g3 = lambda nx, ny, nz: [V3((i - (nx - 1) / 2) / nx, (j - (ny - 1) / 2) / ny, (k - (nz - 1) / 2) / nz) * BX for j in range(ny) for k in range(nz) for i in range(nx)]
hero = ("blue", "green", "gold", "violet"); rg = lambda P: math.sqrt(((P - P.mean(0)) ** 2).sum(1).mean()); clen = lambda P: np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
F = -BX[1] / 4                             # the front layer of coils
A_ = [V3(-2.2, F, 4.6), V3(2.7, F + .8, 2.4), V3(-2.4, F + .3, -1.9), V3(2.2, F, -4.7)]; C_ = [V3(-1.2, F, 1.5), V3(1.3, F, 1.3), V3(-1.2, F, -1.3), V3(1.3, F, -1.5)]
for name, x, cs, pick in (("dilute", -XG, A_, (0, 1, 2, 3)), ("touch", 0, g3(2, 2, 3), (2, 3, 0, 1)), ("semi", XG, C_ + [c for k, c in enumerate(g3(3, 3, 4)) if k not in (4, 7, 3, 6)], (0, 1, 2, 3))):
    at = V3(x, 0, 0); box = (at, BX / 2 - .1); taken = Cells(); got = []; order = list(pick) + [k for k in range(len(cs)) if k not in pick]
    for i, k in enumerate(order): P = grow(cs[k] + at, .115 if name != "semi" else .07 if i < 4 else .12, taken, box); taken.put(P); got.append(P); m = hero[i] if i < 4 else ("dim", "dim2", "dim3")[k % 3]; tube(m, spline(P, 4), r_ * (1.55 if i < 4 else 1), 12 if i < 4 else 8)
    print("COUNT", name, "chains", len(got), "contour %.1f +- %.1f" % (np.mean([clen(P) for P in got]), np.std([clen(P) for P in got])), "Rg %.2f" % np.mean([rg(P) for P in got])); assert len(got) == dict(dilute=4, touch=12, semi=36)[name]
    [mark("%s_%s" % (name, hero[k]), P.mean(0)) for k, P in enumerate(got[:4])]; mark(name + "_top", at + V3(0, -BX[1] / 2, BX[2] / 2)); mark(name + "_low", at - V3(0, BX[1] / 2, BX[2] / 2))
mat("blue", (.06, .30, 1.0), .28, 1, .16); mat("green", (.05, .75, .42), .28, 1, .12); mat("gold", (1.0, .50, .06), .28, 1, .10); mat("violet", (.50, .28, 1.0), .28, 1, .12);
for m, c in (("dim", (.045, .09, .21)), ("dim2", (.03, .12, .21)), ("dim3", (.075, .085, .23))): mat(m, c, .45, .5)
STUDIO(.6)
