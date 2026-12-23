# Three DMA clamps, one polymer: single cantilever (both ends gripped, one moves: an S-curve, no slope at either grip), three-point bend (free ends on rollers, load in the middle),
# film tension (gripped above and below, pulled along its length). Bending shapes are the elastic beam solutions; deflections are hugely exaggerated, a real test stays below about 0.1 to 1 % strain.
import bpy
def prim(k, a, b, r=0, bev=0, n=96):       # ("box", low corner, high corner) or ("cyl", end, end, radius)
    a, b = V3(*a), V3(*b); (bpy.ops.mesh.primitive_cube_add(size=1) if k == "box" else bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=np.linalg.norm(b - a), vertices=n)); o = bpy.context.object; o.location = (a + b) / 2
    if k == "box": o.scale = b - a
    else: from mathutils import Vector; o.rotation_mode = "QUATERNION"; o.rotation_quaternion = Vector(b - a).to_track_quat("Z", "Y")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if bev: m = o.modifiers.new("b", "BEVEL"); m.width = bev; m.segments = 3; m.limit_method = "ANGLE"; bpy.ops.object.modifier_apply(modifier="b")
    return o
def crease(m, v, f, fn, deg=35):           # split vertices at sharp edges, so machined faces shade flat; keeps the winding it is given
    seen, V, F = {}, [], f.copy()
    for i, t in enumerate(f):
        for j, a in enumerate(t):
            for n0, w in seen.setdefault(a, []):
                if n0 @ fn[i] > math.cos(math.radians(deg)): break
            else: w = len(V); V.append(v[a]); seen[a].append((fn[i], w))
            F[i, j] = w
    P = parts.setdefault(m, [[], [], 0]); P[0].append(np.array(V)); P[1].append(F + P[2]); P[2] += len(V)
def solid(m, o, cuts=(), cut=None, join=(), deg=35):      # exact booleans, hard edges kept sharp; faces lying in the slice plane y = 0 get their own material
    for op, L in (("UNION", join), ("DIFFERENCE", cuts)):
        for c in L: bpy.context.view_layer.objects.active = o; q = o.modifiers.new("c", "BOOLEAN"); q.operation = op; q.solver = "EXACT"; q.object = c; bpy.ops.object.modifier_apply(modifier="c"); bpy.data.objects.remove(c)
    me = o.data; me.calc_loop_triangles(); v = np.array([tuple(p.co) for p in me.vertices]); f = np.array([tuple(t.vertices) for t in me.loop_triangles]); assert len(f), m
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); l = np.linalg.norm(fn, axis=1); ok = l > 1e-9; f, fn = f[ok], fn[ok] / l[ok, None]; face = (fn[:, 1] < -.999) & (np.abs(v[f][:, :, 1]).max(1) < 1e-3) if cut else np.zeros(len(f), bool)
    for mt, k in ((m, ~face), (cut, face)):
        if k.any(): crease(mt, v, f[k], fn[k], deg)
    bpy.data.objects.remove(o)
def arrow(m, P, r=.16, k=14): P = spline(P, k); tube(m, P[:-3], r, 16); d = P[-1] - P[-5]; d /= np.linalg.norm(d); lathe(m, [(1e-3, 0), (.46, 0), (1e-3, 1.1)], P[-4], tuple(d), 32)
def strip(m, P, th, wd, ch=.07):           # bar with a rectangular section swept along a curve in the x-z plane; th and wd may vary along it
    P = np.asarray(P, float); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; N_ = np.stack([-T[:, 2], 0 * T[:, 0], T[:, 0]], -1); th, wd = (np.broadcast_to(q, len(P))[:, None] / 2 for q in (th, wd)); Y = V3(0, 1, 0)
    q = np.stack([P + a * N_ * (th - (ch if e else 0)) + b * Y * (wd - (0 if e else ch)) for a, b, e in ((-1, -1, 0), (-1, 1, 0), (-1, 1, 1), (1, 1, 1), (1, 1, 0), (1, -1, 0), (1, -1, 1), (-1, -1, 1))], 1).reshape(-1, 3)
    n = len(P); f = grid(None, n, 8); cap = np.array([(0, i, i + 1) for i in range(1, 7)]); f = np.vstack([f, cap[:, ::-1], cap + 8 * (n - 1)]); c = q - q.mean(0)
    if np.einsum("ij,ij->i", c[f[:, 0]], np.cross(c[f[:, 1]], c[f[:, 2]])).sum() < 0: f = f[:, ::-1]
    fn = np.cross(q[f[:, 1]] - q[f[:, 0]], q[f[:, 2]] - q[f[:, 0]]); crease(m, q, f, fn / np.linalg.norm(fn, axis=1)[:, None], 25)
def dash(P, a=.42, b=.30, r=.045):          # dashed outline of the sample at rest
    P = np.asarray(P, float); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    for t in np.arange(0, s[-1] - .1, a + b): u = np.linspace(t, min(t + a, s[-1]), 4); tube("ghost", np.stack([np.interp(u, s, P[:, k]) for k in range(3)], -1), r, 10)
box = lambda m, lo, hi, bev=.12: solid(m, prim("box", lo, hi, bev=bev))
cyl = lambda m, a, b, r, bev=.06: solid(m, prim("cyl", a, b, r, bev))
def cap_screw(m, p, d): p, d = V3(*p), V3(*d); solid(m, prim("cyl", p, p + .5 * d, .42, .06), [prim("cyl", p + .25 * d, p + d, .2, 0, 6)])
def both(m, p, h=1.5):                       # double-headed arrow: this part oscillates
    p = V3(*p); tube(m, [p - V3(0, 0, h - .8), p, p + V3(0, 0, h - .8)], .13, 16)
    for s in (-1, 1): lathe(m, [(1e-3, 0), (.42, 0), (1e-3, .95)], p + V3(0, 0, s * (h - .9)), (0, 0, s), 32)
FL, TOP = -7.2, 9.2; XA, XB, XC = -15.6, 0, 14.6
# --- single cantilever
D, a, TH, W = 2.3, 3.1, .85, 2.7
def grip(m, x, z, foot):                     # two jaws, tied together behind the bar, with one screw
    g = 1.05; box(m, (x - 1.05, -1.75, z + TH / 2), (x + 1.05, 1.75, z + TH / 2 + g)); box(m, (x - 1.05, -1.75, z - TH / 2 - g), (x + 1.05, 1.75, z - TH / 2)); box(m, (x - 1.05, 1.5, z - TH / 2 - g + .1), (x + 1.05, 2.3, z + TH / 2 + g - .1))
    if foot: box(m, (x - .75, -1.0, FL + .7), (x + .75, 1.9, z - TH / 2 - g + .1)); cap_screw("screw", (x, -.2, z + TH / 2 + g), (0, 0, 1))
    else: cyl(m, (x, .2, z + TH / 2 + g - .1), (x, .2, TOP), .55); cap_screw("screw", (x, -1.75, z + TH / 2 + g / 2), (0, -1, 0))
Z0 = .9; x = np.linspace(-a - 1.45, a + 1.45, 160); u = np.clip((x + a) / (2 * a), 0, 1); strip("bar", np.stack([XA + x, 0 * x, Z0 - D * (3 * u ** 2 - 2 * u ** 3)], -1), TH, W)
grip("fixed", XA - a - 1.05, Z0, True); grip("move", XA + a + 1.05, Z0 - D, False)
for s in (-1, 1): dash([(XA - a, -W / 2 - .05, Z0 + s * TH / 2), (XA + a + 2.1, -W / 2 - .05, Z0 + s * TH / 2)])
dash([(XA + a + 2.1, -W / 2 - .05, Z0 - TH / 2), (XA + a + 2.1, -W / 2 - .05, Z0 + TH / 2)], .3, .2)
# --- three-point bend
aB, dB, rr = 4.1, 1.25, .5; x = np.linspace(-5.3, 5.3, 200); u = (aB - np.abs(x)) / (2 * aB); w = np.where(np.abs(x) < aB, 3 * u - 4 * u ** 3, 3 * u); strip("bar", np.stack([XB + x, 0 * x, Z0 - dB * w], -1), TH, W)
sl = dB * 1.5 / aB; nx = sl / math.hypot(1, sl); nz = 1 / math.hypot(1, sl)      # rollers touch the sloping underside
for s in (-1, 1):
    X, Z = XB + s * (aB - nx * (TH / 2 + rr)), Z0 - nz * (TH / 2 + rr); cyl("fixed", (X, -1.75, Z), (X, 1.75, Z), rr); box("fixed", (X - .34, -1.6, FL + .7), (X + .34, 1.6, Z)); box("fixed", (X - .75, -1.75, FL + .7), (X + .75, 1.75, Z - 1.9))
    dash([(XB - 5.3, -W / 2 - .05, Z0 + s * TH / 2), (XB + 5.3, -W / 2 - .05, Z0 + s * TH / 2)]); dash([(XB + s * 5.3, -W / 2 - .05, Z0 - TH / 2), (XB + s * 5.3, -W / 2 - .05, Z0 + TH / 2)], .3, .2)
zn = Z0 - dB + TH / 2 + rr; cyl("move", (XB, -1.75, zn), (XB, 1.75, zn), rr); box("move", (XB - .34, -1.6, zn), (XB + .34, 1.6, zn + 1.7)); box("move", (XB - 1.0, -1.75, zn + 1.5), (XB + 1.0, 1.75, zn + 2.7)); cyl("move", (XB, .2, zn + 2.6), (XB, .2, TOP), .55)
# --- film tension
H0, H1, WF, z0 = 5.4, 6.9, 3.6, -3.3; z = np.linspace(z0 - .6, z0 + H1 + .6, 160); v = np.clip((z - z0) / H1, 0, 1); lat = 1 - .13 * np.clip(np.minimum(v, 1 - v) / .16, 0, 1) ** 2 * (3 - 2 * np.clip(np.minimum(v, 1 - v) / .16, 0, 1))      # narrows between the grips
hw = WF / 2 * lat; q = np.concatenate([np.stack([XC + s * hw, 0 * z + y, z], -1) for s, y in ((-1, -.09), (1, -.09), (1, .09), (-1, .09))], 1).reshape(-1, 3); f = np.vstack([grid(None, 160, 4), [(0, 2, 1), (0, 3, 2)], [(636, 637, 638), (636, 638, 639)]]); cc = q - q.mean(0)
if np.einsum("ij,ij->i", cc[f[:, 0]], np.cross(cc[f[:, 1]], cc[f[:, 2]])).sum() < 0: f = f[:, ::-1]
fn = np.cross(q[f[:, 1]] - q[f[:, 0]], q[f[:, 2]] - q[f[:, 0]]); crease("film", q, f, fn / np.linalg.norm(fn, axis=1)[:, None])
for m, zz in (("fixed", z0 - 1.5), ("move", z0 + H1)):
    for y0, y1 in ((-.95, -.09), (.09, 1.1)): box(m, (XC - 2.6, y0, zz), (XC + 2.6, y1, zz + 1.5))
    for s in (-1, 1): cap_screw("screw", (XC + s * 2.12, -.95, zz + .75), (0, -1, 0))
box("fixed", (XC - .9, -.8, FL + .7), (XC + .9, 1.0, z0 - 1.4)); cyl("move", (XC, .2, z0 + H1 + 1.4), (XC, .2, TOP), .55)
dash([(XC - WF / 2 - .08, -.15, z0), (XC - WF / 2 - .08, -.15, z0 + H0), (XC + WF / 2 + .08, -.15, z0 + H0), (XC + WF / 2 + .08, -.15, z0)])
for X, wx in ((XA, 6.4), (XB, 6.4), (XC, 4.6)): box("base", (X - wx, -2.8, FL), (X + wx, 3.0, FL + .75), .2)
both("arrow", (XA + a + 1.05 + 1.75, 0, 5.6)); both("arrow", (XB + 1.9, 0, 6.6)); both("arrow", (XC + 1.9, 0, 7.4))
box("floor", (-150, -60, FL - 1), (150, 130, FL), .01)
mat("bar", (.03, .17, .80), .24, 1, .02); mat("film", (.03, .17, .80), .22, 1, .02); mat("fixed", (.40, .45, .53), .34, .3, 0, .65); mat("move", (1.0, .50, .06), .30, .5, .03, .55); mat("screw", (.10, .12, .16), .35, .5, 0, .5); mat("ghost", (.70, .80, .92), .4, .4, .3); mat("arrow", (1.0, .55, .10), .35, .6, .35); mat("base", (.05, .07, .10), .4, .5); mat("floor", (.012, .022, .04), .28, .5)
cam = dict(at=(-5, -76, 17), to=(-1.6, 0, .9), lens=59, focus=76, fstop=2.8); STUDIO(.6); light((2, -40, 30), (0, 0, 0), 300, (1, .95, .88), 140)
for q, p in (("A_fix", (XA - a - 1.05, -1.7, -3)), ("A_move", (XA + a + 1.05, 0, Z0 - D)), ("A_mid", (XA, 0, 0)), ("A_base", (XA, -2.8, FL)), ("A_top", (XA, 0, TOP)), ("B_nose", (XB, 0, 4.5)), ("B_sup", (XB + aB, 0, -4)), ("B_base", (XB, -2.8, FL)), ("B_top", (XB, 0, TOP)), ("C_low", (XC, -1, z0 - .7)), ("C_up", (XC, -1, z0 + H1 + .7)), ("C_film", (XC, 0, z0 + 3)), ("C_rest", (XC + WF / 2, 0, z0 + H0)), ("C_base", (XC, -2.8, FL)), ("C_top", (XC, 0, TOP)), ("A_ghost", (XA + a + 2.1, -1.4, Z0)), ("A_arrow", (XA + a + 2.8, 0, 5.6))): mark(q, p)
