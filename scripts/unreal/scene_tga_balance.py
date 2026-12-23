# Thermogravimetric analyzer, front half cut away. Layout after vertical hang-down balances (TGA 2050/2950 descriptions): beam in its own chamber above the furnace, tare pan at one end, sample pan on a long wire at the other,
# sample purge crossing horizontally just above the open pan, a smaller inert balance purge going down the hang-down tube, thermocouple about 2 mm from the pan edge. Not to scale: the pan is far too large for the furnace.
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
FX, ZP, ZB = 5.5, -7.3, 8.6                 # axis of the wire and furnace, pan floor, beam height
front = lambda: prim("box", (-40, -40, -40), (40, 0, 40))
c = lambda z0, z1, r, x=FX: prim("cyl", (x, 0, z0), (x, 0, z1), r)
arms = lambda r: [prim("cyl", (FX - 20, 0, ZP + 2.0), (FX + 20, 0, ZP + 2.0), r)]      # the two side arms share one line, just above the pan rim
# --- balance chamber and hang-down tube
solid("case", prim("box", (-17.6, -3, 4.0), (10.6, 5.2, 13.2), bev=.35), [prim("box", (-16.7, -2, 4.9), (9.7, 4.4, 12.3), bev=.5), c(0, 6, 1.25), prim("cyl", (-19, 0, 5.75), (-16, 0, 5.75), .55), front()], "case_cut")
solid("case", c(-.6, 4.0, 1.75), [c(-2, 6, 1.25), front()], "case_cut")
# --- furnace: ceramic core, heater winding, insulation, steel shell
solid("core", c(-11.2, -.9, 4.5), [c(-10.2, .5, 3.7), *arms(1.0), front()], "core_cut")
solid("insul", c(-11.2, -.9, 6.6), [c(-13, 1, 5.35), *arms(1.0), front()], "insul_cut")
solid("shell", c(-12.0, -.35, 7.1), [c(-11.2, -.9, 6.6), c(-2, 1, 1.25), *arms(1.0), front()], "case_cut")
solid("shell", prim("cyl", (FX - 11.2, 0, ZP + 2), (FX + 11.2, 0, ZP + 2), 1.25), [prim("cyl", (FX - 12, 0, ZP + 2), (FX + 12, 0, ZP + 2), .98), c(-12, 0, 4.5), front()], "case_cut")
a = np.linspace(-.004, np.pi + .004, 90)
for z in (-10.6, -9.6, -8.6, -7.6, -3.3, -2.3, -1.45): tube("heater", np.stack([FX + 4.92 * np.cos(a), 4.92 * np.sin(a) - .06, z + 0 * a], -1), .32, 18)
# --- balance: beam held level by a coil at the pivot, equal arms
PX = -4.4; L = FX - PX
for s in (-1, 1):
    x = np.linspace(0, L, 60); tube("beam", np.stack([PX + s * x, 0 * x + .0, ZB + 0 * x], -1), .17, 18); tube("beam", np.stack([PX + s * x[:52], 0 * x[:52], ZB + 1.35 * (1 - x[:52] / x[51])], -1), .12, 14)
    for u in (.25, .5, .72): tube("beam", [(PX + s * u * L, 0, ZB), (PX + s * u * L, 0, ZB + .6 * (1 - u)), (PX + s * u * L, 0, ZB + 1.35 * (1 - u / x[51] * L))], .10, 12)
lathe("magnet", [(1.0, .7), (2.0, .7), (2.1, .8), (2.1, 2.5), (2.0, 2.6), (1.0, 2.6)], (PX, 0, ZB), "y"); lathe("coil", [(1e-3, -.35), (.80, -.35), (.92, -.25), (.92, 2.2), (.8, 2.3), (1e-3, 2.3)], (PX, 0, ZB), "y"); lathe("beam", [(1e-3, -.6), (.28, -.6), (.34, -.54), (.34, -.3), (1e-3, -.3)], (PX, 0, ZB), "y", 40)
solid("magnet", prim("box", (PX - 1.1, .9, 4.6), (PX + 1.1, 2.4, ZB - 1.6), bev=.1))
def pan(x, z, r, h, top):                   # half pan, whole bail and wire
    solid("pan", prim("cyl", (x, 0, z), (x, 0, z + h), r, bev=.06), [prim("cyl", (x, 0, z + .16), (x, 0, z + h + 1), r - .16), front()], "pan_cut")
    u = np.linspace(0, np.pi, 50); b = r + .02; tube("wire", np.stack([x + b * np.cos(u), 0 * u - .02, z + h - .1 + 1.15 * b * np.sin(u) ** .8], -1), .085, 12); e = z + h - .1 + 1.15 * b
    tube("wire", [(x, 0, e), (x, 0, (e + top) / 2), (x, 0, top)], .085, 12); sphere("beam", (x, 0, top), .3, 20)
pan(FX, ZP, 2.15, .95, ZB); pan(PX - L, 6.9, .95, .35, ZB)
solid("polymer", prim("cyl", (FX, 0, ZP + .17), (FX, 0, ZP + .72), 1.97, bev=.14), [front()], None)
# --- thermocouple: down the same tube, tip just outside the pan rim
tube("tc", spline([(9.9, .4, 6.6), (8.4, .3, 6.4), (FX + 1.1, .1, 5.2), (FX + .75, .1, 3.4), (FX + .75, .1, 2), (FX + .75, .1, -1), (FX + 1.2, .1, -2.4), (FX + 2.6, .1, -3.6), (FX + 2.85, .1, -5.0), (FX + 2.85, .1, ZP + 1.05)], 16), .15, 16); sphere("tc_tip", (FX + 2.85, .1, ZP + 1.0), .33, 24)
# --- gases
arrow("gas", [(FX + 14.2, .5, ZP + 2.2), (FX + 10, .5, ZP + 2.2), (FX + 6, .6, ZP + 2.2), (FX + 3.6, .9, ZP + 2.2), (FX + 1.0, .9, ZP + 2.25)])
arrow("bal", [(-20.6, .2, 5.75), (-17.6, .2, 5.75), (-13, .2, 5.75), (-6, .2, 6.0), (0, .3, 6.5), (3.4, .3, 6.4), (4.72, .2, 5.0), (4.8, .2, 3.0), (4.8, .2, .8), (4.8, .2, -1.8)], .14)
r_ = np.random.default_rng(4); Q = []
for i in range(4000):                       # what the sample loses: rises off the melt, then leaves with the purge through the left arm
    if len(Q) > 46: break
    t = r_.random(); x = FX + 1.3 - 15.6 * t; w = min(1, max(0, (FX + 1.7 - x) / 2.6)); p = V3(x, r_.uniform(-.1, .6), ZP + 1.0 + 1.0 * w + r_.uniform(-.55, .55) * (1 - .15 * w)) if x > FX - 3 else V3(x, r_.uniform(0, .5), ZP + 2 + r_.uniform(-.6, .6))
    if all(np.linalg.norm(p - q) > .62 for q in Q) and not (abs(x - FX + 2.17) < .4 and p[2] < ZP + 1.5): Q.append(p); sphere("loss", p, r_.uniform(.19, .25), 16)
mat("case", (.13, .16, .21), .42, .3, 0, .5); mat("case_cut", (.17, .23, .33), .42, .4); mat("shell", (.42, .46, .52), .32, .3, 0, .7); mat("core", (.24, .20, .17), .55, .15); mat("core_cut", (.46, .39, .32), .5, .3, .02); mat("insul", (.22, .20, .20), .7, .1); mat("insul_cut", (.23, .20, .19), .7, .1)
mat("heater", (1.0, .26, .03), .35, .5, .7); mat("beam", (1.0, .62, .16), .28, .5, .05, .6); mat("magnet", (.10, .13, .18), .35, .5, 0, .4); mat("coil", (.72, .30, .10), .32, .4, .03, .7); mat("pan", (.78, .82, .88), .28, .5, 0, .5); mat("pan_cut", (.88, .92, .97), .35, .5, .12); mat("wire", (.85, .88, .93), .3, .4, .10, .3)
mat("polymer", (.04, .24, .95), .22, 1, .1); mat("loss", (.06, .32, 1.0), .25, 1, .25); mat("tc", (.05, .75, .42), .3, .8, .12); mat("tc_tip", (.10, .95, .55), .3, .8, .3); mat("gas", (.45, .80, 1.0), .4, .5, .55); mat("bal", (.90, .93, 1.0), .4, .5, .4)
frame(62, 0); cam.update(at=(4, -62, 11), to=(-1.2, 0, .6), lens=45, focus=62, fstop=2.8); STUDIO(.55); light((4, -30, 2), (FX, 0, -6), 170, (1, .97, .92), 60)
for q, p in (("beam", (PX + 5, 0, ZB)), ("pivot", (PX, 0, ZB)), ("tare", (PX - L, 0, 6.9)), ("chamber_tl", (-17.6, 0, 13.2)), ("chamber_tr", (10.6, 0, 13.2)), ("wire", (FX, 0, 2)), ("tube_l", (FX - 1.75, 0, 2)), ("tube_r", (FX + 1.75, 0, 2)), ("tc", (FX + 2.85, 0, ZP + 1)), ("sample", (FX, 0, ZP + .4)), ("pan_low", (FX, 0, ZP)), ("furnace_l", (FX - 7.1, 0, -6)), ("furnace_r", (FX + 7.1, 0, -9)), ("floor", (FX, 0, -11.6)), ("heater", (FX + 4.92, 0, -9.6)), ("heater_l", (FX - 4.92, 0, -9.6)), ("gas_in", (FX + 14.2, 0, ZP + 2)), ("gas_out", (FX - 14.3, 0, ZP + 2)), ("bal_in", (-20.6, 0, 5.75))): mark(q, p)
