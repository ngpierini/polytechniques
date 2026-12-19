# anim.py with the FRP camera fit (Blender).
#   blender -b -P scripts/blender/mech_frp_render.py -- <same arguments as anim.py>
# anim.py is shared and is not edited: this swaps common.camera for one that uses
# mech_frp_fit.fit (atom radii + radical embers, 64 px clear on every side over
# the --orbit sweep and the --dolly push-in, centred on the projected extents),
# then runs anim.py unchanged.
# Needed change in common.camera / anim.py: pad by atom radius and ember, fit
# the whole orbit, and centre on projected extents.
import sys, os, json, runpy
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import bpy, common
import numpy as np
from mathutils import Vector
from mech_frp_fit import pads, fit

argv = sys.argv[sys.argv.index("--") + 1:]
opt = lambda k, d: float(argv[argv.index(k) + 1]) if k in argv else d
ORBIT, DOLLY = opt("--orbit", 14.0), opt("--dolly", 0.10)
CLIP = json.load(open(argv[argv.index("--clip") + 1]))

def camera(points, direction=(0.2, -1.0, 0.45), lens=70, margin=1.12, dof=None):
    sc = bpy.context.scene
    X, r = pads(CLIP["states"])
    c, dist, _ = fit(X, r, np.array(direction, float), ORBIT, sc.render.resolution_x, sc.render.resolution_y, lens)
    dist /= max(1e-6, 1 - DOLLY)                 # anim.py ends the clip DOLLY closer than it starts
    d = Vector(direction).normalized(); centre = Vector(c)
    cd = bpy.data.cameras.new("cam"); cd.lens = lens; cd.sensor_fit = "AUTO"
    cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
    cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = (-d).to_track_quat("-Z", "Y")
    cam.location = centre + d * dist
    if dof:
        cd.dof.use_dof = True; cd.dof.focus_distance = dist; cd.dof.aperture_fstop = dof
    return cam, centre, dist

common.camera = camera
runpy.run_path(os.path.join(D, "anim.py"), run_name="__main__")
