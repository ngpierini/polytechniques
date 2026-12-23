# one porous GPC bead cut open, seen at an angle: small coils wander through the pores, large coils are wider than the pores and go round
import openvdb as vdb
R, L = 7.4, 2.5; h = .075; g = np.arange(-R - 6 * h, R + 6 * h, h, dtype=np.float32); X, Y, Z = np.meshgrid(g, g, g, indexing="ij"); r8 = np.random.default_rng(7)
k = r8.normal(size=(60, 3)); k *= (2 * np.pi / L) / np.linalg.norm(k, axis=1)[:, None]; ph = r8.uniform(0, 2 * np.pi, 60); F = np.zeros_like(X)
for q, p in zip(k.astype(np.float32), ph): F += np.cos(q[0] * X + q[1] * Y + q[2] * Z + np.float32(p))
F /= math.sqrt(30)                         # spinodal: the shape of real controlled-pore glass
sd = np.sqrt(X ** 2 + Y ** 2 + Z ** 2) - R; pore = (F + .10) / (2 * np.pi / L) * 1.1          # >0 in the pores
Q = -Y - .4                                # >0 where the bead is cut away: the front half
f = np.maximum(np.maximum(sd, Q), pore)
gr = vdb.FloatGrid(float(h * 4)); gr.copyFromArray(np.clip(f, -4 * h, 4 * h).astype(np.float32)); v, t, q = gr.convertToPolygons(isovalue=0.0, adaptivity=0.0); q = np.asarray(q); add("bead", np.asarray(v) * h + g[0], np.vstack([np.asarray(t).reshape(-1, 3), q[:, [0, 1, 2]], q[:, [0, 2, 3]]])[:, ::-1])
st = 4; Fz, sdz, Qz = pore[::st, ::st, ::st], sd[::st, ::st, ::st], Q[::st, ::st, ::st]; gg = g[::st]; free = ((Fz > .14) & (sdz < .2) & (Qz < -.1)) | ((sdz > .2) & (np.abs(X[::st, ::st, ::st]) > R - 1.6))
ix = np.argwhere(free); near = lambda p: tuple(ix[np.argmin(np.linalg.norm(gg[ix] - V3(*p), axis=1))]); a, b = near((-R - .4, -.5, -.6)), near((R + .4, .8, -1.6)); pq, D, prev = [(0, a)], {a: 0}, {}; nb = [(i, j, l) for i in (-1, 0, 1) for j in (-1, 0, 1) for l in (-1, 0, 1) if (i, j, l) != (0, 0, 0)]
while pq:                                  # cheapest way through the pores, close under the cut faces
    d, q = heapq.heappop(pq)
    if q == b: break
    if d > D[q]: continue
    for s_ in nb:
        w = tuple(int(x) for x in np.add(q, s_))
        if min(w) < 0 or max(w) >= len(gg) or not free[w]: continue
        e = d + math.dist(q, w) * (1 + 2.5 * max(0, .5 - Fz[w]) + 1.2 * max(0, -Qz[w] - .3))
        if e < D.get(w, 1e9): D[w] = e; prev[w] = q; heapq.heappush(pq, (e, w))
assert b in D, "no pore path"; q = b; path = [q]
while q != a: q = prev[q]; path.append(q)
path = np.array([gg[list(q)] for q in path[::-1]], float); path = np.vstack([[-26, -3, -2.6], [-16, -2, -2.2], [-10.4, -1, -1.2], path[2:-2:3], [10.4, .4, -2.2], [16, -1, -3.0], [26, -3, -3.6]]); sp = spline(path, 10); tube("small_trail", sp, .045)
s_ = np.concatenate([[0], np.linalg.norm(np.diff(sp, axis=0), axis=1).cumsum()]); s_ /= s_[-1]; small = lambda c: tube("small", coil(c, 34, .26, .5), .095, 12)
for u in (.10, .24, .34, .44, .54, .64, .74, .88): small(sp[np.searchsorted(s_, u)])      # one short chain at several moments of its way
cand = np.argwhere((Fz > .55) & (sdz < -.6) & (Qz < -.25) & (Qz > -1.0)); got = []
for q in cand[r8.permutation(len(cand))]:  # more short chains, wherever a pore opens on a cut face
    c = gg[q].astype(float)
    if len(got) < 16 and all(np.linalg.norm(c - o) > 2.0 for o in got) and np.linalg.norm(sp - c, axis=1).min() > 1.1: got.append(c); small(c)
print("EXTRA", len(got)); arc = lambda x: V3(x, -3.2, 10.0 - .022 * x * x)
tube("large_trail", np.array([arc(x) for x in np.linspace(-24, 24, 80)]), .055); big = [arc(x) for x in (-12.5, .2, 13.0)]
for c in big: P = coil(c, 230, .40, 1.9); print("LARGE coil across %.1f, pore %.1f" % (np.ptp(P, axis=0).mean(), L / 2)); tube("large", P, .115, 14)
cam = dict(at=(-17, -46, 9), to=(0, 0, 2.3), lens=43, focus=48, fstop=.6); STUDIO(.7)
mat("bead", (.20, .34, .62), .5, .45); mat("small", (.02, .75, .60), .3, 1, .25); mat("small_trail", (.05, .9, .75), .5, 0, .7); mat("large", (1.0, .13, .36), .3, 1, .12); mat("large_trail", (1.0, .2, .45), .5, 0, .7)
for i, c in enumerate(big): mark("large%d" % i, c)
for i, u in enumerate((.10, .44, .88)): mark("small%d" % i, sp[np.searchsorted(s_, u)])
mark("bead", (0, 0, 0)); mark("bead_top", (0, 0, R)); mark("bead_low", (0, 0, -R))
