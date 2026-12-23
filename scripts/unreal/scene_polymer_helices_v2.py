# v2: thin sticks and small atoms with the backbone as the bold line, nearer camera. Three chains in their crystal conformations (1 unit = 1 angstrom), side view plus a view down the axis; both helices right-handed
# PE: C-C 1.53, 112 deg (Bunn). iPP: C-C 1.54, 114 deg, (T G-)n -> 3/1, h 2.17 (IUPAC; Corradini). PTFE: 13 CF2 in 6 turns, c 16.9 (Bunn and Howells); C-C 1.54, C-F 1.34, F-C-F 108
un = lambda v: v / np.linalg.norm(v); dist = lambda a, b: float(np.linalg.norm(a - b)); rad = math.radians; ME = SIDE = 0
def tors(a, b, c, d): p, q, r = b - a, c - b, d - c; return math.degrees(math.atan2(np.linalg.norm(q) * p @ np.cross(q, r), np.cross(p, q) @ np.cross(q, r)))      # IUPAC sign
def chain(n, L, th, ts):                   # backbone from bond length, bond angle and a repeating list of torsions
    c_, s_ = math.cos(rad(th)), math.sin(rad(th)); P = [V3(0, 0, 0), V3(L, 0, 0), V3(L - L * c_, L * s_, 0)]
    while len(P) < n: b, c = un(P[-2] - P[-3]), un(P[-1] - P[-2]); nn = un(np.cross(b, c)); t = rad(ts[(len(P) - 3) % len(ts)]); P.append(P[-1] + L * (-c_ * c + s_ * (math.cos(t) * np.cross(nn, c) + math.sin(t) * nn)))
    return np.array(P)
def pend(P, i, L, a):                      # the two other bonds of backbone atom i
    b = un(2 * P[i] - P[i - 1] - P[i + 1]); q = un(np.cross(P[i] - P[i - 1], P[i + 1] - P[i])); return [P[i] + L * (math.cos(rad(a / 2)) * b + s * math.sin(rad(a / 2)) * q) for s in (1, -1)]
def screw(P, k):                           # rise and signed turn of the motion that carries atom i to atom i+k; stands its axis on z
    A, B = P[:-k], P[k:]; U_, _, W = np.linalg.svd((A - A.mean(0)).T @ (B - B.mean(0))); M = W.T @ np.diag([1, 1, np.sign(np.linalg.det(W.T @ U_.T))]) @ U_.T; t = B.mean(0) - M @ A.mean(0)
    w = un(V3(M[2, 1] - M[1, 2], M[0, 2] - M[2, 0], M[1, 0] - M[0, 1])); w = w if w @ (P[-1] - P[0]) > 0 else -w; x = un(np.cross(w, V3(.3, .5, .8))); y = np.cross(w, x)
    c0 = np.linalg.lstsq(np.eye(3) - M, t - w * (t @ w), rcond=None)[0]; return t @ w, math.degrees(math.atan2((M @ x) @ y, (M @ x) @ x)), (P - c0) @ np.array([x, y, w]).T
def molecule(kind, n):                     # atoms [(element, position, backbone index)] and bonds; the backbone is built one atom longer at each end so every atom shown has its neighbours
    N_ = n + 2
    if kind == "PE": h = 1.53 * math.sin(rad(56)); P = np.array([[.5 * 1.53 * math.cos(rad(56)) * (-1) ** i, 0, h * i] for i in range(N_)]); s = (h, 180.0)
    elif kind == "PTFE": h, a = 16.9 / 13, rad(360 * 6 / 13); r = math.sqrt((1.54 ** 2 - h * h) / 2 / (1 - math.cos(a))); P = np.array([[r * math.cos(a * i), r * math.sin(a * i), h * i] for i in range(N_)]); s = screw(P, 1)[:2]
    else: *s, P = screw(chain(N_, 1.54, 114, [-60, 180]), 2)
    print("SCREW %-5s rise %.3f A, turn %+.2f deg per unit, backbone torsions %s" % (kind, *s, sorted({round(tors(*P[i:i + 4])) for i in range(N_ - 3)}))); A, B, last = [], [], None
    for i in range(1, N_ - 1):
        A.append(("carbon", P[i], i)); me = len(A) - 1; branch = kind == "iPP" and i % 2 == ME
        for s_ in (0, 1): el, L, a_ = ("fluorine", 1.34, 108) if kind == "PTFE" else ("methyl", 1.54, 109.5) if branch and s_ == SIDE else ("hydrogen", 1.09, 109.5); A.append((el, pend(P, i, L, a_)[s_], i)); B.append((me, len(A) - 1))
        if last is not None: B.append((last, me))
        last = me
    z = np.mean([p[2] for e, p, i in A if e == "carbon"]); return [(e, p - V3(0, 0, z), i) for e, p, i in A], B
def check(kind, A, B):
    nb = {i: set() for i in range(len(A))}; [(nb[a].add(b), nb[b].add(a)) for a, b in B]; best = {}
    for a in range(len(A)):
        near = {a} | nb[a] | {c for b in nb[a] for c in nb[b]}
        for b in range(a):
            if b not in near: k = "-".join(sorted((A[a][0], A[b][0]))); best[k] = min(best.get(k, 99), dist(A[a][1], A[b][1]))
    C = [p for e, p, i in A if e == "carbon"]; print("CHECK %-5s bonds %s; C-C-C %.1f; closest beyond 1,3: %s" % (kind, sorted({(A[a][0] + "-" + A[b][0], round(dist(A[a][1], A[b][1]), 3)) for a, b in B}), math.degrees(math.acos(un(C[0] - C[1]) @ un(C[2] - C[1]))), {k: round(v, 2) for k, v in best.items()}))
def room(m_, s_):                          # the hand of the helix fixes which free bond has room for the methyl: take the roomiest
    global ME, SIDE; ME, SIDE = m_, s_; A, _ = molecule("iPP", 16); return min(dist(p, q) for e, p, i in A for f, q, j in A if e == "methyl" and f in ("methyl", "carbon") and abs(i - j) > 1)
sites = {(a, b): room(a, b) for a in (0, 1) for b in (0, 1)}; print("METHYL SITES", sites); ME, SIDE = max(sites, key=sites.get)
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rope.py"), encoding="utf-8").read())
SIZE = dict(carbon=(.27, 26), hydrogen=(.17, 16), fluorine=(.50, 30), methyl=(.50, 34)); rx = lambda a: np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]); PT = []; rz = lambda a: np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
def draw(A, B, M, at):
    for e, p, i in A: sphere(e, M @ p + at, *SIZE[e])
    for a, b in B: e = {A[a][0], A[b][0]}; tube("carbon" if e == {"carbon"} else "link", np.linspace(M @ A[a][1] + at, M @ A[b][1] + at, 4), .24 if e == {"carbon"} else .06 if "hydrogen" in e else .09, 16, False)
# upright, leaning toward the viewer, with a small view down each axis beside it
view((0, -52, 1.5), (0, 0, 0), 47, 2.8, (0, -1.5, 0)); eye = V3(*cam["at"])
for kind, n, m, x0, x1, tw in (("PE", 15, 8, -15.4, -10.2, 0), ("iPP", 17, 12, -4.0, 2.6, .5), ("PTFE", 15, 13, 9.0, 15.2, .35)):
    A, B = molecule(kind, n); check(kind, A, B); draw(A, B, rx(math.radians(16)) @ rz(tw), V3(x0, 0, 0))
    A, B = molecule(kind, m); c = V3(x1, 0, 0); y = un(eye - c); x = un(np.cross(V3(0, 0, 1), y)); draw(A, B, np.array([x, np.cross(y, x), y]).T @ rz(tw), c)
    for k, p in (("_top", (x0, 0, 9)), ("_low", (x0, 0, -9)), ("_end", c), ("_endlow", c - V3(0, 0, 3))): PT.append((kind + k, V3(*p)))
fit(26, 34, 654, 346); [mark(k, p) for k, p in PT]
mat("carbon", BLUE, .28, 1, .1); mat("link", (.55, .66, .82), .35, .8); mat("hydrogen", (.80, .88, 1.0), .35, .8, .03); mat("methyl", GOLD, .3, 1, .08); mat("fluorine", GREEN, .3, 1, .05); STUDIO(.6)
