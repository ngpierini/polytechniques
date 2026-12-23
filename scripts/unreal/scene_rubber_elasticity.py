# one crosslinked network twice: relaxed above, stretched three times its length below. Same strands, same contour length each, crosslinks moved affinely at constant volume (1/sqrt(3) in both widths)
a, LAM, LC, r_ = 4.5, 3.0, 4.45, .16; box = V3(2, 1, 2) * a; F1 = V3(LAM, LAM ** -.5, LAM ** -.5); up, low = V3(0, 0, 4.9), V3(0, 0, -5.3)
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
X0 = np.array(X0); X0 += rng.uniform(-1, 1, X0.shape) * (.1, .35, .35) * (np.abs(np.abs(X0) - box / 2) > 1e-6); deg = np.bincount(np.array(E).ravel(), minlength=len(X0)); X1 = X0 * F1
t = np.linspace(0, 1, 49); ln = lambda P: np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
def strand(p, q, W):                       # a smooth coil from p to q whose contour length is LC, whatever the distance
    lo, hi = 0., 6.
    for _ in range(40): m_ = (lo + hi) / 2; P = p + np.outer(t, q - p) + m_ * W; lo, hi = (m_, hi) if ln(P) < LC else (lo, m_)
    return P
done0, done1, S0, S1 = [], [], [], []
for i, j in E:                             # of many random coils keep the one that stays clearest of the strands already there, in both states, and inside the sample; front strands coil across the view
    best = (-9,)
    for _ in range(60):
        W = sum(np.outer(np.sin(np.pi * k * t), rng.normal(size=3)) / k ** .8 for k in (1, 2, 3, 4)) * ((1, .25, 1) if min(deg[i], deg[j]) == 4 and X0[[i, j], 1].max() < .3 else 1); P0, P1 = strand(X0[i], X0[j], W), strand(X1[i], X1[j], W); s_ = 0
        for P, D_, B in ((P0, done0, box / 2), (P1, done1, box / 2 * F1)):
            s_ -= 1.5 * np.maximum(0, np.abs(P) - B - .1).max()
            if D_: s_ += min(.5, np.linalg.norm(np.vstack(D_)[None] - P[6:-6, None], axis=2).min())
            s_ += .4 * min(.5, min(np.linalg.norm(P[k_] - P[:k_ - 9], axis=1).min() for k_ in range(12, 49)))
        if s_ > best[0]: best = (s_, P0, P1)
    done0.append(best[1][4:-4]); done1.append(best[2][4:-4]); S0.append(best[1]); S1.append(best[2])
L0, L1 = [ln(P) for P in S0], [ln(P) for P in S1]; assert max(map(abs, np.subtract(L0 + L1, LC))) < .02; print("NET strands", len(E), "crosslinks", (deg > 2).sum(), "contour", LC, "r0 %.2f r1 %.2f" % tuple(np.mean([np.linalg.norm(P[-1] - P[0]) for P in S]) for S in (S0, S1)))
gold = min((k for k, (i, j) in enumerate(E) if deg[i] == 4 and deg[j] == 4 and S0[k][:, 1].max() < .6), key=lambda k: .3 * S0[k][:, 1].max() - 2 * ln(S0[k][:, [0, 2]]) + .15 * np.hypot(*S0[k][:, [0, 2]].mean(0)))      # highlighted: near the front and lying across the view
for S_, X, at, B in ((S0, X0, up, box / 2), (S1, X1, low, box / 2 * F1)):
    for k, P in enumerate(S_): tube("gold" if k == gold else "strand" if P[:, 1].mean() < .2 else "strand2", P + at, r_ * (1.25 if k == gold else 1), 14)
    for x, n_ in zip(X, deg):
        if n_ > 2: sphere("cross", x + at, .34, 22)
    B = B + .3
    for ax in range(3):                    # the edges of the sample
        for s1 in (-1, 1):
            for s2 in (-1, 1): p = V3(0, 0, 0); p[(ax + 1) % 3], p[(ax + 2) % 3] = s1 * B[(ax + 1) % 3], s2 * B[(ax + 2) % 3]; e = np.eye(3)[ax] * B[ax]; tube("edge", np.linspace(p - e, p + e, 6) + at, .05, 8)
for s in (-1, 1): e = low + V3(s * (box[0] / 2 * LAM + .8), 0, 0); tube("pull", np.linspace(e, e + V3(s * 1.6, 0, 0), 6), .2, 24); lathe("pull", [(0, 0), (.62, 0), (.0, 1.3)], e + V3(s * 1.6, 0, 0), (s, 0, 0), 40)
mat("strand", (.06, .30, 1.0), .3, 1, .1); mat("strand2", (.04, .17, .62), .4, .6, .05); mat("gold", (1.0, .50, .06), .3, .8, .3); mat("cross", (.86, .92, 1.0), .3, 1, .06); mat("edge", (.30, .48, .66), .5, .3, .10); mat("pull", (.75, .84, .95), .35, .6, .05)
frame(53, 0); cam.update(at=(6, -52.4, 5), to=(0, 0, .3), fstop=2.8); STUDIO(.6)
for n_, S_, X, at, B in (("rel", S0, X0, up, box / 2), ("str", S1, X1, low, box / 2 * F1)): mark(n_ + "_gold", S_[gold][24] + at); mark(n_ + "_L", at - V3(B[0], 0, 0)); mark(n_ + "_R", at + V3(B[0], 0, 0)); mark(n_ + "_top", at + V3(0, 0, B[2])); mark(n_ + "_bot", at - V3(0, 0, B[2])); k_ = min((k for k in range(len(X)) if deg[k] == 4), key=lambda k: X[k][1] - .5 * X[k][0]); mark(n_ + "_cross", X[k_] + at)
