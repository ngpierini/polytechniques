# gel-effect: 800 monomer units and 4 radicals in both boxes. Left 10 % conversion, 4 short chains; right 50 %, where MMA runs fastest (Odian Table 3-17; near 80 % kp has collapsed too): the radicals sit on long chains caught among dead ones
W, H, DY, NT, st_, rb, rm = 14.6, 13.4, 1.9, 800, .50, .27, .21; X = (-8.9, 8.9); q_ = np.random.default_rng(1)
frame(48.5, 0); cam["fstop"] = 3.2; STUDIO(.6)
def grow(start, u, n, taken, x, seen, reach=-9):    # chain of n units back from its radical end; clear of everything already placed, and never in front of the points in seen
    old = np.array(taken) if len(taken) else np.full((1, 3), 1e3); lim = V3(W / 2 - .75, DY, H / 2 - .75)
    for _ in range(4000):
        P = [V3(*start)]; d = V3(*u) / np.linalg.norm(u); w = np.zeros(3); bad = 0
        while len(P) < n and bad < 300:
            w2 = .75 * w + q_.normal(size=3) * .22; v = d + w2; e = P[-1] - (x, 0, 0); v -= .5 * np.sign(e) * np.maximum(0, abs(e) - lim + .8); v /= np.linalg.norm(v); p = P[-1] + v * st_; e = p - (x, 0, 0)
            if v @ d > .55 and (abs(e) < lim).all() and np.linalg.norm(old - p, axis=1).min() > .62 and (len(P) < 2 or (np.hypot(*(seen - p)[:, [0, 2]].T) + 9 * (p[1] > seen[:, 1] + .3)).min() > .68) and (len(P) < 3 or np.linalg.norm(np.array(P[:-2]) - p, axis=1).min() > .62): P.append(p); d, w = v, w2
            else:
                bad += 1; w = q_.normal(size=3) * .35
                if bad % 15 == 0 and len(P) > 8: P = P[:-6]; d = (P[-1] - P[-2]) / st_
        if len(P) == n and (P[-1] - P[0]) @ u / np.linalg.norm(u) > reach: return np.array(P)
    raise SystemExit("no room")
def lay(P, m, live):
    tube(m, spline(P, 5), .15, 12); [sphere(m, p, rb, 16) for p in (P[1:] if live else P)]
    if live: sphere("radical", P[0], .40, 32)
def panel(x, live, dead, conv):
    ends = [V3(x, 0, 0) + s for s, u, n in live]; free = [e - V3(u[0], 0, u[2]) / math.hypot(u[0], u[2]) * .92 for e, (s, u, n) in zip(ends, live)] if dead else []; got, seen = list(free), np.array(ends + free)      # right: a monomer has slipped in to every radical end
    for s, u, n in live: P = grow(V3(x, 0, 0) + s, u, n, got, x, seen, -9 if dead else 6); got += list(P); lay(P, "live", True)
    for k, n in enumerate(dead):
        while True:
            s = ends[k % 4] + q_.normal(size=3) * (1.0, .5, 1.0) - (0, .6, 0)      # tangled round a living end
            if np.linalg.norm(np.array(got) - s, axis=1).min() > .7 and (abs(s - (x, 0, 0)) < V3(W / 2 - .8, DY, H / 2 - .8)).all() and np.hypot(*(s - ends[k % 4])[[0, 2]]) > .9: break
        P = grow(s, q_.normal(size=3), n, got, x, seen); got += list(P); lay(P, "dead", False)
    inch = len(got) - len(free); assert inch == round(NT * conv), inch
    tries = 0
    while inch + len(free) < NT:           # monomer everywhere else, never in front of a radical end
        p = V3(x, 0, 0) + q_.uniform((-W / 2 + .7, -DY - .3, -H / 2 + .7), (W / 2 - .7, DY + 1.6, H / 2 - .7)); tries += 1; assert tries < 400000, "no room"
        if np.linalg.norm(np.array(got + free) - p, axis=1).min() > .56 and min(np.linalg.norm((p - e)[[0, 2]]) for e in ends) > .95: free.append(p)
    for p in free: sphere("mono" if dead else "mono_low", p, rm, 11)
    gaps = sorted(np.linalg.norm(a - b) for i, a in enumerate(ends) for b in ends[:i]); print("PANEL x", x, "units in chains", inch, "free", len(free), "total", inch + len(free), "chains", len(live) + len(dead), "radicals", len(ends), "closest radicals", np.round(gaps[:2], 2))
    a = np.linspace(0, 2 * np.pi, 200, endpoint=False); s4 = lambda t: np.sign(t) * abs(t) ** .12; ring = np.stack([x + W / 2 * s4(np.cos(a)), 0 * a, H / 2 * s4(np.sin(a))], -1); tube("frame", np.vstack([ring, ring[:1]]), .08, 10); return ends
E1 = panel(X[0], [(V3(-.75, -1.2, .1), (-1, .1, -.3), 20), (V3(.75, -1.2, -.1), (1, .1, .4), 20), (V3(4.4, -.8, -4.3), (-1, .3, -.1), 20), (V3(-4.4, -.8, 4.4), (1, .3, .1), 20)], [], .10)
E2 = panel(X[1], [(V3(-4.3, -.9, 3.3), (1, .5, .2), 50), (V3(4.2, -.9, 2.9), (-.6, .5, -1), 50), (V3(-3.9, -.9, -3.0), (.4, .5, 1), 50), (V3(4.0, -.9, -3.4), (-1, .5, .3), 50)], [50] * 4, .50)
for k, e in enumerate(E1): mark("low%d" % k, e)
for k, e in enumerate(E2): mark("high%d" % k, e)
for x, n_ in zip(X, ("low", "high")): mark(n_ + "_top", (x, 0, H / 2)); mark(n_ + "_bot", (x, 0, -H / 2))
mat("live", (.06, .30, 1.0), .3, 1, .14); mat("dead", (.07, .14, .34), .42, .5, .02); mat("mono", (.04, .62, .36), .35, .7, .07); mat("mono_low", (.04, .62, .36), .35, .7, .07); mat("radical", (1.0, .02, .55), .3, .8, .85); mat("frame", (.09, .18, .29), .4, .5)
