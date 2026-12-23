# one PNIPAM chain in water, cold and warm, drawn as a fine strand: the same chain length and the same number of waters on both sides
NB, BL, RC, NW, HC, HW = 760, .38, .20, 420, 300, 124      # beads, bond, chain radius, waters, held cold, held warm
def settle(P, pull, steps, seed, gap):      # beads on springs that may not overlap; pull draws them together
    q = np.random.default_rng(seed); P = P.copy(); I, J_ = np.triu_indices(NB, 3)
    for t in range(steps):
        P -= P.mean(0); cool = 1 - t / steps; P += q.normal(size=P.shape) * .04 * cool - pull * P / (1 + np.linalg.norm(P, axis=1)[:, None])
        if t % 10 == 0: near = ((P[J_] - P[I]) ** 2).sum(1) < (gap + .7) ** 2; i, j = I[near], J_[near]      # neighbour list
        for _ in range(4):
            d = P[j] - P[i]; r = np.linalg.norm(d, axis=1) + 1e-9; k = r < gap; m = (d[k] / r[k, None]) * ((gap - r[k]) * .5)[:, None]; np.add.at(P, j[k], m * .6); np.add.at(P, i[k], -m * .6)
            d = P[2:] - P[:-2]; r = np.linalg.norm(d, axis=1); c = np.maximum(0, 1.88 * BL - r)[:, None] * d / r[:, None] * .5; P[2:] += c * .7; P[:-2] -= c * .7      # stiffness: smooth bends, no kinks
            for a in (0, 1): d = P[a + 1::2] - P[a:-1:2]; r = np.linalg.norm(d, axis=1)[:, None]; c = d * (1 - BL / r) * .5; P[a:-1:2] += c; P[a + 1::2] -= c
    d = np.linalg.norm(P[J_] - P[I], axis=1); print("CHAIN closest %.2f Rg %.2f" % (d.min(), np.sqrt((P ** 2).sum(1).mean()))); return P
q0 = np.random.default_rng(12); u = V3(1, 0, 0); W = [V3(0, 0, 0)]
while len(W) < NB: u = u * .88 + q0.normal(size=3) * .36 - W[-1] * .006 * (.8, 3.6, 1.2); u /= np.linalg.norm(u); W.append(W[-1] + u * BL)
CO = settle(np.array(W), .0, 200, 1, .62); CO -= (CO.max(0) + CO.min(0)) / 2; GL = settle(CO * .7, .05, 900, 2, .60); ln_ = lambda P: np.linalg.norm(np.diff(P, axis=0), axis=1).sum(); GL *= ln_(CO) / ln_(GL); CL, CR = V3(-7.6, 0, 0), V3(9.0, 0, 0)
print("LENGTH cold %.2f warm %.2f" % (ln_(CO), ln_(GL)), "BOX", np.ptp(CO, axis=0).round(1), np.ptp(GL, axis=0).round(1), "GLOBULE chain volume fraction %.2f" % (np.pi * RC ** 2 * BL * NB / (4.19 * (np.quantile(np.linalg.norm(GL, axis=1), .98) + RC) ** 3)))
def water(m, p, toward, q):                # O with two H at 104.5 degrees, one of them along `toward`
    a = toward / np.linalg.norm(toward); b = np.cross(a, q.normal(size=3)); b /= np.linalg.norm(b); th = math.radians(104.5); sphere(m, p, .20, 14)
    for h in (a, math.cos(th) * a + math.sin(th) * b): sphere(m + "_h", p + h * .22, .125, 10)
def wet(ch, c, bound, seed, rmin):         # `bound` waters held on the chain, the rest loose around it
    q = np.random.default_rng(seed); got = np.full((1, 3), 1e3); hyd = 0
    for t in range(200000):
        if hyd < bound: i = q.integers(1, NB - 1); tn = ch[i + 1] - ch[i - 1]; a = np.cross(tn, q.normal(size=3)); a /= np.linalg.norm(a); p = ch[i] + a * .74
        else: a = q.normal(size=3); p = q.uniform((-9, -7, -9.6), (9, 16, 9.6))
        if np.linalg.norm(ch - p, axis=1).min() > (.70 if hyd < bound else rmin) and np.linalg.norm(got - p, axis=1).min() > (.62 if hyd < bound else 1.3): water("bound" if hyd < bound else "free", c + p, -a, q); got = np.vstack([got, p]); hyd += hyd < bound
        if len(got) == NW + 1: break
    print("WATER", hyd, "bound", len(got) - 1 - hyd, "free"); assert (hyd, len(got)) == (bound, NW + 1)
tube("cold", spline(CO, 4) + CL, RC, 14); tube("warm", spline(GL, 4) + CR, RC, 14); wet(CO, CL, HC, 5, 1.5); wet(GL, CR, HW, 6, 1.6)
mat("cold", (.04, .22, .95), .28, 1, .02); mat("warm", (.04, .22, .95), .28, 1, .02); mat("bound", (.05, .55, .85), .3, .9, .06); mat("bound_h", (.85, .92, 1.0), .35, .7, .02); mat("free", (.10, .24, .38), .4, .6, .02); mat("free_h", (.34, .44, .54), .4, .6, .02)
cam = dict(at=(-6, -42, 4), to=(.4, 0, 0), lens=45, focus=41, fstop=.45); STUDIO(.5)
mark("coil", CL); mark("globule", CR); mark("glob_low", CR - V3(0, 0, 3.6)); mark("glob_top", CR + V3(0, 0, 3.6)); mark("coil_top", CL + V3(0, 0, CO[:, 2].max())); mark("coil_low", CL + V3(0, 0, CO[:, 2].min()))
