# v2 of scene_living_anionic.py: the same counted units (24 blue, 18 green) and the same path at all three moments, but one graceful cord per chain, coming toward the viewer from moment 1 to moment 3
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rope.py"), encoding="utf-8").read())
NA_, NB_, N1, gap = 24, 18, 10, .80
K = spline([(-3.4, 1.4, -7.6), (-1.2, .2, -8.1), (1.6, -1.2, -7.2), (3.6, -.6, -5.1), (3.0, 1.0, -3.0), (.4, 1.6, -2.0), (-2.4, .6, -1.0), (-3.7, -1.0, 1.0), (-2.4, -1.6, 3.0), (.4, -.6, 3.7), (2.8, 1.0, 4.6), (3.6, 1.2, 6.6), (2.4, .4, 8.4)], 60)
s_ = np.concatenate([[0], np.linalg.norm(np.diff(K, axis=0), axis=1).cumsum()]); K = K * ((NA_ + NB_ + 1.6) * gap / s_[-1]); s_ = s_ * ((NA_ + NB_ + 1.6) * gap / s_[-1]); at = lambda s: np.stack([np.interp(s, s_, K[:, k]) for k in range(3)], -1)
X = ((-11.6, 4.5, 0), (-.2, 1.5, 0), (11.2, -2, 0)); count = []
view((-3, -40, 1), (0, 0, .4), 44, 1.3, (11, -2, 4)); fit(22, 46, 656, 350, P=np.vstack([K + V3(*o) for o in X] + [[V3(*X[0]) + V3(-4.6, 0, 0), V3(*X[1]) + V3(0, 0, 8.8)]]))
for i, (na, nb, fa, fb) in enumerate(((N1, 0, NA_ - N1, 0), (NA_, 0, 0, NB_), (NA_, NB_, 0, 0))):
    o = V3(*X[i]); n = na + nb; C = rope(o + at(np.linspace(.3 * gap, (n + .3) * gap, 60 * n)), ["a"] * na + ["b"] * nb, .42); sphere("init", o + at(.15 * gap), .27, 24)
    e = o + at((n + .55) * gap); t = at((n + .5) * gap) - at((n - .5) * gap); t /= np.linalg.norm(t); sphere("anion", e, .46, 40); li = e + t * .55 + V3(.62, -.2, .25); sphere("li", li, .27, 30)      # contact ion pair
    q_ = np.random.default_rng(31 + i); free = []; tries = 0; lo, hi = ((-4.4, -3, -4.4), (4.2, 3.5, 7.6)) if fa else ((-4.4, -3, .6), (4.4, 3.5, 8.6))
    while len(free) < fa + fb:
        p = o + q_.uniform(lo, hi); tries += 1; assert tries < 200000, "no room"
        g = np.array([page(c) for c in list(C) + free + [e, li]])
        if np.linalg.norm(g - page(p), axis=1).min() > 21: free.append(p); bean("a" if fa else "b", p, q_.normal(size=3), .37)      # a free unit is the same swelling, let go
    count.append((na + fa, nb + fb)); mark("anion%d" % i, e); mark("li%d" % i, li); mark("init%d" % i, o + at(0)); mark("top%d" % i, o + V3(0, 0, 9)); mark("low%d" % i, o + V3(0, 0, -8.8))
print("COUNT", count); assert count == [(NA_, 0), (NA_, NB_), (NA_, NB_)]
mat("a", BLUE, .3, 1, .12); mat("b", GREEN, .3, 1, .1); mat("init", (.88, .93, 1.0), .3, 1, .05); mat("anion", (1.0, .44, .04), .3, .8, .45); mat("li", (.52, .30, 1.0), .28, 1, .15); STUDIO(.6)
