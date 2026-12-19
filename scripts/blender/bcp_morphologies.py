# Diblock copolymer microphase morphologies, rendered headless in Blender.
#
#   blender -b -P scripts/blender/bcp_morphologies.py -- --set row    --out .../bcp-morphologies
#   blender -b -P scripts/blender/bcp_morphologies.py -- --set gyroid --out .../bcp-gyroid
#
# Phase sequence with growing minority fraction f: BCC spheres -> hexagonal
# cylinders -> double gyroid -> lamellae (Matsen & Bates, Macromolecules 29,
# 1091, 1996, SCFT phase diagram; Bates & Fredrickson, Physics Today 52(2), 32,
# 1999). Each block is drawn with a sharp interface whose minority volume
# fraction equals the f chosen inside that phase's window at ONE segregation,
# chiN = 30. Windows at chiN = 30 from Matsen, Eur. Phys. J. E 30, 361 (2009),
# Table 2 (checked in the PDF): DIS < 0.1478 < Scp < 0.1538 < S(bcc) < 0.1916
# < C < 0.3202 < G < 0.3485 < L. (chiN = 35 was suggested; rejected because
# G/L there lies between 0.3485 and 0.3374 (chiN 40), so f = 0.34 is marginal.)
#   spheres   f = 0.16  BCC (Im-3m), cubic cell a: spheres at the corners and
#             body centre, 2 per cell, R = (3f/8pi)^(1/3) a = 0.267 a
#   cylinders f = 0.28  hexagonal (p6mm) lattice, nearest-neighbour spacing d,
#             R = sqrt(f * sqrt(3)/2 / pi) d = 0.278 d; block = two
#             orthohexagonal cells (2d x sqrt(3)d) in the x-z plane, 2d along
#             the axis, which points away from the viewer (y) so the front face
#             shows the hexagonal array of cut ends. The window is centred on an
#             axis, so the front face shows that axis with its full hexagon of 6
#             neighbours (cut by the window faces); the window is a whole number
#             of cells (4 cylinders' worth), so f = 0.28 exactly.
#   gyroid    f = 0.34  double gyroid (Ia-3d), one cubic cell. Minority = the two
#             interpenetrating networks {G > t} and {G < -t} of the Schoen
#             gyroid level-set approximation G = sin x cos y + sin y cos z +
#             sin z cos x (Schoen, NASA TN D-5541, 1970; the level-set form as
#             used by Wohlgemuth et al., Macromolecules 34, 6083, 2001); t is
#             solved numerically so the two networks together fill f. In the
#             row the {G < -t} network is a 25% lighter tint of the same blue
#             (same block, two networks).
#   lamellae  f = 0.50  period L, block = 2L, slabs evenly spaced.
# Schematic choices (stated so nobody reads them as data): blocks are drawn
# at about the same size, so real domain spacings (which grow with N^(2/3))
# are not compared; interfaces are sharp (the strong-segregation picture),
# not the finite-width SCFT profile.
# Isosurfaces: Kuhn (6-tetrahedra) marching tetrahedra on a numpy grid (no
# scikit-image in Blender's Python), closed on a box a few cells outside the
# block, then cut to the block with a Boolean intersect so cut domains get
# exact flat caps (lighter blue). Smooth normals come from the analytic field
# gradient. All four blocks share one view (yaw -16, tilt 16). The double-gyroid cell
# window is shifted 1/8 period along [111] (any period-sized cube is a valid
# cell) because that window shows the network junctions whole.

import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as pt
import numpy as np
import bpy
from mathutils import Vector, Matrix

a = pt.args(lambda ap: (ap.add_argument("--set", default="row"), ap.add_argument("--res", type=int, default=0),
                       ap.add_argument("--shift", type=float, default=0.125), ap.add_argument("--yaw", type=float, default=None),
                       ap.add_argument("--tilt", type=float, default=None)))
# final views: row yaw -16 tilt 16 (res 140, 2400x700); gyroid yaw -38 tilt 30 (1300x1200)
if "--width" not in sys.argv: a.width, a.height = (2400, 700) if a.set == "row" else (1300, 1200)   # the site sizes, not common's 1600x900
if a.yaw is None: a.yaw = -16 if a.set == "row" else -38
if a.tilt is None: a.tilt = 16 if a.set == "row" else 30

# ---- marching tetrahedra -----------------------------------------------------
CUBE = np.array([(0,0,0),(1,0,0),(1,1,0),(0,1,0),(0,0,1),(1,0,1),(1,1,1),(0,1,1)])
TETS = [(0,1,2,6),(0,2,3,6),(0,3,7,6),(0,7,4,6),(0,4,5,6),(0,5,1,6)]  # Kuhn split: conforming
TEDGE = [(0,1),(0,2),(0,3),(1,2),(1,3),(2,3)]
def _eid(i, j): return TEDGE.index((min(i, j), max(i, j)))
CASES = {}
for m in range(16):
    ins = [v for v in range(4) if m >> v & 1]; out = [v for v in range(4) if v not in ins]
    if len(ins) in (1, 3):
        v = ins[0] if len(ins) == 1 else out[0]
        CASES[m] = [[_eid(v, o) for o in range(4) if o != v]]
    elif len(ins) == 2:
        (p, q), (r, s) = ins, out
        e = [_eid(p, r), _eid(p, s), _eid(q, s), _eid(q, r)]
        CASES[m] = [[e[0], e[1], e[2]], [e[0], e[2], e[3]]]
    else:
        CASES[m] = []

def isosurface(F, lo, hi, n):
    """Triangles of F = 0 (F > 0 inside) on an n^3 cell grid spanning lo..hi.
    Grid nodes sit half a cell off lo/hi so planar caps land exactly."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    h = (hi - lo) / n
    axes = [lo[k] + (np.arange(n + 4) - 1.5) * h[k] for k in range(3)]
    X, Y, Z = np.meshgrid(*axes, indexing="ij")
    P = np.stack([X, Y, Z], -1).reshape(-1, 3)
    V = F(P[:, 0], P[:, 1], P[:, 2])
    N = n + 4
    ii = np.arange(N - 1)
    I, J, K = np.meshgrid(ii, ii, ii, indexing="ij")
    base = (I * N * N + J * N + K).ravel()
    corner = [base + (c[0] * N * N + c[1] * N + c[2]) for c in CUBE]
    keys, ts = [], []
    for tet in TETS:
        g = np.stack([corner[c] for c in tet], 1)            # (M,4) node ids
        mask = ((V[g] > 0) * (1 << np.arange(4))).sum(1)
        for m, tris in CASES.items():
            if not tris: continue
            sel = g[mask == m]
            if not len(sel): continue
            for tri in tris:
                ek = []
                for e in tri:
                    p, q = TEDGE[e]
                    ek.append(np.stack([sel[:, p], sel[:, q]], 1))
                keys.append(np.stack(ek, 1))                 # (k,3,2)
    E = np.concatenate(keys)                                   # (T,3,2)
    E.sort(2)
    flat = E[..., 0].astype(np.int64) * (N ** 3) + E[..., 1]
    uniq, inv = np.unique(flat.ravel(), return_inverse=True)
    a0, a1 = uniq // (N ** 3), uniq % (N ** 3)
    f0, f1 = V[a0], V[a1]
    t = (f0 / (f0 - f1))[:, None]
    verts = P[a0] + t * (P[a1] - P[a0])
    tris = inv.reshape(-1, 3)
    # drop degenerate triangles (two vertices on the same edge never happen;
    # zero-area ones can when a node value is exactly 0)
    ok = (tris[:, 0] != tris[:, 1]) & (tris[:, 1] != tris[:, 2]) & (tris[:, 0] != tris[:, 2])
    return verts, tris[ok]

def grad(F, p, eps=1e-4):
    g = np.zeros_like(p)
    for k in range(3):
        d = np.zeros(3); d[k] = eps
        g[:, k] = (F(*(p + d).T) - F(*(p - d).T)) / (2 * eps)
    return g

# ---- fields ---------------------------------------------------------------------
def box_sdf(dims):
    def f(x, y, z):
        return np.minimum.reduce([x, dims[0] - x, y, dims[1] - y, z, dims[2] - z])
    return f

def clipped(dom, dims):
    b = box_sdf(dims)
    return lambda x, y, z: np.minimum(dom(x, y, z), b(x, y, z))

def lattice_sdf(points, R):
    pts = np.asarray(points)
    def f(x, y, z):
        d = np.full(x.shape, 1e9)
        for p in pts:
            d = np.minimum(d, (x - p[0]) ** 2 + (y - p[1]) ** 2 + (z - p[2]) ** 2)
        return R - np.sqrt(d)
    return f

def column_sdf(points, R):   # cylinder axes along y; points are (x, z)
    pts = np.asarray(points)
    def f(x, y, z):
        d = np.full(x.shape, 1e9)
        for p in pts:
            d = np.minimum(d, (x - p[0]) ** 2 + (z - p[1]) ** 2)
        return R - np.sqrt(d)
    return f

def gyroid(S, sign, t, shift=0.0):
    k = 2 * math.pi / S
    def f(x, y, z):   # shift: cell origin moved along [111] by shift * period (choice of window only)
        X, Y, Z = k * x + 2 * math.pi * shift, k * y + 2 * math.pi * shift, k * z + 2 * math.pi * shift
        G = np.sin(X) * np.cos(Y) + np.sin(Y) * np.cos(Z) + np.sin(Z) * np.cos(X)
        return (sign * G - t) / k          # roughly length units near the surface
    return f

def gyroid_threshold(f_total):
    u = np.random.default_rng(1).uniform(0, 2 * math.pi, (2_000_000, 3))
    G = np.sin(u[:, 0]) * np.cos(u[:, 1]) + np.sin(u[:, 1]) * np.cos(u[:, 2]) + np.sin(u[:, 2]) * np.cos(u[:, 0])
    return float(np.quantile(np.abs(G), 1 - f_total))

# ---- geometry -> blender --------------------------------------------------------
def domain(coll, dom, dims, res, mat, capmat, R, off, _tries=(4, -4, 8, -8)):
    """Mesh dom >= 0 closed on a box 3 cells larger than the block, then cut it
    to the block with a Boolean, so cut faces are exact planes with a clean rim."""
    dims = np.asarray(dims, float); h = dims / res; m = 3 * h
    big = box_sdf(dims + 2 * m)
    F = lambda x, y, z: np.minimum(dom(x, y, z), big(x + m[0], y + m[1], z + m[2]))
    v, t = isosurface(F, -m, dims + m, res + 6)
    used, inv = np.unique(t.ravel(), return_inverse=True)
    v = v[used]; t = inv.reshape(-1, 3)
    c = v[t].mean(1)   # outward winding: face normal along -grad F
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    flip = (n * -grad(F, c)).sum(1) < 0
    t[flip] = t[flip][:, ::-1]
    me = bpy.data.meshes.new("dom"); me.from_pydata(v.tolist(), [], t.tolist())
    me.materials.append(mat); me.materials.append(capmat)
    ob = bpy.data.objects.new("dom", me); coll.objects.link(ob)
    cm = bpy.data.meshes.new("cut")
    cv = [(x, y, z) for x in (0, dims[0]) for y in (0, dims[1]) for z in (0, dims[2])]
    cm.from_pydata(cv, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    cut = bpy.data.objects.new("cut", cm); coll.objects.link(cut)
    mod = ob.modifiers.new("cut", "BOOLEAN"); mod.operation = "INTERSECT"; mod.object = cut
    try: mod.solver = "MANIFOLD"
    except TypeError: mod.solver = "EXACT"
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    if not len(me2.polygons):   # Manifold refuses some inputs; the exact solver does not
        print("manifold solver gave nothing; using exact")
        mod.solver = "EXACT"; dg = bpy.context.evaluated_depsgraph_get()
        me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(mod); bpy.data.objects.remove(cut); ob.data = me2
    ec = np.zeros(len(me2.loops), int); me2.loops.foreach_get("edge_index", ec)
    open_edges = int((np.bincount(ec, minlength=len(me2.edges)) == 1).sum())
    if open_edges:   # a Boolean that drops part of a cap leaves a hole and a wrong volume: re-mesh at res0 +4, -4, +8, -8
        bpy.data.objects.remove(ob)
        assert _tries, "domain mesh still open after every retry"
        res0 = res - (0, 4, -4, 8, -8)[4 - len(_tries)]
        print("domain open (%d boundary edges) at res %d; retrying at %d" % (open_edges, res, res0 + _tries[0]))
        return domain(coll, dom, dims, res0 + _tries[0], mat, capmat, R, off, _tries[1:])
    ob["res"] = res
    while len(me2.materials) < 2: me2.materials.append(capmat if len(me2.materials) else mat)
    me2.materials[0] = mat; me2.materials[1] = capmat
    # cap faces: every vertex on one face of the block
    co = np.zeros(len(me2.vertices) * 3); me2.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    P = len(me2.polygons); L = len(me2.loops)
    ls = np.zeros(P, int); me2.polygons.foreach_get("loop_start", ls)
    lv = np.zeros(L, int); me2.loops.foreach_get("vertex_index", lv)
    eps = 1e-4 * dims.max(); cap = np.zeros(P, bool)
    for k in range(3):
        for bound in (0.0, dims[k]):
            on = (np.abs(co[lv, k] - bound) < eps).astype(int)
            cap |= np.minimum.reduceat(on, ls).astype(bool)
    me2.polygons.foreach_set("material_index", cap.astype(int))
    me2.polygons.foreach_set("use_smooth", ~cap)
    pn = np.zeros(P * 3); me2.polygons.foreach_get("normal", pn); pn = pn.reshape(-1, 3)
    lp = np.repeat(np.arange(P), np.diff(np.append(ls, L)))
    gn = -grad(dom, co); gn /= np.linalg.norm(gn, axis=1, keepdims=True) + 1e-12
    ln = np.where(cap[lp][:, None], pn[lp], gn[lv])
    me2.normals_split_custom_set(ln.tolist())
    me2.update()
    M = Matrix(np.vstack([np.hstack([R, np.asarray(off).reshape(3, 1)]), [0, 0, 0, 1]]).tolist())
    ob.matrix_world = M
    print("domain", P, "faces,", int(cap.sum()), "cap")
    me2.calc_loop_triangles()   # closed mesh volume (block coords) by the divergence theorem, for the audit
    tv = np.zeros(len(me2.loop_triangles) * 3, int); me2.loop_triangles.foreach_get("vertices", tv)
    T = co[tv.reshape(-1, 3)]
    ob["volume"] = float(abs(np.einsum("ij,ij->i", T[:, 0], np.cross(T[:, 1], T[:, 2])).sum()) / 6)
    return ob

# ---- geometry audit -------------------------------------------------------------
GEO = {"atoms": [], "bonds": [], "stems": [], "panels": {}}
def audit_panel(name, dims, R, off, sites, nn, doms, obs, f_target, extra=None, cross=False):
    """Lattice sites (element, block-coords point) -> world coords as rendered; bond every
    pair at the nearest-neighbour distance nn; minority fraction from the meshes and
    from the field on a 120^3 cell-centre grid inside the block."""
    o = len(GEO["atoms"]); P = np.array([p for _, p in sites], float)
    GEO["atoms"] += [(e, Vector((R @ p + off).tolist())) for (e, _), p in zip(sites, P)]
    D = np.linalg.norm(P[:, None] - P[None], axis=2)
    for i in range(len(P)):
        for j in range(i + 1, len(P)):
            if abs(D[i, j] - nn) < 1e-6 * nn and (cross or sites[i][0] == sites[j][0]): GEO["bonds"].append((o + i, o + j))
    deg = np.array([sum(1 for b in GEO["bonds"] if o + i in b) for i in range(len(P))])
    n = 120; g = [(np.arange(n) + 0.5) * dims[k] / n for k in range(3)]
    X, Y, Z = (q.ravel() for q in np.meshgrid(*g, indexing="ij"))
    inside = np.zeros(X.shape, bool)
    for dom in doms: inside |= dom(X, Y, Z) >= 0
    vol = float(np.prod(dims))
    GEO["panels"][name] = dict({"block_dims": [round(float(v), 4) for v in dims], "f_target": f_target,
        "f_mesh": round(sum(ob["volume"] for ob in obs) / vol, 4), "f_field_grid120": round(float(inside.mean()), 4),
        "f_mesh_per_domain": [round(ob["volume"] / vol, 4) for ob in obs],
        "march_res_per_domain": [ob["res"] for ob in obs], "open_edges_per_domain": [0 for ob in obs],   # domain() refuses open meshes
        "nn_distance": round(nn, 4), "n_sites": len(P), "site_index_range": [o, o + len(P) - 1],
        "coordination_counts": {str(k): int((deg == k).sum()) for k in sorted(set(deg.tolist()))}}, **(extra or {}))
    return o

def srs_nodes(S, shift, sign):
    """Nodes of one gyroid network: the 8 extrema G = +-1.5 per cell of the level-set field
    (found numerically: maxima at fractional (1/8,1/8,1/8) and the 7 other positions below;
    minima at their negatives), i.e. the srs net, 3-connected at sqrt(2)/4 a. Images within
    half a bond of the window are kept (their struts reach into it)."""
    U = np.array([(.125, .125, .125), (.625, .375, .875), (.625, .625, .625), (.375, .875, .625),
                  (.125, .875, .375), (.375, .125, .875), (.875, .625, .375), (.875, .375, .125)]) * sign
    out = []
    for c in np.array([(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)]):
        for u in U:
            x = (np.mod(u, 1) + c - shift) * S
            if np.all(x > -0.18 * S) and np.all(x < 1.18 * S): out.append(x)
    return out

def block_frame(coll, dims, R, off, matrix_mat, edge_mat, r):
    e = 0.006 * max(dims)
    lo = np.array([-e, -e, -e]); hi = np.asarray(dims) + e
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    cw = corners @ R.T + np.asarray(off)
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me = bpy.data.meshes.new("matrix"); me.from_pydata(cw.tolist(), [], faces); me.materials.append(matrix_mat)
    ob = bpy.data.objects.new("matrix", me); coll.objects.link(ob)
    for i in range(8):
        for j in range(i + 1, 8):
            if np.sum(np.abs(corners[i] - corners[j]) > 1e-9) == 1:
                pt.cylinder(coll, Vector(cw[i]), Vector(cw[j]), r, edge_mat)
    for p in cw: pt.sphere(coll, Vector(p), r, edge_mat)
    return cw

def rot(yaw, tilt):
    cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    ct, st = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    Rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, ct, -st], [0, st, ct]])
    return Rx @ Rz

def ortho_camera(points, margin=1.06):
    sc = bpy.context.scene
    P = np.array([tuple(p) for p in points])
    lo, hi = P.min(0), P.max(0); c = (lo + hi) / 2
    w, h = hi[0] - lo[0], hi[2] - lo[2]
    aspect = sc.render.resolution_x / sc.render.resolution_y
    cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"
    cd.ortho_scale = max(w, h * aspect) * margin; cd.clip_end = 1000
    cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
    cam.location = (c[0], lo[1] - 50, c[2])
    cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = Vector((0, 1, 0)).to_track_quat("-Z", "Y")
    return Vector(c), max(w, h)

# ---- scene ------------------------------------------------------------------------
sc = pt.scene(a)
sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.28   # less flat ambient, more modelling from the key
coll = pt.collection()
blue = pt.material("minority", pt.PALETTE["primary"], 0.55, 0.15)   # matte: no white glare on grazing slab tops
blue_cap = pt.material("minority_cut", pt.PALETTE["primary_dark"], 0.55, 0.0)
matrix = pt.material("matrix", pt.PALETTE["C"], 0.5, 0.0, alpha=0.26)
edge = pt.material("matrix_edge", pt.PALETTE["C"], 0.4, 0.1)
S = 2.0
pts = []

if a.set == "row":
    res = a.res or 140
    R = rot(a.yaw, a.tilt)
    gap = 3.15
    # spheres, BCC
    f = 0.16; Rs = (3 * f / (8 * math.pi)) ** (1 / 3) * S
    bcc = [(x, y, z) for x in (0, S) for y in (0, S) for z in (0, S)] + [(S / 2, S / 2, S / 2)]
    # cylinders, hexagonal lattice in x-z, axis along y (toward the viewer)
    f = 0.28; d = S / 2; Rc = math.sqrt(f * math.sqrt(3) / 2 / math.pi) * d
    h3 = d * math.sqrt(3) / 2
    hexp = [(i * d + ((j + 1) % 2) * d / 2, j * h3) for i in range(-1, 4) for j in range(-1, 4)]   # axis at the window centre (d, h3)
    # gyroid
    tG = gyroid_threshold(0.34); print("gyroid t =", tG)
    # second network: primary blue ~35% toward white (25% did not separate after
    # tone mapping); its caps paler still. Network A's caps stay primary blue here
    # so they cannot be mistaken for network B.
    blue_b = pt.material("minority_b", "#719af2", 0.55, 0.15)
    blue_b_cap = pt.material("minority_b_cut", "#9ab6f6", 0.55, 0.0)
    blue_a_cap = pt.material("minority_a_cut", pt.PALETTE["primary"], 0.55, 0.0)
    # grazing Fresnel off the slab tops reflects the pale world as a white sheet: damp the dielectric specular
    for m in (blue, blue_b):
        b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Specular IOR Level"].default_value = 0.15
        b.inputs["Coat Weight"].default_value = 0.0
    # lamellae, normal along z (stacked sheets)
    L = S / 2
    lam = lambda x, y, z: L / 4 - np.abs(np.mod(z, L) - L / 2)
    blocks = [
        ((S, S, S), [lattice_sdf(bcc, Rs)]),
        ((S, S, d * math.sqrt(3)), [column_sdf(hexp, Rc)]),
        ((S, S, S), [gyroid(S, 1, tG, a.shift), gyroid(S, -1, tG, a.shift)]),
        ((S, S, S), [lam]),
    ]
    names = ["spheres", "cylinders", "gyroid", "lamellae"]
    for k, (dims, doms) in enumerate(blocks):
        centre = np.asarray(dims) / 2
        off = np.array([k * gap, 0, 0]) - R @ centre
        obs = [domain(coll, dom, dims, res, m, mc, R, off)
               for dom, (m, mc) in zip(doms, [(blue, blue_a_cap if len(doms) == 2 else blue_cap), (blue_b, blue_b_cap)])]
        pts += [Vector(p) for p in block_frame(coll, dims, R, off, matrix, edge, 0.012)]
        if k == 0:
            audit_panel("spheres", dims, R, off, [("SPH", p) for p in bcc], S * math.sqrt(3) / 2, doms, obs, 0.16,
                        {"lattice": "BCC Im-3m, a = S", "a": S, "R": round(Rs, 4), "R_over_a": round(Rs / S, 4),
                         "f_analytic": round(2 * 4 / 3 * math.pi * Rs ** 3 / S ** 3, 4)})
        elif k == 1:
            vis = [(x, z) for x, z in hexp if -Rc < x < S + Rc and -Rc < z < dims[2] + Rc]   # axes that show in the window
            o = audit_panel("cylinders", dims, R, off, [("CYL", (x, 0.0, z)) for x, z in vis], d, doms, obs, 0.28,
                            {"lattice": "hexagonal p6mm in x-z, axes along y; sites are the front ends (y = 0) "
                             "of the axes whose cross-section shows in the window", "d": d,
                             "R": round(Rc, 4), "R_over_d": round(Rc / d, 4),
                             "f_analytic": round(math.pi * Rc ** 2 / (math.sqrt(3) / 2 * d ** 2), 4)})
            for i, (x, z) in enumerate(vis):   # each axis as a stem: front end -> back end
                GEO["atoms"].append(("CYLb", Vector((R @ np.array([x, S, z]) + off).tolist())))
                GEO["stems"].append((o + i, len(GEO["atoms"]) - 1))
        elif k == 2:
            sites = [("GA", p) for p in srs_nodes(S, a.shift, 1)] + [("GB", p) for p in srs_nodes(S, a.shift, -1)]
            audit_panel("gyroid", dims, R, off, sites, S * math.sqrt(2) / 4, doms, obs, 0.34,
                        {"field": "G = sin x cos y + sin y cos z + sin z cos x, x = 2 pi X/S + 2 pi shift",
                         "t": round(tG, 4), "shift": a.shift, "minority": "{G > t} (GA network) + {G < -t} (GB network)",
                         "site_def": "srs-net nodes of each network (extrema of G), bonds at sqrt(2)/4 S"})
        else:
            sites = [("LAM_A", (S / 2, S / 2, z)) for z in (L / 2, 3 * L / 2)] + [("LAM_B", (S / 2, S / 2, z)) for z in (0, L, 2 * L)]
            audit_panel("lamellae", dims, R, off, sites, L / 2, doms, obs, 0.50,
                        {"period_L": L, "site_def": "slab mid-planes on the block axis: LAM_A minority, LAM_B majority "
                         "(z = 0 and 2L are the cut faces); bonds join adjacent slabs, L/2 apart",
                         "minority_slab_thickness": L / 2}, cross=True)
    c, size = ortho_camera(pts, 1.05)
else:
    res = a.res or 160
    tG = gyroid_threshold(0.34); print("gyroid t =", tG)
    R = rot(a.yaw, a.tilt)
    dims = (S, S, S); off = -R @ (np.asarray(dims) / 2)
    amber = pt.material("network_b", pt.PALETTE["amber"], 0.32, 0.35)
    blue = pt.material("network_a", pt.PALETTE["primary"], 0.32, 0.35)   # hero keeps the glossier pair
    # caps glow faintly (0.6 / 0.4 of base; 0.25 still left the shadowed caps khaki) so caps on faces turned from the key stay pale, not muddy
    amber_cap = pt.material("network_b_cut", "#f9dc9e", 0.55, 0.0, emission=("#f9dc9e", 0.6))
    blue_cap = pt.material("minority_cut_hero", pt.PALETTE["primary_dark"], 0.55, 0.0, emission=(pt.PALETTE["primary_dark"], 0.4))
    matrix = pt.material("matrix_light", pt.PALETTE["C"], 0.5, 0.0, alpha=0.13)   # the networks are the subject here
    doms = [gyroid(S, 1, tG, a.shift), gyroid(S, -1, tG, a.shift)]
    obs = [domain(coll, doms[0], dims, res, blue, blue_cap, R, off),
           domain(coll, doms[1], dims, res, amber, amber_cap, R, off)]
    pts += [Vector(p) for p in block_frame(coll, dims, R, off, matrix, edge, 0.008)]
    sites = [("GA", p) for p in srs_nodes(S, a.shift, 1)] + [("GB", p) for p in srs_nodes(S, a.shift, -1)]
    audit_panel("gyroid", dims, R, off, sites, S * math.sqrt(2) / 4, doms, obs, 0.34,
                {"field": "G = sin x cos y + sin y cos z + sin z cos x, x = 2 pi X/S + 2 pi shift",
                 "t": round(tG, 4), "shift": a.shift, "minority": "{G > t} (GA, blue) + {G < -t} (GB, amber)",
                 "site_def": "srs-net nodes of each network (extrema of G), bonds at sqrt(2)/4 S"})
    c, size = ortho_camera(pts, 1.05)

pt.three_point(c, size, key=1.1)
# a sun as the key: same direction and strength on every block of the row
SUN = (0.55, -1.0, 0.5) if a.set == "row" else (0.6, -1.0, 1.1)   # row: lower key so slab tops do not outshine the slab fronts
sun = bpy.data.lights.new("sun", "SUN"); sun.energy = 2.2; sun.angle = math.radians(12)
if a.set == "row": sun.use_shadow = False   # a low key throws corner-domain shadows that read as dents
so = bpy.data.objects.new("sun", sun); sc.collection.objects.link(so)
so.rotation_mode = "QUATERNION"; so.rotation_quaternion = (-Vector(SUN)).normalized().to_track_quat("-Z", "Y")
pt.dump_geometry(a.out, GEO["atoms"], GEO["bonds"], kind="coarse", stems=GEO["stems"], meta={
    "units": "Blender units in world coordinates as rendered (rotation R(yaw, tilt) + panel offset); cubic cell S = 2.0",
    "model": "continuum domains (sharp interface), no chains or beads are drawn; sites are lattice/network "
             "positions that generate the rendered fields, so chains = [] and bond/angle stats are lattice checks",
    "set": a.set, "yaw": a.yaw, "tilt": a.tilt, "march_res": res,
    "targets": "S / C / G / L with rising f (Matsen & Bates, Macromolecules 29, 1091, 1996); every f inside its window "
               "at chiN = 30 per Matsen, Eur. Phys. J. E 30, 361 (2009) Table 2: Scp/S 0.1538, S/C 0.1916, C/G 0.3202, G/L 0.3485",
    "panels": GEO["panels"]})
pt.render(a.out)
if a.set == "row":   # common.render saves WebP at q88 (213 KB here; q84 gave 203 KB once the cylinder window was recentred); re-save under the 200 KB budget
    st = sc.render.image_settings; st.file_format = "WEBP"; st.color_mode = "RGBA"; st.quality = 80
    bpy.data.images["Render Result"].save_render(a.out + ".webp", scene=sc)
