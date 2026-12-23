# The same 11 chains of 24 beads in two boxes, from a small bead-spring simulation (stiff bonds, soft-core contacts): squeezed and cold on the left, warm and looser on the right.
# Pockets are drawn wherever a ball fits between the chains (its centre further than GAP from every chain axis), by the same rule on both sides. The growth of the box is exaggerated.
NC, NB, K_ = 11, 24, 1.36; NT = NC * NB; q0 = np.random.default_rng(12); cid = np.repeat(np.arange(NC), NB); nxt = np.arange(NT - 1)[cid[1:] == cid[:-1]]; near = np.eye(NT, dtype=bool); near[nxt, nxt + 1] = near[nxt + 1, nxt] = True
A_ = np.array([9.6, 3.2, 8.6]); B_ = A_ * 1.075       # inner box edges in bead diameters
def force(x, L, cap):
    d = x[:, None] - x[None]; r2 = (d ** 2).sum(-1) + 1e-9; r2[near] = 99; s6 = np.where(r2 < 1.26, r2 ** -3., 0); k = np.clip(24 * (2 * s6 * s6 - s6) / r2, -cap, cap); F_ = (k[..., None] * d).sum(1)
    b = x[nxt + 1] - x[nxt]; l = np.linalg.norm(b, axis=1)[:, None]; fb = 900 * (l - .97) * b / l; np.add.at(F_, nxt, fb); np.add.at(F_, nxt + 1, -fb)
    w = L / 2 - .5; return F_ - 120 * (np.maximum(x - w, 0) + np.minimum(x + w, 0))
def run(x, v, L0, L1, T0, T1, n, cap=300, dt=.004, keep=0):
    out = []
    for i in range(n):
        u = i / n; L = L0 + (L1 - L0) * u; T = T0 + (T1 - T0) * u
        if i: x = x * (L / Lp)
        Lp = L; v = .97 * v + dt * np.clip(force(x, L, cap), -400, 400) + math.sqrt(T * (1 - .97 ** 2)) * q0.normal(size=x.shape); x = x + dt * v
        if keep and i % keep == 0: out.append(x.copy())
    return x, v, out
big = A_ * 1.5; x = []
for c in range(NC):
    p = q0.uniform(-.4, .4, 3) * big; u = q0.normal(size=3); u /= np.linalg.norm(u)
    for _ in range(NB): x.append(p); u = u + q0.normal(size=3) * .55 - 1.2 * (np.abs(p) > big / 2 - 1.2) * np.sign(p); u /= np.linalg.norm(u); p = p + .97 * u
x = np.array(x); v = 0 * x
x, v, _ = run(x, v, big, big, 1, 1, 1500, 20); x, v, _ = run(x, v, big, B_, 1.2, 1.0, 2500, 100); warm, v1, _ = run(x, v, B_, B_, .9, .9, 2500)
_, _, traj = run(warm.copy(), v1.copy(), B_, B_, .9, .9, 5000, keep=500)      # where the chains go in the next moment: the ghosts
cold, v2, _ = run(warm.copy(), v1, B_, A_, .9, .3, 3500); cold, _, _ = run(cold, v2, A_, A_, .3, .02, 2500)
import openvdb as vdb, io, re, contextlib
frame(49, 0); cam.update(at=(0, -49, 9), to=(0, 0, 0), fstop=2.8); STUDIO(.6)
GAP = .71; CX = {0: -8.3, 1: 7.6}; hero = 0
chainlen = lambda x: np.linalg.norm(x[nxt + 1] - x[nxt], axis=1).sum()
def pockets(m, x, L, o):
    h = .11; ax = [np.arange(-l / 2, l / 2, h) for l in L]; G = np.stack(np.meshgrid(*ax, indexing="ij"), -1); D_ = np.full(G.shape[:3], 9.)
    for a, b in zip(x[nxt], x[nxt + 1]): u = np.clip(((G - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1); D_ = np.minimum(D_, np.linalg.norm(G - a - u[..., None] * (b - a), axis=-1))
    W_ = np.min(L / 2 - np.abs(G), -1) + .30; D_ = -np.log(np.exp(-8 * D_) + np.exp(-8 * W_)) / 8      # the wall closes a pocket off smoothly
    i_ = np.argwhere(D_ > GAP); i_ = i_[np.argsort(-D_[tuple(i_.T)])]; got = []      # every pocket is the union of the balls that fit between the chains, biggest first
    for w in i_:
        c, r = G[tuple(w)], D_[tuple(w)] - .42
        if all(np.linalg.norm(c - o_) > .9 * R_ for o_, R_ in got): got.append((c, r))
    f = np.pad(-np.log(sum(np.exp(22 * (r - .02 - np.linalg.norm(G - c, axis=-1))) for c, r in got) + 1e-9) / 22, 3, constant_values=.5); print("BALLS", len(got), "largest radius %.2f" % got[0][1], "volume share %.1f %%" % (100 * (f < 0).sum() * h ** 3 / L.prod())); gr = vdb.FloatGrid(.5); gr.copyFromArray(np.clip(f, -.5, .5).astype(np.float32)); v_, t, qd = gr.convertToPolygons(isovalue=0.0, adaptivity=0.0); qd = np.asarray(qd)
    print("POCKETS", m, "share of the box %.2f %%" % (100 * (D_ > GAP).mean())); add(m, (np.asarray(v_) - 3) * h * K_ + (V3(*[a[0] for a in ax])) * K_ + o, np.vstack([np.asarray(t).reshape(-1, 3), qd[:, [0, 1, 2]], qd[:, [0, 2, 3]]]))
def box(o, L):
    e = L / 2 * K_ + .10
    for i in range(3):
        for s in (-1, 1):
            for t in (-1, 1): d = np.zeros(3); d[i] = e[i]; c = np.zeros(3); c[(i + 1) % 3], c[(i + 2) % 3] = s * e[(i + 1) % 3], t * e[(i + 2) % 3]; tube("edge", np.linspace(o + c - d, o + c + d, 4), .075, 12)
for k, (x, L) in enumerate(((cold, A_), (warm, B_))):
    o = V3(CX[k], 0, 0); print("SIDE", k, "beads", len(x), "contour %.1f" % chainlen(x), "edge", L * K_)
    front = np.array([x[cid == c][:, 1].mean() for c in range(NC)]); vis = np.argsort(front)
    if k == 0: hero = vis[0]
    for c in range(NC): tube("hero" if c == hero else ("c1", "c2", "c3")[c % 3], spline(x[cid == c] * K_, 6) + o, .40 * K_, 18)
    pockets("pocket", x, L, o); box(o, L); mark("box%d_top" % k, o + V3(0, -L[1] / 2 * K_, L[2] / 2 * K_)); mark("box%d_low" % k, o - V3(0, L[1] / 2 * K_, L[2] / 2 * K_))
    if k:                                  # ghosts: where stretches at the front go in the next moments. Real glass tubes looked like drops of water, so these are printed as page paths and drawn softly in the SVG
        pj = lambda P: re.findall(r"MARK g (\S+) (\S+)", say(P))
        def say(P): b_ = io.StringIO(); ctx = contextlib.redirect_stdout(b_); ctx.__enter__(); [mark("g", q) for q in P]; ctx.__exit__(None, None, None); return b_.getvalue()
        for c in vis[:7]:
            P0 = x[cid == c]; w = []
            for t in traj[1:]:
                P1 = t[cid == c]; mv = np.linalg.norm((P1 - P0)[:, [0, 2]], axis=1) > .42; runs = np.split(np.arange(NB), np.where(np.diff(mv.astype(int)))[0] + 1); w = max((q for q in runs if mv[q[0]]), key=len, default=[])
                if len(w) >= 6: break
            else: continue
            for u in (.5, 1): print("GHOST", c, u, "depth %.1f" % P0[w][:, 1].mean(), "M" + " L".join("%s,%s" % q for q in pj(spline((P0[w] + (P1[w] - P0[w]) * u) * K_, 3) + o)))
mat("c1", (.05, .24, .90), .32, .8, .06); mat("c2", (.06, .34, 1.0), .32, .8, .06); mat("c3", (.10, .46, 1.0), .32, .8, .06); mat("hero", (.05, .75, .42), .3, .8, .10); mat("pocket", (.95, .44, .05), .5, .2, .16); mat("edge", (.60, .78, .95), .4, .4, .12)
