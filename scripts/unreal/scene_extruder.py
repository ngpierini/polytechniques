# Single-screw extruder, the front half of the barrel, hopper and die cut away; screw and polymer left whole.
# Usual general-purpose screw: one right-handed flight, pitch = diameter (helix angle 17.7 deg), flight 0.1 D wide, feed channel 0.2 D deep, about 3:1 to the metering channel.
# Not to scale: 8 turns instead of 24 or more, pellets and the gap at the flight tip too large; no breaker plate.
R, Pt, w_ = 2.5, 5.0, .5; X0, X1, X2, X3 = -19.5, -4.5, 10.5, 20.5; RB = 2.53; HX = -16.2; FL = -8.6      # feed X0..X1, compression ..X2, metering ..X3; bore, hopper axis, floor
root = lambda x: R - np.interp(x, [X1, X2], [1.0, .34])
def crease(m, v, f, deg=35):               # split vertices at sharp edges, so machined faces shade flat
    v, f = np.asarray(v, float), np.asarray(f, int); fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); l = np.linalg.norm(fn, axis=1); ok = l > 1e-10; f, fn = f[ok], fn[ok] / l[ok, None]
    c = math.cos(math.radians(deg)); seen, V, F = {}, [], f.copy()
    for i, t in enumerate(f):
        for j, a in enumerate(t):
            for n0, k in seen.setdefault(a, []):
                if n0 @ fn[i] > c: break
            else: k = len(V); V.append(v[a]); seen[a].append((fn[i], k))
            F[i, j] = k
    add(m, V, F)
def seg(m, h, ri, ro, axis="x", at=(0, 0, 0), a0=0., a1=np.pi, n=64):      # part of a turned body: a = 0 is up (axis x) or right (axis z), a = pi/2 is away from the camera
    h = np.asarray(h, float); k = len(h); r = np.concatenate([np.broadcast_to(ri, k), np.broadcast_to(ro, k)[::-1]]).astype(float); H = np.concatenate([h, h[::-1]]); a = np.linspace(a0, a1, n)[:, None]
    c, s = r * np.cos(a), r * np.sin(a); Hh = np.broadcast_to(H, c.shape); v = np.stack([Hh, s, c] if axis == "x" else [c, s, Hh], -1).reshape(-1, 3) + V3(*at); f = [grid(None, n, 2 * k)]
    for b, sgn in ((0, -1), ((n - 1) * 2 * k, 1)):
        q = [t for i in range(k - 1) for t in ((b + i, b + i + 1, b + 2 * k - 2 - i), (b + i, b + 2 * k - 2 - i, b + 2 * k - 1 - i))]; f.append(np.array(q)[:, ::sgn])
    f = np.vstack(f); e = {(p, q) for t in f for p, q in zip(t, t[[1, 2, 0]])}; assert all((q, p) in e for p, q in e), 'seg not closed'; crease(m, v, f)
def box(m, lo, hi): lo, hi = V3(*lo), V3(*hi); v = np.array([[(lo, hi)[i][0], (lo, hi)[j][1], (lo, hi)[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)]); crease(m, v, [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])

# --- screw
xs = np.concatenate([[-23.5, X0 - .8], np.linspace(X0, X3, 160), [X3 + .02, X3 + 2.4]]); rs = np.concatenate([[1.5, 1.5], root(np.linspace(X0, X3, 160)), [2.0, .12]])
lathe("root", [(1e-3, -23.5)] + list(zip(rs, xs)) + [(1e-3, X3 + 2.45)], axis="x", n=128)
helix = lambda x: 2 * np.pi * (x - X0) / Pt - 1.2      # angle of the flight at x; y = r cos, z = r sin: right-handed
t = np.linspace(X0, X3, 760); a = helix(t); u = np.clip(np.minimum((t - X0) / 1.2, (X3 - t) / .9), 0, 1) ** .5; ro = root(t) - .1; tip = ro + (R - ro) * u      # the flight runs out into the root at both ends
q = np.stack([np.stack([t + dx, r_ * np.cos(a), r_ * np.sin(a)], -1) for dx, r_ in ((-w_ / 2, ro), (-w_ / 2, tip), (w_ / 2, tip), (w_ / 2, ro))], 1).reshape(-1, 3)
crease("screw", q, np.vstack([grid(None, len(t), 4), [(0, 1, 2), (0, 2, 3)], [(len(q) - 4, len(q) - 2, len(q) - 3), (len(q) - 4, len(q) - 1, len(q) - 2)]]))

# --- melt: a film on the barrel first, then a pool on the pushing side of each flight (the side that faces the die) that widens until the solid bed is gone
XM, XE = X1 - 3.0, X2 - 1.5; bed = lambda x: np.interp(x, [X1 - .5, XE], [1., 0.])        # fraction of the channel width still solid
nu = 26; U = np.linspace(w_ / 2 - .03, Pt - w_ / 2 + .03, nu); T = np.arange(XM - Pt, X3 - w_ / 2, .07); vm = []
for t0 in T:
    x = np.clip(t0 + U, XM, X3 - .02); a_ = helix(t0); B = bed(t0 + Pt / 2); s = 1 / (1 + np.exp(-((U / Pt) - (1 - B)) / .03)); s = 1. if B > .985 else 0. * s if B < .015 else s
    ri = np.maximum((root(x) - .04) * (1 - s) + (R - .10) * s, root(x) - .04)
    for xx, r_ in ((x, np.full(nu, R)), (x[::-1], ri[::-1])): vm.append(np.stack([xx, r_ * np.cos(a_), r_ * np.sin(a_)], -1))
vm = np.vstack(vm); cap = np.array([t for i in range(nu - 1) for t in ((i, i + 1, 2 * nu - 2 - i), (i, 2 * nu - 2 - i, 2 * nu - 1 - i))]); crease("melt", vm, np.vstack([grid(None, len(T), 2 * nu), cap, cap[:, ::-1] + len(vm) - 2 * nu]), 50)
XD, XO, rd = 25.0, 28.6, .62             # die: cone, then a straight land
lathe("melt_die", [(1e-3, X3 + .0), (2.5, X3 + .0), (2.5, 22.4)] + [(rd + (2.5 - rd) * (1 + math.cos(math.pi * k)) / 2, 22.4 + (XD - 22.4) * k) for k in np.linspace(.05, 1, 20)] + [(rd, XO), (1e-3, XO)], axis="x", n=96)
s = np.linspace(0, 1, 90); tube("strand", np.stack([XO - .05 + 15 * s, 0 * s, -2.6 * s ** 2], -1), rd + .17 * (1 - np.exp(-s * 15 / .7)), 40)      # the strand swells as it leaves the die

# --- pellets, settled by pushing overlapping neighbours apart inside their container
def settle(P, keep, r, it=260, g=(0, 0, 0)):
    for k in range(it):
        d = P[:, None] - P[None]; l = np.linalg.norm(d, axis=2) + 1e-9; np.fill_diagonal(l, 9); o = np.maximum(0, 2 * r - l) * (l < 8); P = keep(P + .32 * (d / l[..., None] * o[..., None]).sum(1) + V3(*g) * (1 - k / it))
    return P
pr = .30; pp = np.array([(1e-3, -.29), (.17, -.29), (.245, -.25), (.275, -.17), (.275, .17), (.245, .25), (.17, .29), (1e-3, .29)])
def pellet(m, p, k=1.): lathe(m, pp * k, p, tuple(rng.normal(size=3)), 14)
ZL = 12.2; rh = lambda z: np.interp(z, [5.4, 11.0, 15.0], [1.5, 5.2, 5.2])
def in_hopper(P): z = np.clip(P[:, 2], 2.75, ZL); q = P[:, :2] - V3(HX, 0); q[:, 1] = np.maximum(q[:, 1], .12); l = np.linalg.norm(q, axis=1); k = np.minimum(1, (rh(z) - pr * 1.1) / (l + 1e-9)); return np.column_stack([q * k[:, None] + V3(HX, 0), z])
def in_channel(P):
    x = np.clip(P[:, 0], X0 + 1.2, XE + .5); r_ = np.hypot(P[:, 1], P[:, 2]); a_ = np.arctan2(P[:, 2], P[:, 1]); xf = X0 + (a_ + 1.2) / (2 * np.pi) * Pt; u_ = (x - xf) % Pt; base = x - u_; lo = w_ / 2 + .26 + (1 - bed(base + Pt / 2)) * Pt; u_ = np.clip(u_, np.minimum(lo, Pt - .55), Pt - w_ / 2 - .26)
    r_ = np.clip(r_, np.minimum(root(x) + .27, R - .32), R - .30); a_ = np.where(r_ * np.cos(a_) > .7, np.sign(np.sin(a_)) * np.arccos(np.clip(.7 / r_, -1, 1)), a_); return np.column_stack([base + u_, r_ * np.cos(a_), r_ * np.sin(a_)])
q = rng.uniform([HX - 5, 0, 2.8], [HX + 5, 5, ZL], (4000, 3)); q = q[np.hypot(q[:, 0] - HX, q[:, 1]) < rh(q[:, 2]) - .2]; q = q[:int(len(q) * .55)]; q = q[:900]
Ph = settle(q, in_hopper, pr, g=(0, 0, -.02)); [pellet("pellet", p) for p in Ph]
n_ = 2600; x = rng.uniform(X0 + 1.2, XE, n_); a_ = rng.uniform(np.pi * .42, np.pi * 1.58, n_); r_ = rng.uniform(1.8, 2.2, n_); xf = X0 + (a_ + 1.2) / (2 * np.pi) * Pt; v_ = ((x - xf) % Pt - w_ / 2) / (Pt - w_); base = x - (x - xf) % Pt
ok = (v_ > 1 - bed(base + Pt / 2)) & (v_ < 1); x, a_, r_ = x[ok], a_[ok], r_[ok]; k = rng.random(len(x)) < .42 * (R - root(x)); Pc = settle(np.column_stack([x, r_ * np.cos(a_), r_ * np.sin(a_)])[k], in_channel, .285)
for p in Pc: pellet("pellet", p, np.interp(p[0], [X1, XE], [1, .86]))
print("PELLETS", len(Ph), len(Pc))

# --- barrel, feed throat, heater bands, die, hopper, stand
seg("barrel", [-20.8, HX - 1.5], RB, 3.9); seg("barrel", [HX + 1.5, 22.0], RB, 3.9); seg("barrel", [HX - 1.5, HX + 1.5], RB, 3.9, a0=.62)
seg("barrel", [-20.8, -20.0], 1.55, RB); seg("dark", [-21.6, -20.8], 1.55, 4.7)      # the back end is closed round the shank
for c in (-9.2, -2.6, 4.0, 10.6, 17.2):
    seg("heater", [c - 2.7, c - 2.62, c + 2.62, c + 2.7], 3.92, [4.4, 4.48, 4.48, 4.4])
    for d in (-1.0, 1.0): lathe("ceramic", [(1e-3, 4.3), (.34, 4.3), (.34, 4.95), (.28, 5.02), (1e-3, 5.02)], (c + d, 1.5, -.1), n=32); lathe("brass", [(1e-3, 4.8), (.13, 4.8), (.13, 5.5), (1e-3, 5.5)], (c + d, 1.5, -.1), n=20)
hd = np.linspace(22.4, XD, 24); seg("die", np.concatenate([[22.0], hd]), np.concatenate([[RB], rd + .02 + (2.51 - rd) * (1 + np.cos(np.pi * (hd - 22.4) / (XD - 22.4))) / 2]), 3.9); seg("die", [XD, XO - .5, XO], rd + .02, [2.7, 2.7, 2.3]); seg("dark", [21.2, 22.0], 3.92, 5.0); seg("dark", [22.02, 22.8], 3.92, 5.0); seg("heater", [23.1, 24.9], 3.92, 4.4)
zz = [2.62, 5.4, 11.0, 14.6]; seg("hopper", zz, [1.5, 1.5, 5.2, 5.2], [1.75, 1.75, 5.45, 5.45], "z", (HX, 0, 0)); seg("hopper", [14.55, 14.85], 5.2, 5.75, "z", (HX, 0, 0)); seg("dark", [3.85, 4.6], 1.75, 2.9, "z", (HX, 0, 0))
box("dark", (-31, .0, FL), (-22.6, 6.5, 5.2)); lathe("dark", [(1.5, -22.7), (2.3, -22.7), (2.3, -22.1), (1.52, -22.1)], axis="x")      # drive housing
for x in (-12.4, 19.6): box("dark", (x - .55, .9, FL), (x + .55, 3.0, -3.7)); box("dark", (x - 1.6, .1, FL), (x + 1.6, 4.4, FL + .5))
box("floor", (-130, -60, FL - 1), (130, 130, FL))
mat("root", (.74, .75, .77), .38, .3, metal=.25); mat("screw", (.62, .64, .67), .24, .2, metal=.85); mat("barrel", (.30, .33, .37), .42, .3, metal=.5); mat("die", (.52, .53, .55), .36, .3, metal=.6); mat("dark", (.035, .05, .075), .4, .5); mat("heater", (.50, .20, .085), .36, .4, metal=.7); mat("ceramic", (.75, .73, .68), .4, .6); mat("brass", (.55, .38, .14), .35, 0, metal=1); mat("hopper", (.45, .48, .52), .34, .3, metal=.6)
mat("pellet", (.95, .38, .035), .34, .7); mat("melt", (1, 1, 1), .02, glass=1, ior=1.12, dye=(.88, 1e-4, 1e-12)); mat("melt_die", (1, 1, 1), .02, glass=1, ior=1.12, dye=(.98, .12, .001)); mat("strand", (.95, .36, .03), .16, 1, .04); mat("floor", (.012, .022, .04), .28, .5)
# melt and melt_die: a thin channel and a thick die need two dye strengths for one look
cam = dict(at=(10, -88, 19), to=(3.2, 0, 1.6), lens=50, focus=87, fstop=2.0, aspect=.5); STUDIO(.6); light((2, -40, 34), (2, 0, 0), 420, (1, .95, .88), 160)
for n_, p in (("hopper", (HX + 5.4, 0, 12)), ("feed", ((X0 + X1) / 2, 0, -5.5)), ("comp", ((X1 + X2) / 2, 0, -5.5)), ("meter", ((X2 + X3) / 2, 0, -5.5)), ("x0", (X0, 0, -4.6)), ("x1", (X1, 0, -4.6)), ("x2", (X2, 0, -4.6)), ("x3", (X3, 0, -4.6)), ("heater", (4, 0, 5.6)), ("die", (25, 0, 4.6)), ("strand", (33, 0, 0)), ("bed", (0, -2.5, 0)), ("screw", (-21, 0, 0))): mark(n_, p)
