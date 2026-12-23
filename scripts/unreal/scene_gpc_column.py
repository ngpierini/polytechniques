# gpc-column: a steel SEC column with its front half cut away. Large coils pass between the beads, small ones wander through the pores and fall behind.
import openvdb as vdb
q_ = np.random.default_rng(5); X0, X1, Rc, Rb = -16.5, 16.5, 6.6, 2.05
size = dict(large=.95, mid=.66, small=.37); spots = []      # one moment of the race: all started at the inlet; the slowest covers about half the ground of the fastest
# beads and the coils that travel between them, pushed apart until nothing overlaps
B = [V3(x, y, z) for y, dx in ((.15, 0), (3.7, 2.2)) for x in np.arange(X0 + 1.9, X1 - 1.6, 4.6) + dx for z in ((-4.5, 0, 4.5) if y < 1 else (-2.4, 2.4))]; nb_ = len(B)
Lg = [V3(6.2, .1, 2.2), V3(8.4, .1, -2.4), V3(10.4, .1, 2.0), V3(12.4, .1, -1.6), V3(9.2, .1, 5.0)]; Md = [V3(.2, .1, 2.2), V3(3.2, .1, -2.2), V3(4.6, .1, 2.0)]
P = np.array(B + Lg + Md) + q_.normal(size=(nb_ + 8, 3)) * (.35, .12, .35); r_ = np.array([Rb] * nb_ + [size["large"] + .05] * 5 + [size["mid"] + .05] * 3); y0 = P[:, 1].copy()
for it in range(1500):
    d = P[:, None] - P[None]; l = np.linalg.norm(d, axis=2) + np.eye(len(P)) * 99; o = np.maximum(0, r_[:, None] + r_[None] + .06 - l); P += (d / l[..., None] * o[..., None]).sum(1) * .3; P[:, 1] += (y0 - P[:, 1]) * .02
    rad = np.hypot(P[:, 1], P[:, 2]); k = np.minimum(1, (Rc - .05 - r_) / rad); P[:, 1] *= k; P[:, 2] *= k; P[:, 0] = np.clip(P[:, 0], X0 + r_, X1 - r_)
l = np.linalg.norm(P[:, None] - P[None], axis=2) + np.eye(len(P)) * 99; print("PACK worst overlap %.2f" % (r_[:, None] + r_[None] - l).max()); Bd, Lg, Md = P[:nb_], P[nb_:nb_ + 5], P[nb_ + 5:]
# porous beads: a spinodal sponge inside each sphere, sliced by the cut plane y = 0
h = .09; gx, gy, gz = np.arange(X0 - .3, X1 + .3, h), np.arange(-.3, 6.2, h), np.arange(-Rc - .2, Rc + .2, h); X, Y, Z = [a.astype(np.float32) for a in np.meshgrid(gx, gy, gz, indexing="ij")]
Lp = 1.7; kv = q_.normal(size=(36, 3)); kv *= (2 * np.pi / Lp) / np.linalg.norm(kv, axis=1)[:, None]; F = np.zeros_like(X)
for v in kv: F += np.cos(v[0] * X + v[1] * Y + v[2] * Z + q_.uniform(0, 6.28)).astype(np.float32)
pore = (F / math.sqrt(18) + .06) / (2 * np.pi / Lp) * 1.1; sd = np.full_like(X, 9)
for b in Bd: sd = np.minimum(sd, np.sqrt((X - b[0]) ** 2 + (Y - b[1]) ** 2 + (Z - b[2]) ** 2) - Rb)
pore -= .20 * np.exp(np.minimum(sd, 0) / .22)       # openings narrow at the skin, so each bead still reads as a round bead
f = np.maximum(np.maximum(sd, -Y), np.where(Y < 2.9, pore, -9)); gr = vdb.FloatGrid(4 * h); gr.copyFromArray(np.clip(f, -4 * h, 4 * h).astype(np.float32)); v, t, q = gr.convertToPolygons(isovalue=0.0, adaptivity=0.0)
q = np.asarray(q); v = np.asarray(v) * h + V3(gx[0], gy[0], gz[0]); fc = np.vstack([np.asarray(t).reshape(-1, 3), q[:, [0, 1, 2]], q[:, [0, 2, 3]]]).astype(int)[:, ::-1]
for k, m in enumerate(("bead", "bead2", "bead3")):          # split along the column to stay under the size limit per part
    a = X0 - 1 + k * (X1 - X0 + 2) / 3; c = v[fc[:, 0], 0]; s_ = fc[(c >= a) & (c < a + (X1 - X0 + 2) / 3)]; u, i = np.unique(s_, return_inverse=True); add(m, v[u], i.reshape(-1, 3))
room = np.minimum(np.where(sd > 0, sd, pore), Rc - np.hypot(Y, Z))       # free space around a point: to the nearest bead outside, to the pore wall inside
clear = lambda p, r: p[1] < -r or room[tuple(np.clip(((p - V3(gx[0], gy[0], gz[0])) / h).round().astype(int), 0, np.array(room.shape) - 1))] > r
def saw(c, R, L, r):                         # a coil that does not touch itself, held inside a ball
    st = .16; n = int(L / st); gap = 2.35 * r
    for trial in range(25):
        p = [q_.normal(size=3) * R * .25]; u = q_.normal(size=3); u /= np.linalg.norm(u); bad = 0
        while len(p) < n and bad < 900:
            w = u + q_.normal(size=3) * .5 - p[-1] / R * .55 * (np.linalg.norm(p[-1]) / R) ** 2 * .6; w /= np.linalg.norm(w); e = p[-1] + w * st
            if w @ u > .5 and np.linalg.norm(e) < R and clear(e + V3(*c), r) and (len(p) < 7 or np.linalg.norm(np.array(p[:-5]) - e, axis=1).min() > gap): p.append(e); u = w
            else:
                bad += 1
                if bad % 25 == 0 and len(p) > 14: p = p[:-10]; u = (p[-1] - p[-2]) / st
        if len(p) == n: return np.array(p) + V3(*c)
    return None
tr, Lc = .07, {k: 20 * (s / .95) ** 1.7 for k, s in size.items()}       # contour length goes as size to the 1/0.588: chain length follows from the size drawn
def chain(m, c):
    p = saw(c, size[m], Lc[m], tr)
    if p is not None: tube(m, spline(p, 3), tr, 14)
    return p is not None
for c in Lg: assert chain("large", c)
for c in Md: assert chain("mid", c)
def seat(m, lo, hi, n, need, apart, inside=True):      # open pores at the cut face, widest first
    s = (slice(None, None, 3),) * 3; ok = (room[s] > need) & (X[s] > lo) & (X[s] < hi) & (Y[s] > -.12) & (Y[s] < .7) & ((sd[s] < -.2) if inside else (sd[s] > .1)); c = np.stack([X[s][ok], Y[s][ok], Z[s][ok]], -1); c = c[np.argsort(-room[s][ok] + q_.random(len(c)) * .2)]; out = []
    for p in c:
        if len(out) < n and all(np.linalg.norm(p - o) > apart for o in spots) and chain(m, p): out.append(p); spots.append(p)
    print("SEAT", m, len(out), "of", len(c)); return out
spots += list(Lg) + list(Md)
mp = seat("mid", -1.2, 5.2, 6, .20, 1.6); sp_ = seat("small", -8.6, -1.6, 16, .13, 1.2); sq = seat("small", -8.6, -1.6, 4, .30, 1.3, False)
# steel: back half of the tube, whole rings at both ends
aa = np.linspace(0, np.pi, 90); arc = lambda r, a: np.stack([0 * a, np.sin(a) * r, np.cos(a) * r], -1); e_ = .06
sec = np.vstack([arc(Rc + .9, aa), [[0, -.02, -Rc - .9 + e_], [0, -.02, -Rc - e_]], arc(Rc, aa[::-1]), [[0, -.02, Rc + e_], [0, -.02, Rc + .9 - e_]]]); xs_ = np.linspace(X0 - .6, X1 + .6, 24)
add("steel", (sec[None] + xs_[:, None, None] * V3(1, 0, 0)).reshape(-1, 3), grid(None, len(xs_), len(sec)))
def bev(p, e=.12, k=4):                      # rounded corners, so the smooth normals look right
    out = []; p = np.asarray(p, float)
    for a, b, c in zip(np.roll(p, 1, 0), p, np.roll(p, -1, 0)):
        u, w = b + (a - b) / np.linalg.norm(a - b) * e, b + (c - b) / np.linalg.norm(c - b) * e; out += [(1 - t) ** 2 * u + 2 * t * (1 - t) * b + t * t * w for t in np.linspace(0, 1, k)]
    out.append(out[0]); return np.array(out)
for s in (-1, 1):
    x = X1 if s > 0 else X0
    lathe("frit", bev([(.02, x), (Rc - .02, x), (Rc - .02, x + s * .5), (.02, x + s * .5)], .008), axis="x")
    lathe("cap", bev([(.5, x + s * .45), (8.2, x + s * .45), (8.2, x + s * 2.6), (7.2, x + s * 3.0), (2.0, x + s * 3.0), (2.0, x + s * 4.6), (.5, x + s * 4.6)], .16), axis="x", n=140)
    tube("steel", np.linspace(V3(x + s * .6, 0, 0), V3(x + s * 14, 0, 0), 12), .48, 32)
mat("bead", (.12, .23, .47), .5, .4); mat("bead2", (.12, .23, .47), .5, .4); mat("bead3", (.12, .23, .47), .5, .4)
mat("large", (1.0, .13, .36), .3, 1, .15); mat("mid", (1.0, .50, .06), .3, 1, .12); mat("small", (.02, .78, .55), .3, 1, .22)
mat("steel", (.42, .45, .50), .34, 0, 0, 1); mat("cap", (.36, .39, .44), .38, 0, 0, 1); mat("frit", (.30, .32, .36), .6, .1)
cam = dict(at=(0, -62, 13), to=(0, 0, -.2), lens=50, focus=63.0, fstop=2.0); STUDIO(.6)
for L_ in lights: L_["cd"] *= 1.35
for n_, c in (("large", Lg.mean(0)), ("large_hi", Lg[np.argmax(Lg[:, 2])]), ("large_lo", Lg[np.argmin(Lg[:, 2])]), ("mid", V3(2.5, 0, 0)), ("small", V3(-5, 0, 0)), ("inlet", V3(X0 - 4, 0, 0)), ("outlet", V3(X1 + 4, 0, 0)), ("wall_top", V3(0, 0, Rc + .9)), ("wall_low", V3(0, 0, -Rc - .9))): mark(n_, c)
