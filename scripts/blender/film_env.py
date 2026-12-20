# The solution around a mechanism film's molecules (Blender, imported by anim.py --env <film spec>).
#
# Everything here rides with the CAMERA: the solvent, haze, light shaft and specks live in the
# camera's own frame (x right, y up, depth away from the lens, in angstroms) and their motion is
# a pure function of GLOBAL film time (anim.py --t0 + frame) and the film's seed. Consecutive
# parts are rendered by separate Blender runs with different clips and cameras, but at the same
# global time they show the same medium in the same place on screen, so a dissolve between parts
# reads as one shot. What is not camera-locked: the reacting molecules (the clip), the key/rim
# lights (they breathe around the clip's centre) and the solute exclusion (below).
#
# Solvent: real molecules (scripts/blender/solvent_prep.py: MMFF conformers of the spec's SMILES)
# in a periodic box that encloses the camera frustum. Coarse Langevin dynamics of rigid bodies:
#   * translation: Ornstein-Uhlenbeck velocity relaxing (time tau_v) toward the local flow, with
#     long-time diffusion D_t = D0 * (3 A / a)   (Stokes-Einstein: D ~ 1/radius);
#   * rotation: OU angular velocity with D_r = 3 D_t / (4 a^2)   (Stokes-Einstein-Debye ratio
#     D_r/D_t = (kT/8 pi eta a^3)/(kT/6 pi eta a)), so small molecules tumble faster;
#   * soft-sphere repulsion between solvent molecules (radius a from the vdW volume);
#   * a divergence-free flow: a sum of Fourier modes u = A sin(k.x + w t + phi) with A _|_ k
#     (each mode has zero divergence), slowly travelling, so the liquid drifts and swirls;
# The camera's own travel is added to that afterwards, as a shift of the whole periodic box:
#   * the intro's fly-through: the medium streams toward the lens by exactly the distance the
#     intro camera travels (look "fly");
#   * the glide between steps: around every cut from one clip to the next the camera trucks
#     sideways through the liquid (look "truck" A, over 2 x "glide" s). The finished molecules
#     leave on one side and the next reactants arrive from the other, so at the cut itself the
#     frame holds only solution, identical in both renders: no double exposure.
# Time scale is for the eye, not reality: with D0 = 0.25 A^2/s an anisole-sized molecule wanders
# about 1 A rms per film second. (Small-molecule liquids have D of order 1e-9 m^2/s = 0.1 A^2/ps,
# so one film second is very roughly a picosecond; not a checked value for any given solvent.)
# Solute exclusion is applied per frame against the clip's actual atom positions, as an
# overdamped projection on the free trajectory: each solvent centre is pushed out of a shell
# around every solute atom, and molecules in front of the subject are pushed out of its screen
# silhouette so nothing ever crosses the reaction. Being a projection (not integrated), it keeps
# the free medium a function of global time only, which is what makes seams match.
#
# Also: 4D-noise haze (density evolves in time, drifts with the flow), a fan of slowly swaying
# light rays that show in the haze, specks that catch the light, a breathing key and rim,
# a thermal vibration of the solute atoms (<= 0.03 A rms, smooth), camera drift, the intro's
# establishing push-in, the outro's pull-back and the compositor post (bloom, edge dispersion,
# vignette, grade).
#
# Activation (a step's "activation" in the film spec; absent = none):
#   thermal: warmth builds while the reactant is held (amber light and haze around it, a warm grade,
#            heat shimmer in the background, livelier solvent and solute) and the stretching vibration
#            of the bonds that will break grows until they snap; then everything settles;
#   photo:   wave packets of light streak through; the first passes by, the second strikes the
#            absorbing group and the bonds break on its arrival. A clip with a dye lists its own
#            (photons_at): each is absorbed by the dye, or leaves it as fluorescence.
# A step may carry its own "solvent" (inside a particle, say): that step's surroundings are then this
# liquid, and the light and haze take the "inside" colours. meso.py's clips draw the film's solvent at
# their own, smaller scale. Wherever the liquid changes, its molecules shrink away before the cut and
# the new ones grow after it, in the middle of the glide, so the cut itself shows haze and light alone.
# A last step with "dry": true loses its solvent over its first 40 %, for good: one by one the molecules rise and vanish.
# A spec's "dyes" ({smiles, count, color, emit}) float among the solvent and fluoresce, each on its
# own clock, while the lamp is on; the outro's "lamp_off" [from, to] (s) switches rays and dyes off.
import bpy, bmesh, math, json, os, zlib, subprocess, sys
import numpy as np
from mathutils import Vector, Quaternion, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
LOOK = {
    "solvent_count": 430,       # molecules in the box (a real liquid would be ~20x denser and opaque)
    "box": [176.0, 104.0, -6.0, 165.0],  # width, height, nearest and farthest depth (A, camera frame)
    "shell": 2.8,               # clear gap (A) kept between a solvent molecule's surface and any solute atom
    "front_clear": 1.25,        # in front of the subject, solvent is kept outside this x its screen silhouette
    "near": [20.0, 30.0], "near_keep": 5,        # nearer than this only 1 molecule in near_keep is drawn (fades over the range)
    "D0": 0.25, "tau_v": 0.45, "tau_r": 0.35,   # A^2 per film second for a 3 A molecule; OU times (s)
    "flow": 1.4, "flow_modes": 6,                # rms drift speed (A/s), number of modes
    "fly": 42.0,                # intro push-in distance (A) through the liquid
    "truck": 42.0, "glide": 1.1,                 # half the sideways travel (A) between steps, and half its duration (s)
    "solvent_alpha": 0.80, "solvent_scale": 0.21, "solvent_bond": 0.16,   # atoms as a fraction of the vdW radius; stick radius (A)
    "solvent_tint": "#7fa6d8", "solvent_mix": 0.72, "solvent_glow": 0.16,
    "haze": 0.030, "haze_scale": 0.030, "haze_speed": 0.05, "haze_color": "#8fbdf0",
    "ray": 4.5e6, "rays": 6, "wash": 2.0e5, "shaft_color": "#cfe4ff", "glow": 3.0e4, "specks": 240,   # light powers (W): each ray, the broad cone around them, the blue glow behind
    "breathe": 0.10, "sway_deg": 7.0,            # key/rim energy and angle modulation
    "vib": 0.025,               # solute thermal vibration, A rms
    "drift": 0.010,             # camera drift, fraction of camera distance
    "seam_focus": 34.0,         # focus distance (A) every part shares at a cut
    "pullback": 0.10, "outro_orbit": 26.0,        # outro dolly-out, fraction of distance; slow turn around the product (deg)
    "heat_color": "#ff9440", "heat_light": 1.4e4, "heat_grade": [1.07, 1.0, 0.89], "shimmer": 0.008,   # shimmer: fraction of frame width
    "stretch": 0.24, "stretch_hz": 4.5,          # thermal: final amplitude (A) and rate of the breaking bonds' vibration
    "photon_color": "#8f7bff", "photon_glow": 14.0, "photon_speed": 40.0, "lamp_dark": 0.55,   # lamp_dark: picture brightness with the lamp off
    "inside": {"haze_color": "#5fbccb", "shaft_color": "#c6f2f0", "glow": "#2f9fbd", "world": ["#051b22", "#105767"], "ray": 2.5e6},   # colours and rays of a step with its own solvent...
    "inside_solvent": {"solvent_count": 200, "solvent_tint": "#6a9da3", "solvent_mix": 0.9, "solvent_glow": 0.16, "near": [36.0, 54.0], "near_keep": 0},   # ...whose molecules stay dim and behind the subject
    "bloom": 0.35, "bloom_threshold": 0.85, "bloom_size": 0.55,
    "dispersion": 0.010, "vignette": 0.30, "grade": [1.55, 1.55, 1.59],   # gain per channel
}

def sstep(x):
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)

def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

def mix_hex(h1, h2, t):
    c1 = [int(h1[k:k + 2], 16) for k in (1, 3, 5)]; c2 = [int(h2[k:k + 2], 16) for k in (1, 3, 5)]
    return "#" + "".join("%02x" % round(u + (v - u) * t) for u, v in zip(c1, c2))

def qmul(a, b):   # quaternion products, (w, x, y, z), rows
    w1, x1, y1, z1 = a.T; w2, x2, y2, z2 = b.T
    return np.stack([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2], 1)

def qexp(v):      # rotation vector -> quaternion
    th = np.linalg.norm(v, axis=1, keepdims=True); s = np.where(th > 1e-12, np.sin(th / 2) / np.maximum(th, 1e-12), 0.5)
    return np.concatenate([np.cos(th / 2), v * s], 1)

ELCOL = {"C": "#5d6b80", "H": "#b9c4d4", "O": "#c0767a", "N": "#7088c8", "S": "#c8b060", "Cl": "#78b080", "F": "#88b898", "Br": "#a07050"}
VDW = {"H": 1.20, "C": 1.70, "N": 1.55, "O": 1.52, "F": 1.47, "S": 1.80, "Cl": 1.75, "Br": 1.85}


class Env:
    def __init__(s, a, sc, cam, centre, dist, span, total, organic, size=1.0, copies=1):     # size, copies: of the solvent molecules (meso.py)
        spec = json.load(open(a.env, encoding="utf-8"))
        s.look = L = {**LOOK, **spec.get("look", {})}
        s.seed = int(spec.get("seed", zlib.crc32(spec["mechanism"].encode()) & 0xffff))
        s.a, s.sc, s.cam, s.centre, s.dist, s.total = a, sc, cam, centre.copy(), dist, total
        s.fps = a.fps; s.slot = a.slot if a.slot > 0 else total / a.fps
        s.intro = float(spec["intro"]["slot"]); s.t_in = max(1.0, s.intro - 1.6)
        s.cv0 = cam.location - centre; s.fstop = cam.data.dof.aperture_fstop
        cam.data.clip_start = 0.5; cam.data.clip_end = 1000
        ee = sc.eevee
        for k, v in (("volumetric_start", 0.5), ("volumetric_end", L["box"][3] + 20), ("use_volumetric_shadows", True),
                     ("volumetric_shadow_samples", 12), ("volumetric_tile_size", "4"),
                     ("taa_render_samples", a.samples)):      # anim.py's floor of 24 would double a rough draft's time
            try: setattr(ee, k, v)
            except Exception: pass
        s.rig = cam                         # medium objects are children of the camera
        s.coll = bpy.data.collections.new("medium"); sc.collection.children.link(s.coll)
        # cuts between different clips: the glides. The outro, and an intro without its own clip, show the
        # same pose as their neighbour, so those cuts need none.
        first = spec["steps"][0]; scenes = [{**first, **spec["intro"]}] + spec["steps"]
        s.held = scenes[0]["clip"] == first["clip"]
        meso = {c["name"] for c in json.load(open(os.path.join(HERE, "clips", "master.json"))) if c["wrapper"] == "meso.py"}
        t_ = s.intro; s.cuts = []; s.soft = []; s.here = scenes[0] if a.part == "intro" else scenes[1]
        for k, (p, q) in enumerate(zip(scenes, scenes[1:])):
            c = round(t_ * s.fps) / s.fps; t_ += q["slot"]
            if k or not s.held: s.cuts.append(c)
            if p.get("solvent") != q.get("solvent") or (p["clip"] != q["clip"] and {p["clip"], q["clip"]} & meso): s.soft.append(c)
            if a.part != "intro" and a.t0 / s.fps >= c - 1e-6: s.here = q
        s.own = "solvent" in s.here; s.size, s.copies, s.clear = size, copies, None
        if s.own: L.update(L["inside_solvent"])
        s.done = sum(a.t0 / s.fps >= c - 1e-6 for c in s.cuts)       # glides completed when this part rests
        s.reach = max(1.0, dist / L["truck"])                       # a subject farther from the lens needs to travel farther
        s.act = None; s.vib_rng = {}; s.photons = []; s.target = None; s.lamp_off = spec["outro"].get("lamp_off") if a.part == "outro" else None
        try: sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.45
        except Exception: pass
        s._solvent(spec)
        s._haze(); s._specks(); s._shaft(); s._lights(); s._post()

    # ---- global time -------------------------------------------------------
    def tg(s, fr): return (s.a.t0 + fr) / s.fps

    def fly_E(s, t):                        # intro push-in progress, 0 -> 1 over t_in
        return sstep(t / s.t_in)

    def truck(s, t):                        # sideways camera travel so far (A)
        g = s.look["glide"]
        return 2 * s.look["truck"] * sum(sstep((t - (c - g)) / (2 * g)) for c in s.cuts)

    def rest(s, t):                         # 1 while the subject is in place, 0 while it glides
        return 1 - min(1.0, abs(s.truck(t) - 2 * s.look["truck"] * s.done) / (0.35 * s.look["truck"]))

    def whole(s, t):                        # 0 at a cut where the liquid changes (and through its dissolve), else 1
        return min([sstep((max(c - 0.05 - t, t - c - 0.25)) / 0.45) for c in s.soft] or [1.0])

    def dry(s, tl):                         # a "dry" step: how much is left of each molecule, and how far it has risen (fraction of its depth)
        if s.a.part == "outro": return s.dry_clock * 0, s.dry_clock * 0
        u = np.clip((tl - 1.0 - s.dry_clock * max(0.0, 0.4 * s.here["slot"] - 2.8)) / 1.8, 0, 1); f = np.clip((u - 0.4) / 0.6, 0, 1)
        return 1 - f * f * (3 - 2 * f), 0.22 * u * u

    def orbit_progress(s, fr):              # the orbit eases in and out inside the slot; a held intro and the outro keep its ends
        if s.a.part == "outro":             # starts from rest, then keeps turning through the fade-out
            x = fr / s.fps / s.slot; return 1.0 + s.look["outro_orbit"] / (s.a.orbit or 1.0) * x * x / (0.6 + 0.4 * x)
        return 0.0 if s.a.part == "intro" and s.held else sstep(fr / s.fps / s.slot)

    # ---- activation ----------------------------------------------------------
    def activate(s, kind, snap, frags):
        s.act, s.snap, s.frags = kind, snap / s.fps, frags
        if kind == "photo": s._photons([(s.snap - 0.95, "pass", s.look["photon_color"]), (s.snap, "in", s.look["photon_color"])])

    def photons_at(s, packets, atoms):
        s.act, s.target = "photo", atoms; s._photons(packets)

    def lamp(s, tl):                        # 1 with the lamp on, 0 with it off
        if not s.lamp_off: return 1.0
        return 1 - sstep((tl - s.lamp_off[0]) / 0.5) * (1 - sstep((tl - s.lamp_off[1]) / 0.5))

    def heat(s, tl):                        # warmth, 0..1: builds until the bonds snap, then settles before the cut
        if s.act != "thermal": return 0.0
        up = sstep((tl - 0.6) / max(0.5, s.snap - 0.6))
        return up * (1 - sstep((tl - s.snap - 0.2) / 2.4)) * sstep((s.slot - s.look["glide"] - tl) / 0.8)

    def excite(s, fr, P):
        """Thermal: each bond about to break vibrates along its axis, harder and harder, until it snaps
        at full stretch. Whole fragments swing, so no other bond length changes."""
        if s.act != "thermal": return
        L = s.look; tl = fr / s.fps
        x = min(1.0, max(0.0, (tl - 0.6) / max(0.5, s.snap - 0.6)))
        A = L["stretch"] * x * x * (math.exp(-(tl - s.snap) / 0.12) if tl > s.snap else 1.0)
        if A < 1e-4: return
        d = A * (0.75 * math.cos(2 * math.pi * L["stretch_hz"] * (tl - s.snap)) + 0.25)
        for atoms, i, j in s.frags:
            if i in P and j in P:
                u = (P[i] - P[j]).normalized() * d
                for k in atoms:
                    if k in P: P[k] = P[k] + u

    def _photons(s, packets):
        """A photon as a short wave packet: a sine under a Gaussian envelope, drawn as a glowing thread."""
        L = s.look
        for when, way, color in packets:                   # way: absorbed ("in"), emitted ("out") or passing by ("pass")
            m = bpy.data.materials.new("photon"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
            b.inputs["Emission Color"].default_value = (*srgb(color), 1); b.inputs["Emission Strength"].default_value = L["photon_glow"]
            cu = bpy.data.curves.new("photon", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.075; cu.bevel_resolution = 2
            sp = cu.splines.new("POLY"); n = 121; sp.points.add(n - 1)
            for k in range(n):
                x = -5.0 + 10.0 * k / (n - 1); e = math.exp(-(x / 2.1) ** 2)
                sp.points[k].co = (x, 0.8 * e * math.sin(2 * math.pi * x / 1.9), 0, 1); sp.points[k].radius = 0.25 + 0.75 * e
            cu.materials.append(m)
            ob = bpy.data.objects.new("photon", cu); s.coll.objects.link(ob); ob.rotation_mode = "QUATERNION"
            ld = bpy.data.lights.new("photon", "POINT"); ld.color = srgb(color); ld.shadow_soft_size = 0.4
            lo = bpy.data.objects.new("photon", ld); s.coll.objects.link(lo)
            s.photons.append((ob, lo, when, way))

    def _photon_frame(s, fr, P, right, up, fwd):
        L = s.look; tl = fr / s.fps
        mids = [P[i] for i in s.target if i in P] if s.target else [(P[i] + P[j]) / 2 for _, i, j in s.frags if i in P and j in P]
        if not mids: return
        target = sum(mids, Vector()) / len(mids)
        for ob, lo, when, way in s.photons:
            miss = 1.0 if way == "pass" else 0.0; out = way == "out"
            dirn = (right * 0.80 + up * 0.50 - fwd * 0.25 if out else right * 0.80 - up * 0.52 + fwd * 0.22).normalized()
            x = (tl - when) * L["photon_speed"]               # A along the path; 0 = level with the target
            p = target + dirn * x + up * (6.5 * miss) + fwd * (7.0 * miss)
            vis = 1.0 if miss else sstep(x / 5.0) if out else 1 - sstep((x + 3.0) / 4.0)       # absorbed as it arrives, or passes by, or leaves
            ob.location = p; ob.scale = (max(1e-4, vis),) * 3
            ob.rotation_quaternion = Matrix((dirn, fwd.cross(dirn).normalized(), dirn.cross(fwd.cross(dirn)).normalized())).transposed().to_quaternion()
            lo.location = p if miss or out else target + dirn * min(x, 0.0)
            flash = 0.0 if miss or out else 2500.0 * math.exp(-((tl - when) / 0.10) ** 2)
            lo.data.energy = 160.0 * vis * math.exp(-(x / 45.0) ** 2) + flash
            for o_, ch in ((ob, "location"), (ob, "scale"), (ob, "rotation_quaternion"), (lo, "location")): o_.keyframe_insert(ch, frame=fr)
            lo.data.keyframe_insert("energy", frame=fr)

    # ---- solvent -----------------------------------------------------------
    def _solvent(s, spec):
        L = s.look
        step = [s.here["clip"]] if s.own else []
        path = os.path.join(os.path.dirname(os.path.abspath(s.a.out)), "-".join([spec["mechanism"]] + step) + ".solvent.json")
        if not os.path.exists(path):
            subprocess.run(["py", "-3", os.path.join(HERE, "solvent_prep.py"), s.a.env, path] + step, check=True)
        sol = json.load(open(path))
        rng = np.random.default_rng(s.seed)
        N = int(L["solvent_count"]); W, H, Z0, Z1 = L["box"]
        s.box_lo = np.array([-W / 2, -H / 2, Z0]); s.box_sz = np.array([W, H, Z1 - Z0])
        sp = rng.choice(len(sol["fractions"]), size=N, p=sol["fractions"])
        s.dye = spec.get("dyes") or {}; nd = int(s.dye.get("count", 0))
        if nd: sp[N // 2:N // 2 + nd] = len(sol["fractions"])            # solvent_prep.py puts the dye after the solvents
        s.dye_n = range(N // 2, N // 2 + nd); s.dye_clock = np.random.default_rng(s.seed + 3).uniform([2.6, 0.0], [6.0, 6.0], (nd, 2))
        s.rad = np.array([sol["molecules"][k]["radius"] for k in sp])
        # meshes: one shared mesh per species, drawn as slim rounded sticks so near ones stay light
        meshes = []; U, V, B = (16, 10, 10) if s.size == 1 else (8, 5, 5)      # sides of the balls and sticks: meso.py draws many, and small
        for k, m in enumerate(sol["molecules"]):
            me = bpy.data.meshes.new("solv%d" % k); bm = bmesh.new()
            els = sorted({at[0] for at in m["atoms"]})
            for at in m["atoms"]:
                r = VDW.get(at[0], 1.6) * L["solvent_scale"]
                g = bmesh.ops.create_uvsphere(bm, u_segments=U, v_segments=V, radius=r,
                                              matrix=Matrix.Translation(Vector(at[1:4])))
                for f in {f for v in g["verts"] for f in v.link_faces}: f.material_index = els.index(at[0]); f.smooth = True
            for i, j, _ in m["bonds"]:
                pa, pb = Vector(m["atoms"][i][1:4]), Vector(m["atoms"][j][1:4]); d = pb - pa
                g = bmesh.ops.create_cone(bm, segments=B, radius1=L["solvent_bond"], radius2=L["solvent_bond"], depth=d.length, cap_ends=False,
                                          matrix=Matrix.Translation((pa + pb) / 2) @ Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4())
                for f in {f for v in g["verts"] for f in v.link_faces}:
                    f.material_index = els.index("C") if "C" in els else 0; f.smooth = True
            bm.to_mesh(me); bm.free()
            for el in els: me.materials.append(s._dye_mat(el) if k == len(sol["fractions"]) else s._solvent_mat(el))
            meshes.append(me)
        s.sol_obs = []
        s.dry_clock = np.random.default_rng(s.seed + 5).random(N * s.copies)
        for n in range(N * s.copies):
            ob = bpy.data.objects.new("solvent", meshes[sp[n % N]]); s.coll.objects.link(ob)
            ob.parent = s.rig; ob.rotation_mode = "QUATERNION"; s.sol_obs.append(ob)
        # flow modes
        K = int(L["flow_modes"]); kd = rng.normal(size=(K, 3)); kd /= np.linalg.norm(kd, axis=1, keepdims=True)
        lam = rng.uniform(50, 140, K); s.fk = kd * (2 * np.pi / lam)[:, None]
        A = np.cross(kd, rng.normal(size=(K, 3))); A /= np.linalg.norm(A, axis=1, keepdims=True)
        s.fA = A * L["flow"] * math.sqrt(2.0 / K); s.fw = 2 * np.pi / rng.uniform(18, 40, K); s.fphi = rng.uniform(0, 2 * np.pi, K)
        # Langevin run from global t = 0 to the end of this part (so every part sees the same history)
        g0, g1 = s.a.t0, s.a.t0 + s.total
        x = s.box_lo + rng.random((N, 3)) * s.box_sz
        Dt = L["D0"] * 3.0 / s.rad; Dr = 0.75 * Dt / s.rad ** 2
        dt = 1.0 / s.fps; ev = math.exp(-dt / L["tau_v"]); er = math.exp(-dt / L["tau_r"])
        sv = np.sqrt(Dt / L["tau_v"])[:, None] * math.sqrt(1 - ev * ev); sw = np.sqrt(Dr / L["tau_r"])[:, None] * math.sqrt(1 - er * er)
        q = rng.normal(size=(N, 4)); q /= np.linalg.norm(q, axis=1, keepdims=True)
        v = s.flow(x, 0.0); w = np.zeros((N, 3))
        sig = s.rad[:, None] + s.rad[None, :]
        # specks: advected tracers with their own small diffusion
        M = int(L["specks"]); xs = s.box_lo + rng.random((M, 3)) * s.box_sz; xs[:, 2] = Z0 + 6 + rng.random(M) * (Z1 - Z0 - 6)
        s.X, s.Q, s.XS = {}, {}, {}
        for n in range(g1 + 1):
            t = n * dt
            if n >= g0: s.X[n] = x.copy(); s.Q[n] = q.copy(); s.XS[n] = xs.copy()
            u = s.flow(x, t)
            d = x[:, None, :] - x[None, :, :]; d -= np.round(d / s.box_sz) * s.box_sz
            r = np.linalg.norm(d, axis=2) + np.eye(N) * 1e9
            pen = np.clip(sig - r, 0, None)                       # soft spheres: linear overlap repulsion
            F = (pen / r)[:, :, None] * d
            v = u + (v - u) * ev + sv * rng.normal(size=(N, 3)) + 2.0 * F.sum(1) * dt
            x = s.box_lo + np.mod(x + v * dt - s.box_lo, s.box_sz)
            w = w * er + sw * rng.normal(size=(N, 3)); q = qmul(qexp(w * dt), q); q /= np.linalg.norm(q, axis=1, keepdims=True)
            xs = s.box_lo + np.mod(xs + (s.flow(xs, t) + 0.6 * rng.normal(size=(M, 3))) * dt - s.box_lo, s.box_sz)
        if s.copies > 1:                    # more, smaller molecules: the same trajectories again, each set shifted in the periodic box
            sh = s.box_sz * np.random.default_rng(s.seed + 4).random((s.copies, 1, 3)); sh[0] = 0
            s.X = {n: (x_[None] + sh).reshape(-1, 3) for n, x_ in s.X.items()}; s.Q = {n: np.tile(q_, (s.copies, 1)) for n, q_ in s.Q.items()}

    def flow(s, x, t):
        ph = x @ s.fk.T + s.fw * t + s.fphi
        return np.sin(ph) @ s.fA

    def in_view(s, x, t):                   # box coordinates -> camera frame, after the camera's own travel
        off = np.array([s.truck(t), 0.0, s.look["fly"] * s.fly_E(t)])
        x = s.box_lo + np.mod(x - off - s.box_lo, s.box_sz)
        edge = np.minimum(x[:, :2] - s.box_lo[:2], s.box_lo[:2] + s.box_sz[:2] - x[:, :2]).min(1)
        return x, np.clip((edge - 3.0) / 8.0, 0, 1)          # invisible where it wraps round the box

    def _solvent_mat(s, el):
        L = s.look
        m = bpy.data.materials.new("solv_" + el); m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*srgb(mix_hex(ELCOL.get(el, "#708090"), L["solvent_tint"], L["solvent_mix"])), 1)
        b.inputs["Roughness"].default_value = 0.5
        b.inputs["Alpha"].default_value = L["solvent_alpha"]
        b.inputs["Emission Color"].default_value = (*srgb(L["solvent_tint"]), 1); b.inputs["Emission Strength"].default_value = L["solvent_glow"]
        for k, v in (("Coat Weight", 0.0), ("Sheen Weight", 0.5), ("Subsurface Weight", 0.2)):
            if k in b.inputs: b.inputs[k].default_value = v
        try: m.surface_render_method = "DITHERED"
        except Exception: pass
        return m

    def _dye_mat(s, el):                    # coloured like the dye, glowing as each object's own colour says (frame)
        m = bpy.data.materials.new("bgdye_" + el); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*srgb(mix_hex(ELCOL.get(el, "#708090"), s.dye["color"], 0.8)), 1); b.inputs["Roughness"].default_value = 0.4
        oi = nt.nodes.new("ShaderNodeObjectInfo"); nt.links.new(oi.outputs["Color"], b.inputs["Emission Color"]); nt.links.new(oi.outputs["Alpha"], b.inputs["Emission Strength"])
        return m

    # ---- haze, specks, shaft -------------------------------------------------
    def _box_cube(s, name, mat, pad=0.0):
        W, H, Z0, Z1 = s.look["box"]
        me = bpy.data.meshes.new(name); bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free(); me.materials.append(mat)
        ob = bpy.data.objects.new(name, me); s.coll.objects.link(ob); ob.parent = s.rig
        ob.location = (0, 0, -(Z0 + Z1) / 2); ob.scale = (W + pad, H + pad, Z1 - Z0)
        return ob

    def _haze(s):
        L = s.look
        m = bpy.data.materials.new("haze"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial"); vol = nt.nodes.new("ShaderNodeVolumePrincipled")
        tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
        nz = nt.nodes.new("ShaderNodeTexNoise"); nz.noise_dimensions = "4D"
        nz.inputs["Scale"].default_value = L["haze_scale"]; nz.inputs["Detail"].default_value = 3.0; nz.inputs["Roughness"].default_value = 0.55
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.40; mr.inputs["From Max"].default_value = 0.72
        mr.inputs["To Max"].default_value = L["haze"]
        vol.inputs["Color"].default_value = (*srgb(L["haze_color"]), 1); vol.inputs["Anisotropy"].default_value = 0.55
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
        nt.links.new(nz.outputs["Fac"], mr.inputs["Value"]); nt.links.new(mr.outputs["Result"], vol.inputs["Density"])
        nt.links.new(vol.outputs[0], out.inputs["Volume"])
        s.haze_ob = s._box_cube("haze", m, pad=10)
        s.haze_map, s.haze_noise, s.haze_vol = mp, nz, vol
        s.haze_ob.scale = (1, 1, 1)                     # object coords = camera-frame angstroms
        s.haze_ob.location = (0, 0, 0)
        me = s.haze_ob.data; W, H, Z0, Z1 = L["box"]
        for v_ in me.vertices:
            v_.co = (v_.co.x * (W + 10), v_.co.y * (H + 10), -((Z0 + Z1) / 2) + v_.co.z * (Z1 - Z0))

    def _specks(s):
        m = bpy.data.materials.new("speck"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*srgb("#d8ecff"), 1); b.inputs["Roughness"].default_value = 0.2
        b.inputs["Emission Color"].default_value = (*srgb("#a8d4ff"), 1); b.inputs["Emission Strength"].default_value = 1.1
        me = bpy.data.meshes.new("speck"); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        bm.to_mesh(me); bm.free(); me.materials.append(m)
        for p in me.polygons: p.use_smooth = True
        rng = np.random.default_rng(s.seed + 1)
        s.speck_r = rng.uniform(0.07, 0.19, int(s.look["specks"]))
        s.speck_obs = []
        for r in s.speck_r:
            ob = bpy.data.objects.new("speck", me); s.coll.objects.link(ob); ob.parent = s.rig; ob.scale = (r, r, r)
            s.speck_obs.append(ob)

    def _shaft(s):
        L = s.look
        rng = np.random.default_rng(s.seed + 2); n = int(L["rays"]); s.shafts = []; s.lamps = []
        for k in range(n + 1):              # 0 is the broad cone the narrow rays sit in. No shadows: they cost 5x the render time and barely show
            ld = bpy.data.lights.new("shaft", "SPOT"); ld.spot_blend = 1.0; ld.color = srgb(L["shaft_color"]); ld.use_shadow = False
            ld.shadow_soft_size = 1.0; ld.diffuse_factor = 0.25; ld.spot_size = math.radians(70 if k == 0 else rng.uniform(3.5, 8.5))
            s.lamps.append((ld, "shaft_color"))
            ob = bpy.data.objects.new("shaft", ld); s.coll.objects.link(ob); ob.parent = s.rig; ob.rotation_mode = "QUATERNION"
            lat = 0.10 if k == 0 else -0.42 + 0.95 * (k - 0.5) / n + rng.uniform(-0.04, 0.04)
            s.shafts.append((ob, lat, L["wash"] if k == 0 else L["ray"] * rng.uniform(0.5, 1.5), rng.uniform(11, 23), rng.uniform(0, 6.28)))
        ld = bpy.data.lights.new("glow", "POINT"); ld.color = (0.30, 0.55, 1.0); ld.energy = L["glow"]; ld.use_shadow = False
        ld.shadow_soft_size = 10.0; ld.diffuse_factor = ld.specular_factor = ld.transmission_factor = 0.0        # lights the haze only
        s.lamps.append((ld, "glow"))
        ob = bpy.data.objects.new("glow", ld); s.coll.objects.link(ob); ob.parent = s.rig; ob.location = (8, 42, -95)

    def _lights(s):
        s.breathe = []
        for name in ("key", "rimcool", "rim"):
            ob = bpy.data.objects.get(name)
            if ob is not None and ob.type == "LIGHT":
                s.breathe.append((ob, ob.location - s.centre, ob.data.energy, len(s.breathe)))
        for ob in bpy.data.objects:         # an area light fills only the half-space it faces: in haze that edge reads as a box
            if ob.type == "LIGHT" and ob.data.type == "AREA": ob.data.volume_factor = 0.0
        s.heat_l = []
        for n in range(2):                  # warm lights that only an activation raises
            ld = bpy.data.lights.new("heat", "POINT"); ld.color = srgb(s.look["heat_color"]); ld.shadow_soft_size = 3.0; ld.energy = 0.0
            ob = bpy.data.objects.new("heat", ld); s.coll.objects.link(ob); s.heat_l.append(ob)

    # ---- compositor ------------------------------------------------------------
    def _post(s):
        L = s.look; sc = s.sc
        ng = bpy.data.node_groups.new("film_post", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        N = ng.nodes.new; ln = ng.links.new
        rl = N("CompositorNodeRLayers"); out = N("NodeGroupOutput")
        gl = N("CompositorNodeGlare"); gl.inputs["Type"].default_value = "Bloom"
        gl.inputs["Quality"].default_value = "High" if s.a.quality == "master" else "Medium"
        gl.inputs["Threshold"].default_value = L["bloom_threshold"]; gl.inputs["Strength"].default_value = L["bloom"]
        gl.inputs["Size"].default_value = L["bloom_size"]
        lens = N("CompositorNodeLensdist"); lens.inputs["Dispersion"].default_value = L["dispersion"]
        try: lens.inputs["Fit"].default_value = True
        except Exception: pass
        # vignette: a soft ellipse mask multiplied in
        el = N("CompositorNodeEllipseMask"); el.inputs["Size"].default_value = (1.05, 1.0)
        bl = N("CompositorNodeBlur"); bl.inputs["Size"].default_value = (sc.render.resolution_x * 0.22, sc.render.resolution_x * 0.22)
        vm = N("ShaderNodeMapRange"); vm.inputs["To Min"].default_value = 1 - L["vignette"]
        mul = N("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs[0].default_value = 1.0
        gain = N("ShaderNodeMix"); gain.data_type = "RGBA"; gain.blend_type = "MULTIPLY"; gain.inputs[0].default_value = 1.0
        gain.inputs[7].default_value = (*L["grade"], 1)
        src = rl.outputs["Image"]
        if s.a.activation == "thermal":     # heat shimmer: the background (by depth) wavers through moving noise
            bpy.context.view_layer.use_pass_z = True
            co = N("CompositorNodeImageCoordinates"); ln(rl.outputs["Image"], co.inputs["Image"])
            nz = N("ShaderNodeTexNoise"); nz.noise_dimensions = "4D"; nz.inputs["Scale"].default_value = 9.0; nz.inputs["Detail"].default_value = 1.5
            mp_ = N("ShaderNodeVectorMath"); mp_.operation = "ADD"; ln(co.outputs["Uniform"], mp_.inputs[0]); ln(mp_.outputs[0], nz.inputs["Vector"])
            cen = N("ShaderNodeVectorMath"); cen.operation = "SUBTRACT"; cen.inputs[1].default_value = (0.5, 0.5, 0.5); ln(nz.outputs["Color"], cen.inputs[0])
            far = N("ShaderNodeMapRange"); ln(rl.outputs["Depth"], far.inputs["Value"])
            far.inputs[1].default_value = s.dist + 5; far.inputs[2].default_value = s.dist + 16
            amp = N("ShaderNodeMath"); amp.operation = "MULTIPLY"; amp.inputs[1].default_value = 0.0; ln(far.outputs[0], amp.inputs[0])
            vec = N("ShaderNodeVectorMath"); vec.operation = "SCALE"; ln(cen.outputs[0], vec.inputs[0]); ln(amp.outputs[0], vec.inputs["Scale"])
            dis = N("CompositorNodeDisplace"); dis.inputs["Extension X"].default_value = dis.inputs["Extension Y"].default_value = "Extend"
            ln(src, dis.inputs["Image"]); ln(vec.outputs[0], dis.inputs["Displacement"])
            src = dis.outputs["Image"]; s.shim = (amp, mp_, nz)
        s.gain = gain
        ln(src, gl.inputs["Image"]); ln(gl.outputs["Image"], lens.inputs["Image"])
        ln(el.outputs["Mask"], bl.inputs["Image"]); ln(bl.outputs["Image"], vm.inputs["Value"])
        ln(lens.outputs["Image"], mul.inputs[6]); ln(vm.outputs["Result"], mul.inputs[7])
        ln(mul.outputs[2], gain.inputs[6]); ln(gain.outputs[2], out.inputs[0])
        sc.compositing_node_group = ng
        sc.render.use_compositing = True

    # ---- per frame -------------------------------------------------------------
    def _inside(s, fr, u):
        """A step with its own solvent: haze, light and world ease to the "inside" colours, and are the film's own at the cuts."""
        ramp = [n for n in s.sc.world.node_tree.nodes if n.type == "VALTORGB"][0].color_ramp.elements
        if not hasattr(s, "outside"): s.outside = [tuple(e.color)[:3] for e in ramp] + [tuple(ld.color) for ld, _ in s.lamps]
        L = s.look; I = L["inside"]; mix = lambda c0, c1: [p + (q - p) * u for p, q in zip(c0, srgb(c1))]
        for e, c0, c1 in zip(ramp, s.outside, I["world"]): e.color = (*mix(c0, c1), 1); e.keyframe_insert("color", frame=fr)
        for (ld, k), c0 in zip(s.lamps, s.outside[2:]): ld.color = mix(c0, I[k]); ld.keyframe_insert("color", frame=fr)
        col = s.haze_vol.inputs["Color"]; col.default_value = (*mix(srgb(L["haze_color"]), I["haze_color"]), 1); col.keyframe_insert("default_value", frame=fr)

    def vibrate(s, fr, P):
        """Smooth per-atom thermal jiggle, look['vib'] A rms in 3D: three incommensurate sines per axis."""
        t = s.tg(fr); amp = s.look["vib"] / math.sqrt(3 * 1.5) * (1 + 0.8 * s.heat(fr / s.fps))
        for i in P:
            ph = s.vib_rng.get(i)
            if ph is None:
                r = np.random.default_rng(zlib.crc32(i.encode()) ^ s.seed)
                ph = s.vib_rng[i] = (r.uniform(2.1, 5.3, (3, 3)), r.uniform(0, 2 * np.pi, (3, 3)))
            f, p0 = ph; d = (np.sin(f * t + p0)).sum(1) * amp
            P[i] = P[i] + Vector(d)

    def frame(s, fr, P, focus):
        L = s.look; a = s.a; t = s.tg(fr); tl = fr / s.fps; cam = s.cam
        loc = cam.location.copy(); dv = loc - s.centre; dl = dv.length; heat = s.heat(tl)
        extra = 0.0
        if a.part == "intro": extra = L["fly"] * (1 - s.fly_E(t))
        if a.part == "outro": extra = -0.0 + L["pullback"] * dl * sstep(tl / max(1e-3, s.slot))
        rot = cam.rotation_quaternion.to_matrix(); right, up = rot.col[0], rot.col[1]
        drift = (right * math.sin(2 * math.pi * t / 11.0) + up * 0.6 * math.sin(2 * math.pi * t / 7.3 + 1.0)) * L["drift"] * dl
        glide = right * ((s.truck(t) - 2 * L["truck"] * s.done) * s.reach); rest = s.rest(t)
        cam.location = s.centre + dv * ((dl + extra) / dl) + drift + glide
        cam.keyframe_insert("location", frame=fr)
        # focus: on the reacting atoms, easing to one shared distance while the camera glides
        fsub = (focus - cam.location).dot(-rot.col[2]); r = 1 - sstep(rest)
        cam.data.dof.focus_distance = fsub + (L["seam_focus"] - fsub) * r
        cam.data.keyframe_insert("dof.focus_distance", frame=fr)
        # solute in the camera frame (x, y, depth)
        M = Matrix.Translation(cam.location) @ cam.rotation_quaternion.to_matrix().to_4x4(); Mi = M.inverted()
        S = np.array([tuple(Mi @ p) for p in P.values()]) * np.array([1, 1, -1.0]) if P else np.zeros((0, 3))
        g = a.t0 + fr; s.zsub = float(np.median(S[:, 2])) if len(S) else 30.0
        x, edge = s.in_view(s.X[g], t); left = np.ones(len(x))
        if s.here.get("dry"): left, lift = s.dry(tl); x[:, 1] += lift * x[:, 2]
        if heat > 0:                                                  # hotter: the solvent jostles harder
            n_ = np.arange(len(x))[:, None]; ax = np.arange(3)[None, :]
            x = x + 0.35 * heat * np.sin(2 * np.pi * (2.3 + (n_ * 7 + ax * 3) % 11 * 0.23) * t + n_ * 2.4 + ax * 1.7)
        if len(S):
            R_ = (s.rad * 0.85 + L["shell"])[:, None]
            for _ in range(3):
                d = x[:, None, :] - S[None, :, :]; r = np.linalg.norm(d, axis=2) + 1e-9
                pen = np.clip(R_ - r, 0, None); x += ((pen / r)[:, :, None] * d).max(1) * 1.0
            zf = S[:, 2].min(); sx, sy = S[:, 0] / S[:, 2], S[:, 1] / S[:, 2]
            ex, ey = (sx.max() + sx.min()) / 2, (sy.max() + sy.min()) / 2
            rx, ry = (sx.max() - sx.min()) / 2 + 0.06, (sy.max() - sy.min()) / 2 + 0.06
            z = np.maximum(x[:, 2], 0.5); px, py = x[:, 0] / z - ex, x[:, 1] / z - ey
            own = s.rad / np.maximum(z, 6.0)                       # a molecule near the lens is large on screen: clear it by its edge, not its centre
            e = np.sqrt((px / (rx + own)) ** 2 + (py / (ry + own)) ** 2) + 1e-9
            # in front of, level with or just behind the subject; eased off with depth and while gliding, so nothing jumps
            w_ = np.clip((S[:, 2].max() + 14 - x[:, 2]) / 10, 0, 1) * sstep(rest)
            sc_ = 1 + w_ * (np.maximum(L["front_clear"] / e, 1.0) - 1)
            x[:, 0] = (ex + px * sc_) * z; x[:, 1] = (ey + py * sc_) * z
        W, H, Z0, Z1 = L["box"]; full = s.size * s.whole(t)
        if s.clear: edge = edge * s.clear(x, s.size, Mi)
        def middle(q):                             # 1 where q lies over or under the solute on screen, 0 well clear of it
            if not len(S): return np.zeros(len(q))
            z_ = np.maximum(q[:, 2], 0.5); return np.clip((1.4 - np.hypot((q[:, 0] / z_ - ex) / rx, (q[:, 1] / z_ - ey) / ry)) / 0.4, 0, 1)
        for n, ob in enumerate(s.sol_obs):
            p = x[n]; sz = sstep((p[2] - 2.5) / 5.0) * sstep((Z1 - p[2] - 2) / 18.0) * edge[n]
            if not L["near_keep"] or n % int(L["near_keep"]): sz *= sstep((p[2] - L["near"][0]) / (L["near"][1] - L["near"][0]))
            ob.location = (p[0], p[1], -p[2]); ob.rotation_quaternion = tuple(s.Q[g][n]); ob.scale = (sz * full * left[n],) * 3
            ob.keyframe_insert("location", frame=fr); ob.keyframe_insert("rotation_quaternion", frame=fr); ob.keyframe_insert("scale", frame=fr)
        on = s.lamp(tl)
        mid = middle(x) if len(s.dye_n) else None
        for c_, n in enumerate(s.dye_n):                              # absorbs, then its fluorescence dies away
            T_, p_ = s.dye_clock[c_]; x_ = (t + p_) % T_; e_ = on * sstep(x_ / 0.08) * math.exp(-x_ / 1.1)
            e_ *= (1 - 0.65 * mid[n]) * (0.45 + 0.55 * sstep((x[n][2] - s.zsub - 4) / 10.0))      # never outshines the molecules in focus
            s.sol_obs[n].color = (*srgb(s.dye["emit"]), 0.04 * on + 3.5 * e_); s.sol_obs[n].keyframe_insert("color", frame=fr)
        if s.lamp_off:
            s.gain.inputs[7].default_value = (*[g_ * (L["lamp_dark"] + (1 - L["lamp_dark"]) * on) for g_ in L["grade"]], 1)
            s.gain.inputs[7].keyframe_insert("default_value", frame=fr)
        xs, edge = s.in_view(s.XS[g], t)
        edge = edge * (1 - middle(xs) * np.clip((s.zsub + 6 - xs[:, 2]) / 4, 0, 1))      # no bright speck in front of the molecules: it would read as an electron
        if s.clear: edge = edge * s.clear(xs, 0.1, Mi)
        for n, ob in enumerate(s.speck_obs):
            p = xs[n]; ob.location = (p[0], p[1], -p[2]); ob.keyframe_insert("location", frame=fr)
            ob.scale = (s.speck_r[n] * sstep((p[2] - 8) / 10.0) * sstep((Z1 - p[2] - 2) / 18.0) * edge[n],) * 3; ob.keyframe_insert("scale", frame=fr)
        # haze: evolving 4D noise drifting with the mean flow and the intro stream
        off = Vector((0.6 * t - s.truck(t), 0.25 * t, L["fly"] * s.fly_E(t) + 0.4 * t))
        s.haze_map.inputs["Location"].default_value = -off; s.haze_map.inputs["Location"].keyframe_insert("default_value", frame=fr)
        s.haze_noise.inputs["W"].default_value = t * L["haze_speed"]; s.haze_noise.inputs["W"].keyframe_insert("default_value", frame=fr)
        if s.own: s._inside(fr, s.whole(t))
        # light rays: from above, behind the subject, fanning down and slightly toward the lens
        sw = math.sin(2 * math.pi * t / 17.0); dim = 1 + (L["inside"]["ray"] / L["ray"] - 1) * s.whole(t) if s.own else 1.0
        for k, (ob, lat, e0, T, ph) in enumerate(s.shafts):        # each ray sways and swells on its own clock
            ob.location = (-22 + 6 * sw, 78.0, -112.0)             # above the frame
            aim = Vector((0.12 + lat + 0.05 * math.sin(2 * math.pi * t / T + ph), -0.95, 0.16)).normalized()
            ob.rotation_quaternion = aim.to_track_quat("-Z", "Y"); ob.data.energy = (e0 * dim if k else e0) * on * (1 + 0.35 * math.sin(2 * math.pi * t / (0.6 * T) + 2 * ph))
            ob.keyframe_insert("location", frame=fr); ob.keyframe_insert("rotation_quaternion", frame=fr); ob.data.keyframe_insert("energy", frame=fr)
        # key and rim breathe and sway, so speculars travel over the atoms
        for ob, rel, e0, n in s.breathe:
            ang = math.radians(L["sway_deg"]) * math.sin(2 * math.pi * t / (9.0 + 3.7 * n) + n)
            p = rel.copy(); p.rotate(Quaternion(Vector((0, 0, 1)), ang))
            ob.location = s.centre + glide + p                        # the lights stay with the frame, not the leaving molecules
            ob.rotation_mode = "QUATERNION"; ob.rotation_quaternion = (-p).normalized().to_track_quat("-Z", "Y")
            ob.data.energy = e0 * (1 + L["breathe"] * math.sin(2 * math.pi * t / (6.0 + 2.3 * n) + 2 * n))
            ob.keyframe_insert("location", frame=fr); ob.keyframe_insert("rotation_quaternion", frame=fr)
            ob.data.keyframe_insert("energy", frame=fr)
        if s.act == "thermal":
            warm = [u + (v - u) * 0.6 * heat for u, v in zip(srgb(L["haze_color"]), srgb(L["heat_color"]))]
            s.haze_vol.inputs["Color"].default_value = (*warm, 1); s.haze_vol.inputs["Color"].keyframe_insert("default_value", frame=fr)
            s.gain.inputs[7].default_value = (*[g_ * (1 + (h_ - 1) * heat) for g_, h_ in zip(L["grade"], L["heat_grade"])], 1)
            s.gain.inputs[7].keyframe_insert("default_value", frame=fr)
            flick = 1 + 0.10 * math.sin(2 * math.pi * 1.7 * t) + 0.06 * math.sin(2 * math.pi * 2.9 * t + 1)
            fwd = -rot.col[2]
            for ob, (u_, v_, d_) in zip(s.heat_l, ((-0.10, -0.34, 0.42), (0.22, -0.30, 0.10))):
                ob.location = focus + (right * u_ + up * v_ + fwd * d_) * s.dist
                ob.data.energy = L["heat_light"] * (s.dist / 30.0) ** 2 * heat * flick
                ob.keyframe_insert("location", frame=fr); ob.data.keyframe_insert("energy", frame=fr)
            amp, mp_, nz = s.shim
            amp.inputs[1].default_value = L["shimmer"] * 2 * s.sc.render.resolution_x * heat; amp.inputs[1].keyframe_insert("default_value", frame=fr)
            mp_.inputs[1].default_value = (0, -0.22 * t, 0); mp_.inputs[1].keyframe_insert("default_value", frame=fr)     # rising
            nz.inputs["W"].default_value = 0.9 * t; nz.inputs["W"].keyframe_insert("default_value", frame=fr)
        if s.act == "photo": s._photon_frame(fr, P, Vector(right), Vector(up), -Vector(rot.col[2]))
