# one crosslink changes partner by transesterification: ester + hydroxyl -> tetrahedral intermediate C(OH)(OR)(OR') -> new ester + hydroxyl.
# material names must differ by more than case: they become file names. Every panel holds the same three chains and the same reacting atoms: 1 C, 3 O, 1 H. Atoms drawn far larger than the chains; not to scale
frame(50, 0); PX, BL = 11.8, 1.9; un = lambda v: V3(*v) / np.linalg.norm(v); I0 = V3(0, -1.0, .3)
def arch(sgn, seed, w=2.0, h=13):          # a length of network chain that comes in from the frame edge, turns, and leaves again; the side arm grows from the turn
    q = np.random.default_rng(seed); t = np.linspace(-1, 1, 141); k = np.arange(1, 5)[:, None]; g = lambda: (np.sin(np.pi * k * 1.3 * np.abs(t) + q.uniform(0, 6, (4, 1))) * q.normal(size=(4, 1)) * .42 / k ** .5).sum(0) * np.minimum(1, t ** 2 * 4) * np.where(t < 0, 1, q.choice((-1, .6)))
    P = np.stack([w * np.sin(t * np.pi / 2) + g(), .5 * np.cos(t * 2) + g(), sgn * t ** 2 * h], -1); return P - P[70]
CH = {"a": arch(1, 3), "b": arch(-1, 8), "c": arch(-1, 21)}; ARM = {"a": V3(0, .5, 2.5), "b": V3(-1.25, .7, -2.1), "c": V3(1.25, .7, -2.1)}; tot = {}
def chain(m, end):                         # moved as a rigid piece, so its length cannot change between panels
    r = ARM[m]; P = CH[m] + end + r; tube("chain_" + m, P, .27, 20); u = np.linspace(0, 1, 12)[:, None]; A = end + r * u + V3(.16, 0, 0) * np.sin(u * 2 * np.pi); tube("chain_" + m, A, .24, 20)
    tot.setdefault(m, []).append(np.linalg.norm(np.diff(P, axis=0), axis=1).sum() + np.linalg.norm(np.diff(A, axis=0), axis=1).sum())
def bond(m, p, q, r=.17): tube(m, np.linspace(p, q, 6), r, 16, False)
def oh(o, d): h = o + un(d) * 1.05; bond("stick", o, h, .13); sphere("atom_H", h, .33, 28)
def ester(c, s):                           # s = -1: linked to b (left), +1: to c (right). Flat, 120 degrees apart; the open face looks at the other hydroxyl
    d = un((s * .8, -.6, 0)); oe, oc = c + BL * V3(*(d * .866)[:2], -.5), c + BL * .92 * V3(*(-d * .866)[:2], -.5); bond("swap", c, oe, .2); sphere("atom_O", oe, .58, 36)
    k = un(np.cross(oc - c, V3(0, 1, 0))) * .19; bond("stick", c + k, oc + k, .11); bond("stick", c - k, oc - k, .11); sphere("atom_O", oc, .58, 36); return oe
for i, x in enumerate((-PX, 0, PX)):
    c = I0 + V3(x, 0, 0); sphere("atom_C", c, .68, 40); chain("a", c)
    if i != 1:
        s = -1 if i == 0 else 1; oe = ester(c, s); o = c + V3(-s * 2.75, -2.9, .6); chain("b" if s < 0 else "c", oe); sphere("atom_O", o, .58, 36); chain("c" if s < 0 else "b", o); oh(o, (s * .15, -.55, .85))
        if i == 0:
            for q in (.30, .44, .58, .72): sphere("glow", o + (c - o) * q, .10, 16)
            mark("attack", o)
    else:                                  # carbon with four single bonds, 109.5 degrees apart, leaned back so that the new OH shows below it
        t = math.radians(24); T = lambda az: (lambda v: V3(v[0], v[1] * math.cos(t) - v[2] * math.sin(t), v[1] * math.sin(t) + v[2] * math.cos(t)))((.943 * math.cos(math.radians(az)), .943 * math.sin(math.radians(az)), -.333)); ob, oc, ox = (c + BL * T(z) for z in (150, 30, 270))
        for o, m in ((ob, "b"), (oc, "c")): bond("swap", c, o, .2); sphere("atom_O", o, .58, 36); chain(m, o)
        bond("stick", c, ox, .13); sphere("atom_O", ox, .58, 36); oh(ox, (.75, -.3, -.6))
    mark("c%d" % i, c)
print("CHAIN LENGTHS", {k: np.round(v, 2).tolist() for k, v in tot.items()}); assert all(np.ptp(v) < 1e-6 for v in tot.values())
for k in range(26):                        # the rest of the network, out of focus
    q = np.random.default_rng(100 + k); W = wander(40, .8, .28, un((q.normal(), .1 * q.normal(), q.normal())), .86, k); W -= W.mean(0); tube("far_net", spline(W + V3(q.uniform(-26, 26), q.uniform(12, 26), q.uniform(-14, 14)), 5), .24, 10)
mat("chain_a", (.06, .30, 1.0), .28, 1, .12); mat("chain_b", (.55, .68, .85), .3, 1, .05); mat("chain_c", (.05, .75, .42), .28, 1, .1); mat("far_net", (.03, .11, .36), .6, .2); mat("atom_C", (.07, .08, .10), .3, 1); mat("atom_O", (.85, .05, .04), .3, 1, .08); mat("atom_H", (.85, .9, 1.0), .3, 1, .06)
mat("stick", (.5, .55, .62), .35, .8); mat("swap", (1.0, .50, .06), .3, .8, .55); mat("glow", (1.0, .50, .06), .3, .8, 1.2)
cam["fstop"] = .5; STUDIO(.6)
