# anim.py with framing that allows for atom size, for the RAFT clips.
#   blender -b -P scripts/blender/mech_raft_render.py -- <same arguments as anim.py>
# anim.py frames atom CENTRES with a 1.08 margin around their 3D bounding-box
# centre, so atoms at the edge are cut in half and a clip whose bulk is off
# centre sits low or high in the frame. This wrapper swaps in a camera fit
# that (1) pads each atom centre by its drawn size - PAD_ATOM for a plain atom
# (anim.py's largest ball-and-stick radius here is S 0.36 A), PAD_RAD for an
# atom that is a radical in that state (its ember sits 1.0 A out with a 0.33 A
# halo); (2) centres on the projected extents, not the 3D box; (3) fits every
# camera angle of the --orbit sweep and the start of the --dolly push-in.
# Then it runs anim.py unchanged (anim.py now draws ball-and-stick and
# double bonds itself, so the old source patches are gone).
# Needed change in anim.py/common.py: the same three things in pt.camera.
import sys, os, math, json
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import bpy, common
from mathutils import Vector, Quaternion

PAD_ATOM, PAD_RAD, MARGIN = 0.5, 1.35, 1.04
argv = sys.argv[sys.argv.index("--") + 1:]
opt = lambda k, d: float(argv[argv.index(k) + 1]) if k in argv else d
ORBIT, DOLLY = opt("--orbit", 14.0), opt("--dolly", 0.10)

def camera(points, direction=(0.2, -1.0, 0.45), lens=70, margin=1.12, dof=None):
    sc = bpy.context.scene
    clip = json.load(open(argv[argv.index("--clip") + 1]))
    pads = [PAD_RAD if i in st["radicals"] else PAD_ATOM for st in clip["states"] for i in st["atoms"]]
    assert len(pads) == len(points), "anim.py's camera points no longer match the clip's atoms"
    units = [Vector(v) for v in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    pts = [p + u * r for p, r in zip(points, pads) for u in units]
    lo, hi = common.bounds(pts); centre = (lo + hi) / 2
    d0 = Vector(direction).normalized()
    aspect = sc.render.resolution_x / sc.render.resolution_y
    tan_h = 36 / 2 / lens; tan_v = tan_h / aspect
    axes = lambda d: (lambda r: (r.col[0], r.col[1]))((-d).to_track_quat("-Z", "Y").to_matrix())
    right, up = axes(d0)
    xs = [(p - centre).dot(right) for p in pts]; ys = [(p - centre).dot(up) for p in pts]
    centre = centre + right * (max(xs) + min(xs)) / 2 + up * (max(ys) + min(ys)) / 2
    dist = 0
    for k in (-1, -0.5, 0, 0.5, 1):              # the orbit sweep anim.py applies about z
        d = d0.copy(); d.rotate(Quaternion(Vector((0, 0, 1)), math.radians(ORBIT) * k / 2)); r_, u_ = axes(d)
        for p in pts:
            v = p - centre; x, y, z = v.dot(r_), v.dot(u_), v.dot(d)
            dist = max(dist, abs(x) * MARGIN / tan_h + z, abs(y) * MARGIN / tan_v + z)
    dist /= max(1e-6, 1 - DOLLY)                  # anim.py ends the clip DOLLY closer than it starts
    cd = bpy.data.cameras.new("cam"); cd.lens = lens; cd.sensor_fit = "AUTO"
    cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
    cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = (-d0).to_track_quat("-Z", "Y")
    cam.location = centre + d0 * dist
    if dof:
        cd.dof.use_dof = True; cd.dof.focus_distance = dist; cd.dof.aperture_fstop = dof
    print("RAFT-CAMERA centre", tuple(round(c, 2) for c in centre), "dist", round(dist, 2))
    return cam, centre, dist

common.camera = camera
ANIM = os.path.join(D, "anim.py")
exec(compile(open(ANIM, encoding="utf-8").read(), ANIM, "exec"), {"__name__": "__main__", "__file__": ANIM})
