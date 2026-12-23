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
def mat(name, color, rough=.35, coat=.8, emit=0, metal=0, glass=0, ior=1.47, dye=None, stain=None, tex=None): look[name] = dict(tex=tex, stain=stain, dye=dye, color=color, rough=rough, coat=coat, emit=emit, metal=metal, glass=glass, ior=ior)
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
    if not isinstance(axis, str): w = V3(*axis) / np.linalg.norm(axis); x = np.cross(w, V3(.31, .52, .79)); x /= np.linalg.norm(x); v = v @ np.array([x, np.cross(w, x), w])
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

def mark(name, p):                         # where a point lands on the page's 680-wide picture
    a, b = V3(*cam["at"]), V3(*cam["to"]); w = (b - a) / np.linalg.norm(b - a); x = np.cross(w, V3(0, 0, 1)); x /= np.linalg.norm(x); y = np.cross(x, w); d = V3(*p) - a; k = cam["lens"] / 36 * 680 / (d @ w)
    print("MARK %s %.0f %.0f" % (name, 340 + k * (d @ x), 340 * cam.get("aspect", .5625) - k * (d @ y)))
if N == "schlenk" or N[:3] == "fpt":                         # modelled on photographs of real lines and flasks; about 1.94 cm to the unit; the flask pictures are closer in, 1.42
    ln = lambda p, q, n=24: np.linspace(V3(*p), V3(*q), n); unit = lambda v: V3(*v) / np.linalg.norm(v)
    def lip(m, c, d, r, w):                # the fire-polished end that closes a glass wall
        d = unit(d); x = unit(np.cross(d, V3(.31, .52, .79))); y = np.cross(d, x); a = np.linspace(0, 2 * np.pi, 49); tube(m, V3(*c) + (r - w / 2) * (np.cos(a)[:, None] * x + np.sin(a)[:, None] * y), w * .58, 10, False)
    def pipe(m, P, r, wall=.12, n=40):
        P = np.asarray(P, float); r = np.broadcast_to(np.asarray(r, float), (len(P),)); tube(m, P, r, n, False); tube(m, P, r - wall, n, False, True); lip(m, P[0], P[0] - P[1], r[0], wall); lip(m, P[-1], P[-1] - P[-2], r[-1], wall)
    def barb(p, d, L=2.1):                 # the ridged hose connector
        u = np.linspace(0, 1, 61); r = .27 + .13 * np.where(u > .12, 1 - (u * 5.2) % 1, .3); pipe("glass", V3(*p) + np.outer(u * L, unit(d)), r, .08, 32)
    def tap(c, k, h, L=.95):               # stopcock: glass barrel, ground-glass plug, glass T handle, retaining nut behind
        c, k, h = V3(*c), unit(k), unit(h); pipe("glass", ln(c - k * L, c + k * L), .60, .11); tube("ground", ln(c - k * (L + .15), c + k * (L + .25)), np.linspace(.40, .47, 24), 40)
        tube("glass", ln(c + k * (L + .2), c + k * (L + .62)), .26, 28); q = c + k * (L + .95); s_ = np.cross(h, k); A_, B_ = np.meshgrid(np.linspace(.02, np.pi - .02, 40), np.linspace(0, 2 * np.pi, 48, endpoint=False), indexing="ij"); w_ = np.sin(A_) ** .55
        add("glass", (q + (1.45 * np.cos(A_))[..., None] * h + (.55 * w_ * np.cos(B_))[..., None] * k + ((.17 + .13 * np.cos(A_) ** 2) * w_ * np.sin(B_))[..., None] * s_).reshape(-1, 3), grid(None, 40, 48)); tube("nut", ln(c - k * (L + .12), c - k * (L + .55), 8), .52, 6); tube("ring", ln(c - k * (L + .0), c - k * (L + .12), 4), .58, 30)
    def grip(c, axis, e, R, base, red=True):       # a three-finger clamp: two fingers on one jaw, one on the other, gripping a glass cylinder of radius R
        c, a, e = V3(*c), unit(axis), unit(e); e = unit(e - a * (e @ a)); f = np.cross(a, e); g = .17
        for s, offs in ((1, (-.45, .45)), (-1, (0,))):
            for o in offs:
                th = np.radians(np.linspace(38, 138, 26)); arc = c + a * o + (R + g + .03) * (np.outer(np.cos(th), e) + s * np.outer(np.sin(th), f)); neck = [c + e * (R + 1.75) + s * f * .30 + a * o * .6, c + e * (R + 1.05) + s * f * (R * .55 + .25) + a * o]
                tube("steel", spline([neck[0], neck[1], arc[0], arc[4]], 8), .13, 14); tube("vinyl", arc, g, 18)
            j_ = c + e * (R + 1.35) + s * f * .52; tube("brass", ln(j_ - s * f * .2, j_ + s * f * .75, 8), .11, 12); tube("brass", ln(j_ + s * f * .75 - a * .42, j_ + s * f * .75 + a * .42, 12), .13, 12)
        b0 = c + e * (R + 1.45); tube("cast", ln(b0, b0 + e * .95, 8), .44, 8); base = V3(*base); tube("steel", ln(b0 + e * .8, base), .22, 20); boss(base)
    def boss(p): p = V3(*p); tube("cast", ln(p - V3(0, .75, 0), p + V3(0, .75, 0), 6), .62, 8); tube("brass", ln(p + V3(0, -.7, .1), p + V3(0, -1.35, .1), 6), .12, 12); tube("brass", ln(p + V3(-.42, -1.35, .1), p + V3(.42, -1.35, .1), 10), .13, 12)
    def bez(a, b, c, d, n=60): s = np.linspace(0, 1, n)[:, None]; return V3(*a) * (1 - s) ** 3 + 3 * V3(*b) * s * (1 - s) ** 2 + 3 * V3(*c) * s ** 2 * (1 - s) + V3(*d) * s ** 3
    def joint(p, d, r=.40, L=1.5):         # a ground-glass joint: frosted taper inside a rimmed socket
        p, d = V3(*p), unit(d); s = np.linspace(0, 1, 30); pipe("glass", p + np.outer(s * L, d), r + .10 + .06 * s + .12 * np.exp(-((s - 1) / .05) ** 2), .07, 36); tube("ground", p + np.outer(s * L * .96, d), r + .01 + .05 * s, 36)
    LY_ = 5.0; fib_ = lambda n: (lambda i: np.stack([np.cos(np.pi * (1 + 5 ** .5) * i) * np.sqrt(1 - (1 - 2 * i / n) ** 2), np.sin(np.pi * (1 + 5 ** .5) * i) * np.sqrt(1 - (1 - 2 * i / n) ** 2), 1 - 2 * i / n], -1))(np.arange(n) + .5)
    import bmesh; bm_ = bmesh.new(); [bm_.verts.new(v_) for v_ in fib_(12)]; bm_.verts.index_update(); bmesh.ops.convex_hull(bm_, input=bm_.verts); HULL = np.array([[v_.index for v_ in f_.verts] for f_ in bm_.faces])
    R = 3.0; u = unit((-.74, 0, .67))
    def flask(F, is_open):                 # Schlenk flask: round bottom, ground-glass socket with a rim, side arm off the shoulder with its own stopcock
        w = .15; nr = .80; t0 = math.asin(nr / R); a = np.linspace(math.pi, t0, 70); zt = R * math.cos(t0)
        outer = [(max(1e-3, R * math.sin(q)), R * math.cos(q)) for q in a] + [(nr, zt + .4), (.83, zt + .75), (.97, zt + 3.5), (1.08, zt + 3.58), (1.10, zt + 3.72), (1.02, zt + 3.8)]
        a2 = np.linspace(math.asin((nr - w) / (R - w)), math.pi, 70); inner = [(.87, zt + 3.76), (.85, zt + 3.57), (.715, zt + .75), (nr - w, zt + .5)] + [(max(1e-3, (R - w) * math.sin(q)), (R - w) * math.cos(q)) for q in a2]; lathe("glass", outer + inner, F)
        lathe("ground", [(.708, zt + .78), (.843, zt + 3.55), (.79, zt + 3.55), (.655, zt + .78)], F)       # 24/40 ground joint: 24 mm across at the top, 40 mm long, 1:10 taper
        lathe("glass", [(1e-3, zt + .70), (.50, zt + .73), (.62, zt + .9), (.775, zt + 3.55), (.80, zt + 3.85), (.56, zt + 4.05), (.56, zt + 4.25), (1.02, zt + 4.42), (1.10, zt + 4.6), (1.07, zt + 4.8), (.85, zt + 4.92), (1e-3, zt + 4.95), (1e-3, zt + 4.82), (.80, zt + 4.80), (.98, zt + 4.64), (.92, zt + 4.52), (.46, zt + 4.30), (.46, zt + 4.0), (.68, zt + 3.80), (.54, zt + .95), (1e-3, zt + .82)], F)       # hollow glass stopper
        pipe("glass", np.array([F + u * k_ for k_ in np.linspace(R - .05, R + 1.35, 12)]), np.linspace(.50, .34, 12), .09, 36); tap(F + u * (R + 1.75), (0, -1, 0), u if is_open else (.67, 0, .74), .8)      # handle along the arm: open; across it: closed; barb(F + u * (R + 2.2), u, 2.1)
    mat("glass", (1, 1, 1), .015, glass=1); mat("ground", (1, 1, 1), .38, glass=1, ior=1.3); mat("nut", (.05, .20, .55), .4, .4); mat("ring", (.75, .75, .72), .5, .2); mat("hose", (.36, .13, .035), .5, .3, stain=(.14, .05, .02, .5, .1, .5));
    mat("frost", (.80, .87, .92), .9, 0, stain=(.52, .64, .72, .10, .10, .7)); mat("rimfrost", (.80, .87, .92), .9, 0); mat("ice", (.80, .84, .80), .35, .6); mat("ln2", (1, 1, 1), .02, glass=1, ior=1.03, dye=(.86, .94, 1)); mat("collar", (.06, .16, .34), .45, .4); mat("dry_blue", (.05, .13, .55), .75, .1); mat("dry_pink", (.60, .22, .34), .75, .1); mat("wool", (.75, .75, .72), .95, 0)      # drawn with little refraction: a true index squashes what stands in it
    mat("alu", (.62, .63, .64), .48, .15, metal=.55); mat("silver", (.86, .87, .88), .10, 0, metal=1); mat("tape_gas", (.02, .42, .34), .6, .1); mat("tape_vac", (.24, .12, .62), .6, .1); mat("liquid", (1, 1, 1), .02, glass=1, ior=1.36, dye=(.93, .42, .08)); mat("oil", (1, 1, 1), .02, glass=1, ior=1.42, dye=(.93, .78, .36)); mat("bubble", (1, 1, 1), .02, glass=1, ior=.72); mat("bar", (.9, .9, .9), .35, .5)
    mat("liner", (.33, .34, .315), .6, .1, tex="liner"); mat("slot", (.012, .013, .014), .8, 0); mat("bench", (.030, .032, .036), .42, .25, tex="bench")
    mat("cork", (.50, .27, .115), .9, 0, stain=(.13, .055, .02, 1.1, 1.1, .85)); mat("steel", (.55, .56, .58), .32, 0, metal=1); mat("cast", (.20, .21, .22), .5, .2, metal=.6); mat("brass", (.55, .38, .14), .35, 0, metal=1); mat("vinyl", (.42, .045, .03), .55, .2)
if N == "schlenk":
    GZ, VZ, BZ = 9.4, 7.2, -9.2; GY = 1.3; zc = VZ - 2.4; mr = .82
    # the two manifolds: plain clear glass, told apart by a band of coloured tape as people do in the lab
    for z_, y_, tp, xl, xr in ((GZ, GY, "tape_gas", -16.8, 18.4), (VZ, 0, "tape_vac", -10.6, 13.2)):
        pipe("glass", ln((xl, y_, z_), (xr, y_, z_), 80), mr, .15, 64)
        for x in (-8.9, 9.4): tube(tp, ln((x - .32, y_, z_), (x + .32, y_, z_), 6), mr + .03, 48, False)
    def capend(p, d):                      # the bank necks down to a ground joint, closed by a cap-style stopper held with a pinch clamp
        lathe("glass", [(mr - .14, -.05), (mr, -.05), (mr - .04, .25), (.52, .7), (.50, .95), (.42, 2.3), (.34, 2.3), (.41, .95), (.42, .75), (mr - .18, .22)], p, d); lathe("ground", [(.505, .98), (.585, .98), (.50, 2.28), (.425, 2.28)], p, d)
        lathe("glass", [(.60, .98), (.76, .90), (.78, 1.02), (.69, 1.12), (.61, 2.5), (.45, 2.85), (.22, 2.98), (.30, 3.2), (.24, 3.42), (1e-3, 3.48), (1e-3, 2.80), (.36, 2.70), (.52, 2.44), (.60, 1.1)], p, d)
        d = V3(*d); p = V3(*p); [tube("steel", ln(p + d * (z_ - .05), p + d * (z_ + .05), 4), R_, 40, False) for z_, R_ in ((.80, .66), (1.22, .80))]; [tube("steel", ln(p + d * .78 + V3(0, y_, .74), p + d * 1.26 + V3(0, y_, .84), 6), .09, 10) for y_ in (-.3, .3)]; tube("steel", ln(p + d * 1.0 + V3(0, 0, .8), p + d * 1.0 + V3(0, 0, 1.35), 6), .10, 10); tube("brass", ln(p + d * 1.0 + V3(-.28, 0, 1.35), p + d * 1.0 + V3(.28, 0, 1.35), 6), .12, 10)
    capend((18.35, GY, GZ), (1, 0, 0)); capend((13.15, 0, VZ), (1, 0, 0)); capend((-10.55, 0, VZ), (-1, 0, 0))
    ax = unit((0, -.94, -.34))             # as on Chemglass CG-4440: the stopcocks hang under both tubes, each tube drops into the barrel, the hose port leaves straight down
    for x, an in ((-6, 90), (5.6, 20), (11.2, 155)):
        c = V3(x, -.35, zc); s_ = V3(1, 0, 0); h_ = unit(np.cross(ax, s_)); tap(c, ax, math.sin(math.radians(an)) * h_ * (-1 if h_[2] < 0 else 1) + math.cos(math.radians(an)) * s_, 1.15)
        pipe("glass", ln((x, .0, VZ - .74), (x, -.25, zc + .5), 16), .30, .08); pipe("glass", spline([(x, GY, GZ - .74), (x, GY, VZ - .4), (x, GY - .05, zc + 1.5), (x, .75, zc + .62), (x, .45, zc + .28)], 10), .30, .08)
        pipe("glass", ln((x, -.35, zc - .5), (x, -.35, zc - 1.1), 8), .30, .08); barb((x, -.35, zc - 1.05), (0, 0, -1), 1.9)
    fs = 2.2 / 3; F = V3(2.6, -1.9, BZ + 4.11 * fs); R = 3.0; u = unit((-.74, 0, .67)); port = lambda x: V3(x, -.35, zc - 1.95)
    # one hose feeds the flask; the other two ports are bare hose nipples
    e_ = F + u * (R + 2.9) * fs; tube("hose", bez(port(-6), port(-6) - V3(0, 0, 3.6), e_ + u * 3.0, e_), .38, 28)
    was = {m: len(q[0]) for m, q in parts.items()}; B0 = BZ; BZ = F[2] - 4.11; flask(F, True)
    w = .15; sl = R - w - .02; tl = math.acos(-.22); a3 = np.linspace(math.pi, tl, 50); lathe("liquid", [(max(1e-3, sl * math.sin(q)), sl * math.cos(q)) for q in a3] + [(sl * math.sin(tl) * k_, sl * math.cos(tl)) for k_ in (.98, .6, .3, 1e-3)], F); tube("bar", ln(F + V3(-.75, -.6, -2.42), F + V3(.75, .2, -2.42)), .24, 24)
    # cork ring: as wide as the flask, flat-topped, bevelled inside to seat it, its cut surface rough and flecked
    cp = [(1.25, 0), (2.85, 0), (2.98, .12), (3.0, 1.85), (2.88, 2.0), (2.12, 2.0), (1.80, 1.55), (1.45, .7)]; q_ = []
    for (r0, z0), (r1, z1) in zip(cp, cp[1:] + cp[:1]): m_ = max(2, int(math.hypot(r1 - r0, z1 - z0) / .07)); q_ += [(r0 + (r1 - r0) * k_ / m_, z0 + (z1 - z0) * k_ / m_) for k_ in range(m_)]
    n0 = len(parts.get("cork", [[]])[0]); lathe("cork", q_ + q_[:1], (F[0], F[1], BZ), n=300); vv = parts["cork"][0][n0]; g_ = vv.reshape(len(q_) + 1, 300, 3); nz_ = rng.normal(size=g_.shape[:2]); nz_[-1] = nz_[0]; g_[:, :, :] += (g_ - V3(F[0], F[1], BZ + 1)) * (nz_ * .006)[:, :, None]
    for m, q in parts.items():
        for v_ in q[0][was.get(m, 0):]: v_[:] = F + (v_ - F) * fs      # drawn at R = 3, then brought to a 250 mL flask beside the other glassware
    BZ = B0
    # bubbler: small, oil over a dip tube, held by a three-finger clamp on the lattice
    B = V3(17.0, -1.6, -2.2); br = .50; pipe("glass", spline([(17.0, GY, GZ - .75), (17.0, .6, 7.4), (17.0, -1.2, 6.2), (17.0, -1.6, 4.4)], 14), .20, .06, 32); tube("hose", ln((17.0, -1.6, 5.0), (17.0, -1.6, 3.4)), .32, 28)
    # after the usual glassmaker's pattern: a tall slim tube, a small reservoir head that catches oil drawn back, a centre tube almost to the bottom, a short side vent
    lathe("glass", [(.17, 6.0), (.17, 5.35), (.30, 5.2), (.45, 4.95), (.47, 4.7), (.47, 3.75), (.40, 3.6), (.40, 3.5), (br, 3.35), (br, -2.2), (.43, -2.5), (.25, -2.68), (1e-3, -2.74), (1e-3, -2.66), (.21, -2.60), (.36, -2.45), (br - .07, -2.18), (br - .07, 3.28), (.33, 3.46), (.15, 3.40), (.15, -2.2), (.10, -2.2), (.10, 3.46), (.34, 3.66), (.40, 3.8), (.40, 4.68), (.38, 4.9), (.26, 5.12), (.11, 5.3), (.11, 6.0)][::-1], B)
    pipe("glass", ln(B + V3(br - .04, 0, 2.95), B + V3(br + 1.35, 0, 2.95)), .17, .05, 24)
    lathe("oil", [(1e-3, -2.64), (.20, -2.58), (.35, -2.43), (br - .08, -2.16), (br - .08, -.35), (.3, -.38), (.16, -.35), (.16, -2.22), (1e-3, -2.22)], B)
    for dz, dx, dy, r in ((-2.05, .22, -.18, .07), (-1.72, .27, -.17, .08), (-1.35, .22, -.22, .08), (-.98, .28, -.16, .09), (-.62, .2, -.24, .10), (-.36, .27, -.16, .10)): sphere("bubble", B + V3(dx, dy, dz), r, 18)
    LY = LY_; grip(B + V3(0, 0, 1.3), (0, 0, 1), (.62, .78, 0), br, (21.2, LY - .7, B[2] + 1.3))
    # cold trap: vapour from the line drops into the jacket, the pump draws through the centre tube; the body stands in liquid nitrogen
    T = V3(-15.2, -.9, 0); tr = 1.15; pipe("glass", spline([(-9.7, 0, VZ - .75), (-9.7, -.3, 3.9), (-9.8, -.8, 2.6), (-10.6, -.9, 1.75), (-12.2, -.9, 1.6), (T[0] + tr - .05, T[1], 1.6)], 12), .36, .08, 32); joint((-12.6, -.9, 1.6), (1, 0, 0), .42, 1.5)
    tb = -7.2; q3 = np.linspace(math.pi, math.pi / 2, 24); lathe("glass", [(max(1e-3, tr * math.sin(q)), tb + tr * math.cos(q)) for q in q3] + [(tr, 2.2), (tr - .02, 2.45), (tr + .04, 4.3), (tr + .16, 4.4), (tr + .16, 4.6), (tr - .04, 4.6), (tr - .12, 2.5), (tr - .12, 2.2)] + [(max(1e-3, (tr - .12) * math.sin(q)), tb + (tr - .12) * math.cos(q)) for q in q3[::-1]], T)
    lathe("ground", [(.36, 2.5), (tr - .13, 2.5), (tr - .06, 4.5), (.36, 4.5)], T); lathe("glass", [(.36, 4.62), (tr + .10, 4.62), (tr + .10, 4.85), (.7, 5.2), (.36, 5.5)], T)
    pipe("glass", spline([T + V3(0, 0, -6.2), T + V3(0, 0, -2), T + V3(0, 0, 3), T + V3(0, 0, 5.6), T + V3(-.25, .1, 6.25), T + V3(-1.0, .3, 6.5), T + V3(-1.7, .5, 6.5)], 12), .34, .08, 32); barb(T + V3(-1.6, .48, 6.5), (-1, .3, 0), 1.6)
    lathe("frost", [(tr + .015, tb + .2), (tr + .06, -5), (tr + .05, -1.4), (tr + .015, -.2), (tr + .005, -.2), (tr + .005, tb + .2)], T); lathe("ice", [(1e-3, tb - tr + .14), (.7, tb - .72), (tr - .14, tb), (tr - .15, tb + .9), (.6, tb + 1.15), (1e-3, tb + 1.0)], T)
    h0 = T + V3(-2.4, .72, 6.5); tube("hose", bez(h0, h0 + V3(-3.0, 1.2, .2), h0 + V3(-1.6, 4.2, -4), h0 + V3(-1.0, 4.4, -15.5)), .52, 28)
    Dz = BZ + .02; lathe("alu", [(1e-3, -.02), (3.22, -.02), (3.25, .05), (3.25, 1.0), (3.17, 1.08), (3.17, 8.75), (3.22, 8.85), (3.18, 9.05), (3.04, 9.12), (2.92, 9.05), (2.9, 8.9), (3.05, 8.8), (3.05, .3), (1e-3, .3)], (T[0], T[1], Dz), n=160)      # aluminium housing up to the rim, silvered glass inside
    lathe("silver", [(2.34, 1.4), (1.9, .85), (1e-3, .7), (1e-3, .58), (2.0, .7), (2.5, 1.3), (2.5, 8.7), (2.72, 9.1), (2.95, 9.0), (2.98, 9.12), (2.72, 9.24), (2.42, 9.0), (2.34, 8.6)], (T[0], T[1], Dz), n=160)
    lathe("ln2", [(1e-3, .84), (1.82, .98), (2.28, 1.5), (2.28, 7.3), (1e-3, 7.3)], (T[0], T[1], Dz)); lathe("rimfrost", [(2.30, 7.45), (2.31, 8.5), (2.34, 8.5), (2.34, 7.45)], (T[0], T[1], Dz))
    grip(T + V3(0, 0, 3.45), (0, 0, 1), (.62, .78, 0), tr + .04, (-10.6, LY_ - .7, 3.45))
    # drying column: nitrogen comes in at the foot, leaves dry at the top; the indicator has turned pink where the damp gas enters
    C = V3(-20.7, 1.7, -7.2); cr = 1.75; ch = 13.6; side = unit((.62, -.78, 0))
    lathe("glass", [(1e-3, 0), (cr - .1, 0), (cr, .12), (cr, ch), (cr - .13, ch), (cr - .13, .2), (1e-3, .15)], C, n=128); cR = cr * 1.19; lathe("smoke", [(1e-3, ch + .8), (cR - .15, ch + .8), (cR, ch + .65), (cR, ch - .5), (cR - .12, ch - .6), (cr + .03, ch - .6), (cr + .03, ch + .15), (1e-3, ch + .15)][::-1], C, n=160)
    tube("ring", ln(C + V3(0, 0, ch - .75), C + V3(0, 0, ch - .62), 4), cr + .07, 64, False)
    a_ = np.linspace(-math.pi * .80, -math.pi * .36, 40); add("paper", np.array([(C[0] + (cr + .02) * math.cos(q), C[1] + (cr + .02) * math.sin(q), C[2] + z_) for z_ in (5.6, 8.9) for q in a_]), grid(None, 2, 40, False))
    for z_, w0, w1, hh in ((8.35, .56, .60, .26), (7.85, .50, .66, .07), (7.6, .46, .70, .07), (7.35, .50, .66, .07), (6.75, .44, .72, .07), (6.5, .44, .72, .07), (6.1, .50, .66, .14)): a_ = np.linspace(-math.pi * (w1 + .02), -math.pi * (w0 - .02), 24); add("print", np.array([(C[0] + (cr + .035) * math.cos(q), C[1] + (cr + .035) * math.sin(q), C[2] + z_ + dz) for dz in (0, hh) for q in a_]), grid(None, 2, 24, False))
    lo, hi = C + side * (cr - .05) + V3(0, 0, .85), C + side * (cr - .05) + V3(0, 0, ch - 1.35)
    for p_ in (lo, hi): tube("glass", ln(p_, p_ + side * .35), .36, 32); barb(p_ + side * .3, side, 1.1)
    ho = hi + side * .75; tube("hose", bez(ho, ho + side * 2.0 + V3(0, 0, .2), (-20.4, GY, GZ), (-17.9, GY, GZ)), .40, 28); pipe("glass", ln((-18.6, GY, GZ), (-16.7, GY, GZ)), .27, .07, 28); lathe("glass", [(.27, -.0), (.5, .12), (mr, .5), (mr - .14, .5), (.4, .22), (.18, .1)], (-16.95, GY, GZ), (1, 0, 0))
    li = lo + side * .75; tube("hose", bez(li, li + side * 1.7, li + V3(-.6, -2.2, -2.0), (-27, -2.0, BZ + .5)), .40, 28)
    q_ = np.random.default_rng(3); cell = {}; k_ = 0
    for _ in range(120000):                 # granules packed at random, no two overlapping
        z_ = q_.uniform(2.0, ch - 2.2); a_ = q_.uniform(0, 6.283); rr = (cr - .30) * math.sqrt(q_.uniform(.35, 1)); p_ = V3(rr * math.cos(a_), rr * math.sin(a_), z_); c_ = tuple(np.floor(p_ / .34).astype(int))
        if any(np.linalg.norm(p_ - o) < .27 for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) for o in cell.get((c_[0] + dx, c_[1] + dy, c_[2] + dz), ())): continue
        cell.setdefault(c_, []).append(p_); g_ = fib_(12) * q_.uniform(.13, .185, (12, 1)); add("dry_pink" if z_ < 4.2 + q_.normal() * .25 else "dry_blue", C + p_ + g_, HULL); k_ += 1
    print("GRANULES", k_)
    for z_ in (1.62, ch - 2.02): lathe("wool", [(1e-3, z_), (cr - .16, z_), (cr - .16, z_ + .26), (1e-3, z_ + .26)], C)      # felt pads, held by steel plates and, at the top, a spring
    for z_ in (1.5, ch - 1.76): lathe("steel", [(1e-3, z_), (cr - .2, z_), (cr - .2, z_ + .08), (1e-3, z_ + .08)], C)
    s_ = np.linspace(0, 1, 160); tube("steel", C + np.stack([(cr - .55) * np.cos(s_ * 18), (cr - .55) * np.sin(s_ * 18), ch - 1.6 + 1.6 * s_], -1), .07, 10)
    grip(C + V3(0, 0, 10.2), (0, 0, 1), (.9, .44, 0), cr, (-16.9, LY_ - .6, C[2] + 10.2)); tube("steel", ln((-16.9, LY_, BZ), (-16.9, LY_, 26)), .30, 24)
    # lattice of steel rods at the back of the hood, holding the line
    for x in (-10.6, 1.2, 21.2): tube("steel", ln((x, LY, BZ), (x, LY, 26)), .30, 24)
    for z_ in (1.4, 12.0): tube("steel", ln((-30, LY + .7, z_), (30, LY + .7, z_)), .30, 24); [boss((x, LY + .2, z_)) for x in (-10.6, 1.2, 21.2)]
    for x, xg in ((-10.6, -7.4), (1.2, 1.2)):
        for z_, y_ in ((GZ, GY), (VZ, 0)): grip((xg, y_, z_), (1, 0, 0), (0, 1, -.12), mr, (x, LY - .3, z_ - .3))
    # the hood: stained liner with baffle slots, spotted epoxy bench, things left standing about
    box = lambda m, lo, hi: add(m, [[(lo, hi)[(k_ >> b_) & 1][b_] for b_ in range(3)] for k_ in range(8)], [(0, 2, 3), (0, 3, 1), (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4), (2, 6, 7), (2, 7, 3), (0, 4, 6), (0, 6, 2), (1, 3, 7), (1, 7, 5)])
    HY = 10.0; box("slot", (-60, HY + 1.2, BZ), (60, HY + 1.6, 40))
    for x0, x1 in ((-60, -13.6), (-13.4, 8.9), (9.1, 60)): [box("liner", (x0, HY, z0), (x1, HY + .4, z1)) for z0, z1 in ((BZ + 1.3, 3.6), (4.5, 40))]
    for x in (-14.7, -12.3, 7.8, 10.2):
        for z_ in (-6.6, 2.4, 5.7): sphere("steel", (x, HY - .02, z_), .20, 12)
    box("bench", (-60, -30, BZ - 2), (60, HY + 1.2, BZ))
    def bottle(m, x, y, R_, H, nk, wall=.12): lathe(m, [(1e-3, 0), (R_ - .15, 0), (R_, .2), (R_, H * .62), (R_ * .9, H * .70), (nk, H * .84), (nk, H * .95), (nk - wall, H * .95), (nk - wall, H * .84), (R_ * .9 - wall, H * .69), (R_ - wall, H * .61), (R_ - wall, .25), (1e-3, .2)], (x, y, BZ))
    AX = 12.4; bottle("amber", AX, 7.7, 2.2, 9.6, .95); lathe("cap", [(1e-3, 0), (1.2, 0), (1.25, 1.4), (1.1, 1.55), (1e-3, 1.55)], (AX, 7.7, BZ + 8.8)); a_ = np.linspace(-math.pi * .95, -.05 * math.pi, 40); add("label", np.array([(AX + 2.23 * math.cos(q), 7.7 + 2.23 * math.sin(q), BZ + z_) for z_ in (1.5, 4.9) for q in a_]), grid(None, 2, 40, False))
    bottle("poly", -6.6, 7.7, 1.9, 8.2, .9); lathe("cap_red", [(1e-3, 0), (1.05, 0), (1.05, 1.0), (.4, 1.3), (1e-3, 1.3)], (-6.6, 7.7, BZ + 7.6)); tube("poly", spline([(-6.6, 7.7, BZ + 8.8), (-6.6, 7.7, BZ + 10.0), (-6.1, 7.7, BZ + 10.7), (-5.0, 7.7, BZ + 10.6), (-4.0, 7.7, BZ + 10.0)]), .16, 14)
    lathe("glass", [(1e-3, 0), (1.75, 0), (1.9, .2), (1.9, 4.6), (2.05, 4.8), (1.92, 4.8), (1.78, 4.6), (1.78, .25), (1e-3, .14)], (8.0, 1.6, BZ)); lathe("residue", [(1e-3, .16), (1.74, .2), (1.74, .9), (1e-3, .88)], (8.0, 1.6, BZ)); tube("poly", ln((6.8, 1.4, BZ + .4), (10.0, 1.9, BZ + 6.8)), .17, 12)
    mat("amber", (1, 1, 1), .03, glass=1, dye=(.55, .20, .03)); mat("smoke", (1, 1, 1), .05, glass=1, ior=1.3, dye=(.42, .37, .38)); mat("paper", (.62, .62, .58), .8, 0); mat("print", (.05, .06, .09), .8, 0); mat("cap", (.02, .02, .022), .4, .3); mat("cap_red", (.42, .035, .025), .4, .4); mat("label", (.58, .56, .50), .8, 0, stain=(.30, .20, .10, .12, .12, .6)); mat("poly", (.55, .57, .56), .5, .3); mat("residue", (.16, .08, .02), .4, .5)
    cam = dict(at=(0, -64, 6.0), to=(0, 0, .9), lens=50, focus=62.4, fstop=1.6)
    light((-4, -8, 27), (0, 3, -4), 820, (1, .965, .88), 150); light((-24, -30, 10), (0, 0, 0), 340, (.86, .93, 1), 100); light((26, -18, 8), (6, 0, 0), 170, (.80, .90, 1), 80)
    for n_, p_ in (("gas", (-8.9, GY, GZ)), ("vac", (-8.9, 0, VZ)), ("tap", (5.6, -2.4, zc - .7)), ("port", port(5.6)), ("flask", F), ("flask_R", F + V3(3 * fs, 0, 0)), ("sidetap", F + u * (R + 1.75) * fs), ("bubbler", B), ("bubbler_low", B - V3(0, 0, 2.2)), ("trap", T + V3(0, 0, 3.5)), ("dewar_low", (T[0], T[1] - 3, BZ)), ("dewar_top", (T[0], T[1], 0)), ("column", C + V3(0, 0, 6)), ("column_low", C), ("column_top", C + V3(0, 0, ch + .7)), ("col_in", lo), ("neck", F + V3(0, 0, 5) * fs)): mark(n_, p_)

if N[:3] == "fpt":                         # freeze, evacuate, isolate, thaw: one flask, one camera, four moments
    k = int(N[3]); BZ = -7.6; F = V3(0, 0, {1: -1.2, 2: -1.2, 3: 2.0, 4: -1.2}[k]); flask(F, k < 3)      # open to nitrogen, open to vacuum, then shut
    si = R - .15 - .02; lv = -.35; tl = math.acos(lv / si); cap = lambda s, l: [(max(1e-3, s * math.sin(q)), s * math.cos(q)) for q in np.linspace(math.pi, math.acos(l / s), 50)] + [(math.sqrt(s * s - l * l) * f_, l) for f_ in (.98, .6, .3, 1e-3)]
    if k == 1: lathe("frozen", cap(si, -1.45), F); lathe("liquid", [(max(1e-3, math.sqrt(si * si - 1.44 ** 2) * f_), -1.44) for f_ in (1e-3, .3, .6, .98)] + cap(si, lv)[[i_ for i_, q in enumerate(cap(si, lv)) if q[1] > -1.44][0]:], F)      # freezing from the bottom up
    elif k in (2, 3): lathe("frozen", cap(si, lv)[:-4] + [(math.sqrt(si * si - lv * lv) * f_, lv + .10 * math.cos(f_ * 7) * (1 - f_)) for f_ in np.linspace(.99, 1e-3, 24)], F)
    else:
        lathe("liquid", cap(si, lv), F); q = np.random.default_rng(11); core = fib_(900); core = core * (1 + .10 * np.sin(core @ V3(3, 1, 2) * 2) + .07 * np.sin(core @ V3(-2, 4, 1) * 3))[:, None] * V3(1.25, 1.0, .62)
        bm2 = bmesh.new(); [bm2.verts.new(v_) for v_ in core]; bm2.verts.index_update(); bm2.verts.ensure_lookup_table(); hl = bmesh.ops.convex_hull(bm2, input=bm2.verts); add("frozen", F + V3(.1, .3, -1.75) + core, [[v_.index for v_ in f_.verts] for f_ in bm2.faces])
        got = []
        for _ in range(9000):              # gas leaving as it melts: small below, larger as it rises
            p_ = V3(q.uniform(-2.3, 2.3), q.uniform(-2.4, .2), q.uniform(-2.5, lv - .12)); s_ = .08 + .17 * (p_[2] + 2.5) / 2.2 * q.uniform(.5, 1.3)
            if len(got) < 110 and np.linalg.norm(p_) < si - s_ - .12 and np.linalg.norm((p_ - V3(.1, .3, -1.75)) / V3(1.45, 1.2, .85)) > 1 and all(np.linalg.norm(p_ - o) > s_ + r_ + .05 for o, r_ in got): got.append((p_, s_)); sphere("bubble", F + p_, s_, 14)
        for i_ in range(60): a_, r_ = q.uniform(0, 6.28), 2.5 * math.sqrt(q.uniform(.05, 1)); sphere("glass", F + V3(r_ * math.cos(a_), r_ * math.sin(a_), lv + .04), q.uniform(.12, .27), 16)
    gap = math.radians(47)
    if k < 4:                              # frost: water vapour from the room settles wherever the glass is below 0 C. The wall is a cooling fin: held at -196 C by the bath, it warms towards room temperature over L = sqrt(k d / h)
        U_ = 1.417; L_ = 100 * math.sqrt(1.1 * .002 / 6) / U_; wet = BZ + 5.7 + 1.2; q = np.random.default_rng(5)      # 2 mm borosilicate, still air 6 W/m2K; wet = bath level measured from the flask's centre
        def crystals(C_, n_, grow):        # each a small pointed grain standing on the surface
            keep = q.random(len(n_)) < grow; C_, n_, grow = C_[keep], n_[keep], grow[keep]; a_ = np.cross(n_, q.normal(size=n_.shape)); a_ /= np.linalg.norm(a_, axis=1)[:, None]; b_ = np.cross(n_, a_); s_ = (.022 + .035 * q.random(len(n_)) * grow)[:, None]
            six = np.stack([C_ + n_ * s_ * 1.3, C_ + a_ * s_, C_ + b_ * s_, C_ - a_ * s_, C_ - b_ * s_, C_ - n_ * s_ * .2], 1).reshape(-1, 3); f_ = np.array([(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1), (5, 2, 1), (5, 3, 2), (5, 4, 3), (5, 1, 4)]); add("rime", six, (f_[None] + 6 * np.arange(len(n_))[:, None, None]).reshape(-1, 3)); return len(n_)
        n_ = fib_(60000); n_ = n_[(n_[:, 2] < .95) & (np.linalg.norm(n_ - u, axis=1) > .2)]; z_ = n_[:, 2] * R; up = R * (np.arcsin(np.clip(n_[:, 2], -1, 1)) - math.asin(wet / R)); T_ = 20 - 216 * np.exp(-np.maximum(up, 0) / L_)
        ice = 611.2 * np.exp(22.46 * T_ / (272.62 + T_)); grow = np.where(T_ < 0, np.clip(1 - ice / 1170, 0, 1), 0)      # how far the air (1170 Pa of water: 20 C, 50 % humidity) is above saturation at the glass
        rim = BZ + 7.3 + 1.2
        if k < 3: grow = grow * (z_ > wet + .05) * (.25 + .75 * np.clip((z_ - wet) / (rim - wet + .4), 0, 1))      # none under the liquid; little below the rim, where dry nitrogen boiling off keeps the damp air out
        c1 = crystals(F + n_ * R, n_, grow * {1: .55, 2: 1, 3: .62}[k] * (.72 + .28 * np.sin(n_ @ V3(9, 4, 7) + 2 * np.sin(n_ @ V3(-5, 11, 3)))))
        # the Dewar: its jacket keeps the outside near room temperature, so frost sits on the lip and only trails off below it where the cold air spills
        th = q.uniform(-math.pi / 2 + gap, 1.5 * math.pi - gap, 26000); s = q.random(26000); e = np.stack([np.cos(th), np.sin(th), 0 * th], -1); Z = V3(0, 0, 1.0); w3 = np.array([.30, .60])[None] < s[:, None]; part = w3.sum(1); f3 = np.where(part == 0, s / .3, np.where(part == 1, (s - .3) / .3, (s - .6) / .4))[:, None]
        lip3 = e * (3.98 + .72 * f3) + Z * (BZ + 7.32 + .05 * np.sin(np.pi * f3)); inn = e * 3.84 + Z * (BZ + 5.8 + 1.5 * f3); out = e * 4.81 + Z * (BZ + 6.93 - .6 * f3); P_ = np.where(part[:, None] == 0, lip3, np.where(part[:, None] == 1, inn, out)); N_ = np.where(part[:, None] == 0, Z + 0 * e, np.where(part[:, None] == 1, -e, e))
        c2 = crystals(P_, N_, np.where(part == 0, .95, np.where(part == 1, .7, .8 * np.exp(-3.2 * f3[:, 0]))) * (.7 + .3 * np.sin(5 * th + 2 * np.sin(3 * th)))); print("FROST glass below 0 C up to %.1f cm above the bath; crystals: flask %d, Dewar %d" % (L_ * U_ * math.log(216 / 20), c1, c2))
        if k < 3:                          # the bath boils against the warm flask, harder while the solution is still giving up heat
            for _ in range(150 if k == 1 else 30): th, hh = q.uniform(0, 6.28), q.uniform(-2.7, wet - .1); rr = math.sqrt(max(0, R * R - hh * hh)) + q.uniform(.08, .45); sphere("glass", F + V3(rr * math.cos(th), rr * math.sin(th), hh), q.uniform(.04, .10), 10)
    vessel = lambda ri, H, rb: lathe("glass", [(1e-3, 0), (ri - .3, 0), (ri + .12, .35), (ri + .16, 1.0), (ri + .16, H - .1), (ri + .3, H), (ri + .22, H + .14), (ri + .02, H), (ri, 1.0), (ri - .3, .4), (1e-3, .22)], (0, 0, BZ), n=128)
    if k < 4:
        gap = math.radians(47); from mathutils.geometry import tessellate_polygon
        def shell(m, prof, n=150):         # turned like a lathe, but with a window left open at the front
            a_ = np.linspace(-math.pi / 2 + gap, 1.5 * math.pi - gap, n); q = np.array(prof, float); k_ = len(q); v_ = np.stack([q[None, :, 0] * np.cos(a_)[:, None], q[None, :, 0] * np.sin(a_)[:, None], BZ + q[None, :, 1] + 0 * a_[:, None]], -1).reshape(-1, 3)
            f_ = [w_ for i_ in range(n - 1) for j_ in range(k_) for w_ in ((i_ * k_ + j_, (i_ + 1) * k_ + j_, (i_ + 1) * k_ + (j_ + 1) % k_), (i_ * k_ + j_, (i_ + 1) * k_ + (j_ + 1) % k_, i_ * k_ + (j_ + 1) % k_))]; end = [tuple(w_) for w_ in tessellate_polygon([[(x_, y_, 0) for x_, y_ in prof]])]; up_ = lambda w_: (q[w_[1]][0] - q[w_[0]][0]) * (q[w_[2]][1] - q[w_[0]][1]) - (q[w_[1]][1] - q[w_[0]][1]) * (q[w_[2]][0] - q[w_[0]][0]) > 0
            ar = sum(q[j_][0] * q[(j_ + 1) % k_][1] - q[(j_ + 1) % k_][0] * q[j_][1] for j_ in range(k_)) > 0; end = [w_ if up_(w_) == ar else w_[::-1] for w_ in end]; f_ += end + [tuple((n - 1) * k_ + x_ for x_ in w_[::-1]) for w_ in end]; add(m, v_, f_)
        shell("alu", [(4.62, .75), (4.62, 7.0), (4.45, 7.12), (4.48, 7.3), (4.68, 7.36), (4.82, 7.25), (4.80, 7.05), (4.80, .75)]); lathe("alu", [(1e-3, 0), (4.72, 0), (4.80, .08), (4.80, .76), (4.62, .76), (4.62, .3), (1e-3, .3)], (0, 0, BZ), n=160)
        shell("silver", [(3.86, 1.6), (3.86, 6.95), (4.12, 7.3), (4.46, 7.2), (4.46, 7.06), (4.16, 7.14), (3.98, 6.9), (3.98, 1.6)]); lathe("silver", [(1e-3, .78), (3.2, .82), (3.72, 1.2), (3.86, 1.61), (3.98, 1.61), (3.84, 1.1), (3.25, .70), (1e-3, .66)], (0, 0, BZ), n=160)
        lathe("ln2", [(1e-3, .80), (3.18, .85), (3.70, 1.25), (3.84, 1.7), (3.84, 5.7 if k < 3 else 5.2), (1e-3, 5.7 if k < 3 else 5.2)], (0, 0, BZ), n=128)
    else: vessel(4.6, 6.4, 0); lathe("water", [(1e-3, .24), (4.28, .42), (4.58, 1.0), (4.58, 5.6), (1e-3, 5.6)], (0, 0, BZ), n=128)
    zt = R * math.cos(math.asin(.8 / R)); grip(F + V3(0, 0, zt + 2.3), (0, 0, 1), (.75, .66, 0), .93, (5.6, 4.6, F[2] + zt + 2.3)); tube("steel", ln((5.6, 5.3, BZ), (5.6, 5.3, 24)), .30, 24); tube("steel", ln((-30, 5.9, 9.6), (30, 5.9, 9.6)), .30, 24); boss((5.6, 5.4, 9.6))
    e_ = F + u * (R + 2.9); hs = bez(V3(-6.4, -.3, 16), V3(-6.6, -.3, 11), e_ + u * 3.6, e_, 120); tube("hose", hs, .46, 28)
    if k < 3: i_ = np.argmin(abs(hs[:, 2] - 7.4)); tube(("tape_gas", "tape_vac")[k - 1], hs[i_ - 4:i_ + 5], .50, 32)      # same tape colours as the manifolds
    box = lambda m, lo, hi: add(m, [[(lo, hi)[(k_ >> b_) & 1][b_] for b_ in range(3)] for k_ in range(8)], [(0, 2, 3), (0, 3, 1), (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4), (2, 6, 7), (2, 7, 3), (0, 4, 6), (0, 6, 2), (1, 3, 7), (1, 7, 5)])
    box("liner", (-60, 10, BZ + 1.3), (-3.1, 10.4, 40)); box("liner", (-2.9, 10, BZ + 1.3), (60, 10.4, 40)); box("slot", (-60, 11.2, BZ), (60, 11.6, 40)); box("bench", (-60, -30, BZ - 2), (60, 11.2, BZ))
    mat("frozen", (.93, .84, .64), .5, .4, .04, stain=(.97, .95, .90, .12, .12, .9)); mat("rime", (.90, .94, .97), .75, 0); mat("water", (1, 1, 1), .02, glass=1, ior=1.04, dye=(.80, .93, .97))
    cam = dict(at=(0, -44, 5.5), to=(0, 0, .75), lens=85, focus=42.2, fstop=2.2, aspect=1.1)
    if k == 4: cam.update(at=(0, -44, 4.0), to=(0, 0, -.6), lens=140)      # close in on the bubbles
    light((-4, -8, 22), (0, 1, -3), 560, (1, .965, .88), 110); light((-22, -26, 8), (0, 0, 0), 230, (.86, .93, 1), 80); light((20, -16, 8), (0, 0, 0), 120, (.80, .90, 1), 70)
    for n_, p_ in (("flask", F), ("tap", F + u * (R + 1.75)), ("hose", (-6.4, 0, 9)), ("hosetape", hs[np.argmin(abs(hs[:, 2] - 7.4))]), ("barb", e_), ("head", F + V3(0, 0, 1.5)), ("neck", F + V3(0, 0, 5))): mark(n_, p_)

def frame(D, z=0., f=50., dx=0.):          # a level camera D away; mark() gives the page position of a point in it
    global cam; cam = dict(at=(dx, -D, z), to=(dx, 0, z), lens=f, focus=D, fstop=2.0)
def wander(n, step, amp, d=(1, 0, 0), stiff=.7, seed=0):      # a chain running mostly along d
    r = np.random.default_rng(seed); d = V3(*d); u = d.copy(); P = [V3(0, 0, 0)]
    for _ in range(n): u = stiff * u + d * .22 + r.normal(size=3) * amp - .05 * (P[-1] - d * (P[-1] @ d)); u /= np.linalg.norm(u); P.append(P[-1] + u * step)
    return np.array(P)
def fib(n): i = np.arange(n) + .5; q = np.arccos(1 - 2 * i / n); a = np.pi * (1 + 5 ** .5) * i; return np.stack([np.cos(a) * np.sin(q), np.sin(a) * np.sin(q), np.cos(q)], -1)
STUDIO = lambda k=1: (light((-18, -30, 22), (0, 0, 0), 760 * k, (1, .96, .9), 80), light((24, -14, 2), (0, 0, 0), 260 * k, (.55, .75, 1), 90), light((4, 24, 20), (0, 0, 0), 850 * k, (.45, .8, 1), 100))

if N in ("lamella", "stack"):              # chain-folded crystals after Odian sec. 1-5a: stems parallel, standing across the thin direction, folding back at both faces
    def crystal(x0, z0, nx, ny, H, a=.82, gold=(), loose=.10, m=("stem", "stem2")):      # one platelet; returns points on its faces where chains leave
        out = []
        for j in range(ny):
            y = (j - (ny - 1) / 2) * a * 1.05; P = []; mt = "chain" if j in gold else m[j % len(m)]; up = True
            for k in range(nx):
                x = x0 + (k - (nx - 1) / 2) * a + (j % 2) * a / 2; za, zb = (z0 - H / 2, z0 + H / 2) if up else (z0 + H / 2, z0 - H / 2); s = 1 if up else -1
                P += [(x, y, za + (zb - za) * q) for q in (0, .25, .5, .75, 1)]
                if k < nx - 1:
                    h = a * .55 if rng.random() > loose else rng.uniform(1.6, 2.6); w = rng.uniform(-.5, .5) if h > 1 else 0      # mostly tight folds to the next stem, now and then a loose loop
                    P += [(x + a * .16, y + w * .5, zb + s * h * .75), (x + a * .5, y + w, zb + s * h), (x + a * .84, y + w * .5, zb + s * h * .75)]
                up = not up
            e = V3(*P[0]); f = V3(*P[-1]); sf = 1 if not up else -1; out += [(e, -1), (f, sf)]; tube(mt, spline(P, 4), .20 if mt == "chain" else .17, 10)
        return out
    def tangle(m, a, b=None, n=9, amp=1.5, r=.15):      # an amorphous length of chain, from a to b or just wandering off
        a = V3(*a); d = np.zeros((n, 3)); q = np.linspace(0, 1, n)[:, None]; w_ = rng.normal(size=(n, 3)) * amp * np.sin(np.pi * np.clip(q, 0, 1 if b is not None else .5))
        P = a + (V3(*b) - a) * q + w_ if b is not None else a + np.cumsum(np.vstack([[0, 0, 0], rng.normal(size=(n - 1, 3)) * amp * .7]), 0); tube(m, spline(P, 6), r, 9)
    if N == "lamella":
        H = 11.0; ends = crystal(0, 0, 25, 7, H, gold=(0,)); 
        for k_, (e, s) in enumerate(ends): tangle("chain" if k_ < 2 else "amor", e, e + V3(np.sign(e[0]) * rng.uniform(2, 5), rng.uniform(-1, 3), s * rng.uniform(1, 5)), 7, .8, .20 if k_ < 2 else .15)
        frame(47, -.2); cam.update(at=(17, -44, 13), to=(0, 0, -.2)); mark("top", (0, -2.6, H / 2)); mark("bottom", (0, -2.6, -H / 2)); mark("left_top", (-10, -2.6, H / 2)); mark("left_bottom", (-10, -2.6, -H / 2)); mark("fold", (4, -2.6, H / 2 + .5))
    else:
        H, G = 4.6, 3.4; zs = [(k - 1) * (H + G) for k in range(3)]; faces = []
        for k, z in enumerate(zs): crystal(0, z, 29, 6, H, loose=.16)
        for k in range(2):                 # between the crystals: loops, loose ends, and tie chains that hold neighbouring crystals together
            zl, zh = zs[k] + H / 2 + .3, zs[k + 1] - H / 2 - .3
            for _ in range(95): x, y, s = rng.uniform(-11.8, 11.8), rng.uniform(-2.7, 2.4), rng.random() < .5; x2 = np.clip(x + rng.uniform(-3.5, 3.5), -11.8, 11.8); zm = (zl + zh) / 2 + rng.uniform(-.4, .4); tangle("amor", (x, y, zl if s else zh), (x2, rng.uniform(-2.7, 2.4), zm), 7, .75, .13)
            for x in (-8.2, -1.6, 4.4, 9.6): tangle("chain", (x, -2.4, zl - .3), (x + rng.choice((-1.6, 1.6)), -2.4, zh + .3), 6, .55, .22)
        frame(66, 0); cam.update(at=(18, -64, 12), to=(0, 0, 0)); mark("crystal", (-11.8, -2.6, 0)); mark("amorphous", (12, -2.6, (H + G) / 2)); mark("tie", (-1.6, -2.4, (H + G) / 2)); mark("h_top", (-12, -2.6, H / 2)); mark("h_low", (-12, -2.6, -H / 2))
    mat("stem", (.05, .27, .95), .32, .8, .06); mat("stem2", (.09, .42, 1.0), .32, .8, .06); mat("chain", (1.0, .50, .06), .3, .8, .22); mat("amor", (.10, .55, .60), .4, .5, .05); STUDIO(.6)

if N == "spherulite":                      # cut in half: ribbon-like fibrils leave the nucleus, twist together and branch to fill space
    R = 10.5
    def ribbon(m, a, d, r0, r1, ph):
        d = d / np.linalg.norm(d); n_ = max(8, int((r1 - r0) * 5)); s = np.linspace(r0, r1, n_); side = np.cross(d, V3(.3, .2, .93)); side /= np.linalg.norm(side); nn = np.cross(d, side); bend = rng.normal(size=2) * .05
        c = a + np.outer(s - r0, d) + np.outer((s - r0) ** 2 * bend[0] * .35, side) + np.outer((s - r0) ** 2 * bend[1] * .35, nn); th = 2 * np.pi * s / 3.4 + ph; w = np.cos(th)[:, None] * side + np.sin(th)[:, None] * nn; t_ = np.cross(d, w); hw, ht = .30, .055
        v = np.stack([c + w * hw + t_ * ht, c - w * hw + t_ * ht, c - w * hw - t_ * ht, c + w * hw - t_ * ht], 1).reshape(-1, 3); f = grid(None, n_, 4); f = np.vstack([np.asarray(f), [(0, 2, 1), (0, 3, 2), (4 * n_ - 4, 4 * n_ - 3, 4 * n_ - 2), (4 * n_ - 4, 4 * n_ - 2, 4 * n_ - 1)]]); add(m, v, f); return c, s
    D_ = fib(900); D_ = D_[D_[:, 1] > -.02]
    for k, d in enumerate(D_):
        lvl = k % 9; start = .5 if lvl == 0 else 3.0 if lvl < 4 else 6.0; m = ("fib1", "fib2", "fib3")[k % 3]; ribbon(m, d * start, d + rng.normal(size=3) * .05, start, R * rng.uniform(.95, 1.0), rng.uniform(-.35, .35))      # branches start further out, so the density stays even
    P_ = np.linspace(0, 2 * np.pi, 240, endpoint=False)
    for k, a_ in enumerate(P_):            # the cut face itself, densely packed
        d = V3(math.cos(a_), .02 * rng.normal(), math.sin(a_)); start = .4 if k % 12 == 0 else 2.0 if k % 6 == 0 else 4.0 if k % 2 == 0 else 6.6; ribbon(("fib1", "fib2", "fib3")[k % 3], d * start, d + V3(rng.normal() * .03, 0, rng.normal() * .03), start, R * rng.uniform(.96, 1.0), rng.uniform(-.3, .3))
    sphere("nucleus", (0, 0, 0), .55, 40)
    mat("fib1", (.05, .30, .95), .34, .8, .05); mat("fib2", (.12, .50, 1.0), .34, .8, .05); mat("fib3", (.35, .70, 1.0), .34, .8, .05); mat("nucleus", (1.0, .50, .06), .3, .8, .5)
    frame(50, 0); cam.update(at=(11, -48, 11), to=(0, 1.5, 0)); STUDIO(.6); mark("nucleus", (0, 0, 0)); mark("edge", (R, 0, 0)); mark("mid", (R * .6, 0, 0))

if N == "mesh":
    c = 6.0; nx, nz = 13, 7; sol = [("small", V3(-2.5 * c, 0, .5 * c), .15 * c), ("mid", V3(-.5 * c, 0, -.5 * c), .4 * c), ("big", V3(2.0 * c, 0, .5 * c), 1.0 * c)]
    sol[2][1][0] = 2.5 * c; sol[2][1][1] = -math.sqrt(max(0, (1.0 * c + .3) ** 2 - (.5 * c) ** 2))          # as deep as a sphere this size gets into a square opening of side c
    J = lambda i, j, k: V3((i - 6) * c, k * c, (j - 3) * c) + np.random.default_rng(i * 97 + j * 13 + k * 7 + 5).uniform(-.35, .35, 3) * (1, 1, 1)
    def clear(P, m):                       # strands bow round a solute held inside the net
        for n_, s_, r_ in sol[1:2]:
            d = P - s_; q = np.linalg.norm(d, axis=1); w_ = np.maximum(0, r_ + .22 - q); P = P + d / (q[:, None] + 1e-9) * w_[:, None]
        return P
    def strand(m, a, b, r):
        u = np.linspace(0, 1, 7)[:, None]; P = a + (b - a) * u; P[1:-1] += rng.normal(size=(5, 3)) * .22; tube(m, clear(spline(P, 8 if m == "net" else 3), m), r, 16 if m == "net" else 7, m == "net")
    for k in range(3):
        m = "net" if k == 0 else "net_back"
        for i in range(nx):
            for j in range(nz):
                a = J(i, j, k); sphere("node" if k == 0 else "net_back", clear(a[None], m)[0], .42 if k == 0 else .34, 20 if k == 0 else 9)
                if i < nx - 1: strand(m, a, J(i + 1, j, k), .17)
                if j < nz - 1: strand(m, a, J(i, j + 1, k), .17)
                if k < 2 and (i + j) % 2 == 0: strand("net_back", a, J(i, j, k + 1), .15)
    for n_, s_, r_ in sol: sphere(n_, s_, r_, 64)
    mat("net", (.06, .30, 1.0), .3, 1, .12); mat("node", (.30, .55, 1.0), .3, 1, .1); mat("net_back", (.05, .16, .48), .5, .4); mat("small", (.05, .80, .45), .25, 1, .2); mat("mid", (.80, .42, .12), .5, .25); mat("big", (.55, .11, .09), .58, .2)
    frame(80, .7); cam["fstop"] = 1.2; STUDIO(.62)
    for n_, s_, r_ in sol: mark(n_, s_); mark(n_ + "_low", s_ - V3(0, 0, r_))
    [mark("node%d%d" % (i, j), J(i, j, 0)) for i in (4, 5) for j in (2, 3)]

if N == "coupling":
    r = .17; zt, zb = 4.0, -3.2
    def grow(seed):                        # a coil that never touches itself, grown back from its live end; the first steps lead away from it
        q = np.random.default_rng(seed); P = [V3(0, 0, 0)]; u = V3(-1, 0, 0); c = V3(-6.0, 0, 0); tries = 0
        while len(P) < 190:
            pull = V3(-1, 0, 0) * .6 if len(P) < 9 else (c - P[-1]) * .05 * (np.linalg.norm((c - P[-1]) / (1, .9, .75)) / 2.9) ** 2
            v = .8 * u + q.normal(size=3) * .5 + pull; v /= np.linalg.norm(v); n_ = P[-1] + v * .42; tries += 1
            if len(P) < 4 or np.linalg.norm(np.array(P[:-3]) - n_, axis=1).min() > .56: P.append(n_); u = v
            elif tries % 12 == 0: P = P[:-6] if len(P) > 12 else P; u = P[-1] - P[-2]
        return np.array(P)[::-1]
    A, B_ = grow(57), grow(20) * (-1, 1, 1)
    a, b = A + V3(-1.25, 0, zt), B_ + V3(1.25, 0, zt); a2, b2 = A + V3(-.30, 0, zb), B_ + V3(.30, 0, zb)
    for m_, P in (("a", a), ("b", b), ("a", a2), ("b", b2)): tube(m_, spline(P, 5), r, 20)
    sphere("radical", a[-1] + V3(.30, 0, 0), .42, 40); sphere("radical", b[-1] - V3(.30, 0, 0), .42, 40); tube("bond", np.linspace(V3(-.42, 0, zb), V3(.42, 0, zb), 12), .23, 32)
    ln_ = lambda P: np.linalg.norm(np.diff(P, axis=0), axis=1).sum(); print("LENGTH before %.1f + %.1f after %.1f" % (ln_(a), ln_(b), ln_(np.vstack([a2, b2[::-1]]))))
    mat("a", (.06, .30, 1.0), .28, 1, .12); mat("b", (.04, .75, .42), .28, 1, .1); mat("radical", (1.0, .02, .55), .3, .8, .9); mat("bond", (.92, .95, 1.0), .25, 1, .1)
    half = max(abs(np.vstack([a, b])[:, 0]).max(), 11); frame(half * 2 * 50 / 36 * 1.12, 0); cam["fstop"] = 4; STUDIO(.75)
    for q, P in (("a", a), ("b", b), ("a2", a2), ("b2", b2)): mark(q + "_end", P[-1]); mark(q + "_far", P[0]); mark(q + "_low", V3(P[:, 0].mean(), 0, P[:, 2].min()))

if N == "segments":
    x = -15.2; z = lambda x: .55 * math.sin(x * .33); end = V3(x, 0, z(x)); nh = [0]
    def soft(end, L, seed):                # a flexible polyol: longer than the gap it spans
        t = np.linspace(0, 1, 60)[:, None]; r_ = np.random.default_rng(seed); q = r_.uniform(0, 6.28, 4); env = np.sin(np.pi * t) ** .6
        P = end + V3(L, 0, 0) * t + env * np.hstack([.5 * np.sin(4 * np.pi * t + q[0]), .9 * np.sin(5 * np.pi * t + q[1]), 1.25 * np.sin(6 * np.pi * t + q[2])]); tube("soft", P, .30, 28); return P[-1]
    def hard(p): tube("hard", np.linspace(p + V3(.75, 0, 0), p + V3(2.75, 0, 0), 12), .78, 48); tube("link", np.linspace(p, p + V3(3.5, 0, 0), 10), .20, 20); return p + V3(3.5, 0, 0)
    p = V3(-15.4, 0, 0); sphere("oh", p, .46, 32); s0 = p; p = soft(p, 7.0, 4); p = hard(p); sphere("ext", p + V3(.5, 0, 0), .62, 40); p = hard(p + V3(1.0, 0, 0)); p = soft(p, 7.0, 9); p = hard(p); sphere("nco", p + V3(.2, 0, 0), .46, 32)
    cx = (s0[0] + p[0]) / 2
    mat("soft", (1.0, .52, .08), .3, 1, .06); mat("hard", (.05, .24, .95), .25, 1, .1); mat("link", (.55, .62, .72), .35, .8); mat("ext", (.04, .75, .42), .25, 1, .12); mat("oh", (.95, .12, .10), .28, 1, .1); mat("nco", (.55, .35, 1.0), .28, 1, .12)
    print("CENTRE", cx); frame((p[0] - s0[0]) * 50 / 36 * 1.12, -.9, dx=cx); cam["aspect"] = .27; STUDIO(.75)
    for q, P in (("HO", s0), ("h0", s0 + V3(7, 0, 0)), ("h1", s0 + V3(15, 0, 0)), ("ext", s0 + V3(11, 0, 0)), ("s0", s0 + V3(15.2, 0, 0)), ("s1", s0 + V3(22, 0, 0)), ("NCO", p)): mark(q, P)

if N == "emulsion":
    frame(54, 0); front = -.30             # surfactant facing the camera is left out, so the inside shows
    def surf(c, d, R, L=1.15, hr=.34): h_ = c + d * R; sphere("head", h_, hr, 10); q = np.cross(d, V3(.3, .5, .8)); q /= np.linalg.norm(q); t = np.linspace(0, 1, 5)[:, None]; tube("tail", h_ - d * (t * L) + q * .13 * np.sin(t * 7), .11, 6, False)
    def shell(c, R, n, L=1.15, hr=.34):
        for d in fib(n):
            if d[1] > front: surf(c, d, R, L, hr)
    def fill(m, c, R, n, r, seed, avoid=None):
        q = np.random.default_rng(seed); got = []
        for _ in range(6000):
            p = q.normal(size=3); p *= R * q.random() ** (1 / 3) / np.linalg.norm(p)
            if len(got) < n and all(np.linalg.norm(p - o) > 2.05 * r for o in got) and (avoid is None or np.linalg.norm(avoid - c - p, axis=1).min() > r + .22): got.append(p); sphere(m, c + p, r, 18)
    M, Q, Dp = V3(-.5, 0, 4.6), V3(-10.6, 0, -3.0), V3(21.0, 4, -.6)
    shell(M, 2.7, 120); fill("mono", M, 1.35, 16, .34, 4)
    shell(Q, 4.3, 260); ch = coil(Q, 95, .62, 2.35); tube("poly", ch, .24, 22); sphere("radical", ch[-1], .46, 32); fill("mono", Q, 2.7, 26, .34, 6, ch)
    sphere("drop", Dp, 10.2, 90); S_ = fib(520)
    for d in S_:
        if d[1] < .1 and d[0] < .25: surf(Dp, d, 10.55, .5, .32)
    def stream(a, b, bow, n, seed):
        q = np.random.default_rng(seed); u = (np.arange(n) + .5) / n
        for t in u: sphere("mono", V3(*a) * (1 - t) + V3(*b) * t + V3(0, 0, bow * math.sin(math.pi * t)) + q.normal(size=3) * (.3, .8, .3), .34, 20)
    stream((10.0, 0, 1.6), (2.9, 0, 4.0), .5, 7, 2); stream((10.4, 0, -3.2), (-5.6, 0, -3.6), -1.3, 12, 3)
    R0 = V3(4.6, -.3, 7.3); sphere("radical", R0, .52, 36)
    for p in ((-15.6, 1, 3.6), (-4.2, 2, -8.4), (8.8, -1, 8.6), (-8.4, 3, 8.2)): sphere("radical", V3(*p), .40, 30)
    for p in ((-13.2, 0, 6.6), (-6.0, -1, 2.0), (4.6, 1, -7.6), (-16.4, 1, -8.0), (6.6, 2, .2), (-1.8, -1, -1.0)): d = rng.normal(size=3) * (1, .3, 1); d /= np.linalg.norm(d); surf(V3(*p), d, 0)
    mat("head", (.88, .93, 1.0), .3, 1, .04); mat("tail", (.42, .52, .66), .5, .4); mat("mono", (.04, .78, .44), .28, 1, .14); mat("poly", (.06, .30, 1.0), .28, 1, .18); mat("radical", (1.0, .02, .55), .3, .8, .9); mat("drop", (.02, .36, .22), .5, .35)
    STUDIO(.65)
    for n_, p in (("micelle", M), ("micelle_low", M - V3(0, 0, 3.1)), ("micelle_R", M + V3(2.4, 0, 1.9)), ("micelle_L", M + V3(-2.6, 0, -1.8)), ("particle", Q), ("particle_low", Q - V3(0, 0, 4.7)), ("particle_top", Q + V3(3.6, 0, 3.2)), ("radical", R0), ("drop", V3(14, 0, -.6)), ("stream", V3(2, 0, -5.4))): mark(n_, p)

own = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scene_%s.py" % N.replace("-", "_"))
if os.path.exists(own): exec(compile(open(own, encoding="utf-8").read(), own, "exec"))      # scenes kept one to a file use every helper above
flip = lambda p: [p[0] * S, -p[1] * S, p[2] * S]
for m, (v, f, _) in parts.items():
    v, f = np.vstack(v) * S, np.vstack(f); n = np.zeros_like(v); fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    for k_ in range(3): np.add.at(n, f[:, k_], fn)
    n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12; assert np.isfinite(v).all(), m
    with open(os.path.join(OUT, m + ".obj"), "w") as o:
        np.savetxt(o, v, "v %.4f %.4f %.4f"); np.savetxt(o, n, "vn %.4f %.4f %.4f"); q = f + 1; np.savetxt(o, np.repeat(q, 2, 1), "f %d//%d %d//%d %d//%d")
    print("MESH", m, len(v), len(f))
missing = set(parts) - set(look); assert not missing, missing
if any(look[k]["tex"] for k in parts):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import hood; [hood.paint(k, os.path.join(OUT, k + ".png")) for k in ("bench", "liner")]
json.dump(dict(name=N, bench=globals().get("BZ"), S=S, parts=list(parts), look={k: look[k] for k in parts}, cam={**cam, "at": flip(cam["at"]), "to": flip(cam["to"]), "focus": cam["focus"] * S}, lights=[{**l, "at": flip(l["at"]), "to": flip(l["to"])} for l in lights]), open(os.path.join(OUT, "scene.json"), "w"))
if os.environ.get("QUICK"):                # a few seconds instead of minutes: Blender's workbench view of the same geometry and camera, for composition only -> out/<scene>_quick.png
    import bpy; bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    for k, (v, f, _) in parts.items():
        me = bpy.data.meshes.new(k); me.from_pydata(np.vstack(v).tolist(), [], np.vstack(f).tolist()); [setattr(q, "use_smooth", True) for q in me.polygons]; ob = bpy.data.objects.new(k, me); sc.collection.objects.link(ob); a = look[k]; ob.color = (*[min(1, max(0, c)) ** .4545 for c in (a["color"] if not a["glass"] else (.7, .85, .95))], .35 if a["glass"] else 1)
    from mathutils import Vector
    cd = bpy.data.cameras.new("c"); cd.lens = cam["lens"]; cd.clip_end = 1000; co = bpy.data.objects.new("c", cd); sc.collection.objects.link(co); co.location = cam["at"]; co.rotation_euler = (Vector(cam["to"]) - Vector(cam["at"])).to_track_quat("-Z", "Y").to_euler(); sc.camera = co
    sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "OBJECT"; sh.show_shadows = True; sh.show_cavity = True; sc.render.resolution_x = 960; sc.render.resolution_y = round(960 * cam.get("aspect", .5625)); w_ = bpy.data.worlds.new("w"); sc.world = w_; w_.color = (.01, .04, .08); sc.view_settings.view_transform = "Standard"
    sc.render.filepath = os.path.join(os.path.dirname(OUT), "out", N + "_quick.png"); bpy.ops.render.render(write_still=True)
