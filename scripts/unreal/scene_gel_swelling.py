# one crosslinked network dry (left) and swollen at equilibrium (right): same strands, crosslinks and contour lengths; volume times Q, so every edge times the cube root of Q
Q, a, LC, r_, rs = 4.0, 4.1, 4.25, .165, .2; LAM = Q ** (1 / 3); box = V3(2, 1, 2) * a; dry, wet = V3(-11.4, 0, 0), V3(4.1, 0, 0)
chi, V1 = .465, 106.3                      # the page's worked example, silicone rubber in toluene
FR = lambda q: -(math.log(1 - 1 / q) + 1 / q + chi / q ** 2) / (V1 * (q ** (-1 / 3) - .5 / q))      # strands per cm3 of dry polymer that hold the swelling at q
lo, hi = 1.2, Q
for _ in range(60): m_ = (lo + hi) / 2; lo, hi = (m_, hi) if FR(m_) > 2 * FR(Q) else (lo, m_)
print("FLORY-REHNER nu(Q=4) %.3g mol/cm3; twice the strands: Q = %.2f" % (FR(Q), lo))
base = [V3(*q) for q in ((0, 0, 0), (0, .5, .5), (.5, 0, .5), (.5, .5, 0))]; idx, X0, E = {}, [], []      # a diamond net: every inner crosslink joins four strands
def node(p):
    k = tuple(np.round(p * 4).astype(int))
    if k not in idx: idx[k] = len(X0); X0.append(p * a - box / 2)
    return idx[k]
inside = lambda p: (p > -1e-6).all() and (p < box / a + 1e-6).all()
for i in range(-1, 4):
    for j in range(-1, 3):
        for k in range(-1, 4):
            for b in base:
                c = V3(i, j, k) + b + .25
                if inside(c):
                    for d in ((-1, -1, -1), (-1, 1, 1), (1, -1, 1), (1, 1, -1)):
                        if inside(c + V3(*d) * .25): E.append((node(c), node(c + V3(*d) * .25)))
X0 = np.array(X0); X0 += rng.uniform(-.3, .3, X0.shape) * (np.abs(np.abs(X0) - box / 2) > 1e-6); deg = np.bincount(np.array(E).ravel(), minlength=len(X0)); X1 = X0 * LAM
t = np.linspace(0, 1, 61); ln = lambda P: np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
def strand(p, q, W):                       # a smooth coil from p to q whose contour length is LC, whatever the distance
    lo, hi = 0., 6.
    for _ in range(40): m_ = (lo + hi) / 2; P = p + np.outer(t, q - p) + m_ * W; lo, hi = (m_, hi) if ln(P) < LC else (lo, m_)
    return P
done0, done1, S0, S1 = [], [], [], []
for i, j in E:                             # of many random coils keep the one that stays clearest of the strands already there, in both states, and inside the sample
    best = (-9,)
    for _ in range(200):
        W = sum(np.outer(np.sin(np.pi * k * t), rng.normal(size=3)) / k ** 1.4 for k in (1, 2, 3)); P0, P1 = strand(X0[i], X0[j], W), strand(X1[i], X1[j], W); s_ = 0
        for P, D_, B in ((P0, done0, box / 2), (P1, done1, box / 2 * LAM)):
            s_ -= 6 * np.maximum(0, np.abs(P) - B + .05).max(); T = np.diff(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; s_ -= 2 * max(0, np.linalg.norm(np.diff(T, axis=0), axis=1).max() - .16)      # inside the sample, no tight kinks
            if D_: s_ += min(.5, np.linalg.norm(np.vstack(D_)[None] - P[6:-6, None], axis=2).min())
            s_ += .4 * min(.5, min(np.linalg.norm(P[k_] - P[:k_ - 14], axis=1).min() for k_ in range(16, 61)))
        if s_ > best[0]: best = (s_, P0, P1)
    done0.append(best[1][4:-4]); done1.append(best[2][4:-4]); S0.append(best[1]); S1.append(best[2])
assert len(S0) == len(S1) == len(E) and max(abs(ln(P) - LC) for P in S0 + S1) < .02 and abs(np.prod(box * LAM) / np.prod(box) - Q) < 1e-9
print("NET strands", len(E), "crosslinks", (deg > 2).sum(), "edge x %.3f volume x %.2f" % (LAM, Q), "end to end %.2f to %.2f" % tuple(np.mean([np.linalg.norm(P[-1] - P[0]) for P in S]) for S in (S0, S1)))
gold = min((k for k, (i, j) in enumerate(E) if deg[i] == 4 and deg[j] == 4), key=lambda k: S1[k][:, 1].max() + S0[k][:, 1].max() - 1.5 * abs(X1[E[k][0]][0] - X1[E[k][1]][0]))      # near the front, lying across the view
for S_, X, at, B in ((S0, X0, dry, box / 2), (S1, X1, wet, box / 2 * LAM)):
    for k, P in enumerate(S_): tube("gold" if k == gold else "strand" if P[:, 1].mean() < .2 else "strand2", P + at, r_ * (1.25 if k == gold else 1), 14)
    for x, n_ in zip(X, deg):
        if n_ > 2: sphere("cross", x + at, .32, 22)
    B = B + .3
    for ax in range(3):                    # the edges of the sample
        for s1 in (-1, 1):
            for s2 in (-1, 1): p = V3(0, 0, 0); p[(ax + 1) % 3], p[(ax + 2) % 3] = s1 * B[(ax + 1) % 3], s2 * B[(ax + 2) % 3]; e = np.eye(3)[ax] * B[ax]; tube("edge", np.linspace(p - e, p + e, 6) + at, .05, 8)
allp = np.vstack(S1); B = box / 2 * LAM - rs; sol = []      # solvent in the gaps, touching neither strands nor crosslinks nor each other
for p in rng.uniform(-B, B, (6000, 3)):
    if np.linalg.norm(allp - p, axis=1).min() > r_ + rs + .12 and np.linalg.norm(X1 - p, axis=1).min() > .62 and (not sol or np.linalg.norm(np.array(sol) - p, axis=1).min() > 1.22): sol.append(p); sphere("solvent", p + wet, rs, 11)
print("SOLVENT", len(sol))
def arrow(m, p, d, L, r=.17): p, d = V3(*p), V3(*d); tube(m, np.linspace(p, p + d * (L - 1.0), 6), r, 24); lathe(m, [(0, 0), (.5, 0), (.0, 1.0)], p + d * (L - 1.0), tuple(d), 40)
arrow("go", ((dry[0] + box[0] / 2 + wet[0] - B[0]) / 2 - 1.0, 0, 0), (1, 0, 0), 2.0)
R = wet[0] + box[0] / 2 * LAM + .75; arrow("solvent", (R, 0, 1.6), (1, 0, 0), 2.4); arrow("strand", (R + 2.4, 0, -1.6), (-1, 0, 0), 2.4)      # equal lengths: at equilibrium the push and the pull balance
mat("strand", (.06, .30, 1.0), .3, 1, .1); mat("strand2", (.04, .17, .62), .4, .6, .05); mat("gold", (1.0, .50, .06), .3, .8, .3); mat("cross", (.86, .92, 1.0), .3, 1, .06); mat("edge", (.30, .48, .66), .5, .3, .10); mat("solvent", (.08, .60, .48), .5, .4, .05); mat("go", (.75, .84, .95), .35, .6, .05)
frame(52, 0); cam.update(at=(0, -51.6, 5), to=(0, 0, 0), fstop=2.8); STUDIO(.6)
for n_, S_, X, at, B in (("dry", S0, X0, dry, box / 2), ("wet", S1, X1, wet, box / 2 * LAM)):
    mark(n_ + "_gold", S_[gold][30] + at); [mark(n_ + k, at + V3(*v)) for k, v in (("_L", (-B[0], 0, 0)), ("_R", (B[0], 0, 0)), ("_top", (0, -B[1], B[2])), ("_bot", (0, -B[1], -B[2])))]
mark("push", (R + 1.2, 0, 1.6)); mark("pull", (R + 1.2, 0, -1.6)); mark("pull_end", (R + 2.4, 0, -1.6))
