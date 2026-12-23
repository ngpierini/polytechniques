# regioregular P3HT crystal (1 unit = 1 angstrom): x along the chains, y through the pi stack, z across the side-chain layers
# cell: Dudenko et al., Angew. Chem. 51 (2012) 11068, flat untilted stacks, P2(1)/c, a 16.3, b 7.7 (two chains, so 3.85 apart), gamma 87
# ring: microwave structure of thiophene, Bak et al., J. Mol. Spectrosc. 7 (1961) 58; ring to ring C-C 1.45. Hexyl torsions and the slip between neighbors: own Lennard-Jones fit in that cell
rad = math.radians; un = lambda v: v / np.linalg.norm(v); dist = lambda a, b: float(np.linalg.norm(a - b))
def tors(a, b, c, d): p, q, r = b - a, c - b, d - c; return math.degrees(math.atan2(np.linalg.norm(q) * p @ np.cross(q, r), np.cross(p, q) @ np.cross(q, r)))
def put(a, b, c, L, th, ph): p, q = un(b - a), un(c - b); n = un(np.cross(p, q)); return c + L * (-math.cos(rad(th)) * q + math.sin(rad(th)) * (math.cos(rad(ph)) * np.cross(n, q) + math.sin(rad(ph)) * n))
hw, up = 1.714 * math.sin(rad(46.085)), 1.714 * math.cos(rad(46.085)); C2, C5 = V3(-hw, 0, 0), V3(hw, 0, 0); t_ = rad(43.915 - 111.47); C3 = C2 + 1.370 * V3(math.cos(t_), 0, math.sin(t_)); C4 = C3 * (-1, 1, 1)
tip = 180 - 43.915 - 120.5; RING = np.array([V3(0, 0, up), C2, C3, C4, C5]) - (0, 0, .725 * math.sin(rad(tip))); CC_ = 2 * (2 * hw + 1.45 * math.cos(rad(tip)))      # the bond between rings leaves 120.5 degrees from S
TORS, SLIP = (-179.4, 178.1, 173.7, -174.1, -176.6), .209; A_, B_ = 16.3, 7.7; av, bv = V3(0, A_ * math.cos(rad(87)), A_ * math.sin(rad(87))), V3(0, B_, 0)
S_, c2, c3, c4, c5 = RING; tail = [c2, c3, c3 - 1.50 * un(un(c2 - c3) + un(c4 - c3))]
for p in TORS: tail.append(put(*tail[-3:], 1.53, 113, p))
UNIT = np.vstack([RING, tail[2:]])      # atoms 0 S, 1-4 C2 C3 C4 C5, 5-10 hexyl; hydrogens are left out so the layers read
def spin(k, d): c, s = math.cos(rad(d)), math.sin(rad(d)); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]] if k == "x" else [[c, -s, 0], [s, c, 0], [0, 0, 1]])
M = spin("x", 13) @ spin("z", -56); NR, NS, NL = 4, 10, 2      # looking mostly along the chains, so the rings stand like cards in a rack
chains = []                         # rings in a chain, chains in a stack, layers
for l in range(NL):
    for s in range(NS):
        U = []
        for r in range(-3 * NR, 3 * NR):
            u = UNIT * ((1, 1, 1) if r % 2 == 0 else (1, -1, -1)) + (CC_ / 2 * r, 0, 0)                  # the chain's own twofold screw: rings alternate up and down
            if s % 2: u = V3(SLIP * CC_, B_ / 2, 0) - u + (s // 2) * bv                                  # the neighbor in the stack is the inverted chain, so it runs the other way
            else: u = u + (s // 2) * bv
            U.append(u + l * av)
        U.sort(key=lambda u: u[0, 0]); i = min(range(len(U)), key=lambda i: abs(U[i][0, 0])); chains.append((l, s, U[i:i + NR]))
MIDP = np.mean([u[:5].mean(0) for _, _, U in chains for u in U], axis=0); W = lambda p: (np.asarray(p) - MIDP) @ M.T
stick = lambda m, a, b, r, n=10: tube(m, np.linspace(a, b, 3), r, n, False)
for l, s, U in chains:
    fwd = s % 2 == 0
    for k, u in enumerate(U):
        v = W(u); sphere("sulfur", v[0], .60, 22); [sphere("ring", v[i], .40, 15) for i in range(1, 5)]; [sphere("tail", v[i], .38, 14) for i in range(5, 11)]
        for i, j in ((0, 1), (1, 2), (2, 3), (3, 4), (4, 0)): stick("ringbond", v[i], v[j], .19)
        for i in range(5, 11): stick("tailbond", v[2] if i == 5 else v[i - 1], v[i], .17, 10)
        c = v[:5].mean(0); n_ = un(np.cross(v[1] - c, v[4] - c)); E = c + (v[:5] - c) * .93; hi_, lo_ = E + .06 * n_, E - .06 * n_; T = [[hi_[0], hi_[i], hi_[i + 1]] for i in (1, 2, 3)] + [[lo_[0], lo_[i], lo_[i + 1]] for i in (1, 2, 3)]
        for i in range(5): j = (i + 1) % 5; T += [[hi_[i], lo_[i], hi_[j]], [hi_[j], lo_[i], lo_[j]]]
        T = [t if np.cross(t[1] - t[0], t[2] - t[0]) @ (np.mean(t, 0) - c) > 0 else t[::-1] for t in T]; add("plate", np.vstack(T), np.arange(3 * len(T)).reshape(-1, 3))      # corners not shared, so the plate shades flat
        if k: stick("ringbond", W(U[k - 1][4 if fwd else 1]), v[1 if fwd else 4], .19)
# checks from the finished coordinates
for l, s, U in chains:
    fwd = s % 2 == 0; a, b = (4, 1) if fwd else (1, 4)
    for p, q in zip(U, U[1:]): assert abs(dist(p[a], q[b]) - 1.45) < .01 and abs(abs(tors(p[0], p[a], q[b], q[0])) - 180) < .1, "not head to tail and anti"
near = lambda A, B: float(np.linalg.norm(A[:, None] - B[None], axis=2).min()); heavy = lambda U: np.vstack([u[:11] for u in U])
print("CHECK %d chains x %d rings; every ring-ring bond joins C2 to C5 (head to tail), S-C-C-S 180 (anti); repeat of two rings %.2f A" % (len(chains), NR, CC_))
print("CHECK ring S-C %.3f C=C %.3f C-C %.3f; stack spacing %.2f, layer spacing %.2f; closest heavy atoms: in the stack %.2f, between layers %.2f; S-S %.2f" % (dist(S_, c2), dist(c2, c3), dist(c3, c4), abs(chains[1][2][0][0, 1] - chains[0][2][0][0, 1]), abs(av[2]), near(heavy(chains[0][2]), heavy(chains[1][2])), min(near(heavy(x[2]), heavy(y[2])) for x in chains for y in chains if x[0] < y[0]), near(np.array([u[0] for u in chains[0][2]]), np.array([u[0] for u in chains[1][2]]))))
X = np.vstack([W(u) for _, _, U in chains for u in U]); print("EXTENT", X.min(0).round(1), X.max(0).round(1))
frame(104, -1.2, dx=-1.5); cam["fstop"] = 4
def arrow(m, a, b, r, dash=0):             # a slim pointer; dashed where charge hardly passes
    a, b = W(a), W(b); L = dist(a, b); d = (b - a) / L; e = L - 7 * r; k = dash or 1
    for i in range(k): tube(m, np.linspace(a + d * e * i / k, a + d * e * (i + (.55 if dash else 1)) / k, 4), r, 18)
    tube(m, np.array([a + d * e, a + d * (e + .02), b]), [r, 2.4 * r, .02], 24, False)
front = min(u[0, 1] for _, _, U in chains for u in U); hi = max(u[:5, 0].max() for _, _, U in chains for u in U); O = V3(hi + 3.2, front - 3.4, 0)      # one corner, three directions
arrow("along", O, O - (CC_ / 2 * NR + 5, 0, 0), .36); arrow("across", O, O + (0, (NS - 1) * B_ / 2 + 2, 0), .36); arrow("through", O + .10 * av, O + .97 * av, .30, 5); sphere("along", W(O), .38, 24)
for n, p in (("corner", O), ("along_tip", O - (CC_ / 2 * NR + 5, 0, 0)), ("across_tip", O + (0, (NS - 1) * B_ / 2 + 2, 0)), ("through_mid", O + .5 * av), ("through_tip", O + av), ("sheet0_R", chains[NS - 1][2][-1][0]), ("sheet1_R", chains[-1][2][-1][0]), ("top", X[X[:, 2].argmax()] @ M + MIDP), ("low", X[X[:, 2].argmin()] @ M + MIDP), ("right", X[X[:, 0].argmax()] @ M + MIDP), ("card0", chains[4][2][-1][0]), ("card1", chains[5][2][-1][0])): mark(n, W(p))
mat("sulfur", (1.0, .80, .05), .3, 1, .06); mat("ring", (.10, .11, .13), .3, 1); mat("ringbond", (.30, .33, .38), .35, .8); mat("tail", (.16, .17, .19), .4, .6); mat("tailbond", (.34, .37, .42), .4, .6); mat("plate", (.06, .30, 1.0), .3, 1, .2); STUDIO(.8)
mat("along", (1.0, .50, .06), .3, 1, .35); mat("across", (.05, .75, .42), .3, 1, .3); mat("through", (.70, .78, .90), .5, .4, .12)
