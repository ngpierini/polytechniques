# one PNIPAM chain in water, cold and warm: the same beads, the same bond length and the same number of waters on both sides
NB, BL, RC, NW = 340, .50, .33, 190        # beads, bond, chain radius, waters
def settle(P, pull, steps, seed, gap=.86, squash=(1, 1, 1)):      # beads on springs that may not overlap; pull draws them together
    q = np.random.default_rng(seed); P = P.copy(); i, j = np.triu_indices(NB, 3); sq = V3(*squash)
    for t in range(steps):
        P -= P.mean(0); cool = 1 - t / steps; P += q.normal(size=P.shape) * .05 * cool - pull * P * sq / (1 + np.linalg.norm(P, axis=1)[:, None])
        for _ in range(4):
            d = P[j] - P[i]; r = np.linalg.norm(d, axis=1) + 1e-9; k = r < gap; m = (d[k] / r[k, None]) * ((gap - r[k]) * .5)[:, None]; np.add.at(P, j[k], m * .6); np.add.at(P, i[k], -m * .6)
            d = P[2:] - P[:-2]; r = np.linalg.norm(d, axis=1); c = np.maximum(0, 1.86 * BL - r)[:, None] * d / r[:, None] * .5; P[2:] += c * .7; P[:-2] -= c * .7      # stiffness: smooth bends, no kinks
            for a in (0, 1): d = P[a + 1::2] - P[a:-1:2]; r = np.linalg.norm(d, axis=1)[:, None]; c = d * (1 - BL / r) * .5; P[a:-1:2] += c; P[a + 1::2] -= c
    d = np.linalg.norm(P[j] - P[i], axis=1); L = np.linalg.norm(np.diff(P, axis=0), axis=1); print("CHAIN length %.1f bond %.2f-%.2f closest %.2f Rg %.2f" % (L.sum(), L.min(), L.max(), d.min(), np.sqrt((P ** 2).sum(1).mean()))); return P
q0 = np.random.default_rng(12); u = V3(1, 0, 0); W = [V3(0, 0, 0)]
while len(W) < NB: u = u * .86 + q0.normal(size=3) * .42 - W[-1] * .016 * (1, 1.9, 1.05); u /= np.linalg.norm(u); W.append(W[-1] + u * BL)
CO = settle(np.array(W), .0, 260, 1); CO -= (CO.max(0) + CO.min(0)) / 2; GL = settle(CO * .8, .055, 1500, 2, .77); ln_ = lambda P: np.linalg.norm(np.diff(P, axis=0), axis=1).sum(); GL *= ln_(CO) / ln_(GL); print("LENGTH cold %.2f warm %.2f" % (ln_(CO), ln_(GL))); CL, CR = V3(-10.9, 0, 0), V3(11.6, 0, 0)
print("BOX", np.ptp(CO, axis=0).round(1), np.ptp(GL, axis=0).round(1)); print("GLOBULE chain volume fraction %.2f" % (np.pi * RC ** 2 * BL * NB / (4.19 * (np.linalg.norm(GL, axis=1).max() + RC) ** 3)))
def water(m, p, toward, q):                # O with two H at 104.5 degrees, one of them along `toward`
    a = toward / np.linalg.norm(toward); b = np.cross(a, q.normal(size=3)); b /= np.linalg.norm(b); th = math.radians(104.5); sphere(m, p, .30, 14)
    for h in (a, math.cos(th) * a + math.sin(th) * b): sphere(m + "_h", p + h * .33, .185, 10)
def wet(ch, c, bound, seed, rmin):         # `bound` waters held on the chain, the rest loose in the panel
    q = np.random.default_rng(seed); got = []; hyd = 0
    for t in range(60000):
        if hyd < bound:
            i = q.integers(1, NB - 1); tn = ch[i + 1] - ch[i - 1]; a = np.cross(tn, q.normal(size=3)); a /= np.linalg.norm(a); p = ch[i] + a * 1.17
        else: a = q.normal(size=3); p = q.uniform((-10.9, -4, -11.6), (10.9, 8, 11.6))
        dc = np.linalg.norm(ch - p, axis=1).min()
        if (dc > 1.11 if hyd < bound else dc > rmin) and all(np.linalg.norm(p - g) > (1.0 if hyd < bound else 1.6) for g in got):
            water("bound" if hyd < bound else "free", c + p, -a, q); got.append(p); hyd += hyd < bound
            if len(got) == NW: break
    print("WATER", hyd, "bound", len(got) - hyd, "free")
tube("cold", spline(CO, 5) + CL, RC, 20); tube("warm", spline(GL, 5) + CR, RC, 20); wet(CO, CL, 150, 5, 2.0); wet(GL, CR, 62, 6, 2.4)
mat("cold", (.04, .22, .95), .28, 1, .02); mat("warm", (.04, .22, .95), .28, 1, .02)
mat("bound", (.05, .55, .85), .3, .9, .06); mat("bound_h", (.85, .92, 1.0), .35, .7, .02); mat("free", (.10, .24, .38), .4, .6, .02); mat("free_h", (.34, .44, .54), .4, .6, .02)
frame(63, 0); cam["fstop"] = 1.6; STUDIO(.5); light((30, -20, -12), (13, 0, 0), 700, (1, .40, .10), 60)      # a warm light on the warm side
mark("coil", CL); mark("globule", CR); mark("glob_low", CR - V3(0, 0, 4)); mark("coil_top", CL + V3(0, 0, CO[:, 2].max())); mark("coil_low", CL + V3(0, 0, CO[:, 2].min()))
