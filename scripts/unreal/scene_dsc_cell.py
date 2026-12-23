# Heat-flux DSC cell sliced in half through both pans. Layout after the DSC 910/2920 cell descriptions (silver block bridged by a constantan disc with two raised platforms, chromel wafers and wires beneath,
# preheated purge gas entering between the platforms, vent in the lid). Proportions are for the eye, not to scale.
from mathutils.geometry import tessellate_polygon
def half(m, prof, at=(0, 0, 0), cut=None, bev=.07, n=120):      # profile turned through the back half only; faces keep their own vertices so flats stay flat, and corners get a small bevel to catch light
    q = np.array(prof, float); p = []; k = len(q)
    for i in range(k):
        for o in (q[i - 1], q[(i + 1) % k]): d = o - q[i]; l = np.linalg.norm(d); p.append(q[i] + d / l * (min(bev, l * .3) if q[i][0] > .01 else 0))      # no bevel on the axis
    p = np.array(p); p[:, 0] = np.maximum(p[:, 0], 1e-3); k = len(p); a = np.linspace(0, np.pi, n); ring = lambda r, z: np.stack([r * np.cos(a), r * np.sin(a), z + 0 * a], -1); v, f = [], []
    for i in range(k): f.append(grid(None, 2, n, False) + 2 * n * i); v += [ring(*p[i]), ring(*p[(i + 1) % k])]
    ar = (p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]).sum(); V, F = np.vstack(v), np.vstack(f)
    if ar < 0: F = F[:, ::-1]              # counter-clockwise in (r, z) -> outward
    P_ = parts.setdefault(m, [[], [], 0]); P_[0].append(V + V3(*at)); P_[1].append(F + P_[2]); P_[2] += len(V)
    t = np.array([tuple(w) for w in tessellate_polygon([[(x, z, 0) for x, z in p]])]);
    for sx in (1, -1):                     # the sliced faces, turned to the camera
        W = np.stack([p[:, 0] * sx, 0 * p[:, 0] - .002, p[:, 1]], -1); nrm = np.cross(W[t[:, 1]] - W[t[:, 0]], W[t[:, 2]] - W[t[:, 0]])[:, 1]; T = np.where((nrm < 0)[:, None], t, t[:, ::-1]); P_ = parts.setdefault(cut or m, [[], [], 0]); P_[0].append(W + V3(*at)); P_[1].append(T + P_[2]); P_[2] += len(W)
bz = lambda *p, n=60: spline(p, max(2, n // len(p)))
X0, RP, HP = 4.35, 2.55, 1.15             # platform centre, radius, height
half("silver", [(1.5, -6.4), (12, -6.4), (12, 5.9), (10.4, 5.9), (10.4, 4.9), (9, 4.9), (9, .02), (9.7, .02), (9.7, -.34), (8.2, -.34), (8.2, -4.4), (1.5, -4.4)], cut="silver_cut")
half("silver", [(.75, 5.0), (10.3, 5.0), (10.3, 6.3), (3.0, 6.3), (2.7, 6.75), (.75, 6.75)], cut="silver_cut")      # lid with the vent in the middle
half("ceramic", [(12.05, -5.6), (13.3, -5.6), (13.3, 5.2), (12.05, 5.2)])
for z in np.linspace(-4.9, 4.5, 9): t = np.linspace(-.004, np.pi + .004, 90); tube("heater", np.stack([12.67 * np.cos(t), 12.67 * np.sin(t) - .05, z + 0 * t], -1), .30, 18)
# the disc: one thin sheet pressed up into two platforms
nr, na = 150, 220; r_, a_ = np.meshgrid(np.linspace(1e-3, 9.68, nr), np.linspace(0, np.pi, na), indexing="ij"); x_, y_ = r_ * np.cos(a_), r_ * np.sin(a_)
def lift(x, y): d = np.minimum(np.hypot(x - X0, y), np.hypot(x + X0, y)); u = np.clip((RP + .55 - d) / .5, 0, 1); return HP * u * u * (3 - 2 * u)
xs = np.linspace(-9.68, 9.68, 500)
top = np.stack([x_, y_, lift(x_, y_)], -1).reshape(-1, 3); g_ = grid(None, nr, na, False); th_ = .30
for z, fl in ((0, 0), (-th_, 1)): P_ = parts.setdefault("disc", [[], [], 0]); P_[0].append(top + V3(0, 0, z)); P_[1].append((g_ if fl else g_[:, ::-1]) + P_[2]); P_[2] += len(top)
e_ = np.stack([np.stack([xs, 0 * xs - .02, lift(xs, 0 * xs)], -1), np.stack([xs, 0 * xs - .02, lift(xs, 0 * xs) - th_], -1)]).reshape(-1, 3); P_ = parts.setdefault("disc_cut", [[], [], 0]); f_ = grid(None, 2, 500, False); P_[0].append(e_); P_[1].append(f_[:, ::-1] + P_[2]); P_[2] += len(e_)
for s in (-1, 1):
    at = (s * X0, 0, HP + .02); w, h = .15, 1.75
    half("pan", [(1e-3, 0), (2.35, 0), (2.35, h), (2.35 - w, h), (2.35 - w, w), (1e-3, w)], at, "pan_cut", .04)
    half("pan", [(1e-3, h - .42), (2.0, h - .42), (2.0, h + .0), (2.62, h + .0), (2.62, h + .16), (1.86, h + .16), (1.86, h - .27), (1e-3, h - .27)], at, "pan_cut", .04)      # crimped lid
    if s < 0: half("polymer", [(1e-3, w + .01), (2.12, w + .01), (2.12, .92), (1e-3, .92)], at, None, .12)
    zu = HP - th_; half("wafer", [(1e-3, zu - .22), (1.9, zu - .22), (1.9, zu - .01), (1e-3, zu - .01)], (s * X0, 0, 0), None, .04)
    for m, dx, x1 in (("chromel", -.55 * s, .32), ("alumel", .55 * s, .95)):
        a = V3(s * X0 + dx, .35, zu - .2); sphere(m, a - V3(0, 0, .08), .24, 18); tube(m, bz(a, a - V3(0, 0, 1.5), V3(s * (2.4 + x1), .5, -3.0), V3(s * x1, .6, -4.6), V3(s * x1, .6, -6.4), V3(s * x1, .6, -9.0)), .13, 14)
# purge gas: up through the hot block, out of a port in the back wall midway between the platforms, and away through the vent
tube("steel", [(10.6, .15, -9.0), (10.6, .15, -7.7), (10.6, .15, -6.3)], .52, 32); tube("gas", bz((10.6, -.02, -6.4), (10.6, -.02, -4), (10.6, -.02, -1.0), (10.6, .1, .8), (10.45, 1.2, 1.5)), .24, 18)
tube("port", np.linspace(V3(0, 8.9, 2.0), V3(0, 9.2, 2.0), 3), .62, 32)
def arrow(P, r=.13): P = spline(P, 14); tube("gas", P[:-4], r, 14); d = P[-1] - P[-6]; d /= np.linalg.norm(d); lathe("gas", [(1e-3, 0), (.40, 0), (1e-3, .95)], P[-5], tuple(d), 28)
arrow([(0, 8.6, 2.0), (0, 6.2, 2.0), (0, 3.4, 2.4), (0, 1.6, 3.9), (0, 1.0, 5.2), (0, .55, 7.0), (0, .5, 8.3)])
for s in (-1, 1): arrow([(s * .35, 8.6, 2.0), (s * 1.8, 6.4, 2.4), (s * 4.6, 4.2, 3.7), (s * 6.6, 1.6, 4.0)], .11)
mat("silver", (.62, .66, .72), .30, .3, 0, .75); mat("silver_cut", (.20, .27, .37), .42, .4); mat("ceramic", (.50, .43, .35), .6, .1); mat("heater", (1.0, .30, .04), .35, .5, .55)
mat("disc", (.72, .50, .28), .32, .5, .02, .5); mat("disc_cut", (.90, .56, .26), .4, .4, .15); mat("pan", (.80, .83, .87), .28, .5, 0, .5); mat("pan_cut", (.88, .92, .97), .35, .5, .12); mat("polymer", (.04, .24, .95), .22, 1, .08)
mat("wafer", (1.0, .55, .10), .3, .6, .08); mat("chromel", (1.0, .50, .06), .3, .8, .15); mat("alumel", (.05, .75, .42), .3, .8, .12); mat("steel", (.55, .60, .66), .3, .4, 0, .6); mat("gas", (.45, .80, 1.0), .4, .5, .55); mat("port", (.01, .015, .02), .8, 0)
frame(50, 0); cam.update(at=(7, -47, 15), to=(0, 0, -.2), lens=48.5, focus=49, fstop=3.2); STUDIO(.62); light((0, -22, 6), (0, 4, 1), 150, (1, .97, .92), 60)
for q, p in (("sample", (-X0, 0, HP + .6)), ("sample_lid", (-X0, 0, HP + 1.9)), ("ref", (X0, 0, HP + .8)), ("disc", (8.6, 0, 0)), ("disc_mid", (0, 0, -.1)), ("platform", (-X0, 0, .9)), ("lid", (-6.5, 0, 5.6)), ("vent", (0, .5, 9)), ("block", (-10.5, 0, -2)), ("floor", (-5, 0, -5.4)), ("heater", (-12.7, 0, 1.0)), ("heater_R", (12.9, 0, 2)), ("wire", (-1.5, .6, -4)), ("wire_out", (-.95, .6, -9)), ("gas_in", (10.6, 0, -9)), ("gas_wall", (10.6, 0, -1)), ("port", (0, 9, 2))): mark(q, p)
for m_, ax_, sg in (("disc", 2, 1), ("silver_cut", 1, -1), ("disc_cut", 1, -1), ("silver", 2, 1), ("polymer", 2, 1)):      # self-check: the highest (or the cut) face must look up (or at the camera), or it renders black
    v_, f_ = np.vstack(parts[m_][0]), np.vstack(parts[m_][1]); c_ = v_[f_].mean(1); n_ = np.cross(v_[f_[:, 1]] - v_[f_[:, 0]], v_[f_[:, 2]] - v_[f_[:, 0]]); k_ = np.abs(n_[:, ax_]) > .5 * np.linalg.norm(n_, axis=1); hi = k_ & (c_[:, ax_] * sg > (c_[k_, ax_] * sg).max() - .02); assert (n_[hi, ax_] * sg).sum() > 0, m_
