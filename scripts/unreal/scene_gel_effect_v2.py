# gel-effect, redrawn as two round samples of the same liquid: 800 monomer units and 4 radicals in each. Left 10 % conversion, 4 short chains; right 50 %, the radicals sit on long chains caught among 4 dead ones
R_, NT, st_, rb, rm = 7.2, 800, .50, .26, .175; X = (-9.0, 9.0); q_ = np.random.default_rng(1)
cam = dict(at=(0, -34, 5), to=(0, 0, .3), lens=35, focus=30, fstop=.6)
EYE = V3(*cam["at"])
def view(p): d = np.atleast_2d(p) - EYE; r = np.linalg.norm(d, axis=1); return d / r[:, None] * 45, r      # where a point is seen, and how far away
ENDS = [V3(0, 1e3, 0)]
def hides(p): (v, r), (e, q) = view(p), view(np.array(ENDS)); return bool(((np.linalg.norm(e - v, axis=1) < .85) & (r < q - .3)).any())      # a unit in front of a radical end
def grow(start, u, n, taken, x, pull=0., reach=-9):    # chain of n units back from its radical end, inside the ball, clear of everything already placed
    # the few short chains on the left (reach > 0) do not even cross as seen
    old = np.array(taken) if len(taken) else np.full((1, 3), 1e3); c = V3(x, 0, 0)
    for _ in range(4000):
        P = [V3(*start)]; d = V3(*u) / np.linalg.norm(u); w = np.zeros(3); bad = 0
        while len(P) < n and bad < 300:
            w2 = .75 * w + q_.normal(size=3) * .2; e = P[-1] - c; r = np.linalg.norm(e); v = d + w2 - e / (r + 1e-9) * max(0, r - R_ + 1.8) * .55 + pull * V3(0, -1, 0) * max(0, e[1] + 2) * .1; v /= np.linalg.norm(v); p = P[-1] + v * st_
            if v @ d > .6 and np.linalg.norm(p - c) < R_ - .3 and np.linalg.norm(old - p, axis=1).min() > .60 and not hides(p) and (reach < 0 or np.linalg.norm(view(old)[0] - view(p)[0], axis=1).min() > .9) and (len(P) < 3 or np.linalg.norm(np.array(P[:-2]) - p, axis=1).min() > .60): P.append(p); d, w = v, w2
            else:
                bad += 1; w = q_.normal(size=3) * .35
                if bad % 15 == 0 and len(P) > 8: P = P[:-6]; d = (P[-1] - P[-2]) / st_
        if len(P) == n and (P[-1] - P[0]) @ u / np.linalg.norm(u) > reach: return np.array(P)
    raise SystemExit("no room")
def lay(P, m, live):
    tube(m, spline(P, 5), .16, 12); [sphere(m, p, rb, 16) for p in (P[1:] if live else P)]
    if live: sphere("radical", P[0], .33, 32)
def panel(x, live, dead, conv):
    c = V3(x, 0, 0); ends = [c + s for s, u, n in live]; free = [e - V3(*u) / np.linalg.norm(u) * .95 for e, (s, u, n) in zip(ends, live)] if dead else []; ENDS.extend(ends); got, front = list(free), []      # right: a monomer has slipped in to every radical end
    for s, u, n in live: P = grow(c + s, V3(*u), n, got + [e for e in ends if np.linalg.norm(e - c - s) > .1], x, .5, -9 if dead else 5); got += list(P); front += list(P); lay(P, "live", True)
    for k, n in enumerate(dead):
        while True:
            s = ends[k % 4] + q_.normal(size=3) * (1.2, .8, 1.2) + (0, 1.6, 0)      # tangled behind a living end
            if np.linalg.norm(np.array(got) - s, axis=1).min() > .7 and np.linalg.norm(s - c) < R_ - 1: break
        P = grow(s, q_.normal(size=3), n, got, x); got += list(P); lay(P, "dead", False)
    inch = len(got) - len(free); assert not any(hides(p) for p in got), "a radical end is covered"; assert inch == round(NT * conv), inch
    fv, fr = view(np.array(front)); ev = view(np.array(ends))[0]; tries = 0
    while inch + len(free) < NT:           # monomer everywhere else, but not in front of a living chain
        p = q_.normal(size=3); p = c + p / np.linalg.norm(p) * R_ * q_.uniform() ** (1 / 3); tries += 1; assert tries < 400000, "no room"; v, r = view(p)
        if np.linalg.norm(np.array(got + free) - p, axis=1).min() > .5 and not ((np.linalg.norm(fv - v, axis=1) < .42) & (r < fr)).any() and np.linalg.norm(ev - v, axis=1).min() > .8: free.append(p)
    for p in free: sphere("mono" if dead else "mono_low", p, rm, 11)
    gaps = sorted(np.linalg.norm(a - b) for i, a in enumerate(ends) for b in ends[:i]); print("PANEL x", x, "units in chains", inch, "free", len(free), "total", inch + len(free), "chains", len(live) + len(dead), "radicals", len(ends), "closest radicals", np.round(gaps[:2], 2)); return ends
E1 = panel(X[0], [(V3(-.72, -5.0, .7), (-1, .15, -.35), 20), (V3(.72, -5.0, .5), (1, .15, .35), 20), (V3(3.6, -3.6, -3.4), (-1, .1, -.15), 20), (V3(-3.4, -3.4, 4.0), (1, .1, .15), 20)], [], .10)
E2 = panel(X[1], [(V3(-3.7, -4.0, 2.9), (1, .4, .2), 50), (V3(3.6, -4.0, 2.5), (-.6, .4, -1), 50), (V3(-3.3, -4.4, -2.6), (.4, .4, 1), 50), (V3(3.3, -4.4, -2.9), (-1, .4, .3), 50)], [50] * 4, .50)
for n_, E_ in (("low", E1), ("high", E2)): [mark("%s%d" % (n_, k), e) for k, e in enumerate(E_)]
for x, n_ in zip(X, ("low", "high")): mark(n_ + "_top", (x, 0, R_)); mark(n_ + "_bot", (x, 0, -R_))
mat("live", (.06, .30, 1.0), .3, 1, .14); mat("dead", (.07, .14, .34), .42, .5, .02); mat("mono", (.04, .62, .36), .35, .7, .07); mat("mono_low", (.04, .62, .36), .35, .7, .07); mat("radical", (1.0, .02, .55), .3, .8, .85); STUDIO(.6)
