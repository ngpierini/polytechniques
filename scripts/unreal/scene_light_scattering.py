# light-scattering: the same mass of polymer as 16 short chains (left) and as 2 chains eight times longer (right), same laser. Each ray's width is c M P(theta):
# the Debye coil at qRg from 532 nm light in a solvent of n = 1.40, Rg 21 and 60 nm. Coil sizes follow Rg ~ M^1/2; coils against instrument are not to scale
# the bench is tipped 52 degrees toward a level camera instead of raising the camera, which would look down into the black end of the backdrop
frame(66.7, 0, 76); cam["fstop"] = 4; STUDIO(.6); tip = np.radians(50); TIP = np.array([[1, 0, 0], [0, np.cos(tip), -np.sin(tip)], [0, np.sin(tip), np.cos(tip)]]); turn = lambda p: V3(*p) @ TIP.T; mark_ = mark; mark = lambda n, p: mark_(n, turn(p))
for L_ in lights: L_["cd"] *= 1.6
RC, RD, XP, L0, G0 = 3.4, 6.0, 7.75, 3.2, .42; ang = np.radians(np.arange(30, 151, 30)); q_ = np.random.default_rng(5)
def debye(rg, th): u = (4 * np.pi * 1.40 / 532 * np.sin(th / 2) * rg) ** 2; return 2 * (np.exp(-u) - 1 + u) / u ** 2
def walk(c, L, Rg, taken, tol=.05, st=.1):  # smooth random coil of contour L and radius of gyration Rg that never touches itself or a neighbour
    n = int(round(L / st)) + 1; old = np.vstack(taken) if taken else np.full((1, 3), 1e3)
    while True:
        P = [np.zeros(3)]; u = q_.normal(size=3); u /= np.linalg.norm(u); w = np.zeros(3); bad = 0
        while len(P) < n and bad < 400:
            w2 = .8 * w + q_.normal(size=3) * .17; d = P[-1] - np.mean(P, 0); v = u + w2 - d * .10 * (np.linalg.norm(d) / (1.5 * Rg)) ** 3; v /= np.linalg.norm(v); p = P[-1] + v * st
            if len(P) > 6 and np.linalg.norm(np.array(P[:-5]) - p, axis=1).min() < .21:
                bad += 1; w = q_.normal(size=3) * .3
                if bad % 12 == 0 and len(P) > 12: P = P[:-6]; u = (P[-1] - P[-2]) / st
            else: P.append(p); u, w = v, w2
        P = np.array(P); P -= P.mean(0); r = math.sqrt((P ** 2).sum(1).mean())
        if len(P) == n and abs(r / Rg - 1) < tol and np.linalg.norm(P + c - old[:, None], axis=2).min() > .24 and np.hypot(*(P + c - (np.sign(c[0]) * XP, 0, 0))[:, :2].T).max() < RC - .3 and abs(P[:, 2] + c[2]).max() < 1.75: return P + c
for s, name, n, k, rg in ((-1, "small", 16, 1, 21.2), (1, "big", 2, 8, 60.0)):
    o = V3(s * XP, 0, 0); got = []
    if k == 1:
        cs = []
        while len(cs) < n:
            p = q_.uniform((-2.2, -2.2, -1.0), (2.2, 2.2, 1.0))
            if np.hypot(p[0], p[1]) < 2.2 and all(np.linalg.norm((p - c) * (1, 1, .5)) > .98 for c in cs): cs.append(p)
    else: cs = [V3(.35, .45, 0), V3(-.9, -1.25, 0)]      # the first one sits where the rays start
    for c in cs: got.append(walk(o + c, L0 * k, G0 * math.sqrt(k), got)); tube("chain", got[-1], .085, 12)
    I = k * debye(rg, ang); print("PANEL", name, "chains", n, "total contour", round(sum(np.linalg.norm(np.diff(P, axis=0), axis=1).sum() for P in got), 1), "Rg", np.round([math.sqrt(((P - P.mean(0)) ** 2).sum(1).mean()) for P in got], 2), "I(theta)", np.round(I, 2))
    # the cell: drawn as its outline over a dark window. Real wall glass bends the beams here and mirrors the lamps
    a = np.linspace(0, 2 * np.pi, 241); [tube("rim", np.stack([o[0] + RC * np.cos(a), RC * np.sin(a), z + 0 * a], -1), w, 14, False) for z, w in ((1.5, .075), (-1.9, .10))]
    for e in (-1, 1): tube("rim", [o + V3(e * RC, .22, z) for z in np.linspace(-1.9, 1.5, 9)], .05, 12)      # just behind the beam
    lathe("floor", [(1e-3, -2.1), (RC, -2.1), (RC, -1.92), (1e-3, -1.92)], o, "z", 140)
    # laser, beam, beam stop
    lathe("dark", [(1e-3, -7.5), (.75, -7.5), (.85, -7.4), (.85, -5.7), (.75, -5.6), (.42, -5.6), (.42, -5.2), (.2, -5.2), (.2, -5.5), (1e-3, -5.5)], o, "x", 64); lathe("metal", [(.80, -6.15), (.93, -6.15), (.93, -5.9), (.80, -5.9)], o, "x", 64)
    tube("beam", [o + V3(x, 0, 0) for x in np.linspace(-5.45, 6.2, 30)], .115, 20)
    lathe("dark", [(1e-3, 6.6), (.25, 6.3), (.62, 5.6), (.85, 5.6), (.92, 5.7), (.92, 7.3), (.85, 7.4), (1e-3, 7.4)], o, "x", 64)
    # ring of detectors on a rail; both sides get the same light. Rays start together where the beam meets a coil and widen, as light spreading out does; their width at the detector follows I(theta)
    t = np.linspace(0, 2 * np.pi, 241); tube("rail", np.stack([o[0] + (RD + .75) * np.cos(t), (RD + .75) * np.sin(t), -1.15 + 0 * t], -1), .16, 16, False)
    for j, (th, i) in enumerate(zip([*ang, *-ang], [*I, *I])):
        d = V3(np.cos(th), np.sin(th), 0); r = .55 * i / 8; m = "eye%d%d" % (k, j)
        lathe("dark", [(1e-3, 1.7), (.68, 1.7), (.78, 1.6), (.78, .02), (.72, -.06), (.60, -.06), (.60, .16), (1e-3, .16)], o + d * RD, tuple(d), 56)
        lathe(m, [(1e-3, .02), (.50, .02), (.585, .08), (.585, .15), (1e-3, .15)], o + d * RD, tuple(d), 48); mat(m, tuple(np.array((.02, .75, .12)) * (.22 + .78 * i / 8)), .4, .3, .05 + .11 * i)
        tube("dark", [o + d * (RD + .75) + V3(0, 0, z) for z in (-1.2, -.9, -.6)], .16, 14)
        tube("ray", [o + d * x for x in np.linspace(0, RD - .02, 24)], np.linspace(.05, 1, 24) * (r - .04) + .04, 24); mark("%s_det%d" % (name, round(np.degrees(th))), o + d * (RD + 1.7))
mat("chain", (.06, .30, 1.0), .28, 1, .12); mat("floor", (.010, .035, .065), .6, .3); mat("rim", (.28, .50, .66), .3, .7, .05); mat("dark", (.035, .06, .10), .42, .5); mat("metal", (.62, .68, .75), .3, .3, 0, .7); mat("rail", (.10, .17, .26), .4, .5)
mat("beam", (.03, .95, .16), .4, .3, .8); mat("ray", (.02, .75, .14), .4, .3, .32)
for s, w in ((-1, "small"), (1, "big")):
    for q, p in (("laser", (-6.5, 0, 0)), ("stop", (6.5, 0, 0)), ("centre", (0, 0, 0)), ("top", (0, 7.7, .8)), ("low", (0, -7.7, -.8))): mark(w + "_" + q, V3(*p) + (s * XP, 0, 0))
for P_ in parts.values(): P_[0] = [v @ TIP.T for v in P_[0]]
