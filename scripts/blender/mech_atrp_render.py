# Blender driver for the ATRP clips: runs anim.py unchanged, but first refits its
# camera so whole atoms stay in frame across the entire camera orbit.
#   blender -b -P scripts/blender/mech_atrp_render.py -- <the usual anim.py arguments>
#
# Why: anim.py's pt.camera(margin=1.08) fits atom CENTRES at the mid-orbit pose only,
# so an end atom's sphere and the ends that swing toward the lens
# during --orbit were cut at the frame edge. Wanted in anim.py/common.py: this same
# fit (sphere radius added, every orbit angle sampled); then this file can go.
import sys, os, math, runpy
import bpy
from mathutils import Vector, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import common

argv = sys.argv[sys.argv.index("--") + 1:]
ORBIT = float(argv[argv.index("--orbit") + 1]) if "--orbit" in argv else 14.0   # anim.py's default
R_ATOM = 0.50                    # largest drawn ball-and-stick radius in these clips (anim.py BS: Cu 0.50, Br 0.42 A)
MARGIN = float(os.environ.get("MECH_MARGIN", 1.06))   # edge margin beyond the sphere (end-group: 1.12)
_camera = common.camera

def camera(points, direction=(0.2, -1.0, 0.45), lens=70, margin=1.12, dof=None):
    cam, centre, _ = _camera(points, direction, lens, margin, dof)
    rot = cam.rotation_quaternion.to_matrix(); right, up = rot.col[0], rot.col[1]
    d = Vector(direction).normalized(); sc = bpy.context.scene
    tan_h = 18 / lens; tan_v = tan_h / (sc.render.resolution_x / sc.render.resolution_y)
    dist = 0
    for k in range(13):          # the camera orbits about world Z == the atoms turning the other way
        Rz = Matrix.Rotation(-math.radians(ORBIT * (k / 12 - 0.5)), 3, "Z")
        for p in points:
            v = Rz @ (p - centre); x, y, z = v.dot(right), v.dot(up), v.dot(d)
            dist = max(dist, (abs(x) + R_ATOM) * MARGIN / tan_h + z, (abs(y) + R_ATOM) * MARGIN / tan_v + z)
    cam.location = centre + d * dist
    if dof: cam.data.dof.focus_distance = dist
    print("mech_atrp_render: camera distance %.1f A (orbit %g deg)" % (dist, ORBIT))
    return cam, centre, dist

common.camera = camera
runpy.run_path(os.path.join(HERE, "anim.py"), run_name="__main__")
