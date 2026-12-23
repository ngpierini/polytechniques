# Electrospinning: charged solution at a blunt needle, Taylor cone, short straight jet, bending coils of growing radius, random mat on a grounded plate.
# The lens ring shows the needle tip enlarged, with Taylor's half angle of 49.3 deg drawn true. Not to scale: jet and fibers are far too thick, the plate far too close.
FL = -9.2; ln = lambda p, q, n=12: np.linspace(V3(*p), V3(*q), n); NX = -9.0      # floor, needle tip
def flat(m, v, f):                         # own corners for every face: crisp edges
    v = np.asarray(v, float); f = np.asarray(f, int); c = v.mean(0); n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); o = np.einsum("ij,ij->i", n, v[f[:, 0]] - c) < 0; f[o] = f[o][:, ::-1]; add(m, v[f].reshape(-1, 3), np.arange(f.size).reshape(-1, 3))
def box(m, lo, hi, M=np.eye(3), at=(0, 0, 0)): v = np.array([[(lo, hi)[i][0], (lo, hi)[j][1], (lo, hi)[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)], float) @ np.asarray(M).T + V3(*at); flat(m, v, [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])

# --- syringe, its pump and the needle
Rb = 1.75; xa, xb = -25.5, -14.8
lathe("glass", [(Rb, xa), (Rb, xb), (Rb - .25, xb + .35), (.55, xb + .6), (.55, xb + 1.5), (.36, xb + 1.5), (.36, xb + .45), (Rb - .4, xb + .15), (Rb - .2, xb - .1), (Rb - .2, xa)], axis="x"); lathe("glass", [(Rb - .2, xa - .2), (2.5, xa - .2), (2.5, xa + .1), (Rb - .2, xa + .1)], axis="x")
lathe("solution", [(1e-3, -21.7), (Rb - .22, -21.7), (Rb - .22, xb - .12), (Rb - .42, xb + .12), (.34, xb + .42), (.34, xb + 1.4), (1e-3, xb + 1.4)], axis="x")
lathe("rubber", [(1e-3, -22.9), (Rb - .24, -22.9), (Rb - .21, -22.7), (Rb - .30, -22.5), (Rb - .30, -22.2), (Rb - .21, -22.0), (Rb - .24, -21.72), (1e-3, -21.72)], axis="x"); tube("white", ln((-28.6, 0, 0), (-22.9, 0, 0)), .55, 32); lathe("white", [(1e-3, -28.9), (1.5, -28.9), (1.5, -28.6), (1e-3, -28.6)], axis="x")
lathe("hub", [(.2, xb + .75), (.78, xb + .75), (.78, xb + 1.6), (.62, xb + 1.8), (.5, xb + 2.6), (.30, xb + 2.8), (.2, xb + 2.8)], axis="x"); lathe("steel", [(.17, xb + 2), (.30, xb + 2), (.30, NX), (.17, NX)], axis="x", n=48)
box("pump", (-31.5, -2.4, FL), (-14.4, 3.2, -3.2)); box("pump", (-24.6, -2.2, -3.2), (-23.2, 2.4, -1.35)); box("pump", (-17.6, -2.2, -3.2), (-16.2, 2.4, -1.35)); box("pump", (-30.3, -2.0, -3.2), (-28.92, 2.2, 2.0)); [tube("steel", ln((-29, y, -2.4), (-15, y, -2.4)), .17, 16) for y in (-1.5, 1.5)]
for k in range(3): lathe("knob", [(1e-3, -2.4), (.42, -2.4), (.42, -2.75), (.34, -2.85), (1e-3, -2.85)], (-27.5 + 1.6 * k, 0, -5.6), "y", 32)
box("screen", (-22.4, -2.46, -6.8), (-16.4, -2.40, -4.5))
# high-voltage lead: a clip on the needle, red cable away above the syringe (behind it, the glass would bend it into a red blot)
for s_ in (-1, 1): flat("clip", np.array([(x, y, z) for z, w in ((.12, .10), (2.5, .42)) for x in (-11.0 + s_ * w, -11.0 + s_ * (w + .16)) for y in (-.33, .33)]), [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])
tube("boot", ln((-11, 0, 1.7), (-11, 0, 3.5)), np.linspace(.62, .42, 12), 28); tube("lead", spline([(-11, 0, 3.3), (-11.1, .2, 4.9), (-12.6, .8, 6.9), (-16.5, 2, 7.6), (-22, 3, 6.9), (-29, 4, 7.4), (-44, 6, 10)], 16), .27, 24)

# --- collector, turned a little so its face can be seen
CX = 21.0; g = math.radians(24); M = np.array([[math.cos(g), math.sin(g), 0], [-math.sin(g), math.cos(g), 0], [0, 0, 1.0]]).T      # local x points away from the needle
C = V3(CX, 1.0, 0); W = 8.6; box("plate", (0, -W, -W + .6), (.45, W, W), M, C); box("pump", (.45, -1.2, FL), (1.6, 1.2, 4), M, C); box("pump", (-1.6, -5, FL), (4.2, 5, FL + .5), M, C)
e1, e2, nn = M @ V3(0, 1, 0), V3(0, 0, 1), M @ V3(-1, 0, 0)
tube("boot2", ln(M @ V3(.1, -W + 1.1, -W + 1.5) + C, M @ V3(-1.5, -W + 1.0, -W + 1.4) + C), .42, 24); tube("ground", spline([M @ V3(-.3, -W + 1.1, -W + 1.5) + C, M @ V3(-1.6, -W + .9, -W + 1.3) + C, M @ V3(-2.4, -W + .2, FL + .5) + C, V3(12.5, -10.5, FL + .28), V3(9, -16, FL + .28), V3(8, -30, FL + .28), V3(8, -60, FL + .28)], 14), .24, 22)
for i in range(520):                       # the mat: long fibers lying every way, thickest in the middle
    n_ = 62; th = rng.uniform(0, 2 * np.pi); k = np.cumsum(rng.normal(size=n_)) * .035; k -= k.mean(); a = th + np.cumsum(k) * .22 + rng.normal() * .012 * np.arange(n_); d = np.stack([np.cos(a), np.sin(a)], -1) * .27; p = np.cumsum(d, 0); p += rng.normal(size=2) * 2.1 - p[n_ // 2]; r_ = np.linalg.norm(p, axis=1); p = p[(r_ < 6.6 + rng.normal() * .5) & (np.abs(p).max(1) < 7.9)]
    if len(p) < 8: continue
    h = .06 + .5 * (i / 520) * np.exp(-(np.linalg.norm(p, axis=1) / 5) ** 2) + .02 * np.sin(np.arange(len(p)) * .7 + i); tube(("fiber", "fiber2", "fiber3")[i % 3], C + p[:, :1] * e1 + p[:, 1:] * e2 + h[:, None] * nn, .055, 6, False)

# --- the jet
xs_ = -1.6; t = np.linspace(0, 1, 1500); turns = 10.5; amp = 6.1 * t ** 1.15; ph = 2 * np.pi * turns * t ** .92; sm = .30 * np.clip(t * 3 - 1.6, 0, 1); x = xs_ + (CX - 1.0 - xs_) * t ** .95      # small second-order coils ride on the big ones near the end
P = np.stack([x + sm * np.cos(ph * 9), (amp + sm * np.sin(ph * 9)) * np.cos(ph), (amp + sm * np.sin(ph * 9)) * np.sin(ph) - .3 * t], -1)
end = C + nn * .5; pl = (P - end) @ nn; j = np.argmax(pl < .1) or len(P); P = P[:j]      # it stops where it meets the mat
cn = .30 / math.tan(math.radians(49.3)); s = np.linspace(0, 1, 60); st = np.stack([NX + .15 + (xs_ - NX - .15) * s, 0 * s, 0 * s], -1)
J = np.vstack([st[:-1], P]); rj = np.concatenate([np.linspace(.115, .095, 59), np.linspace(.095, .062, len(P))]); tube("jet", J, rj, 14)
lathe("jet", [(1e-3, NX - .02), (.30, NX - .02), (.11, NX + cn * .8), (1e-3, NX + cn)], axis="x", n=40)

# --- the lens: needle tip 4.6 times larger
Lc = V3(-4.2, -1.5, 8.6); Rl = 4.6; f_ = V3(-.30, -.94, .15) / np.linalg.norm((-.30, -.94, .15))      # faces the camera
ex = np.cross(V3(0, 0, 1), f_) ; ex /= np.linalg.norm(ex); ez = np.cross(f_, ex); a = np.linspace(0, 2 * np.pi, 161); ring = lambda r, d: Lc + d * f_ + r * (np.cos(a)[:, None] * ex + np.sin(a)[:, None] * ez)
tube("ring", ring(Rl, 0), .20, 20, False); lathe("disc", [(1e-3, -.9), (Rl - .05, -.9), (Rl - .05, -.8), (1e-3, -.8)], Lc, tuple(f_), 128)
rn = .30 * 4.6; tipx = -1.2
lathe("steel", [(rn * .56, -math.sqrt(Rl ** 2 - rn ** 2) + .1), (rn, -math.sqrt(Rl ** 2 - rn ** 2) + .1), (rn, tipx), (rn * .56, tipx)], Lc + f_ * 1.1, tuple(ex), 96)
h = rn / math.tan(math.radians(49.3)); rj2 = .16; u = np.linspace(0, 1, 60); cone = lambda z: np.sqrt((np.maximum(rn * (1 - z / h), 0)) ** 2 + (rj2 * np.clip(z / h, 0, 1)) ** 2)      # straight flank, running over into the jet
z = np.linspace(0, math.sqrt(Rl ** 2) + 1.05, 120); lathe("drop", [(1e-3, tipx - .02)] + [(r_, tipx + z_) for r_, z_ in zip(cone(z), z)] + [(1e-3, tipx + z[-1])], Lc + f_ * 1.1, tuple(ex), 96)
print("CONE half angle", math.degrees(math.atan(rn / h)))

box("floor", (-150, -70, FL - 1), (150, 130, FL))
mat("glass", (1, 1, 1), .02, glass=1); mat("solution", (.06, .32, 1.0), .2, .9, .08); mat("rubber", (.02, .02, .025), .5, .3); mat("white", (.55, .60, .66), .4, .5); mat("hub", (.05, .30, .85), .35, .7); mat("steel", (.66, .68, .71), .30, .2, metal=.6)
mat("pump", (.07, .10, .15), .42, .5); mat("knob", (.45, .48, .52), .35, .4, metal=.5); mat("screen", (.05, .45, .60), .3, 1, .35); mat("clip", (.55, .38, .14), .35, 0, metal=1); mat("boot", (.80, .03, .03), .35, .6); mat("lead", (.80, .03, .03), .35, .6); mat("boot2", (.03, .42, .16), .4, .5); mat("ground", (.03, .42, .16), .4, .5)
mat("plate", (.16, .20, .26), .34, .3, metal=.6); mat("fiber", (.70, .84, 1.0), .4, .4, .05); mat("fiber2", (.45, .68, 1.0), .4, .4, .05); mat("fiber3", (.86, .92, 1.0), .4, .4, .05); mat("jet", (.12, .48, 1.0), .25, 1, .55); mat("drop", (.05, .33, 1.0), .16, 1, .18); mat("ring", (.80, .60, .28), .28, .4, metal=.8); mat("disc", (.010, .03, .055), .5, .2); mat("floor", (.012, .022, .04), .36, .5)
cam = dict(at=(-21, -76, 14), to=(-.4, 0, .9), lens=50, focus=79, fstop=2.2); STUDIO(.6)
for n_, p in (("syringe", (-20, 0, 2)), ("clip", (-11, 0, 3)), ("cone", (NX, 0, 0)), ("straight", (-5, 0, 0)), ("coil", (9, 0, -4)), ("plate_top", C + V3(0, 0, W)), ("plate", C), ("lens", Lc), ("lens_top", Lc + ez * Rl), ("lens_cone", Lc + ex * (tipx + h / 2) + f_ * 1.1), ("lens_low", Lc - ez * Rl), ("ground", (12.5, -10.5, FL)), ("mat", C + nn * .5 - e2 * 6)): mark(n_, p)
