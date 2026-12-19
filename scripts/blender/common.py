# Shared look for every PolyTechniques Blender render, so a set made by
# different scripts reads as one family of images.
#
# Import from a model script with:
#     import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
#     import common as pt
#
# Conventions every script follows:
#   * Geometry in angstroms, built from real bond lengths/angles/torsions (or
#     the physics the figure is about); state the source in a header comment.
#   * Transparent background: renders sit on the light (#ffffff card) and the
#     dark (#1f1e24 card) theme alike, so nothing in a render may rely on a
#     backdrop colour for contrast.
#   * Output both <out>.png (for review) and <out>.webp (what the site loads).

import bpy, math, sys, argparse
from mathutils import Vector

BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"

def args(extra=None):
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="output path WITHOUT extension")
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--height", type=int, default=900)
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--seed", type=int, default=7)
    if extra: extra(ap)
    return ap.parse_args(argv)

# ---- palette ---------------------------------------------------------------
# Muted, theme-neutral atom colours (CPK-derived, desaturated) plus the site's
# accent hues for highlighting. Hex values are sRGB, as written in style.css.
PALETTE = {
    "C": "#5d6679",   # slate: reads on both #ffffff and #1f1e24 cards
    "H": "#eef1f5",   # porcelain
    "O": "#d65a4a",   # brick
    "N": "#4f7fdc",   # site blue family
    "F": "#8fc79a",   # sage
    "Cl": "#5fb36b",
    "S": "#e0b84a",
    "Si": "#c9a46a",
    "Br": "#b5653a",   # rust
    "Cu": "#c8865a",   # copper
    "Ru": "#3f9c9c",   # teal
    "P": "#e39a4f",    # tangerine
    "bond": "#a3abb9",
    "primary": "#2563eb", "primary_dark": "#5b8def",
    "accent": "#0b7954", "accent_dark": "#37c98f",
    "violet": "#8a4fb0", "amber": "#f2b84b", "danger": "#b83b3b",
}
RADIUS = {"C": 0.40, "H": 0.25, "O": 0.38, "N": 0.39, "F": 0.36, "Cl": 0.50, "S": 0.50, "Si": 0.55,
          "Br": 0.55, "Cu": 0.58, "Ru": 0.62, "P": 0.52}

def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

# ---- scene -----------------------------------------------------------------

def scene(a, transparent=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            if any(d.type == backend for d in prefs.devices):
                for d in prefs.devices: d.use = d.type == backend
                sc.cycles.device = "GPU"
                break
        except Exception:
            pass
    sc.cycles.samples = a.samples
    sc.cycles.use_denoising = True
    sc.render.film_transparent = transparent
    sc.render.resolution_x, sc.render.resolution_y = a.width, a.height
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.80, 0.84, 0.90, 1)
    bg.inputs[1].default_value = 0.45
    return sc

_mats = {}
def material(name, hexcol, rough=0.35, coat=0.3, metallic=0.0, emission=None, alpha=1.0):
    key = (name, hexcol, rough, coat, metallic, emission, alpha)
    if key in _mats: return _mats[key]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*srgb(hexcol), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in b.inputs: b.inputs["Coat Weight"].default_value = coat
    if emission:
        b.inputs["Emission Color"].default_value = (*srgb(emission[0]), 1)
        b.inputs["Emission Strength"].default_value = emission[1]
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
    _mats[key] = m
    return m

def atom_material(el):
    return material("atom_" + el, PALETTE.get(el, "#9aa0aa"), 0.30 if el == "C" else 0.38)

_protos = {}
def _proto(kind, mat):
    key = (kind, mat.name)
    if key in _protos: return _protos[key]
    if kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1)
    else:
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=1, depth=1)
    o = bpy.context.object; o.data.materials.append(mat); bpy.ops.object.shade_smooth()
    me = o.data; bpy.data.objects.remove(o)
    _protos[key] = me
    return me

def collection(name="model"):
    c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c); return c

def sphere(coll, pos, r, mat):
    ob = bpy.data.objects.new("s", _proto("sphere", mat)); ob.location = pos; ob.scale = (r, r, r)
    coll.objects.link(ob); return ob

def cylinder(coll, pa, pb, r, mat):
    d = pb - pa
    if d.length < 1e-6: return None
    ob = bpy.data.objects.new("c", _proto("cyl", mat))
    ob.location = (pa + pb) / 2; ob.scale = (r, r, d.length)
    ob.rotation_mode = "QUATERNION"; ob.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d)
    coll.objects.link(ob); return ob

def tube(coll, points, radius, mat, resolution=12):
    """A smooth tube through points (for coarse-grained chains)."""
    cu = bpy.data.curves.new("tube", "CURVE"); cu.dimensions = "3D"
    cu.bevel_depth = radius; cu.bevel_resolution = resolution // 3; cu.use_fill_caps = True
    sp = cu.splines.new("NURBS"); sp.points.add(len(points) - 1)
    for i, p in enumerate(points): sp.points[i].co = (p.x, p.y, p.z, 1)
    sp.order_u = 4; sp.use_endpoint_u = True; sp.resolution_u = resolution
    ob = bpy.data.objects.new("tube", cu); ob.data.materials.append(mat); coll.objects.link(ob)
    return ob

def ball_and_stick(coll, atoms, bonds, atom_scale=1.0, bond_r=0.12):
    """atoms: list of (element, Vector); bonds: list of (i, j). Bonds are split
    at the midpoint and coloured by atom, which reads better than grey sticks."""
    for el, p in atoms:
        sphere(coll, p, RADIUS.get(el, 0.4) * atom_scale, atom_material(el))
    bm = material("bond", PALETTE["bond"], 0.45, 0.1)
    for i, j in bonds:
        cylinder(coll, atoms[i][1], atoms[j][1], bond_r, bm)

def align(points, start, end, axis=(1, 0, 0)):
    """Rotate points about their centroid so the start->end direction lies
    along axis (default: image horizontal, world X). Returns new points."""
    q = (end - start).normalized().rotation_difference(Vector(axis).normalized())
    c = sum(points, Vector()) / len(points)
    return [q @ (p - c) for p in points]

# ---- camera and light ------------------------------------------------------

def bounds(points):
    lo = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    hi = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    return lo, hi

def camera(points, direction=(0.2, -1.0, 0.45), lens=70, margin=1.12, dof=None):
    """Aim along -direction at the centre of points and back off until every
    point fits in frame with the given margin."""
    sc = bpy.context.scene
    lo, hi = bounds(points); centre = (lo + hi) / 2
    d = Vector(direction).normalized()
    cd = bpy.data.cameras.new("cam"); cd.lens = lens; cd.sensor_fit = "AUTO"
    cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
    cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = (-d).to_track_quat("-Z", "Y")
    rot = cam.rotation_quaternion.to_matrix()
    right, up = rot.col[0], rot.col[1]
    aspect = sc.render.resolution_x / sc.render.resolution_y
    half_w = 36 / 2 / lens  # tan of half the horizontal field (36 mm sensor, horizontal fit when aspect>=1)
    tan_h = half_w if aspect >= 1 else half_w * aspect
    tan_v = tan_h / aspect
    dist = 0
    for p in points:
        v = p - centre
        x, y, z = v.dot(right), v.dot(up), v.dot(d)
        dist = max(dist, abs(x) * margin / tan_h + z, abs(y) * margin / tan_v + z)
    cam.location = centre + d * dist
    if dof:
        cd.dof.use_dof = True; cd.dof.focus_distance = dist; cd.dof.aperture_fstop = dof
    return cam, centre, dist

def three_point(centre, size, key=1.0):
    sc = bpy.context.scene
    def area(name, off, energy, sz, rgb):
        L = bpy.data.lights.new(name, "AREA"); L.energy = energy * key; L.size = sz; L.color = rgb
        o = bpy.data.objects.new(name, L); o.location = centre + Vector(off)
        o.rotation_mode = "QUATERNION"; o.rotation_quaternion = (-Vector(off)).normalized().to_track_quat("-Z", "Y")
        sc.collection.objects.link(o)
    s = size
    area("key", (s * 0.7, -s * 1.1, s * 1.2), 9.0 * s * s, s * 0.9, (1.0, 0.97, 0.93))
    area("fill", (-s * 1.3, -s * 0.5, s * 0.2), 2.6 * s * s, s * 1.3, (0.86, 0.91, 1.0))
    area("rim", (s * 0.1, s * 1.4, s * 0.9), 6.5 * s * s, s * 0.7, (1.0, 0.95, 0.9))

def dump_geometry(out, atoms, bonds, kind="atomistic", chains=None, stems=None, meta=None):
    """Write <out>.geom.json for scripts/blender/geometry_check.py. atoms:
    [(element, Vector)], bonds: [(i, j)], chains: ordered backbone index lists,
    stems: [(i_start, i_end)] for straight crystalline stems. For coarse models
    put the bead unit (e.g. 'one bead = one Kuhn segment, b = 1.54 nm') and the
    literature targets you built to in meta."""
    import json
    with open(out + ".geom.json", "w") as f:
        json.dump({"kind": kind,
                   "atoms": [[e, round(p.x, 4), round(p.y, 4), round(p.z, 4)] for e, p in atoms],
                   "bonds": [list(b) for b in bonds],
                   "chains": [list(c) for c in (chains or [])],
                   "stems": [list(s) for s in (stems or [])],
                   "meta": meta or {}}, f)
    print("GEOMETRY", out + ".geom.json")

def render(out):
    """Write <out>.png (review copy) and <out>.webp (site copy, quality 88)."""
    sc = bpy.context.scene
    st = sc.render.image_settings
    st.file_format = "PNG"; st.color_mode = "RGBA"
    sc.render.filepath = out + ".png"
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images["Render Result"]
    st.file_format = "WEBP"; st.color_mode = "RGBA"; st.quality = 88
    img.save_render(out + ".webp", scene=sc)
    print("RENDERED", out)
