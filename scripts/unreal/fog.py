# blender -b -P fog.py -- <name> <flask centre z> [neck radius] [scale] [x y] [bench z]: smoke simulation of the fog that spills from an open liquid-nitrogen Dewar.
# Fog is room moisture condensed by the cold boil-off; that air is denser than the room's, so it climbs over the rim and falls. Writes <name>/fog.vdb in Unreal's axes (cm)
import bpy, sys, os, glob, math, numpy as np, openvdb as vdb
a_ = sys.argv[sys.argv.index("--") + 1:]; N = a_[0]; FZ, NECK, K, X0, Y0, Z0 = [float(q) for q in a_[1:] + ["1.05", "1", "0", "0", "-7.6"][len(a_) - 2:]]; D = os.path.join(os.environ.get("UE_DIA", os.path.expanduser("~/films/unreal/dia")), N); C = os.path.join(D, "fogcache"); BZ = -7.6; END = 110
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.frame_start, sc.frame_end = 1, END; sc.gravity = (0, 0, -9.81)
def fluid(o, kind): bpy.context.view_layer.objects.active = o; m = o.modifiers.new("f", "FLUID"); m.fluid_type = kind; return {"DOMAIN": m.domain_settings, "FLOW": m.flow_settings, "EFFECTOR": m.effector_settings}[kind] if kind != "NONE" else None
def lathe(prof, n=96):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); v = [(r * math.cos(t), r * math.sin(t), z) for r, z in prof for t in a]; k = len(prof); me = bpy.data.meshes.new("l"); me.from_pydata(v, [], [(i * n + j, i * n + (j + 1) % n, ((i + 1) % k) * n + (j + 1) % n, ((i + 1) % k) * n + j) for i in range(k) for j in range(n)]); o = bpy.data.objects.new("l", me); sc.collection.objects.link(o); return o
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, BZ + 6.5)); dom = bpy.context.object; dom.scale = (24, 20, 13); bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
d = fluid(dom, "DOMAIN"); d.domain_type = "GAS"; d.resolution_max = 110; d.cache_directory = C; d.cache_type = "ALL"; d.cache_data_format = "OPENVDB"; d.cache_frame_start, d.cache_frame_end = 1, END
d.alpha = -9.0; d.beta = 0; d.vorticity = .35; d.use_adaptive_domain = False; d.use_noise = False; d.use_dissolve_smoke = True; d.dissolve_speed = 110; d.use_dissolve_smoke_log = True
for s in ("front", "back", "left", "right", "top"): setattr(d, "use_collision_border_" + s, False)
d.use_collision_border_bottom = True
e = fluid(lathe([(.01, BZ - .5), (4.85, BZ - .5), (4.85, BZ + 7.3), (.01, BZ + 7.3)]), "EFFECTOR"); e.effector_type = "COLLISION"
bpy.ops.mesh.primitive_uv_sphere_add(radius=3.05, location=(0, 0, FZ), segments=64, ring_count=32); fluid(bpy.context.object, "EFFECTOR").effector_type = "COLLISION"
bpy.ops.mesh.primitive_cylinder_add(radius=NECK, depth=6, location=(0, 0, FZ + 5.6)); fluid(bpy.context.object, "EFFECTOR").effector_type = "COLLISION"
s = fluid(lathe([(3.0, BZ + 7.35), (4.3, BZ + 7.35), (4.3, BZ + 7.95), (3.0, BZ + 7.95)]), "FLOW"); s.flow_type = "SMOKE"; s.flow_behavior = "INFLOW"; s.density = 1; s.temperature = 0; s.use_initial_velocity = True; s.velocity_normal = 1.2; s.velocity_coord = (0, 0, 1.0)
with bpy.context.temp_override(scene=sc, active_object=dom, object=dom): bpy.ops.fluid.bake_all()
f = sorted(glob.glob(C + "/data/*.vdb"))[-1]; g = next(x for x in vdb.readAllGridMetadata(f)); names = [x.name for x in vdb.readAllGridMetadata(f)]; print("GRIDS", names)
g = vdb.read(f, "density"); lo, hi = g.evalActiveVoxelBoundingBox(); A = np.zeros([hi[i] - lo[i] + 1 for i in range(3)], np.float32); g.copyToArray(A, ijk=lo); h = 24 / 110
print("FOG", A.shape, "max %.2f filled %.3f" % (A.max(), (A > .02).mean()), "transform", g.transform.voxelSize(), g.transform.indexToWorld((0, 0, 0)))
o = np.array(lo) * h + (-12, -10, BZ); print("FROM", o, "TO", o + np.array(A.shape) * h)
import json; json.dump(dict(voxel=h * K, dense=K ** -2.5, min=[float(X0 + o[0] * K), float(-(Y0 + (o[1] + A.shape[1] * h) * K)), float(Z0 + (o[2] - BZ) * K)], res=A.shape), open(D + "/fog.json", "w")); np.save(D + "/fog.npy", A)
out = vdb.FloatGrid(); out.copyFromArray(np.ascontiguousarray(A[:, ::-1])); out.name = "density"; out.gridClass = vdb.GridClass.FOG_VOLUME; vdb.write(D + "/fog.vdb", grids=[out])
