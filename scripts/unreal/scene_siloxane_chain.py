# a polyethylene and a poly(dimethylsiloxane) segment at one scale (1 unit = 1 angstrom), ball and stick
# PDMS: Si-O 1.64, Si-O-Si 143, O-Si-O 110 (Mark 2004; Mark 1968); Si-C 1.86, C-Si-C 109.5 (Bahar 1991). PE: C-C 1.53, C-C-C 112, C-H 1.09
un = lambda v: v / np.linalg.norm(v); dist = lambda a, b: float(np.linalg.norm(a - b)); rad = math.radians
angle = lambda a, b, c: math.degrees(math.acos(un(a - b) @ un(c - b)))
def step(a, b, c, L, th, t): u, v = un(b - a), un(c - b); n = un(np.cross(u, v)); return c + L * (-math.cos(rad(th)) * v + math.sin(rad(th)) * (math.cos(rad(t)) * np.cross(n, v) + math.sin(rad(t)) * n))      # next atom from bond length, angle at c and torsion
def chain(L, ang, ts):                     # ang alternates (even atoms, odd atoms)
    P = [V3(0, 0, 0), V3(L, 0, 0)]; P.append(P[1] + L * V3(-math.cos(rad(ang[1])), math.sin(rad(ang[1])), 0))
    for t in ts: P.append(step(P[-3], P[-2], P[-1], L, ang[(len(P) - 1) % 2], t))
    return np.array(P)
def pend(P, i, L, a): b = un(2 * P[i] - P[i - 1] - P[i + 1]); q = un(np.cross(P[i] - P[i - 1], P[i + 1] - P[i])); return [P[i] + L * (math.cos(rad(a / 2)) * b + s * math.sin(rad(a / 2)) * q) for s in (1, -1)]
def build(kind, P):                        # atoms (element, position, backbone index) and bonds; the end atoms of P only give directions
    A, B, last = [], [], None
    for i in range(1, len(P) - 1):
        e = "C" if kind == "PE" else ("Si", "O")[i % 2 == 0]; A.append((e, P[i], i)); me = len(A) - 1
        if last is not None: B.append((last, me))
        last = me
        if e == "C":
            for q in pend(P, i, 1.09, 107): A.append(("H", q, i)); B.append((me, len(A) - 1))
        if e == "Si":
            for q in pend(P, i, 1.86, 109.5):
                A.append(("Me", q, i)); c = len(A) - 1; B.append((me, c))
                for t in (60, 180, 300): A.append(("H", step(P[i - 1], P[i], q, 1.09, 109.5 + 1.5, t), i)); B.append((c, len(A) - 1))
    return A, B
def clash(A):                              # closest methyl-methyl and methyl-oxygen carbon distances between different units
    M = [(p, i) for e, p, i in A if e == "Me"]; O = [(p, i) for e, p, i in A if e == "O"]; HH = [(p, i) for e, p, i in A if e == "H"]; h = np.array([p for p, i in HH]); k = np.array([i for p, i in HH]); D = np.linalg.norm(h[:, None] - h[None], axis=2); D[abs(k[:, None] - k[None]) < 1] = 99
    return min(dist(p, q) for p, i in M for q, j in M if i != j), min([dist(p, q) for p, i in M for q, j in O if abs(i - j) > 1]), float(D.min())
# a relaxed coil: torsions spread broadly about trans and both gauche wells (Bahar 1991); picked from 40000 random draws for no contacts and few atoms hidden behind others
PD = chain(1.64, (143, 110), [-137, -178, 55, 149, -63, -61, -151, -169, -164, 70, 164, 157]); far = clash(build("PDMS", PD)[0]); assert far[0] > 3.6 and far[1] > 3.2 and far[2] > 2.3, far
PD -= PD.mean(0); w = np.linalg.svd(PD)[2]; w[2] = np.cross(w[0], w[1]); PD = PD @ w.T
PD = PD[:, [0, 2, 1]] * V3(1, 1, -1)       # flat side to the camera, handedness kept
PE_ = chain(1.53, (112, 112), [180] * 12); PE_ -= PE_.mean(0); w = np.linalg.svd(PE_)[2]; w[2] = np.cross(w[0], w[1]); PE_ = PE_ @ w.T; PE_ = PE_[:, [0, 2, 1]] * V3(1, -1, 1)
def turn(a, k): c, s = math.cos(rad(a)), math.sin(rad(a)); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]] if k == "x" else [[c, -s, 0], [s, c, 0], [0, 0, 1]])
SIZE = dict(C=(.40, 28), Me=(.40, 28), Si=(.54, 34), O=(.42, 30), H=(.22, 18)); NAME = dict(C="carbon", Me="carbon", Si="silicon", O="oxygen", H="hydrogen")
frame(62, 0, f=78); cam["fstop"] = 4; STUDIO(.6)
RB = 7
for kind, P, R_, at in (("PE", PE_, turn(22, "x") @ turn(-8, "z"), V3(0, 0, 5.0)), ("PDMS", PD, np.eye(3), V3(0, 0, -1.9))):
    A, B = build(kind, P); w = lambda p: R_ @ p + at
    for e, p, i in A: sphere(NAME[e], w(p), *SIZE[e])
    for i, j in B: a, b = w(A[i][1]), w(A[j][1]); h_ = A[j][0] == "H"; tube("link" if h_ else "bond", np.linspace(a, b, 3), .09 if h_ else .16, 16, False)
    for a, b in ((P[1], P[0]), (P[-2], P[-1])): tube("bond", np.linspace(w(a), w(a + .8 * (b - a)), 6), np.linspace(.16, .07, 6), 16)      # the chain goes on
    if kind == "PDMS":                     # a turning arrow round one Si-O bond
        a, b = w(P[RB]), w(P[RB + 1]); d = un(b - a); c = a + .56 * (b - a); x = un(np.cross(d, V3(0, 1, 0))); y = np.cross(d, x); q = np.radians(np.linspace(-165, 70, 60)); ring = lambda u, r=.95: c + r * (np.cos(u)[:, None] * x + np.sin(u)[:, None] * y)
        tube("turn", ring(q), .10, 14); e = np.linspace(q[-1], q[-1] + .75, 12); tube("turn", ring(e), np.linspace(.24, .01, 12), 16); mark("ring", c)
    Q = P[1:-1]; L = [dist(a, b) for a, b in zip(Q, Q[1:])]; th = [angle(*Q[k:k + 3]) for k in range(len(Q) - 2)]
    print("CHECK %-4s atoms in backbone %d, bond %.3f-%.3f A, angles %s" % (kind, len(Q), min(L), max(L), sorted({round(x, 1) for x in th})), "next substituted atom %.2f A" % (dist(P[1], P[3]) if kind == "PDMS" else dist(P[1], P[2])), "clearances", clash(A) if kind == "PDMS" else "")
    for i in range(1, len(P) - 1): mark("%s%d_%s" % (kind, i, [e for e, p, j in A if j == i][0]), w(P[i]))
mat("carbon", (.17, .185, .21), .3, 1); mat("silicon", (.82, .50, .22), .3, 1, .03); mat("oxygen", (.85, .03, .02), .28, 1, .08); mat("hydrogen", (.80, .86, .95), .35, .8); mat("link", (.55, .62, .74), .35, .8); mat("turn", (1.0, .50, .06), .35, .6, .9); mat("bond", (.40, .47, .58), .35, .8)

