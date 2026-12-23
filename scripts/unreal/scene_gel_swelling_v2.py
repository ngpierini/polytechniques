# gel-swelling, second design: one network seen close, dry on the left and swollen to equilibrium on the right, solvent between the strands.
# Every strand has the same contour length. Every edge grows smoothly from 1 to the cube root of Q across the picture, so the volume grows to Q = 4 times. Like the front in a gel that is still taking up solvent; idealized.
Q, a, LC, r_, rs = 4.0, 4.5, 5.0, .10, .115; JIT = V3(.38, .38, .38); LAM = Q ** (1 / 3); U0, U1, T0, T1, HY, HZ, X_L = -15.5, 14.5, -2.8, 2.2, 4.4, 5.5, -20.5; wid = lambda l: l; GOLD = ((-13.5, .0, -.1), (10.0, .5, 1))
def orbit(az, el, D, to, lens, fstop): q, e = math.radians(az), math.radians(el); w = V3(math.sin(q) * math.cos(e), -math.cos(q) * math.cos(e), math.sin(e)); cam.update(at=tuple(V3(*to) + w * D), to=tuple(to), lens=lens, focus=D, fstop=fstop)
frame(48, 0); orbit(12, 6, 50, (0, 0, 0), 46, .45)
# u runs along the network at rest; x(u) grows at the local stretch lam(u), and both widths by wid(lam)
UU = np.linspace(U0, U1, 4001); ss = np.clip((UU - T0) / (T1 - T0), 0, 1); LM = 1 + (LAM - 1) * ss * ss * (3 - 2 * ss); XX = np.r_[0, np.cumsum((LM[1:] + LM[:-1]) / 2 * np.diff(UU))]; XX += X_L
def place(P): P = np.atleast_2d(P); l = np.interp(P[:, 0], UU, LM); return np.stack([np.interp(P[:, 0], UU, XX), P[:, 1] * wid(l), P[:, 2] * wid(l)], -1)
q0 = np.random.default_rng(5); base = [V3(*q) for q in ((0, 0, 0), (0, .5, .5), (.5, 0, .5), (.5, .5, 0))]; idx, N0, E = {}, [], []      # a diamond net: every inner crosslink joins four strands
lo_, hi_ = V3(U0, -HY, -HZ), V3(U1, HY, HZ); inside = lambda p: (p > lo_).all() and (p < hi_).all()
def node(p):
    k = tuple(np.round(p / a * 8).astype(int))
    if k not in idx: idx[k] = len(N0); N0.append(p + q0.uniform(-1, 1, 3) * JIT)
    return idx[k]
n3 = [range(int(l / a) - 2, int(h / a) + 2) for l, h in zip(lo_, hi_)]
for i in n3[0]:
    for j in n3[1]:
        for k in n3[2]:
            for b in base:
                c = (V3(i, j, k) + b + .2) * a
                for d in ((-1, -1, -1), (-1, 1, 1), (1, -1, 1), (1, 1, -1)):
                    p = c + V3(*d) * a / 4
                    if inside(c) and inside(p): E.append((node(c), node(p)))
N0 = np.array(N0); X = place(N0); deg = np.bincount(np.array(E).ravel(), minlength=len(X)); t = np.linspace(0, 1, 61); ln = lambda P: np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
def strand(p, q, W):                       # a coil from p to q whose contour length is LC, whatever the distance
    lo, hi = 0., 9.
    for _ in range(34): m_ = (lo + hi) / 2; P = p + np.outer(t, q - p) + m_ * W; lo, hi = (m_, hi) if ln(P) < LC else (lo, m_)
    return P
S_, mid = [], []
for i, j in E:                             # of several random coils keep the one that stays clearest of its neighbors
    m_ = (X[i] + X[j]) / 2; near = [S_[k][::3] for k in np.flatnonzero(np.linalg.norm(np.array(mid) - m_, axis=1) < 4)] if mid else []; near = np.vstack(near) if near else None; best = (-9,)
    for _ in range(14):
        W = sum(np.outer(np.sin(np.pi * k * t), q0.normal(size=3)) / k ** .9 for k in (1, 2, 3, 4, 5)); P = strand(X[i], X[j], W); T = np.diff(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; s_ = -max(0, np.linalg.norm(np.diff(T, axis=0), axis=1).max() - .3) + .5 * min(.4, min(np.linalg.norm(P[k_] - P[:k_ - 14], axis=1).min() for k_ in range(16, 61, 2)))
        if near is not None: s_ += min(.35, np.linalg.norm(near[None] - P[6:-6:2, None], axis=2).min())
        if s_ > best[0]: best = (s_, P)
    S_.append(best[1]); mid.append(m_)
assert max(abs(ln(P) - LC) for P in S_) < .02
c_ = V3(*cam["at"]); w_ = V3(*cam["to"]) - c_; w_ /= np.linalg.norm(w_); x_ = np.cross(w_, V3(0, 0, 1)); x_ /= np.linalg.norm(x_); y_ = np.cross(x_, w_); pr = lambda P: (P - c_) @ np.stack([x_, y_, w_], 1); PP = [pr(P) for P in S_]
def hidden(k):                             # how much of strand k lies behind others from the camera, how long it looks, how far away it is
    A = PP[k]; O_ = np.vstack([PP[n][::2] for n in range(len(S_)) if n != k and np.linalg.norm(PP[n][30, :2] - A[30, :2]) < 6]); d = np.linalg.norm(A[:, None, :2] / A[:, None, 2:] - O_[None, :, :2] / O_[None, :, 2:], axis=2) * A[:, 2:]; return ((d < .26) & (O_[None, :, 2] < A[:, 2:])).any(1).mean(), ln(A[:, :2]) / LC, A[:, 2].mean()
def pick(x0, z0, s): return min((k for k, (i, j) in enumerate(E) if deg[i] > 1 and deg[j] > 1 and abs(mid[k][0] - x0) < 3.2 and abs(mid[k][2] - z0) < 3.2), key=lambda k: 6 * hidden(k)[0] - 1.5 * hidden(k)[1] + .25 * hidden(k)[2] - .9 * s * ln(PP[k][[0, -1], :2]))      # s: -1 looks for a coiled one, 1 for one drawn out
gold = [pick(*g) for g in GOLD]; cam["focus"] = float(np.mean([hidden(k)[2] for k in gold])); lay = lambda y: 0 if y < -HY * .3 else 1 if y < HY * .35 else 2; print("GOLD", [tuple(round(float(v), 2) for v in hidden(k)) for k in gold])
for k, P in enumerate(S_): tube("gold" if k in gold else ("strand", "strand2", "back")[lay((N0[E[k][0]][1] + N0[E[k][1]][1]) / 2)], P, r_ * (2.2 if k in gold else 1), 14 if k in gold else 9, k in gold)
ends_ = {n for k in gold for n in E[k]}
for n, p in enumerate(X):
    sphere("cross" if lay(N0[n][1]) < 2 else "cross_back", p, .36 if n in ends_ else .23, 18)
E0, E1 = [[np.linalg.norm(X[i] - X[j]) for i, j in E if f(max(N0[i][0], N0[j][0]), min(N0[i][0], N0[j][0]))] for f in (lambda h, l: h < T0, lambda h, l: l > T1)]
print("COUNT strands %d crosslinks of four %d contour %.2f end to end %.2f -> %.2f" % (len(E), (deg == 4).sum(), LC, np.mean(E0), np.mean(E1)))
assert abs(LAM * wid(LAM) ** 2 - Q) < 1e-9 and abs((XX[-1] - XX[-2]) / (UU[-1] - UU[-2]) - LAM) < 1e-6
cell, taken, sol = .3, {}, []              # solvent in the gaps, touching no strand; as much of it as the local volume has room for, 1 - 1/stretch^3
for P in S_:
    for p in P: taken.setdefault(tuple(np.floor(p / cell).astype(int)), 1)
big = {}
for u, y, z, r in q0.uniform((U0, -HY, -.88 * HZ, 0), (U1, HY, .88 * HZ, 1), (9000, 4)):
    l = np.interp(u, UU, LM); p = place(V3(u, y, z))[0]
    if r > (1 - l ** -3) / .75: continue
    k = np.floor(p / cell).astype(int); g = tuple(np.floor(p / 1.0).astype(int))
    if any((k[0] + i, k[1] + j, k[2] + m) in taken for i in (-1, 0, 1) for j in (-1, 0, 1) for m in (-1, 0, 1)) or any(np.linalg.norm(o - p) < .95 for i in (-1, 0, 1) for j in (-1, 0, 1) for m in (-1, 0, 1) for o in big.get((g[0] + i, g[1] + j, g[2] + m), ())): continue
    big.setdefault(g, []).append(p); sol.append(p); sphere("solvent" if lay(y) < 1 else "solvent_back", p, rs, 9)
print("SOLVENT", len(sol))
mat("strand", (.06, .30, 1.0), .3, 1, .1); mat("strand2", (.04, .17, .62), .4, .6, .05); mat("back", (.02, .08, .30), .7, 0); mat("gold", (1.0, .50, .06), .3, .8, .3); mat("cross", (.86, .92, 1.0), .3, 1, .06); mat("cross_back", (.2, .25, .35), .5, 0); mat("solvent", (.08, .60, .48), .5, .4, .05); mat("solvent_back", (.02, .2, .15), .5, 0); STUDIO(.6)
for n_, k in zip(("dry", "wet"), gold): mark(n_ + "_gold", S_[k][30]); mark(n_ + "_cross", X[E[k][0]])
mark("dry_top", (-12, 0, HZ)); mark("dry_bot", (-12, 0, -HZ)); mark("front", place(V3((T0 + T1) / 2, 0, 0))[0]); mark("wet_mid", (10, 0, 0))
