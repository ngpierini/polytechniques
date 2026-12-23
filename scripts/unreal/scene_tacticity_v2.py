# v2: seen along the chains, small atoms, and a thin clear sheet through each zigzag so above and below are plain. Three all-trans vinyl chains (1 unit = 1 angstrom): the zigzag plane lies nearly flat, so "which side" reads as up or down
CC, TH, CH, NU, GAP = 1.54, math.radians(112), 1.09, 9, 5.1; hx, hy = CC * math.sin(TH / 2), CC * math.cos(TH / 2) / 2
ca, sa = math.cos(math.radians(54.75)), math.sin(math.radians(54.75))          # the two other bonds, 109.5 degrees apart
def turn(a, k): c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]] if k == "x" else [[c, -s, 0], [s, c, 0], [0, 0, 1]])
R_ = turn(-10, "z") @ turn(24, "x"); SENSE = dict(isotactic=[1] * NU, syndiotactic=[(-1) ** k for k in range(NU)], atactic=[int(s) for s in np.random.default_rng(11).choice([1, -1], NU)])
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rope.py"), encoding="utf-8").read())
view((-3.5, -34, 0), (-3.5, 0, 0), 37, 2.8)      # square on, so the three rows stay level
stick = lambda m, a, b, r: tube(m, np.linspace(a, b, 4), r, 18, False); height = lambda p: -page(p)[1]      # height in the picture
PT = []
for row, (name, sense) in enumerate(SENSE.items()):
    at = V3(0, 0, GAP * (1 - row)); R_ = turn(18 + math.degrees(math.atan2(at[2], 34)), "x"); C = np.array([[(i - NU + .5) * hx, hy * (-1) ** (i + 1), 0] for i in range(2 * NU)]); w = lambda p: R_ @ p + at; X = []
    for i, c in enumerate(C):              # even carbons, the row nearer the viewer, carry the side group
        out = np.sign(c[1]); sphere("carbon", w(c), .27, 28)
        for up in (1, -1):
            d = V3(0, out * ca, up * sa)
            if i % 2 == 0 and up == sense[i // 2]: X.append(c + CC * d); stick("link", w(c), w(X[-1]), .15); sphere("side", w(X[-1]), .46, 40)
            else: stick("link", w(c), w(c + CH * d), .055); sphere("hydrogen", w(c + CH * d), .15, 18)
        if i: stick("carbon", w(C[i - 1]), w(c), .19)
    for e, s in ((C[0], -1), (C[-1], 1)): q = e + V3(s * hx, -2 * e[1], 0) * .62; tube("carbon", np.linspace(w(e), w(q), 6), np.linspace(.19, .06, 6), 18)      # the chain goes on
    x0, x1 = C[0][0] - .5, C[-1][0] + .5; B = [w(V3(x_, y_, z_)) for x_ in (x0, x1) for y_ in (-1.25, 1.25) for z_ in (-.012, .012)]; add("sheet", B, [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])
    # check from the finished coordinates: side = triple product of (chain direction, outward, side group); equal neighbours = meso
    side = [int(np.sign(np.cross(C[2 * k + 1] - C[2 * k], V3(0, C[2 * k][1], 0)) @ (X[k] - C[2 * k]))) for k in range(NU)]; dy = "".join("m" if a == b else "r" for a, b in zip(side, side[1:]))
    seen = [int(np.sign(height(w(X[k])) - height(w((C[2 * k] + C[2 * k + 1]) / 2)))) for k in range(NU)]; assert seen == sense and dy == "".join("m" if a == b else "r" for a, b in zip(seen, seen[1:])), (side, seen, sense)
    ang = lambda a, b, c: math.degrees(math.acos((a - b) @ (c - b) / np.linalg.norm(a - b) / np.linalg.norm(c - b)))
    print("CHECK %-12s seen %s dyads %s  m %d r %d  C-C %.3f  C-C-C %.1f  nearest side groups %.2f A" % (name, "".join("+-"[s < 0] for s in seen), dy, dy.count("m"), dy.count("r"), np.linalg.norm(C[1] - C[0]), ang(C[0], C[1], C[2]), min(np.linalg.norm(X[i] - X[j]) for i in range(NU) for j in range(i))))
    for k, p in (("_L", C[0]), ("_R", C[-1]), ("_top", V3(0, 0, 2)), ("_low", V3(0, 0, -2))): PT.append((name + k, w(p)))
[mark(k, p) for k, p in PT]
mat("carbon", (.06, .30, 1.0), .28, 1, .1); mat("link", (.55, .66, .82), .35, .8); mat("hydrogen", (.80, .88, 1.0), .35, .8, .03); mat("side", (1.0, .50, .06), .3, 1, .08); mat("sheet", (.2, .5, .9), .3, .5); STUDIO(.6)
