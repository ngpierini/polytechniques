# blender -b -P scenes.py -- <scene>: builds a still diagram as one OBJ per material + scene.json for still.py (Unreal)
# UE_DIA: working folder (meshes and renders stay out of the repo)
# units: the scene's own; x right, z up, camera looks along +y
import sys, os, json, math, heapq, numpy as np
N = sys.argv[sys.argv.index("--") + 1]; OUT = os.path.join(os.environ.get("UE_DIA") or os.path.expanduser("~/films/unreal/dia"), N); os.makedirs(OUT, exist_ok=True)
S = 10.0; parts, look, lights = {}, {}, []; rng = np.random.default_rng(7); V3 = lambda *a: np.array(a, float)
def add(mat, v, f, inner=False):
    v, f = np.asarray(v, float), np.asarray(f, int); c = v - v.mean(0); vol = np.einsum("ij,ij->i", c[f[:, 0]], np.cross(c[f[:, 1]], c[f[:, 2]])).sum()
    if (vol < 0) != inner and abs(vol) > 1e-9: f = f[:, ::-1]          # normals point out of the solid (into the bore for an inner wall)
    P = parts.setdefault(mat, [[], [], 0]); P[0].append(np.asarray(v, float)); P[1].append(np.asarray(f, int) + P[2]); P[2] += len(v)
def mat(name, color, rough=.35, coat=.8, emit=0, metal=0, glass=0, ior=1.47, dye=None): look[name] = dict(dye=dye, color=color, rough=rough, coat=coat, emit=emit, metal=metal, glass=glass, ior=ior)
def grid(m, nu, nv, wrapv=True):           # nu rings of nv points -> triangles
    i, j = np.meshgrid(np.arange(nu - 1), np.arange(nv if wrapv else nv - 1), indexing="ij"); j2 = (j + 1) % nv
    a, b, c, d = i * nv + j, i * nv + j2, (i + 1) * nv + j2, (i + 1) * nv + j
    return np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])
def sphere(m, p, r, n=40):
    t = np.linspace(0, np.pi, n)[:, None]; u = np.linspace(0, 2 * np.pi, 2 * n, endpoint=False)[None]
    v = np.stack([np.sin(t) * np.cos(u), np.sin(t) * np.sin(u), np.cos(t) * np.ones_like(u)], -1).reshape(-1, 3); add(m, V3(*p) + r * v, grid(None, n, 2 * n)[:, ::-1])
def spline(P, k=14):                       # Catmull-Rom through the points
    P = np.asarray(P, float); Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); t = np.linspace(0, 1, k, endpoint=False)[:, None]; out = []
    for a, b, c, d in zip(Q, Q[1:], Q[2:], Q[3:]): out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.vstack(out + [P[-1:]])
def tube(m, P, r, n=20, caps=True, inner=False):
    P = np.asarray(P, float); r = np.broadcast_to(np.asarray(r, float), (len(P),)); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None] + 1e-12
    x = np.cross(T[0], V3(.31, .52, .79)); x /= np.linalg.norm(x); X = []
    for t in T: x = x - t * (x @ t); x = x / np.linalg.norm(x); X.append(x)      # parallel transport: no twist
    X = np.array(X); Y = np.cross(T, X); a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    v = P[:, None] + r[:, None, None] * (np.cos(a)[None, :, None] * X[:, None] + np.sin(a)[None, :, None] * Y[:, None]); add(m, v.reshape(-1, 3), grid(None, len(P), n), inner)
    if caps: sphere(m, P[0], r[0], 14); sphere(m, P[-1], r[-1], 14)
def lathe(m, prof, at=(0, 0, 0), axis="z", n=96):      # closed profile (radius, height) turned round an axis
    p = np.asarray(prof, float); a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    v = np.stack([p[:, 0, None] * np.cos(a), p[:, 0, None] * np.sin(a), p[:, 1, None] * np.ones(n)], -1).reshape(-1, 3)
    if axis == "x": v = v[:, [2, 0, 1]]
    if axis == "y": v = v[:, [1, 2, 0]]
    add(m, v + V3(*at), grid(None, len(p), n))
def coil(c, n, step, rmax, avoid=None):    # self-avoiding-looking walk kept inside a ball
    P = [V3(0, 0, 0)]; d = rng.normal(size=3); d /= np.linalg.norm(d)
    while len(P) < n:
        d = d + rng.normal(size=3) * .6 - P[-1] * .16 * (np.linalg.norm(P[-1]) / rmax) ** 2; d /= np.linalg.norm(d); P.append(P[-1] + d * step)
    P = np.array(P); return spline(P - P.mean(0) + V3(*c), 8)
def light(at, to, cd, color=(1, 1, 1), size=60): lights.append(dict(at=list(at), to=list(to), cd=cd * .04, color=color, size=size))
cam = {}

if N == "gpc":
    import openvdb as vdb
    R, L = 7.2, 2.7; h = .085; g = np.arange(-R - 6 * h, R + 6 * h, h); X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
    k = rng.normal(size=(60, 3)); k *= (2 * np.pi / L) / np.linalg.norm(k, axis=1)[:, None]; ph = rng.uniform(0, 2 * np.pi, 60)
    F = sum(np.cos(q[0] * X + q[1] * Y + q[2] * Z + p) for q, p in zip(k, ph)) / math.sqrt(30)      # spinodal: the shape of real controlled-pore glass
    cut = -.6                              # everything nearer the camera than this plane is sliced away
    sd = np.sqrt(X ** 2 + Y ** 2 + Z ** 2) - R; pore = (F + .10) / (2 * np.pi / L) * 1.1          # >0 in the pores
    f = np.maximum(np.maximum(sd, cut - Y), pore)
    def surf(m, field):
        gr = vdb.FloatGrid(float(h * 4)); gr.copyFromArray(np.clip(field, -4 * h, 4 * h).astype(np.float32)); v, t, q = gr.convertToPolygons(isovalue=0.0, adaptivity=0.0)
        q = np.asarray(q); add(m, np.asarray(v) * h + g[0], np.vstack([np.asarray(t).reshape(-1, 3), q[:, [0, 1, 2]], q[:, [0, 2, 3]]])[:, ::-1])
    surf("bead", f)
    # a way through: cheapest path in the pore space close under the cut face, from the left edge to the right edge
    st = 4; Fz = pore[::st, ::st, ::st]; sdz = sd[::st, ::st, ::st]; gg = g[::st]; free = ((Fz > .16) | (sdz > .2)); D = {}; j0 = int(np.argmin(abs(gg - (cut + .25))))
    free &= (gg[None, :, None] < cut + 1.6) & (gg[None, :, None] > cut + .1); free &= ~((sdz > .2) & (np.abs(X[::st, ::st, ::st]) < R - 1.2) )
    near = lambda p: min(np.argwhere(free), key=lambda q: np.linalg.norm(gg[q] - V3(*p))); a, b = tuple(near((-R - .4, cut + .5, -1.6))), tuple(near((R + .4, cut + .5, -2.4)))
    pq, D, prev = [(0, a)], {a: 0}, {}
    nb = [(i, j, l) for i in (-1, 0, 1) for j in (-1, 0, 1) for l in (-1, 0, 1) if (i, j, l) != (0, 0, 0)]
    while pq:
        d, q = heapq.heappop(pq)
        if q == b: break
        if d > D[q]: continue
        for s_ in nb:
            w = tuple(np.add(q, s_))
            if min(w) < 0 or max(w) >= len(gg) or not free[w]: continue
            e = d + math.dist(q, w) * (1 + 2.5 * max(0, .55 - Fz[w]) + .8 * (gg[w[1]] - cut))
            if e < D.get(w, 1e9): D[w] = e; prev[w] = q; heapq.heappush(pq, (e, w))
    assert b in D, "no pore path"; q = b; path = [q]
    while q != a: q = prev[q]; path.append(q)
    path = np.array([gg[list(q)] for q in path[::-1]]); path = np.vstack([[-23, cut + .4, -4.4], [-13.5, cut + .4, -3.6], [-9.6, cut + .4, -2.4], path[2:-2:3], [9.4, cut + .4, -3.0], [14, cut + .4, -3.4], [23, cut + .4, -4.2]])
    print("PATH length %.1f across %.1f" % (np.linalg.norm(np.diff(path, axis=0), axis=1).sum(), path[-1][0] - path[0][0]))
    sp = spline(path, 10); tube("small_trail", sp, .055)
    s_ = np.concatenate([[0], np.linalg.norm(np.diff(sp, axis=0), axis=1).cumsum()]); s_ /= s_[-1]
    for u in (.03, .22, .36, .50, .64, .77, .97):       # one short chain at several moments of its way
        c = sp[np.searchsorted(s_, u)]; tube("small", coil(c, 18, .40, .5), .15)
    cand = np.argwhere((Fz > .75) & (sdz < -.8) & (gg[None, :, None] > cut + .3) & (gg[None, :, None] < cut + 1.2)); got = []
    for q in cand[rng.permutation(len(cand))]:          # more short chains, wherever a pore is open to the cut face
        c = gg[q]
        if len(got) < 9 and all(np.linalg.norm(c - o) > 2.6 for o in got) and np.linalg.norm(sp - c, axis=1).min() > 1.3: got.append(c); tube("small", coil(c, 18, .40, .5), .15)
    print("EXTRA", len(got))
    arc = lambda x: V3(x, cut - .4, 10.0 - .022 * x * x)
    A_ = np.array([arc(x) for x in np.linspace(-19.5, 19.5, 70)]); tube("large_trail", A_, .075)
    for x in (-13, .4, 13.4): tube("large", coil(arc(x), 100, .62, 1.75), .17)
    rr = rng.uniform([-17, 2, -9], [17, 16, 11], (90, 3))
    mat("bead", (.20, .34, .62), .5, .45); mat("small", (.02, .75, .60), .3, 1, .25); mat("small_trail", (.05, .9, .75), .5, 0, .7); mat("large", (1.0, .13, .36), .3, 1, .12); mat("large_trail", (1.0, .2, .45), .5, 0, .7)
    cam = dict(at=(0, -55, 5.0), to=(0, 0, 2.5), lens=50, focus=54.4, fstop=1.4)
    light((-16, -26, 24), (0, 0, 0), 620, (1, .95, .88), 60); light((22, -10, 6), (0, 0, 0), 200, (.55, .75, 1), 90); light((6, 22, 22), (0, 0, 2), 900, (.45, .8, 1), 90)

if N == "network":
    xs = (-10.5, 0, 10.5); nodes = []; 
    for i, x in enumerate(np.arange(-24, 24.1, 3.0)):
        for y in np.arange(-1.4, 10, 3.4):
            for z in (5.4, 8.2, 11.0): nodes.append(V3(x, y, z) + rng.uniform(-.85, .85, 3))
    nodes = np.array(nodes); deg = np.zeros(len(nodes), int); E = []
    D = np.linalg.norm(nodes[:, None] - nodes[None], axis=2); pairs = sorted((D[i, j], i, j) for i in range(len(nodes)) for j in range(i) if D[i, j] < 5.2); w = rng.permutation(len(pairs))
    for n_, (d, i, j) in enumerate(pairs):
        if deg[i] < 3 and deg[j] < 3 and rng.random() < .8: E.append((i, j)); deg[i] += 1; deg[j] += 1
    def strand(m, p, q, r, amp=.42, k=5):
        p, q = V3(*p), V3(*q); u = np.linspace(0, 1, k + 1)[:, None]; P = p + (q - p) * u; P[1:-1] += rng.normal(size=(k - 1, 3)) * amp * np.linalg.norm(q - p) / 6; tube(m, spline(P, 4 if m == "net" else 9), r, 8 if m == "net" else 28, m != "net")
    for i, j in E: strand("net", nodes[i], nodes[j], .13)
    for p, d in zip(nodes, deg):
        if d: sphere("node", p, .30, 9)
    used = set()
    def top(p):
        c = [i for i in np.argsort(np.linalg.norm(nodes - V3(*p), axis=1)) if deg[i] and i not in used and nodes[i][1] < 1.6 and nodes[i][2] < 6.6][0]; used.add(c); return nodes[c]
    for x, up in zip(xs, (3, 2, 1)):
        J = V3(x, -1.5, -.9); sphere("junction" if up == 3 else "junction_off", J, .82, 48)
        for dx in {3: (-3, 0, 3), 2: (-2.6, 2.6), 1: (0,)}[up]: strand("elastic", J, top((x + dx, -1.4, 5.0)), .24, .42, 5)
        for sx in {3: (), 2: (.75,), 1: (-1, 1)}[up]:
            e = J + V3(2.9 * sx, -.4, -3.3); strand("dangling", J, e, .24, .6, 5); sphere("free_end", e, .42, 28)
    mat("net", (.10, .30, .85), .35, .9, .05); mat("node", (.35, .60, 1.0), .3, 1, .1); mat("elastic", (.06, .33, 1.0), .28, 1, .18); mat("junction", (.12, .85, .55), .25, 1, .15)
    mat("junction_off", (.42, .47, .55), .35, .8); mat("dangling", (.95, .55, .12), .35, .9, .06); mat("free_end", (1.0, .72, .25), .3, 1, .5)
    cam = dict(at=(0, -46, 1.2), to=(0, 0, 2.0), lens=49, focus=44.6, fstop=.9)
    light((-18, -28, 22), (0, 0, 2), 720, (1, .96, .9), 90); light((24, -14, 2), (0, 0, 0), 240, (.55, .75, 1), 90); light((0, 26, 20), (0, 0, 4), 900, (.45, .8, 1), 100)

if N == "schlenk":
    def pipe(m, P, r, wall=.12):           # an open glass tube with real wall thickness
        tube(m, P, r, 48, False); tube(m, P, r - wall, 48, False, True)
        for e, o in ((P[0], P[1]), (P[-1], P[-2])): sphere_ring(m, e, V3(*e) - V3(*o), r, wall)
    def sphere_ring(m, c, d, r, w):        # the fire-polished lip that closes the wall
        d = V3(*d) / np.linalg.norm(d); x = np.cross(d, V3(.31, .52, .79)); x /= np.linalg.norm(x); y = np.cross(d, x); a = np.linspace(0, 2 * np.pi, 65); tube(m, V3(*c) + (r - w / 2) * (np.cos(a)[:, None] * x + np.sin(a)[:, None] * y), w * .56, 12, False)
    ln = lambda p, q, n=24: np.linspace(V3(*p), V3(*q), n)
    GZ, VZ = 8.2, 5.2
    pipe("glass_gas", ln((-25, 0, GZ), (14.2, 0, GZ), 60), .78); pipe("glass_vac", ln((-25, 0, VZ), (14.2, 0, VZ), 60), .78)
    tube("gas", ln((-24.9, 0, GZ), (14.0, 0, GZ), 60), .50); tube("vac", ln((-24.9, 0, VZ), (14.0, 0, VZ), 60), .50)
    taps = (-12, -5, 6.5)
    for n_, x in enumerate(taps):          # double oblique stopcock: barrel, bore to each manifold, key
        zc = (GZ + VZ) / 2; pipe("glass", ln((x, -.2, GZ - .7), (x, -1.0, zc + .5)), .33, .09); pipe("glass", ln((x, -.2, VZ + .7), (x, -1.0, zc - .5)), .33, .09)
        pipe("glass", ln((x, -.1, zc), (x, -2.2, zc)), .74, .13); tube("key", ln((x, -.2, zc), (x, -2.7, zc)), .56, 40)
        ang = {0: 1.2, 1: math.pi / 2, 2: 1.9}[n_]; d = V3(math.cos(ang), 0, math.sin(ang)); c = V3(x, -2.95, zc); tube("key", spline([c - d * 1.25, c - d * .6, c, c + d * .6, c + d * 1.25]), [.30 + .10 * abs(math.cos(t)) for t in np.linspace(0, 2 * math.pi, 57)], 28)
        o = spline([(x + .5, -1.3, zc - .1), (x + 1.35, -1.5, zc - .4), (x + 1.5, -1.6, zc - 1.6), (x + 1.5, -1.6, zc - 2.7)]); pipe("glass", o, .33, .09)
    # the middle port feeds the flask through rubber hose; the others hang capped
    zc = (GZ + VZ) / 2; x = taps[1] + 1.5; F = V3(2.5, -1.8, -6.0)
    for t_ in (taps[0], taps[2]): tube("hose", spline([(t_ + 1.5, -1.6, zc - 2.3), (t_ + 1.5, -1.6, 2.6), (t_ + 1.35, -1.7, 1.4)]), .47)
    side = F + V3(-3.9, 0, 5.15); tube("hose", spline([(x, -1.6, zc - 2.3), (x, -1.7, 1.6), (x + .15, -1.8, .3), (x + .9, -1.8, -.65), (side[0] - .5, side[1], side[2]), (side[0] + .2, side[1], side[2])], 20), .47)
    # Schlenk flask: round bottom, neck, side arm with its own tap, glass stopper, solution
    R, nr = 3.0, .95; t0 = math.asin(nr / R); a = np.linspace(math.pi, t0, 60); w = .16
    outer = [(max(1e-3, R * math.sin(t)), R * math.cos(t)) for t in a] + [(nr, 3.4), (nr, 5.6), (nr + .16, 5.85), (nr + .16, 6.1)]
    a2 = np.linspace(math.asin((nr - w) / (R - w)), math.pi, 60); inner = [(nr - .02, 6.1), (nr - w, 5.8), (nr - w, 3.4)] + [(max(1e-3, (R - w) * math.sin(t)), (R - w) * math.cos(t)) for t in a2]
    lathe("glass", outer + inner, F)
    sl = R - w - .02; tl = math.acos(-.15); a3 = np.linspace(math.pi, tl, 50); lathe("liquid", [(max(1e-3, sl * math.sin(t)), sl * math.cos(t)) for t in a3] + [(sl * math.sin(tl) * k, sl * math.cos(tl)) for k in (.98, .6, .3, 1e-3)], F)
    lathe("stopper", [(1e-3, 5.0), (.72, 5.0), (.78, 5.9), (1.15, 6.15), (1.2, 6.5), (.62, 6.7), (.5, 7.0), (.95, 7.3), (1.0, 7.6), (.7, 7.85), (1e-3, 7.9)], F)
    pipe("glass", ln(side, F + V3(-.8, 0, 5.15)), .36, .09); sx = side + V3(1.55, 0, 0); pipe("glass", ln(sx + V3(0, .6, 0), sx + V3(0, -.8, 0)), .58, .1); tube("key", ln(sx + V3(0, .5, 0), sx + V3(0, -1.2, 0)), .42, 36); tube("key", spline([sx + V3(-.8, -1.4, 0), sx + V3(0, -1.4, 0), sx + V3(.8, -1.4, 0)]), .22, 24)
    tube("bar", ln(F + V3(-.8, -.5, -2.45), F + V3(.8, .3, -2.45)), .26)
    lathe("cork", [(1.35 + .42 * math.cos(q), .42 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 40)], F + V3(0, 0, -2.78))
    # bubbler at the end of the gas line: dip tube under oil, a vent, rising bubbles
    B = V3(12.6, -1.5, -3.2); pipe("glass", spline([(12.6, 0, GZ - .7), (12.6, -.9, 6.75), (12.6, -1.45, 5.6), (12.6, -1.5, 3), (12.6, -1.5, -4.9)], 30), .36, .09)
    lathe("glass", [(1e-3, -3.2), (1.0, -3.1), (1.75, -2.5), (1.95, -1.6), (1.95, 3.6), (1.6, 4.4), (.62, 4.9), (.5, 5.0), (.5, 4.85), (1.5, 4.25), (1.81, 3.5), (1.81, -1.6), (1.62, -2.4), (.95, -2.95), (1e-3, -3.05)], B)
    lathe("oil", [(1e-3, -3.0), (.93, -2.92), (1.58, -2.38), (1.78, -1.6), (1.79, .9), (1.2, .86), (.42, .9), (.40, -1.72), (1e-3, -1.72)], B)
    pipe("glass", spline([B + V3(1.75, 0, 2.9), B + V3(2.7, 0, 3.0), B + V3(3.2, 0, 3.7), B + V3(3.2, 0, 4.9)], 16), .30, .08)
    for dz, dx, dy, r in ((-1.95, .1, -.3, .24), (-1.35, .72, -.5, .22), (-.7, .62, -.8, .27), (-.05, .95, -.6, .24), (.45, .5, -.9, .30), (-1.0, -.7, -.6, .17), (.1, -.72, -.8, .22)): sphere("bubble", B + V3(dx, dy, dz), r, 24)
    v = V3(0, 0, 0); add("wall", [(-60, 7, -9.2), (60, 7, -9.2), (60, 7, 40), (-60, 7, 40)], [(0, 1, 2), (0, 2, 3)]); add("bench", [(-60, -30, -9.2), (60, -30, -9.2), (60, 7, -9.2), (-60, 7, -9.2)], [(0, 1, 2), (0, 2, 3)])
    mat("glass", (.97, .99, 1), .02, glass=1); mat("glass_gas", (.80, 1, .97), .02, glass=1); mat("glass_vac", (.90, .86, 1), .02, glass=1)
    mat("gas", (.03, .75, .62), .6, 0, .55); mat("vac", (.33, .18, .95), .6, 0, .55); mat("key", (.80, .84, .88), .25, 1); mat("hose", (.70, .26, .07), .5, .35); mat("stopper", (.85, .92, .95), .3, 1)
    mat("liquid", (1, 1, 1), .02, glass=1, ior=1.36, dye=(.97, .55, .12)); mat("oil", (1, 1, 1), .02, glass=1, ior=1.40, dye=(.96, .84, .42)); mat("bubble", (1, 1, 1), .02, glass=1, ior=.72); mat("cork", (.62, .38, .18), .8, .1); mat("bar", (.95, .95, .95), .3, .8); mat("wall", (.018, .055, .085), .75, 0); mat("bench", (.02, .05, .075), .22, .6)
    cam = dict(at=(0, -52, 2.2), to=(0, 0, .55), lens=50, focus=50.5, fstop=4)
    light((-20, -26, 26), (0, 0, 0), 1150, (1, .96, .9), 120); light((26, -16, 12), (4, 0, 0), 700, (.6, .8, 1), 120); light((0, 4, 26), (0, 0, 0), 900, (.5, .85, 1), 100)

flip = lambda p: [p[0] * S, -p[1] * S, p[2] * S]
for m, (v, f, _) in parts.items():
    v, f = np.vstack(v) * S, np.vstack(f); n = np.zeros_like(v); fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    for k_ in range(3): np.add.at(n, f[:, k_], fn)
    n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12; assert np.isfinite(v).all(), m
    with open(os.path.join(OUT, m + ".obj"), "w") as o:
        np.savetxt(o, v, "v %.4f %.4f %.4f"); np.savetxt(o, n, "vn %.4f %.4f %.4f"); q = f + 1; np.savetxt(o, np.repeat(q, 2, 1), "f %d//%d %d//%d %d//%d")
    print("MESH", m, len(v), len(f))
missing = set(parts) - set(look); assert not missing, missing
json.dump(dict(name=N, S=S, parts=list(parts), look={k: look[k] for k in parts}, cam={**cam, "at": flip(cam["at"]), "to": flip(cam["to"]), "focus": cam["focus"] * S}, lights=[{**l, "at": flip(l["at"]), "to": flip(l["to"])} for l in lights]), open(os.path.join(OUT, "scene.json"), "w"))
