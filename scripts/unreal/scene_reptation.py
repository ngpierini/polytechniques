# an entangled melt: one gold chain in the tube its neighbors leave it; it has slid to the right, so its head is out and the left end of the tube is empty
RT, RG, RB = 1.75, .40, .30                # tube, gold chain, neighbors
cx = lambda x: np.stack([x, 1.1 * np.sin(x * .19 + .6), 3.0 * np.sin(x * .205 + .35) + .9 * np.sin(x * .43)], -1)
X_ = np.linspace(-27, 23, 700); C_ = cx(X_); x0, xt, xh = -21.5, -10.5, 9.0      # old tube starts, chain tail, tube mouth
T_ = np.gradient(C_, axis=0); T_ /= np.linalg.norm(T_, axis=1)[:, None]; N1 = np.cross(T_, V3(0, 1, 0)); N1 /= np.linalg.norm(N1, axis=1)[:, None]; N2 = np.cross(T_, N1)
s_ = np.concatenate([[0], np.linalg.norm(np.diff(C_, axis=0), axis=1).cumsum()]); am = np.where(X_ < xh, .92, .92 + .10 * np.minimum(X_ - xh, 6))[:, None]
off = N1 * np.sin(s_ * 1.02 + .7 * np.sin(s_ * .31))[:, None] * .86 + N2 * np.sin(s_ * .71 + 1.1)[:, None] * .5; G_ = (C_ + off * am)[(X_ > xt) & (X_ < 18.6)]; tube("gold", G_, RG, 32)
a_ = np.array([np.linalg.norm(off * am, axis=1)[X_ < xh].max()]); print("GOLD reach in tube %.2f of %.2f" % (a_[0] + RG, RT - .14))
w = .13; live = (X_ > -13.2) & (X_ < xh); tube("tube", C_[live], RT, 72, False); tube("tube", C_[live], RT - w, 72, False, True)
def rim(m, i, r): a = np.linspace(0, 2 * np.pi, 97); tube(m, C_[i] + (RT - w / 2) * (np.cos(a)[:, None] * N1[i] + np.sin(a)[:, None] * N2[i]), r, 10, False)
idx = np.flatnonzero(live); rim("rim", idx[-1], .12)
rim("rim", idx[0], .10); [rim("hoop", int(i), .035) for i in np.linspace(idx[0], idx[-1], 12)[1:-1]]      # fine hoops, so the clear wall can be seen
for k, (a, b) in enumerate(((-14.9, -13.75), (-16.5, -15.65), (-18.1, -17.5), (-19.8, -19.45))): sl = C_[(X_ > a) & (X_ < b)]; tube("tube", sl, RT, 72, False); tube("tube", sl, RT - w, 72, False, True); rim("fade", int(np.argmin(abs(X_ - a))), .085 - .012 * k)      # the empty end breaks up and fades out
# neighbors: random coils pushed clear of the tube, of the chain's free head and of one another
q = np.random.default_rng(21); chains = []; M = 84
for k in range(74):
    y = q.uniform(2.6, 15) if k > 15 else -2.6 + q.uniform(-.8, .4); d = q.normal(size=3) * (1, .25, 1); d /= np.linalg.norm(d)
    if k <= 15: x = -23 + k * 3.05 + q.uniform(-.6, .6); z = cx(np.array([x]))[0, 2]; d = V3(q.uniform(-.55, .55), .05, 1); d /= np.linalg.norm(d); c = V3(x, y, z)      # these cross right at the tube, some before it and some behind
    else: c = V3(q.uniform(-26, 26), y, q.uniform(-14, 14))
    if k <= 15 and k % 3: c[1] = 2.7 + q.uniform(0, .6)
    P = wander(M - 1, .55, .46, d, .78, 100 + k); chains.append(P - P[M // 2] + c)
B = np.array(chains); K = len(B); own = np.repeat(np.arange(K), M); keep = np.vstack([C_[(X_ > -20.1) & (X_ < xh + .3)][::4], G_[::4]]); lim = np.r_[np.full(len(C_[(X_ > -20.1) & (X_ < xh + .3)][::4]), RT + RB + .10), np.full(len(G_[::4]), RG + RB + .14)]
for it in range(90):
    F = B.reshape(-1, 3)
    if it % 10 == 0:                       # who is close enough to matter, looked up now and then
        I, J = [], []
        for a in range(0, len(F), 600): d2 = ((F[a:a + 600, None].astype("f4") - F[None].astype("f4")) ** 2).sum(2); i, j = np.nonzero(d2 < 2.6); i += a; k = (i < j) & ((own[i] != own[j]) | (j - i > 3)); I.append(i[k]); J.append(j[k])
        I, J = np.concatenate(I), np.concatenate(J)
    d = F[I] - F[J]; r = np.linalg.norm(d, axis=1)[:, None] + 1e-9; m_ = d / r * np.maximum(0, 2 * RB + .12 - r) * .5; np.add.at(F, I, m_); np.add.at(F, J, -m_)      # chains may touch, not cross
    B = F.reshape(K, M, 3); B[:, 1:-1] += .12 * (B[:, :-2] + B[:, 2:] - 2 * B[:, 1:-1]); F = B.reshape(-1, 3)
    for a in range(0, len(F), 1500):
        d = F[a:a + 1500, None] - keep[None]; r = np.linalg.norm(d, axis=2); g = lim[None] - r; j = g.argmax(1); n = np.arange(len(j)); F[a:a + 1500] += np.maximum(0, g[n, j])[:, None] * d[n, j] / r[n, j, None]
    B = F.reshape(K, M, 3)
F = B.reshape(-1, 3); print("CLEAR tube %.2f" % min((np.linalg.norm(F[a:a + 1500, None] - keep[None], axis=2) - lim[None]).min() for a in range(0, len(F), 1500)))
for P in B: near = P[:, 1].mean() < 4.5; tube("near" if near else "far", spline(P, 5 if near else 3), RB, 16 if near else 9)
mat("gold", (1.0, .50, .06), .28, 1, .06); mat("tube", (.6, .85, 1.0), .1, 1, glass=1, ior=1.33, dye=(.45, .78, 1.0)); mat("rim", (.55, .80, 1.0), .3, .9, .35); mat("fade", (.22, .42, .62), .4, .6, .12)
mat("hoop", (.45, .75, 1.0), .3, .9, .25); mat("near", (.06, .30, 1.0), .3, 1, .04); mat("far", (.03, .13, .50), .45, .5, .05)      # not "back": still.py keeps that name for the backdrop
frame(62, 0); cam["fstop"] = .5; STUDIO(.6)
for n_, x in (("empty", -17), ("tail", xt), ("mid", -1), ("mouth", xh), ("q", 14)): mark(n_, cx(np.array([x]))[0]); mark(n_ + "_top", cx(np.array([x]))[0] + V3(0, 0, RT))
mark("head", G_[-1]); mark("tail_end", G_[0])
