# Render a mesoscale clip (clips/<name>.meso.npz: micelles, particles, whole chains) for a film.
# film.py calls it exactly as it calls anim.py: --clip clips/<name>.anim.json is read as <name>.meso.npz
# and --hold-state is ignored (the data plays on).
#
#   blender -b --python-exit-code 1 -P scripts/blender/meso.py -- --clip clips/em-entry.anim.json --out <dir>/em-entry
#       --env films/emulsion.json --t0 <film frame> --part step --slot 13 --tail 0.2 [--still <frame>]
#
# The data are in angstroms (x right, y away from the viewer, z up). They are drawn scaled down, so that
# the camera sits about as far off as in the single-molecule clips: film_env's liquid, light and haze then
# need no change, and the solvent molecules are shrunk by the same factor (to at least MIN_SOLVENT).
#
# Every group is one point cloud that geometry nodes turn into one mesh, so 15,000 items cost three
# objects, not 15,000. A handler loads each frame's positions together with the steps to the frames
# before and after it; the nodes move the points along those steps by the scene's fractional frame,
# which is what gives the motion blur its velocities.
import bpy, bmesh, sys, os, json, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as pt
import film_env
from mathutils import Vector, Quaternion, Matrix

a = pt.args(lambda ap: (ap.add_argument("--clip", required=True), ap.add_argument("--fps", type=int, default=30),
                        ap.add_argument("--orbit", type=float, default=10.0, help="degrees of slow camera orbit over the clip"),
                        ap.add_argument("--still", type=int, default=-1, help="render only this frame (preview)"),
                        ap.add_argument("--quality", default="draft", choices=["draft", "master"]),
                        ap.add_argument("--env", required=True, help="film spec"),
                        ap.add_argument("--t0", type=int, default=0, help="global film frame of this part's frame 0"),
                        ap.add_argument("--slot", type=float, required=True), ap.add_argument("--tail", type=float, default=0.0),
                        ap.add_argument("--part", default="step", choices=["intro", "step", "outro"]),
                        # taken so that film.py can call every wrapper alike; they mean nothing here
                        ap.add_argument("--radical-sphere", action="store_true"), ap.add_argument("--hold-state", type=int),
                        ap.add_argument("--dolly", type=float), ap.add_argument("--activation", default="none")))
DIST = 28.0             # camera distance in drawing units, as in the single-molecule clips: the haze between dulls colours
MIN_SOLVENT = 0.18      # smallest solvent scale: below it a water molecule is a few pixels of dust
DRY_SOLVENT = 0.32      # the same in a step whose solvent evaporates: there it must be seen to leave
COPIES = 4              # times film_env's number of solvent molecules, since they are small here
FSTOP = 0.48            # depth of field at rest; at a cut it is anim.py's 0.12
BLOB_GLOW = 22.0        # W per unit^2 of a blob's radius
FLASH_LIGHT = 90.0      # the same for a flash
ELECTRON_LIGHT = 50.0   # W at the radius of anim.py's electron (there 14): it tints the particle it is in
KEY = 2.6               # key light (anim.py: 1.6); whole crowds of small things shade each other
ACCENT = {"O": "#ff6f61", "N": "#6f9bff", "S": "#ffd23f"}
BS = {"H": 0.20, "C": 0.30, "N": 0.30, "O": 0.30, "S": 0.36}      # ball-and-stick radii, as in anim.py
RADICAL = "#ff22e0"

# ---- data ------------------------------------------------------------------
spec = json.load(open(a.env, encoding="utf-8"))
Z = np.load(a.clip.replace(".anim.json", ".meso.npz")); meta = json.loads(str(Z["meta"]))
fps, total = a.fps, max(1, round((a.slot + a.tail) * a.fps))
hx, hz = meta["half"]; tan_h = 18 / 40
K = DIST / max(hx / tan_h, hz / (tan_h * a.height / a.width))     # drawing units per angstrom
PX = 1920 / (2 * DIST * tan_h)                                    # pixels per drawing unit at y = 0, full HD
before = 0                                                        # data frames already shown by earlier parts
if a.part == "outro":                                             # the last step's data run on through the outro
    t_ = spec["intro"]["slot"] + sum(s["slot"] for s in spec["steps"][:-1]); before = a.t0 - round(t_ * fps)
HELD = a.part == "intro" and spec["intro"].get("clip", spec["steps"][0]["clip"]) == spec["steps"][0]["clip"]

def lin(c):             # sRGB 0..1 -> linear
    c = np.asarray(c, np.float32); return np.where(c <= 0.04045, c / 12.92, ((np.maximum(c, 0) + 0.055) / 1.055) ** 2.4)

class Group:
    colls = None
    """One group's arrays, flattened to points: pos (T, P, 3), r (T or 1, P), col (T or 1, P, 3), quat (T, P, 4) or None."""
    def __init__(s, g):
        s.g, s.id, s.kind = g, g["id"], g["kind"]
        arr = lambda n: Z[s.id + "." + n] if s.id + "." + n in Z.files else None
        pos = arr("pos"); T = len(pos); s.K = pos.shape[2] if s.kind in ("tubes", "links") else 1
        M = pos.shape[1]; r = arr("r") if s.kind in ("beads", "tubes", "blobs") else arr("w")
        if r is None: r = np.ones(M, np.float32)
        r = np.asarray(r if r.ndim == 2 else r[None], np.float32)
        if s.kind == "electrons": r = r * g["r"]
        if s.kind == "links" and g.get("glow"):     # no dashes but a flash of light at the middle of each link
            s.kind = "glows"; pos = pos.mean(2); s.K = 1; r = r * g["r"] * 2.5        # r: the core; the falloff reaches this much further
        col = arr("col"); col = np.float32(pt.srgb(g.get("color", {"links": "#e8eefc"}.get(s.kind, RADICAL))))[None, None] if col is None else lin(col)
        if s.kind == "links":                       # a dashed line: five short rods with gaps between them
            u = (np.arange(5)[:, None] + np.array([0.3, 0.7])) / 5        # (5, 2)
            p, q = pos[:, :, None, None, 0], pos[:, :, None, None, 1]
            pos = (p + (q - p) * u[None, None, :, :, None]).reshape(T, M * 5, 2, 3); M, s.K = M * 5, 2
            r = np.repeat(r, 5, 1) * max(g.get("r", 0.22), 1.1 / PX / K)
        if s.K > 1:                                 # one colour and radius per tube, or per point of it
            if col.shape[-2:] == (s.K, 3) and col.shape[-3] == M: col = col.reshape(-1, M * s.K, 3)
            elif col.shape[-2] == M: col = np.repeat(col.reshape(-1, M, 3), s.K, 1)
            r = np.repeat(r, s.K, 1)
        s.M, s.P = M, M * s.K
        s.pos = pos.reshape(T, s.P, 3).astype(np.float32) * K; s.r = r * (K if s.kind != "mols" else 1.0)
        s.col = np.broadcast_to(col if col.ndim == 3 else col[None], (max(1, col.shape[0] if col.ndim == 3 else 1), s.P, 3))
        s.quat = arr("quat"); s.T = T
        assert len(s.r) in (1, T) and len(s.col) in (1, T) and s.r.shape[1] == s.P, s.id + ": arrays do not match its pos"
        assert np.isfinite(s.pos).all() and np.isfinite(s.r).all(), s.id + ": not finite"
    def at(s, x, f): return x[min(max(f, 0), len(x) - 1)]
    def window(s, f):
        """Positions and radii at frame f, with the steps to it from f - 1 and from it to f + 1. A hidden item waits where
        it will appear (or was last seen), and a jump (a wrap round a box) is no motion: neither may smear across the frame."""
        p = [s.at(s.pos, f + d) for d in (-1, 0, 1)]; r = [s.at(s.r, f + d) for d in (-1, 0, 1)]
        off = r[1] <= 0; p[1] = np.where((off & (r[0] > 0))[:, None], p[0], np.where((off & (r[2] > 0))[:, None], p[2], p[1]))
        for k in (0, 2): p[k] = np.where(((r[k] <= 0) | (np.linalg.norm(p[k] - p[1], axis=1) > 0.08 * DIST))[:, None], p[1], p[k])
        return p[1], p[1] - p[0], p[2] - p[1], r[1], r[1] - r[0], r[2] - r[1]

groups = [Group(g) for g in meta["groups"] if Z[g["id"] + ".pos"].size]
T = min(g.T for g in groups)
if before + total > T: print("MESO: the data end %d frames early; the last one is held" % (before + total - T))
data = (lambda fr: 0) if HELD else (lambda fr: min(before + fr, T - 1))

# ---- scene: engine, world and light as in anim.py -----------------------------
sc = pt.scene(a, transparent=False)
sc.render.engine = "BLENDER_EEVEE"; ee = sc.eevee
for attr, val in (("use_raytracing", True), ("use_shadows", True), ("volumetric_samples", 96 if a.quality == "master" else 48)): setattr(ee, attr, val)
sc.render.fps = fps; sc.frame_start, sc.frame_end = 0, total - 1
sc.view_settings.look = "AgX - Punchy"
if a.quality == "master":
    ee.shadow_ray_count, ee.shadow_step_count, ee.fast_gi_quality = 2, 8, 0.75
sc.unit_settings.scale_length = 0.01
w = sc.world; nt = w.node_tree; nt.nodes.clear(); ln = nt.links.new
outn = nt.nodes.new("ShaderNodeOutputWorld"); bg = nt.nodes.new("ShaderNodeBackground")
tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); ramp = nt.nodes.new("ShaderNodeValToRGB")
for e, c in zip(ramp.color_ramp.elements, ("#06111f", "#163a5c")): e.color = (*pt.srgb(c), 1)
mapr = nt.nodes.new("ShaderNodeMapRange"); mapr.inputs["From Min"].default_value = -0.6; mapr.inputs["From Max"].default_value = 0.6
ln(tc.outputs["Generated"], sep.inputs[0]); ln(sep.outputs["Z"], mapr.inputs["Value"]); ln(mapr.outputs["Result"], ramp.inputs["Fac"])
ln(ramp.outputs["Color"], bg.inputs[0]); ln(bg.outputs[0], outn.inputs["Surface"])
vol = nt.nodes.new("ShaderNodeVolumePrincipled"); vol.inputs["Color"].default_value = (*pt.srgb("#7fb6e6"), 1)
vol.inputs["Density"].default_value = 0.0035; vol.inputs["Anisotropy"].default_value = 0.35; ln(vol.outputs[0], outn.inputs["Volume"])

centre, span = Vector(), 2 * DIST * tan_h
cd = bpy.data.cameras.new("cam"); cd.lens = 40; cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
cam.rotation_mode = "QUATERNION"; cam_vec = Vector((0, -DIST, 0)); cam.location = cam_vec; cam.rotation_quaternion = (-cam_vec).to_track_quat("-Z", "Y")
cd.dof.use_dof = True; cd.dof.focus_distance = DIST; cd.dof.aperture_fstop = FSTOP
pt.three_point(centre, span, key=KEY); bpy.data.lights["fill"].use_shadow = False
for k in ("key", "fill", "rim"): bpy.data.lights[k].shape = "DISK"                  # round highlights on the droplets, not square windows
L = bpy.data.lights.new("rimcool", "AREA"); L.energy = 14.0 * span * span; L.size = span; L.color = (0.55, 0.8, 1.0)
o = bpy.data.objects.new("rimcool", L); o.location = Vector((-0.4, 1.3, 0.7)) * span
o.rotation_mode = "QUATERNION"; o.rotation_quaternion = (-o.location).normalized().to_track_quat("-Z", "Y"); sc.collection.objects.link(o)

if sum(g.M for g in groups) > 8000:      # a crowd: shadows from the two lights behind it cost 0.7 s a frame and hardly show
    for n in ("rim", "rimcool"): bpy.data.lights[n].use_shadow = False

# ---- materials -----------------------------------------------------------------
def attr_node(nt, name):
    n = nt.nodes.new("ShaderNodeAttribute"); n.attribute_name = name; return n

def organic(name, attr="col", rough=0.32, glow=0.50, pale=False):
    """anim.py's glossy material, coloured by a mesh attribute; its bumps are fainter here, where things are small, and stay with each
    item. A little light of its own (glow) keeps strong hues clear in a crowd, where things shade one another; pale things need less, unless they are lights (pale)."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; ln = nt.links.new
    c = attr_node(nt, attr); ln(c.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = rough
    for k_, v_ in (("Coat Weight", 0.35), ("Coat Roughness", 0.2), ("Subsurface Weight", 0.25), ("Sheen Weight", 0.4)): b.inputs[k_].default_value = v_
    b.inputs["Subsurface Radius"].default_value = (0.4, 0.3, 0.25)
    hsv, lit = nt.nodes.new("ShaderNodeSeparateColor"), nt.nodes.new("ShaderNodeMath"); hsv.mode = "HSV"; lit.operation = "MULTIPLY_ADD"
    ln(c.outputs["Color"], b.inputs["Emission Color"]); ln(c.outputs["Color"], hsv.inputs[0]); ln(lit.outputs[0], b.inputs["Emission Strength"]); lit.inputs[1].default_value = 0.7 * glow; lit.inputs[2].default_value = 0.3 * glow
    if pale: lit.inputs[0].default_value = 1.0
    else: ln(hsv.outputs[1], lit.inputs[0])
    loc, seed, add = attr_node(nt, "loc"), attr_node(nt, "seed"), nt.nodes.new("ShaderNodeVectorMath")
    ln(loc.outputs["Vector"], add.inputs[0]); ln(seed.outputs["Vector"], add.inputs[1])
    tex = nt.nodes.new("ShaderNodeTexNoise"); tex.inputs["Scale"].default_value = 4.5; tex.inputs["Detail"].default_value = 4.0
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.15
    ln(add.outputs[0], tex.inputs["Vector"]); ln(tex.outputs["Fac"], bump.inputs["Height"]); ln(bump.outputs["Normal"], b.inputs["Normal"])
    return m

def liquid(name, alpha):
    """A translucent liquid body: clear in the middle, denser and brighter towards the rim, glossy in front, and on its far
    wall a slowly moving net of light, as if the key light were focused through it."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; ln = nt.links.new
    N = nt.nodes.new
    def math_(op, x, y):
        n = N("ShaderNodeMath"); n.operation = op
        for i, v in enumerate((x, y)):
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: ln(v, n.inputs[i])
        return n.outputs[0]
    def mix(f, x, y):
        n = N("ShaderNodeMix"); ln(f, n.inputs["Factor"])
        for i, v in ((2, x), (3, y)):
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: ln(v, n.inputs[i])
        return n.outputs[0]
    col = attr_node(nt, "col").outputs["Color"]
    lw = N("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5; rim = lw.outputs["Facing"]; back = N("ShaderNodeNewGeometry").outputs["Backfacing"]
    r3 = math_("POWER", rim, 3.0)
    loc, seed, add = attr_node(nt, "loc"), attr_node(nt, "seed"), N("ShaderNodeVectorMath")
    ln(loc.outputs["Vector"], add.inputs[0]); ln(seed.outputs["Vector"], add.inputs[1])
    clock = N("ShaderNodeValue").outputs[0]; net = None
    for k, sc_ in enumerate((1.7, 2.9)):            # two ridged noises multiplied: thin bright lines that split and join
        t = N("ShaderNodeTexNoise"); t.noise_dimensions = "4D"; t.inputs["Scale"].default_value = sc_; t.inputs["Detail"].default_value = 0.0
        ln(add.outputs[0], t.inputs["Vector"]); ln(math_("ADD", clock, 7.0 * k), t.inputs["W"])
        ridge = math_("SUBTRACT", 1.0, math_("ABSOLUTE", math_("MULTIPLY", math_("SUBTRACT", t.outputs["Fac"], 0.5), 5.0), 0))
        net = ridge if net is None else math_("ADD", net, ridge)
    net = math_("POWER", math_("MAXIMUM", math_("MULTIPLY", net, 0.5), 0.0), 5.0)
    def facing(d, power):                           # how squarely the sphere's surface faces d
        n = N("ShaderNodeVectorMath"); n.operation = "DOT_PRODUCT"; ln(loc.outputs["Vector"], n.inputs[0]); n.inputs[1].default_value = d
        return math_("POWER", math_("MAXIMUM", n.outputs["Value"], 0.0), power)
    to_key = Vector((0.7, -1.1, 1.2)).normalized()
    spot = facing((to_key + Vector((0, -1, 0))).normalized(), 700.0)         # the key light's reflection, kept however clear the body is
    focus = facing(-to_key, 4.0)                    # and its light gathered on the far wall, opposite the lamp
    ln(mix(back, math_("ADD", math_("ADD", 0.42 * alpha, math_("MULTIPLY", r3, 0.9 - 0.42 * alpha)), math_("MULTIPLY", spot, 0.8)),
           math_("ADD", math_("ADD", 0.55 * alpha, math_("MULTIPLY", focus, 0.35)), math_("MULTIPLY", net, 0.6))), b.inputs["Alpha"])
    white = N("ShaderNodeMix"); white.data_type = "RGBA"; ln(math_("ADD", math_("MULTIPLY", r3, 0.55), spot), white.inputs[0]); ln(col, white.inputs[6]); white.inputs[7].default_value = (1, 1, 1, 1)
    ln(white.outputs[2], b.inputs["Base Color"]); ln(white.outputs[2], b.inputs["Emission Color"])
    ln(mix(back, math_("ADD", math_("ADD", 0.04, math_("MULTIPLY", r3, 1.5)), math_("MULTIPLY", spot, 2.2)),
           math_("ADD", math_("ADD", 0.10, math_("MULTIPLY", focus, 0.7)), math_("MULTIPLY", net, math_("ADD", 0.5, math_("MULTIPLY", focus, 2.5))))), b.inputs["Emission Strength"])
    for k_, v_ in (("Roughness", 0.16), ("Coat Weight", 0.8), ("Coat Roughness", 0.05), ("Subsurface Weight", 0.5), ("IOR", 1.35)): b.inputs[k_].default_value = v_
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.9, 0.7); b.inputs["Subsurface Scale"].default_value = 0.6
    m.surface_render_method = "DITHERED"; m.use_transparency_overlap = True
    for fr in (0, total):                           # the net drifts with film time, so it is the same on both sides of a cut
        clock.default_value = (a.t0 + fr) / fps * 0.22; clock.keyframe_insert("default_value", frame=fr)
    for fc in curves(nt):
        for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
    return m

def flash(name):
    """A ball of light with no surface: a bright core and a soft falloff to nothing at its edge, added to what lies behind."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N, ln = nt.nodes.new, nt.links.new
    lw = N("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5; cur = N("ShaderNodeValToRGB"); cur.color_ramp.interpolation = "EASE"
    for x, v in ((0.0, 1.0), (0.03, 0.40), (0.10, 0.12), (0.25, 0.035), (0.5, 0.008), (1.0, 0.0)):       # over 1 - cos(angle) from the middle of the ball to its rim
        e = cur.color_ramp.elements.new(x) if x not in (0.0, 1.0) else cur.color_ramp.elements[-1 if x else 0]; e.color = (v, v, v, 1)
    em, tr, add, out = N("ShaderNodeEmission"), N("ShaderNodeBsdfTransparent"), N("ShaderNodeAddShader"), N("ShaderNodeOutputMaterial")
    gain = N("ShaderNodeMath"); gain.operation = "MULTIPLY"; gain.inputs[1].default_value = 5.0
    back = N("ShaderNodeNewGeometry"); front = N("ShaderNodeMath"); front.operation = "SUBTRACT"; front.inputs[0].default_value = 1.0; both = N("ShaderNodeMath"); both.operation = "MULTIPLY"
    ln(lw.outputs["Facing"], cur.inputs[0]); ln(cur.outputs[0], gain.inputs[0]); ln(back.outputs["Backfacing"], front.inputs[1]); ln(gain.outputs[0], both.inputs[0]); ln(front.outputs[0], both.inputs[1])
    ln(attr_node(nt, "col").outputs["Color"], em.inputs[0]); ln(both.outputs[0], em.inputs[1]); ln(em.outputs[0], add.inputs[0]); ln(tr.outputs[0], add.inputs[1]); ln(add.outputs[0], out.inputs["Surface"])
    m.surface_render_method = "BLENDED"; return m

def curves(id_):
    return [fc for layer in id_.animation_data.action.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]

# ---- templates, and the node trees that place them -------------------------------
def set_attr(me, name, kind, vals, domain="POINT"):
    at = me.attributes.get(name) or me.attributes.new(name, kind, domain)
    at.data.foreach_set({"FLOAT": "value", "INT": "value", "FLOAT_VECTOR": "vector", "QUATERNION": "value"}[kind], np.ascontiguousarray(vals).ravel())

def template(bm, name, cols=None):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    set_attr(me, "loc", "FLOAT_VECTOR", np.float32([v.co for v in me.vertices]))
    if cols is not None: set_attr(me, "mcol", "FLOAT_VECTOR", np.float32(cols))
    ob = bpy.data.objects.new(name, me); co = bpy.data.collections.new(name); co.objects.link(ob); return co

def ball(level):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=level, radius=1.0); return template(bm, "ball%d" % level)

def level(r):           # icosphere subdivisions for a sphere of r drawing units: its outline strays under half a pixel at full HD
    px = r * PX; return 2 if px < 11 else 3 if px < 35 else 4 if px < 140 else 5

def molecule(g):
    """Ball and stick, bonds as in anim.py; drawn thicker where the true sticks would be lost at this scale."""
    fat = min(2.0, max(1.0, 3.6 / (BS["C"] * K * PX))); bm = bmesh.new(); cols = []
    h = lambda c, t: lin([int(c[k:k + 2], 16) / 255 * (1 - t) + t for k in (1, 3, 5)])
    P = [Vector(at[1:4]) for at in g["atoms"]]; C = g["color"]
    for (el, *_), p in zip(g["atoms"], P):
        n = len(bmesh.ops.create_icosphere(bm, subdivisions=level(BS.get(el, 0.30) * fat * K), radius=BS.get(el, 0.30) * fat, matrix=Matrix.Translation(p))["verts"])
        cols += [h(ACCENT[el], 0) if el in ACCENT else h(C, 0.42 if el == "H" else 0)] * n
    for i, j, order in g["bonds"]:
        d = P[j] - P[i]; nb = [P[y if x in (i, j) else x] for x, y, _ in g["bonds"] if len({x, y} & {i, j}) == 1]
        perp = ((nb[0] - P[i]) if nb else Vector((0, 0, 1))); perp -= d * (perp.dot(d) / d.dot(d)); perp = perp.normalized() if perp.length > 1e-4 else d.orthogonal().normalized()
        sticks = {1: [(0.10, 0)], 2: [(0.065, 0.125), (0.065, -0.125)], 3: [(0.06, 0), (0.06, 0.17), (0.06, -0.17)]}.get(order, [(0.085, 0), (0.05, 0.19)])
        for r, off in sticks:
            n = len(bmesh.ops.create_cone(bm, segments=7, radius1=r * fat, radius2=r * fat, depth=d.length, cap_ends=False,
                    matrix=Matrix.Translation((P[i] + P[j]) / 2 + perp * off * fat) @ Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4())["verts"])
            cols += [h(C, 0.35)] * n
    return template(bm, g["id"] + "-mol", cols)

class Tree:
    """Shorthand for building a geometry node tree."""
    def __init__(s, name):
        s.ng = bpy.data.node_groups.new(name, "GeometryNodeTree"); s.ng.interface.new_socket("G", in_out="INPUT", socket_type="NodeSocketGeometry")
        s.ng.interface.new_socket("G", in_out="OUTPUT", socket_type="NodeSocketGeometry"); s.inp = s.ng.nodes.new("NodeGroupInput").outputs[0]; s.out = s.ng.nodes.new("NodeGroupOutput")
        now, f = s.node("GeometryNodeInputSceneTime").outputs["Frame"], s.attr("F"); t = s.math("SUBTRACT", now, f)
        s.fwd, s.bwd = s.math("MAXIMUM", t, 0.0), s.math("MINIMUM", t, 0.0)      # time since the loaded frame, split by sign
    def node(s, kind, out=None, **inputs):
        n = s.ng.nodes.new(kind)
        for k, v in inputs.items():
            k = n.inputs[k.replace("_", " ")]
            if isinstance(v, bpy.types.NodeSocket): s.ng.links.new(v, k)
            else: k.default_value = v
        return n if out is None else n.outputs[out]
    def math(s, op, x, y, kind="ShaderNodeMath"):
        n = s.ng.nodes.new(kind); n.operation = op
        for i, v in ((0, x), (3 if op == "SCALE" else 1, y)):
            if isinstance(v, bpy.types.NodeSocket): s.ng.links.new(v, n.inputs[i])
            else: n.inputs[i].default_value = v
        return n.outputs[0]
    def attr(s, name, kind="FLOAT"):
        n = s.ng.nodes.new("GeometryNodeInputNamedAttribute"); n.data_type = kind; n.inputs["Name"].default_value = name; return n.outputs[0]
    def live(s, name, kind="FLOAT"):                    # value + its step back * (t < 0) + its step on * (t > 0)
        add, mul, M = ("ADD", "SCALE", "ShaderNodeVectorMath") if kind == "FLOAT_VECTOR" else ("ADD", "MULTIPLY", "ShaderNodeMath")
        return s.math(add, s.attr(name, kind), s.math(add, s.math(mul, s.attr(name + "_", kind), s.bwd, M), s.math(mul, s.attr(name + "+", kind), s.fwd, M), M), M)
    def place(s, geo, colls, selection=True):           # realised copies of template colls[lod] on every point
        j = s.node("GeometryNodeJoinGeometry"); pick = None
        for c in reversed(colls):                       # join adds new links in front
            ci = s.node("GeometryNodeCollectionInfo", "Instances", Collection=c); s.ng.links.new(ci, j.inputs[0])
        n = s.node("GeometryNodeInstanceOnPoints", Points=geo, Selection=selection, Instance=j.outputs[0], Pick_Instance=True, Scale=s.live("r"))
        s.ng.links.new(s.attr("lod", "INT"), n.inputs["Instance Index"])
        return n
    def finish(s, ob, geo, mat):                        # mat None: the templates keep their own
        if mat: geo = s.node("GeometryNodeSetMaterial", "Geometry", Geometry=geo, Material=mat)
        s.ng.links.new(geo, s.out.inputs[0])
        ob.modifiers.new("meso", "NODES").node_group = s.ng

def build(g):
    me = bpy.data.meshes.new(g.id); me.vertices.add(g.P); ob = bpy.data.objects.new(g.id, me); sc.collection.objects.link(ob)
    rng = np.random.default_rng(a.seed); rmax = g.r.max(0) if g.kind != "mols" else np.ones(g.P)
    tube = g.K > 1; lods = sorted({level(x) for x in rmax}) if g.kind not in ("mols", "blobs", "glows") else [0]
    seeds = np.repeat(rng.uniform(-50, 50, (g.M, 3)), g.K, 0)
    set_attr(me, "seed", "FLOAT_VECTOR", np.float32(seeds)); set_attr(me, "lod", "INT", np.int32(g.species if g.colls else [lods.index(level(x)) if len(lods) > 1 else 0 for x in rmax]))
    t = Tree(g.id); geo = t.node("GeometryNodeSetPosition", "Geometry", Geometry=t.inp, Position=t.live("p", "FLOAT_VECTOR"))
    colls = g.colls if g.colls else [molecule(g.g)] if g.kind == "mols" else [ball(5)] if g.kind in ("blobs", "glows") else [ball(k) for k in lods]
    if tube:
        first = np.arange(g.P).reshape(g.M, g.K); e = np.stack([first[:, :-1], first[:, 1:]], -1).reshape(-1, 2)
        me.edges.add(len(e)); me.edges.foreach_set("vertices", e.ravel().astype(np.int32))
        set_attr(me, "loc", "FLOAT_VECTOR", np.float32(np.tile(np.stack([np.arange(g.K) * 0.2] + [np.zeros(g.K)] * 2, 1), (g.M, 1))))
        cu = t.node("GeometryNodeMeshToCurve", "Curve", Mesh=geo)
        seg = np.median(np.linalg.norm(np.diff(g.pos[0].reshape(g.M, g.K, 3), axis=1), axis=2)); rpx = rmax.max() * PX
        if g.K > 2:
            st = t.node("GeometryNodeCurveSplineType", Curve=cu); st.spline_type = "CATMULL_ROM"
            cu = t.node("GeometryNodeSetSplineResolution", "Curve", Curve=st.outputs[0], Resolution=int(np.clip(math.ceil(seg * PX / 12), 1, 8)))
        ring = t.node("GeometryNodeCurvePrimitiveCircle", "Curve", Resolution=6 if rpx < 4 else 8 if rpx < 10 else 12 if rpx < 25 else 16, Radius=1.0)
        body = t.node("GeometryNodeCurveToMesh", "Mesh", Curve=cu, Profile_Curve=ring, Scale=t.live("r"))
        caps = t.node("GeometryNodeRealizeInstances", "Geometry", Geometry=t.place(cu, colls, t.node("GeometryNodeCurveEndpointSelection", 0)).outputs[0])
        j = t.node("GeometryNodeJoinGeometry"); t.ng.links.new(body, j.inputs[0]); t.ng.links.new(caps, j.inputs[0])
        geo = t.node("GeometryNodeSetShadeSmooth", "Mesh", Mesh=j.outputs[0])
        mat = organic(g.id, rough=0.30, glow=1.6, pale=True) if g.kind == "links" else organic(g.id, rough=0.30)
    else:
        inst = t.place(geo, colls)
        if g.quat is not None:
            m = []
            for k, f in (("q", t.fwd), ("q_", t.math("MULTIPLY", t.bwd, -1.0))):
                n = t.node("ShaderNodeMix"); n.data_type = "ROTATION"; t.ng.links.new(f, n.inputs["Factor"])
                t.ng.links.new(m[-1] if m else t.attr("q", "QUATERNION"), [i for i in n.inputs if i.name == "A" and i.type == "ROTATION"][0])
                t.ng.links.new(t.attr("q+" if k == "q" else "q_", "QUATERNION"), [i for i in n.inputs if i.name == "B" and i.type == "ROTATION"][0])
                m.append([o_ for o_ in n.outputs if o_.type == "ROTATION"][0])
            t.ng.links.new(m[-1], inst.inputs["Rotation"])
        geo = t.node("GeometryNodeRealizeInstances", "Geometry", Geometry=inst.outputs[0])
        if g.kind == "blobs":                          # the surface breathes: smooth noise over the sphere, in film time
            nz = t.ng.nodes.new("ShaderNodeTexNoise"); nz.noise_dimensions = "4D"; nz.inputs["Scale"].default_value = 0.9; nz.inputs["Detail"].default_value = 0.0
            t.ng.links.new(t.math("ADD", t.attr("loc", "FLOAT_VECTOR"), t.attr("seed", "FLOAT_VECTOR"), "ShaderNodeVectorMath"), nz.inputs["Vector"])
            now = t.math("ADD", t.node("GeometryNodeInputSceneTime", "Frame"), float(a.t0)); t.ng.links.new(t.math("MULTIPLY", now, 0.45 / fps), nz.inputs["W"])
            size = t.math("MULTIPLY", t.math("SUBTRACT", nz.outputs[0], 0.5), t.math("MULTIPLY", t.live("r"), 0.16))      # about 2 % of the radius, 4 % at most
            geo = t.node("GeometryNodeSetPosition", "Geometry", Geometry=geo, Offset=t.math("SCALE", t.attr("loc", "FLOAT_VECTOR"), size, "ShaderNodeVectorMath"))
        mat = (None if g.colls else flash(g.id) if g.kind == "glows" else liquid(g.id, g.g["alpha"]) if g.kind == "blobs" else organic(g.id, "mcol") if g.kind == "mols"
               else organic(g.id, rough=0.22, glow=0.7) if g.kind == "electrons" else organic(g.id))
    if g.kind in ("blobs", "links", "glows") or g.colls: ob.visible_shadow = False           # the light must reach what is inside
    t.finish(ob, geo, mat); g.ob = ob
    if g.kind == "mols" and not g.colls: g.r = g.r * K
    # EEVEE blurs a deforming mesh only if it sees that the object is animated
    ob["tick"] = 0.0; ob.keyframe_insert('["tick"]', frame=0)

def load(f, fr):
    """Put data frame f (and the steps to its neighbours) on the meshes as scene frame fr."""
    for g in groups + SWARMS:
        if g.colls: f = fr - frames[0]          # these were worked out for this part's own frames
        me = g.ob.data; p, pb, pf, r, rb, rf = g.window(f)
        if HELD: pb, pf, rb, rf = pb * 0, pf * 0, rb * 0, rf * 0
        for k, v in (("p", p), ("p_", pb), ("p+", pf)): set_attr(me, k, "FLOAT_VECTOR", np.float32(v))
        for k, v in (("r", r), ("r_", rb), ("r+", rf), ("F", np.full(g.P, fr))): set_attr(me, k, "FLOAT", np.float32(v))
        set_attr(me, "col", "FLOAT_VECTOR", np.float32(g.at(g.col, f)))
        me.vertices.foreach_set("co", np.float32(p).ravel())
        if g.quat is not None:
            for k, d in (("q", 0), ("q_", -1), ("q+", 1)): set_attr(me, k, "QUATERNION", np.float32(g.at(g.quat, f if HELD else f + d)))
        me.update()

for g in groups: build(g)

# ---- the solution ------------------------------------------------------------------
DRY = any(s["clip"] == meta["name"] and s.get("dry") for s in spec["steps"])      # its solvent evaporates: more of it, and larger
ENV = film_env.Env(a, sc, cam, centre, DIST, span, total, organic, copies=COPIES * (2 if DRY else 1), size=max(K, DRY_SOLVENT if DRY else MIN_SOLVENT))

def solute(f, cap=2500):
    """Spheres (centre, radius) that stand for the subject when the solvent makes room: every blob, and every n-th other item."""
    C, R = [], []
    for g in groups:
        if g.kind in ("links", "electrons", "glows"): continue
        p, r = g.at(g.pos, f), g.at(g.r, f); n = 1 if g.kind == "blobs" else max(1, math.ceil(sum(h.P for h in groups) / cap))
        ok = r[::n] > 0; C.append(p[::n][ok]); R.append(r[::n][ok] * (3.5 if g.kind == "mols" else 1.04 if g.kind == "blobs" else 1.0))
    return np.concatenate(C), np.concatenate(R)

class Ghost:            # stands in for one of film_env's solvent or speck objects while it works out where they are
    def keyframe_insert(s, *_, **__): pass

class Swarm(Group):
    """film_env's solvent or specks as one point cloud that rides with the camera: 1,700 moving objects would cost 2 s a frame."""
    def __init__(s, id_, obs):
        s.g, s.id, s.kind, s.K, s.M, s.P = {}, id_, "mols", 1, len(obs), len(obs); s.track = []; s.ghosts = []; meshes = []
        for ob in obs:
            if ob.data not in meshes: meshes.append(ob.data)
            q = Ghost(); q.scale = tuple(ob.scale); q.rotation_quaternion = (1, 0, 0, 0); s.ghosts.append(q)
        s.species = [meshes.index(ob.data) for ob in obs]; s.colls = []; s.col = np.ones((1, s.P, 3), np.float32)
        for ob in obs: bpy.data.objects.remove(ob)
        for k, me in enumerate(meshes):
            co = bpy.data.collections.new("%s%d" % (id_, k)); co.objects.link(bpy.data.objects.new("%s%d" % (id_, k), me)); s.colls.append(co)
    def record(s): s.track.append([(*q.location, *q.rotation_quaternion, q.scale[0]) for q in s.ghosts])
    def finish(s):
        A_ = np.float32(s.track); s.pos, s.quat, s.r = A_[..., :3], A_[..., 3:7], A_[..., 7]; s.T = len(A_); build(s); s.ob.parent = cam
SWARMS = [Swarm("solvent", ENV.sol_obs), Swarm("specks", ENV.speck_obs)]
ENV.sol_obs, ENV.speck_obs = (w_.ghosts for w_ in SWARMS)

def clear(x, size, Mi):
    """1 for a solvent molecule in open water, easing to 0 as it comes to the subject or in front of it."""
    M = np.array(Mi); S = (SOL[0] @ M[:3, :3].T + M[:3, 3]) * [1, 1, -1]; S, R, x = np.float32(S), np.float32(SOL[1]), np.float32(x)
    out = np.ones(len(x), np.float32); ease = lambda u: (lambda c: c * c * (3 - 2 * c))(np.clip(u, 0, 1))
    for k in range(0, len(x), 256):
        q = x[k:k + 256, None]; d = np.sqrt(((q - S[None]) ** 2).sum(2)) - R - 1.5 * size
        z = np.maximum(q[..., 2], 1.0); sc_ = S[None, :, 2] / z
        s_ = np.hypot(q[..., 0] * sc_ - S[None, :, 0], q[..., 1] * sc_ - S[None, :, 1]) - R - 1.5 * size * sc_
        s_ = np.where(q[..., 2] < S[None, :, 2], s_, 9.0)
        out[k:k + 256] = ease(np.minimum(d / 0.5, s_ / 0.3).min(1))
    return out
ENV.clear = clear
if a.height < 1000: ee.volumetric_tile_size = "2"      # less defocus than in the close shots: in a small draft the haze's own grid would show

def glide_needed():
    """How far the camera must truck so that every item is out of frame at a cut, as a multiple of the solvent's travel."""
    far = 0.0
    for f in (data(0), data(total - 1)):
        for g in groups:
            p, r = g.at(g.pos, f), g.at(g.r, f) * (4 if g.kind == "mols" else 1); ok = r > 0
            if ok.any(): far = max(far, float((np.abs(p[ok, 0]) + r[ok] + 1.05 * tan_h * (DIST + 0.1 * np.abs(p[ok, 0]) + p[ok, 1])).max()))
    return far / ENV.look["truck"]
ENV.reach = max(ENV.reach, glide_needed())
print("MESO %s: %.3f units per A, %d drawn items, glide x%.2f" % (meta["name"], K, sum(g.M for g in groups), ENV.reach))

# ---- electrons light what they pass, as in anim.py; a flash does too; a liquid body glows faintly from within ---------
lamps = []
for g in groups:
    if g.kind not in ("electrons", "blobs", "glows"): continue
    for n in range(g.P):
        c = pt.srgb(RADICAL) if g.kind == "electrons" else tuple(g.col[0, n]) if g.kind == "glows" else [0.5 + 0.5 * x / max(g.col[0, n]) for x in g.col[0, n]]
        ld = bpy.data.lights.new("inner", "POINT"); ld.color = c; ld.shadow_soft_size = 0.15 if g.kind == "electrons" else 1.0; ld.use_shadow = False
        lo = bpy.data.objects.new("inner", ld); sc.collection.objects.link(lo); lamps.append((g, n, lo))

frames = range(total) if a.still < 0 else [a.still]
for fr in frames:
    f = data(fr); SOL = solute(f)
    cv = cam_vec.copy(); cv.rotate(Quaternion(Vector((0, 0, 1)), math.radians(a.orbit) * (ENV.orbit_progress(fr) - 0.5)))
    cam.location = centre + cv; cam.rotation_quaternion = (-cv).to_track_quat("-Z", "Y"); cam.keyframe_insert("rotation_quaternion", frame=fr)
    ENV.frame(fr, {}, centre)
    for w_ in SWARMS: w_.record()
    cd.dof.aperture_fstop = 0.12 + (FSTOP - 0.12) * film_env.sstep(ENV.rest(ENV.tg(fr))); cd.dof.keyframe_insert("aperture_fstop", frame=fr)
    for g, n, lo in lamps:
        p, *_, = g.window(f); r = float(g.at(g.r, f)[n])
        lo.location = p[n]; lo.keyframe_insert("location", frame=fr); lo.data.energy = ELECTRON_LIGHT * (r / 0.30) ** 2 if g.kind == "electrons" else (BLOB_GLOW if g.kind == "blobs" else FLASH_LIGHT) * r * r; lo.data.keyframe_insert("energy", frame=fr)

for w_ in SWARMS: w_.finish()

out_dir = a.out + "_frames"; os.makedirs(out_dir, exist_ok=True)
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGB"
if a.still >= 0:
    load(data(a.still), a.still); sc.frame_set(a.still); sc.render.filepath = a.out + "_still.png"
    bpy.ops.render.render(write_still=True); print("STILL", a.out + "_still.png")
else:
    def step(scene, *_):
        fr = scene.frame_current                    # the motion blur's in-between times keep the frame that is loaded
        if scene.frame_subframe == 0: load(data(fr), fr)
    bpy.app.handlers.frame_change_pre.append(step)
    sc.render.filepath = os.path.join(out_dir, "####")
    bpy.ops.render.render(animation=True)
    print("FRAMES", out_dir, total)
