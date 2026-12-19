# Render a mechanism clip (from molecules.py) as an animation on a dark stage.
#
#   blender -b -P scripts/blender/anim.py -- --clip step.anim.json --out <dir>/<name> [--fps 30 --width 1280 --height 720]
#   then: py -3 scripts/blender/encode.py <dir>/<name>     (WebM + MP4 + poster)
#
# Every atom keeps its identity through the clip and moves by smooth (eased)
# interpolation between force-field-optimised states. Bonds are drawn from the
# union of all states with their order interpolated, so a forming bond grows in,
# a breaking bond thins away, and a C=C turning single loses its second stick.
# An unpaired electron is a small glowing amber bead on the radical atom,
# placed along its singly-occupied orbital (normal to the plane of a planar
# radical centre, opposite the substituents otherwise).
#
# Frames go to <out>_frames/####.png; encode.py turns them into video.

import bpy, sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as pt
from mathutils import Vector

a = pt.args(lambda ap: (ap.add_argument("--clip", required=True), ap.add_argument("--fps", type=int, default=30),
                        ap.add_argument("--orbit", type=float, default=8.0, help="degrees of slow camera orbit over the clip"),
                        ap.add_argument("--still", type=int, default=-1, help="render only this frame (preview)")))
if a.width == 1600 and a.height == 900: a.width, a.height = 1280, 720
clip = json.load(open(a.clip))
ids, states = clip["ids"], clip["states"]
holds, moves = clip["holds"], clip["moves"]

# ---- timeline --------------------------------------------------------------
fps = a.fps
segments = []   # (kind, k, frames)
for k in range(len(states)):
    segments.append(("hold", k, max(1, round(holds[k] * fps))))
    if k < len(moves): segments.append(("move", k, max(1, round(moves[k] * fps))))
total = sum(f for _, _, f in segments)

def ease(t):  # smootherstep: zero velocity and acceleration at both ends
    return t * t * t * (t * (t * 6 - 15) + 10)

def state_at(frame):
    f = frame
    for kind, k, n in segments:
        if f < n:
            return (k, k, 0.0) if kind == "hold" else (k, k + 1, ease(f / n))
        f -= n
    return (len(states) - 1, len(states) - 1, 0.0)

def pos(st, i):
    v = st["atoms"].get(i)
    return Vector(v[1:4]) if v else None

def lerp(u, v, t): return u + (v - u) * t

# ---- scene -----------------------------------------------------------------
sc = pt.scene(a, transparent=False)
sc.render.engine = "BLENDER_EEVEE"
ee = sc.eevee
for attr, val in (("taa_render_samples", max(16, a.samples)), ("use_raytracing", True), ("use_shadows", True)):
    try: setattr(ee, attr, val)
    except Exception: pass
sc.render.fps = fps
sc.frame_start, sc.frame_end = 0, total - 1

# Dark stage: a deep slate radial falloff. Works framed on either site theme.
w = sc.world; nt = w.node_tree; nt.nodes.clear()
outn = nt.nodes.new("ShaderNodeOutputWorld")
bg = nt.nodes.new("ShaderNodeBackground"); bg.inputs[1].default_value = 1.0
lp = nt.nodes.new("ShaderNodeLightPath")
mix = nt.nodes.new("ShaderNodeMixShader")
env = nt.nodes.new("ShaderNodeBackground"); env.inputs[0].default_value = (0.75, 0.8, 0.9, 1); env.inputs[1].default_value = 0.6
bg.inputs[0].default_value = (*pt.srgb("#1d212b"), 1)   # lifted slate stage
nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
nt.links.new(env.outputs[0], mix.inputs[1]); nt.links.new(bg.outputs[0], mix.inputs[2])
nt.links.new(mix.outputs[0], outn.inputs[0])

STAGE = dict(pt.PALETTE); STAGE["C"] = "#8f98ad"   # lifted slate: reads on the dark stage
# clip["faded"]: spectator atoms modelled in full but dimmed (e.g. the PCy3
# cyclohexyls of a Grubbs catalyst) so the eye stays on the reacting centre.
FADED = set(clip.get("faded", []))
def amat(el, faded=False):
    if faded: return pt.material("faded_" + el, "#4d5566" if el != "H" else "#6b7383", 0.55, 0.0)
    return pt.material("stage_" + el, STAGE.get(el, "#b8bec9"), 0.3 if el == "C" else 0.38, 0.35)
coll = pt.collection("clip")

atoms = {}
for i in ids:
    el = clip["elements"][i]
    ob = pt.sphere(coll, Vector((0, 0, 0)), pt.RADIUS.get(el, 0.45), amat(el, i in FADED))
    atoms[i] = ob

bond_keys = []
for st in states:
    for x, y, _ in st["bonds"]:
        k = tuple(sorted((x, y)))
        if k not in bond_keys: bond_keys.append(k)
def order(st, k):
    for x, y, o in st["bonds"]:
        if tuple(sorted((x, y))) == k: return o
    return 0.0

bm = pt.material("stage_bond", "#aab2c2", 0.42, 0.15)
bmf = pt.material("faded_bond", "#4a5160", 0.55, 0.0)
sticks = {k: [pt.cylinder(coll, Vector((0, 0, 0)), Vector((0, 0, 1)), 1, bmf if (k[0] in FADED and k[1] in FADED) else bm) for _ in range(3)] for k in bond_keys}

def stick_params(o):
    # (r_centre, r_side, side_offset) as continuous functions of bond order
    pts_ = [(0, (0, 0, 0.12)), (1, (0.12, 0, 0.12)), (1.5, (0.11, 0.05, 0.17)), (2, (0, 0.085, 0.12)), (3, (0.075, 0.075, 0.17))]
    o = max(0, min(3, o))
    for (o0, p0), (o1, p1) in zip(pts_, pts_[1:]):
        if o <= o1:
            t = (o - o0) / (o1 - o0) if o1 > o0 else 0
            return tuple(u + (v - u) * t for u, v in zip(p0, p1))
    return pts_[-1][1]

rad_mat = pt.material("radical", "#f2a93b", 0.2, 0.0, emission=("#f2a93b", 2.2))   # amber, not blown to white
radical_obs = {i: pt.sphere(coll, Vector((0, 0, 0)), 0.16, rad_mat) for i in ids}

def neighbours(st, i):
    return [y if x == i else x for x, y, _ in st["bonds"] if i in (x, y)]

def orbital_dir(st, i, P):
    nb = [P[j] - P[i] for j in neighbours(st, i) if j in P]
    if not nb: return Vector((0, 0, 1))
    s = sum((v.normalized() for v in nb), Vector())
    if len(nb) >= 2:
        n = nb[0].cross(nb[1])
        if n.length > 1e-6 and s.length < 0.6:  # planar (sp2) centre: the p orbital
            return n.normalized()
    return (-s).normalized() if s.length > 1e-6 else Vector((0, 0, 1))

# ---- camera framing over every state --------------------------------------
allpts = [Vector(st["atoms"][i][1:4]) for st in states for i in st["atoms"]]
cam, centre, dist = pt.camera(allpts, (0.25, -1.0, 0.5), lens=55, margin=1.06)
cam_dir0 = (cam.location - centre)
lo, hi = pt.bounds(allpts); pt.three_point(centre, (hi - lo).length, key=0.9)

def key(ob, frame, loc=None, scale=None, rot=None):
    if loc is not None: ob.location = loc; ob.keyframe_insert("location", frame=frame)
    if scale is not None: ob.scale = scale; ob.keyframe_insert("scale", frame=frame)
    if rot is not None:
        ob.rotation_mode = "QUATERNION"; ob.rotation_quaternion = rot; ob.keyframe_insert("rotation_quaternion", frame=frame)

frames = range(total) if a.still < 0 else [a.still]
for fr in frames:
    k0, k1, t = state_at(fr)
    s0, s1 = states[k0], states[k1]
    P, vis = {}, {}
    for i in ids:
        p0, p1 = pos(s0, i), pos(s1, i)
        if p0 is None and p1 is None: continue
        P[i] = lerp(p0 or p1, p1 or p0, t)
        vis[i] = (1.0 if p0 else 0.0) * (1 - t) + (1.0 if p1 else 0.0) * t
    for i, ob in atoms.items():
        r = pt.RADIUS.get(clip["elements"][i], 0.45)
        key(ob, fr, loc=P.get(i, Vector((0, 0, -999))), scale=(ob.scale.x if False else (r * vis.get(i, 0),) * 3))
    for kb, cyls in sticks.items():
        x, y = kb
        o = order(s0, kb) * (1 - t) + order(s1, kb) * t
        rc, rs, off = stick_params(o)
        if x not in P or y not in P: rc = rs = 0
        pa, pb = P.get(x, Vector()), P.get(y, Vector())
        d = pb - pa
        # side-stick offset direction: in the plane of a neighbour of x
        st = s0 if t < 0.5 else s1
        ref = next((P[j] for j in neighbours(st, x) if j != y and j in P), None) or next((P[j] for j in neighbours(st, y) if j != x and j in P), None)
        perp = (ref - pa) if ref is not None else Vector((0, 0, 1))
        perp = (perp - d.normalized() * perp.dot(d.normalized())) if d.length > 1e-6 else Vector((0, 0, 1))
        perp = perp.normalized() if perp.length > 1e-6 else Vector((0, 0, 1))
        q = Vector((0, 0, 1)).rotation_difference(d) if d.length > 1e-6 else None
        for n_, (r_, sgn) in enumerate(((rc, 0), (rs, 1), (rs if o > 2.5 else 0, -1))):
            shift = perp * off * sgn if n_ else Vector()
            key(cyls[n_], fr, loc=(pa + pb) / 2 + shift, scale=(r_, r_, d.length if r_ > 0 else 0.0), rot=q or cyls[n_].rotation_quaternion)
    for i, ob in radical_obs.items():
        w0 = 1.0 if i in s0["radicals"] else 0.0
        w1 = 1.0 if i in s1["radicals"] else 0.0
        wv = w0 * (1 - t) + w1 * t
        if i in P and wv > 0.001:
            dirv = orbital_dir(s0 if w0 >= w1 else s1, i, P)
            key(ob, fr, loc=P[i] + dirv * 0.85, scale=(0.16 * wv,) * 3)
        else:
            key(ob, fr, loc=Vector((0, 0, -999)), scale=(0, 0, 0))
    # slow orbit
    ang = math.radians(a.orbit) * (fr / max(1, total - 1) - 0.5)
    rot = Vector((0, 0, 1))
    cdir = cam_dir0.copy(); cdir.rotate(__import__("mathutils").Quaternion(rot, ang))
    cam.location = centre + cdir
    cam.rotation_quaternion = (-cdir).to_track_quat("-Z", "Y")
    cam.keyframe_insert("location", frame=fr); cam.keyframe_insert("rotation_quaternion", frame=fr)

# linear interpolation between baked keys (they are already eased)
for ob in bpy.data.objects:
    ad = ob.animation_data
    if ad and ad.action:
        try:
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
        except AttributeError:
            pass

out_dir = a.out + "_frames"
os.makedirs(out_dir, exist_ok=True)
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGB"
if a.still >= 0:
    sc.frame_set(a.still); sc.render.filepath = a.out + "_still.png"
    bpy.ops.render.render(write_still=True); print("STILL", a.out + "_still.png")
else:
    sc.render.filepath = os.path.join(out_dir, "####")
    bpy.ops.render.render(animation=True)
    print("FRAMES", out_dir, total)
