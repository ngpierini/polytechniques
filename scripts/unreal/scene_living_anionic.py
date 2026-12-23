# Living anionic block copolymerization: one chain at three moments. Units are counted: 24 blue + 18 green in all, on the same path each time
NA_, NB_, N1, gap = 24, 18, 10, .84
K = spline([(-3.9, .3, -6.9), (-2.6, -.9, -7.6), (-.6, -.6, -7.0), (1.4, .9, -7.5), (3.3, 1.2, -6.4), (3.6, .2, -4.6), (2.2, -1.0, -3.5), (.4, -.9, -3.7), (-1.4, .6, -2.8), (-3.4, 1.2, -2.3), (-3.9, .2, -.4), (-3.1, -1.0, 1.1), (-1.2, -.9, 1.3), (.5, .6, .7), (2.3, 1.2, 1.4), (3.8, .3, 2.8), (3.5, -1.0, 4.7), (1.8, -.9, 5.6), (0, .4, 5.0), (-1.8, 1.0, 5.7), (-3.6, .2, 6.6), (-4.4, -.5, 8.4)], 40)
s_ = np.concatenate([[0], np.linalg.norm(np.diff(K, axis=0), axis=1).cumsum()]); at = lambda s: np.array([np.interp(s, s_, K[:, k]) for k in range(3)]); print("PATH", s_[-1], "need", (NA_ + NB_ + 2) * gap)
X = (-12.6, 0, 12.6); count = []; ends = []
for x, na, nb, fa, fb in ((X[0], N1, 0, NA_ - N1, 0), (X[1], NA_, 0, 0, NB_), (X[2], NA_, NB_, 0, 0)):
    o = V3(x, 0, 0); n = na + nb; B = [o + at((i + 1) * gap) for i in range(n)]
    sphere("init", o + at(.12), .34, 36); [sphere("a" if i < na else "b", p, .47, 34) for i, p in enumerate(B)]
    S1, S2 = (na + .5) * gap, (n + 1) * gap; T = lambda a, b: np.array([o + at(s) for s in np.linspace(a, b, 60)])
    tube("a", T(.1, S1 if nb else S2), .22, 18)
    if nb: tube("b", T(S1, S2), .22, 18)
    e = o + at(S2 + .06); t = at(S2 + .3) - at(S2 - .3); t /= np.linalg.norm(t); sphere("anion", e, .52, 44); li = e + t * .98 + V3(0, -.15, 0); sphere("li", li, .33, 36); ends.append((e, li))      # contact ion pair
    q_ = np.random.default_rng(12 + int(x)); free = []; tries = 0
    lo, hi = ((-4.6, -1.5, -3.6), (4.6, 2, 7.6)) if fa else ((-4.6, -1.5, 3.0), (4.7, 2, 8.8))
    while len(free) < fa + fb:
        p = o + q_.uniform(lo, hi); tries += 1; assert tries < 200000, "no room"
        if min(np.linalg.norm((np.array(B + free + [e, li]) - p)[:, [0, 2]], axis=1)) > 1.3: free.append(p); sphere("a" if fa else "b", p, .47, 34)
    count.append((na + fa, nb + fb))
print("COUNT", count); assert count == [(NA_, 0), (NA_, NB_), (NA_, NB_)]
mat("a", (.06, .30, 1.0), .3, 1, .12); mat("b", (.05, .75, .42), .3, 1, .1); mat("init", (.88, .93, 1.0), .3, 1, .05); mat("anion", (1.0, .44, .04), .3, .8, .45); mat("li", (.52, .30, 1.0), .28, 1, .15)
frame(56, .2); cam["fstop"] = 2.8; STUDIO(.6)
for i, (e, l) in enumerate(ends): mark("anion%d" % i, e); mark("li%d" % i, l); mark("panel%d" % i, V3(X[i], 0, 0)); mark("init%d" % i, V3(X[i], 0, 0) + K[0])
mark("sep0", (-6.3, 0, 0)); mark("sep1", (6.3, 0, 0)); mark("top", (0, 0, 9)); mark("bot", (0, 0, -8.6))
