# hydrogel mesh in depth: fine wavy strands, openings of side c = mesh size, three solutes of 0.15, 0.4 and 1.0 times c
c = 6.0; LAY = 6; sol = [("small", V3(-1.5 * c, 0, .5 * c), .15 * c), ("mid", V3(-.5 * c, 0, -.5 * c), .4 * c), ("big", V3(1.5 * c, 0, .5 * c), 1.0 * c)]
sol[2][1][1] = -math.sqrt((c + .3) ** 2 - (.5 * c) ** 2)      # as deep as a sphere this size gets into a square opening of side c
J = lambda i, j, k: V3(i * c, k * c, j * c) + np.random.default_rng((i + 20) * 97 + (j + 9) * 13 + k * 7 + 5).uniform(-.5, .5, 3) * (1, 1, 1) * (1 if k == 0 else 2.2)
def clear(P):                              # strands bow round a solute held inside the net
    for n_, s_, r_ in sol: d = P - s_; q = np.linalg.norm(d, axis=1); P = P + d / (q[:, None] + 1e-9) * np.maximum(0, r_ + .22 - q)[:, None]
    return P
def strand(m, a, b, r):                    # a coil pulled out between its two crosslinks: bridge walk, wavy at every length
    n = 15 if m == "net" else 11; u = np.linspace(0, 1, n)[:, None]; w = rng.normal(size=(n, 3)).cumsum(0) * .20; P = a + (b - a) * u + (w - w[0]) - u * (w[-1] - w[0]); tube(m, clear(spline(P, 5 if m == "net" else 3)), r, 14 if m == "net" else 7, m == "net")
NX, NZ = 7, 5
for k in range(LAY):
    m = "net" if k == 0 else "net_mid" if k < 3 else "net_back"
    for i in range(-NX, NX + 1):
        for j in range(-NZ, NZ + 1):
            a = J(i, j, k); r = .15 if k == 0 else .13
            if i < NX: strand(m, a, J(i + 1, j, k), r)
            if j < NZ: strand(m, a, J(i, j + 1, k), r)
            if k < LAY - 1: strand("net_mid" if k < 2 else "net_back", a, J(i, j, k + 1), .13)
            if k == 0: sphere("node", a, .30, 20)
for n_, s_, r_ in sol: sphere(n_, s_, r_, 90); print("SOLUTE", n_, "radius / c = %.2f" % (r_ / c))
cam = dict(at=(-27, -46, 9.5), to=(.8, 0, .2), lens=51, focus=53, fstop=.6); STUDIO(.62)
mat("node", (.3, .55, 1.0), .3, 1, .1); mat("net", (.06, .30, 1.0), .3, 1, .12); mat("net_mid", (.05, .2, .7), .5, .4); mat("net_back", (.05, .16, .48), .5, .4); mat("small", (.05, .8, .45), .25, 1, .2); mat("mid", (.8, .42, .12), .5, .25); mat("big", (.55, .11, .09), .58, .2)
for n_, s_, r_ in sol: mark(n_, s_); mark(n_ + "_low", s_ - V3(0, 0, r_))
mark("xi_a", J(-2, -1, 0)); mark("xi_b", J(-1, -1, 0)); mark("xi_c", J(-2, 0, 0)); mark("xi_d", J(-1, 0, 0))
