# Render a mechanism clip (from molecules.py) as a cinematic animation.
#
#   blender -b -P scripts/blender/anim.py -- --clip step.anim.json --out <dir>/<name> [--samples 32 --still N]
#   then: py -3 scripts/blender/encode.py <dir>/<name>     (WebM + MP4 + poster)
#
# Look (after "The Inner Life of the Cell"): chunky glossy atoms with a faint
# organic surface texture; every atom coloured by the MOLECULE IT STARTED IN, so
# as monomers join a chain you can see whose atoms went where; element shown by
# tone (H a pale tint of its molecule's hue, O/N/S/Br/metals keep accent hues);
# a deep-blue hazy solution with out-of-focus copies of the reactants drifting
# behind; depth of field focused on the atoms that react; slow low dolly-orbit.
#
# The chemistry is untouched by any of this: every atom keeps its identity and
# moves by eased interpolation between force-field-optimised states; bonds are
# drawn from the union of all states with interpolated order; a bond that is
# forming or breaking glows while it changes; an unpaired electron is a glowing
# ember on the radical atom along its singly-occupied orbital.
#
# Clip options read from the JSON (all optional):
#   "accents": {el: hex}     override an element's accent colour
#   "key": 2.4                strength of the key, fill and rim lights (default 1.6)
#   "fit": [ids]              with --env: atoms the camera must keep in frame (default: all; the others may leave it)
#   "ts": true                states may hold a computed transition state: its partial bonds change thickness smoothly,
#                             and the unpaired electron of an atom with a partial bond sits on that bond
#   "faded": [ids]            spectator atoms dimmed (e.g. PCy3 cyclohexyls)
#   "origin_colors": {id: hex} override the automatic molecule colour of atoms
#   "focus": [ids]            atoms the camera focuses on (default: reacting atoms)
#   "background": false        no drifting background molecules
# With --env and --radical-sphere (photochemistry, see mech_petraft.py; move k runs from state k to k+1):
#   "excited": {"atoms": [ids], "levels": [per state], "colors": [per state]}   a dye that glows while excited
#   "photons": [{"move": k, "dir": "in"|"out", "color": hex}]   light absorbed or emitted by that dye
#   "hops": [{"move": k, "from": id, "to": id}]   an electron passed between molecules, through space
#   "signs": [ids]            atoms whose formal charge is drawn as a + or - beside them

import bpy, sys, os, json, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as pt
from mathutils import Vector, Quaternion, Euler

a = pt.args(lambda ap: (ap.add_argument("--clip", required=True), ap.add_argument("--fps", type=int, default=30),
                        ap.add_argument("--orbit", type=float, default=14.0, help="degrees of slow camera orbit over the clip"),
                        ap.add_argument("--dolly", type=float, default=0.10, help="fractional push-in over the clip"),
                        ap.add_argument("--still", type=int, default=-1, help="render only this frame (preview)"),
                        ap.add_argument("--quality", default="draft", choices=["draft", "master"],
                                        help="draft: fast iteration while the GPU is shared; master: final render, run one at a time"),
                        # film flags (scripts/blender/film.py); with none of them anim.py renders exactly as before
                        ap.add_argument("--radical-sphere", action="store_true",
                                        help="unpaired electron as a glossy sphere that travels along bonds; bonds split and grow"),
                        ap.add_argument("--env", default="", help="film spec: solution, haze, lights and post (film_env.py)"),
                        ap.add_argument("--t0", type=int, default=0, help="global film frame of this part's frame 0"),
                        ap.add_argument("--slot", type=float, default=0.0, help="fit the clip into this many seconds"),
                        ap.add_argument("--tail", type=float, default=0.0, help="extra seconds on the last state (dissolve overlap)"),
                        ap.add_argument("--hold-state", type=int, default=None, help="show only this state (-1: last) for --slot s"),
                        ap.add_argument("--part", default="step", choices=["intro", "step", "outro"]),
                        ap.add_argument("--activation", default="none", choices=["none", "thermal", "photo"],
                                        help="show what breaks the first bond: heat building up, or a photon arriving (film_env.py)")))
if a.width == 1600 and a.height == 900:
    a.width, a.height = (1920, 1080) if a.quality == "master" else (1280, 720)
if a.quality == "master" and not a.env: a.samples = max(a.samples, 96)
clip = json.load(open(a.clip))
ids, states = clip["ids"], clip["states"]
holds, moves = clip["holds"], clip["moves"]
random.seed(a.seed)
if a.env: clip["background"] = False      # the film's solvent replaces the drifting reactant copies

def fit_slot(holds, moves, S, through):
    """Fit the clip into S s. The first and last holds get a floor, so nothing reacts while the camera
    is still gliding in or already leaving (an activation also needs time to build up); moves stretch
    by a bounded factor (<= 1.5); the rest goes into the holds, favouring reactants and products."""
    last = len(holds) - 1
    h = [0.0 if k in through else x for k, x in enumerate(holds)]
    if last > 0: h[0] = max(h[0], {"none": 1.1, "photo": 1.4}.get(a.activation, 3.4)); h[last] = max(h[last], 2.4)
    f = min(1.5, max(1.0, (S - sum(h)) / max(1e-6, sum(moves))))
    m = [x * f for x in moves]
    spare = S - sum(m) - sum(h)
    w = [0.0 if k in through else (1.2 if k == 0 else 1.6 if k == last else 0.35) for k in range(len(h))]
    if spare >= 0:
        h = [x + spare * wk / sum(w) for x, wk in zip(h, w)]
    else:                                  # slot shorter than the clip: shrink holds (to 0.1 s), then moves
        hs = sum(max(0.0, x - 0.1) for x in h); cut = min(-spare, hs)
        h = [x - (max(0.0, x - 0.1) / hs * cut if hs else 0) for x in h]
        rest = -spare - cut
        if rest > 0: m = [x * (sum(m) - rest) / sum(m) for x in m]; print("fit_slot: moves compressed to fit", S, "s")
    print("fit_slot: moves x%.2f, holds %s" % (f, [round(x, 2) for x in h]))
    return h, m
if a.slot > 0 and a.hold_state is None:
    holds, moves = fit_slot(holds, moves, a.slot, set(clip.get("through", [])))

# ---- timeline --------------------------------------------------------------
fps = a.fps
RUN = [0.0]
THROUGH = set(clip.get("through", []))     # states passed without a hold: the moves on either side run as one eased motion
segments = []
for k in range(len(states)):
    if k not in THROUGH: segments.append(("hold", k, max(1, round(holds[k] * fps))))
    if k < len(moves): segments.append(("move", k, max(1, round(moves[k] * fps))))
total = sum(f for _, _, f in segments)
if a.hold_state is not None: segments[:] = [("hold", a.hold_state % len(states), 1)]
if a.slot > 0:                             # exact part length: the last hold absorbs rounding and the tail
    want = max(1, round((a.slot + a.tail) * fps)); kind_, k_, n_ = segments[-1]
    segments[-1] = (kind_, k_, max(1, n_ + want - sum(f for _, _, f in segments)))
    total = sum(f for _, _, f in segments)

def ease(t): return t * t * t * (t * (t * 6 - 15) + 10)

def state_at(frame):
    f = frame; i = 0
    while i < len(segments):
        kind, k, n = segments[i]
        if kind == "move":
            run = [segments[i]]
            while i + len(run) < len(segments) and segments[i + len(run)][0] == "move": run.append(segments[i + len(run)])
            N = sum(r_[2] for r_ in run)
            if f < N:
                RUN[0] = ease(f / N)   # progress through the whole run: the changing bonds glow once
                u = ease(f / N) * N
                for _, kk, nn in run:
                    if u < nn or kk == run[-1][1]: return (kk, kk + 1, min(1.0, u / nn))
                    u -= nn
            f -= N; i += len(run); continue
        if f < n: RUN[0] = 0.0; return (k, k, 0.0)
        f -= n; i += 1
    return (len(states) - 1, len(states) - 1, 0.0)

def pos(st, i):
    v = st["atoms"].get(i)
    return Vector(v[1:4]) if v else None

def lerp(u, v, t): return u + (v - u) * t

def bkey(x, y): return tuple(sorted((x, y)))
def order(st, k):
    for x, y, o in st["bonds"]:
        if bkey(x, y) == k: return o
    return 0.0
def neighbours(st, i):
    return [y if x == i else x for x, y, _ in st["bonds"] if i in (x, y)]

# ---- colour by molecule of origin -----------------------------------------
def components(st):
    adj = {i: set() for i in st["atoms"]}
    for x, y, _ in st["bonds"]: adj[x].add(y); adj[y].add(x)
    seen, comps = set(), []
    for i in st["atoms"]:
        if i in seen: continue
        stack, comp = [i], []
        while stack:
            j = stack.pop()
            if j in seen: continue
            seen.add(j); comp.append(j); stack += adj[j] - seen
        comps.append(comp)
    return comps

HUES = ["#2ee6c8", "#ffc23d", "#a08cff", "#ff7a59", "#4fb6ff", "#b6f05a", "#ff6fc0", "#5ce8f2"]
ACCENT = {"O": "#ff6f61", "N": "#6f9bff", "S": "#ffd23f", "Br": "#d9773f", "Cl": "#79de7a", "F": "#9be3a8",
          "P": "#ffa24c", "Cu": "#d68a52", "Ru": "#5fc4c4", "Si": "#e0c07a"}
ACCENT.update(clip.get("accents", {}))
origin = {}
comps0 = sorted(components(states[0]), key=lambda c: -len(c))
for n, comp in enumerate(comps0):
    for i in comp: origin[i] = HUES[n % len(HUES)]
origin.update(clip.get("origin_colors", {}))
FADED = set(clip.get("faded", []))

def mix_hex(h1, h2, t):
    c1 = [int(h1[k:k + 2], 16) for k in (1, 3, 5)]; c2 = [int(h2[k:k + 2], 16) for k in (1, 3, 5)]
    return "#" + "".join("%02x" % round(u + (v - u) * t) for u, v in zip(c1, c2))

_mcache = {}
def organic(name, hexcol, metallic=0.0, emission=None, rough=0.42):
    """Glossy, faintly bumpy 'molecular surface' material."""
    key = (name, hexcol, metallic, emission, rough)
    if key in _mcache: return _mcache[key]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*pt.srgb(hexcol), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    for k_, v_ in (("Coat Weight", 0.35), ("Coat Roughness", 0.2), ("Subsurface Weight", 0.25), ("Sheen Weight", 0.4)):
        if k_ in b.inputs: b.inputs[k_].default_value = v_
    if "Subsurface Radius" in b.inputs: b.inputs["Subsurface Radius"].default_value = (0.4, 0.3, 0.25)
    if emission:
        b.inputs["Emission Color"].default_value = (*pt.srgb(emission[0]), 1)
        b.inputs["Emission Strength"].default_value = emission[1]
    tex = nt.nodes.new("ShaderNodeTexNoise"); tex.inputs["Scale"].default_value = 9.0; tex.inputs["Detail"].default_value = 4.0
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.28
    nt.links.new(tex.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    _mcache[key] = m
    return m

EXC = clip.get("excited") if a.env else None
DYE = set(EXC["atoms"]) if EXC else set()      # the dye has its own materials, so it can light up alone
def atom_mat(i, el):
    if i in DYE:
        b_ = ACCENT.get(el) or (mix_hex(origin[i], "#ffffff", 0.42) if el == "H" else origin[i])
        return organic("dye_" + el, b_, rough=0.33)
    if i in FADED:
        return organic("faded", "#3c4658" if el != "H" else "#56607a", rough=0.6)
    base = origin.get(i, "#9aa5b8")
    if el in ACCENT:
        return organic("acc_" + el, ACCENT[el], metallic=0.85 if el in ("Cu", "Ru") else 0.0, rough=0.28 if el in ("Cu", "Ru") else 0.33)
    if el == "H":
        return organic("h_" + base, mix_hex(base, "#ffffff", 0.42))
    return organic("c_" + base, base)

VDW = {"H": 1.20, "C": 1.70, "N": 1.55, "O": 1.52, "F": 1.47, "S": 1.80, "Cl": 1.75, "Br": 1.85, "P": 1.80, "Si": 2.10, "Cu": 1.40, "Ru": 1.50}
# Ball-and-stick radii (A): small enough that a 1.34 A C=C or a 1.11 A N#N shows its sticks between the atoms.
# Faded spectators (e.g. PCy3 cyclohexyls) are drawn smaller still.
BS = {"H": 0.20, "C": 0.30, "N": 0.30, "O": 0.30, "F": 0.30, "P": 0.36, "S": 0.36, "Cl": 0.40, "Br": 0.42, "Cu": 0.50, "Ru": 0.52}
def radius(el, i=None): return 0.15 if i in FADED else BS.get(el, 0.30)

# ---- scene -----------------------------------------------------------------
sc = pt.scene(a, transparent=False)
sc.render.engine = "BLENDER_EEVEE"
ee = sc.eevee
for attr, val in (("taa_render_samples", max(24, a.samples)), ("use_raytracing", True), ("use_shadows", True),
                  ("volumetric_tile_size", "4"), ("volumetric_samples", 48)):
    try: setattr(ee, attr, val)
    except Exception: pass
sc.render.fps = fps
sc.frame_start, sc.frame_end = 0, total - 1
sc.view_settings.look = "AgX - Punchy"
if a.quality == "master":
    # Final renders: motion blur on moving atoms, finer shadows and full-resolution
    # ray tracing. Each setting is guarded so an API rename cannot stop a render.
    for obj, attr, val in ((sc.render, "use_motion_blur", True), (sc.render, "motion_blur_shutter", 0.45),
                           (ee, "motion_blur_steps", 4), (ee, "shadow_ray_count", 3), (ee, "shadow_step_count", 12),
                           (ee, "shadow_resolution_scale", 1.0), (ee, "volumetric_samples", 96),
                           (ee, "use_volumetric_shadows", True), (ee, "fast_gi_quality", 0.75)):
        try: setattr(obj, attr, val)
        except Exception: pass
    try:
        ee.ray_tracing_options.resolution_scale = "1"
        ee.ray_tracing_options.screen_trace_quality = 0.75
    except Exception: pass
# Coordinates are angstroms; at 1 unit = 1 m a real lens gives ~1 px of defocus.
# Treating 1 unit as 1 cm makes the depth of field read like macro photography.
sc.unit_settings.scale_length = 0.01

allpts = [Vector(st["atoms"][i][1:4]) for st in states for i in st["atoms"]]
lo, hi = pt.bounds(allpts); centre0 = (lo + hi) / 2; span = (hi - lo).length

# Deep-blue solution with volumetric haze; brighter toward the camera's horizon.
w = sc.world; nt = w.node_tree; nt.nodes.clear()
outn = nt.nodes.new("ShaderNodeOutputWorld")
bg = nt.nodes.new("ShaderNodeBackground"); bg.inputs[1].default_value = 1.0
grad_tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
ramp = nt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (*pt.srgb("#06111f"), 1)
ramp.color_ramp.elements[1].position = 1.0; ramp.color_ramp.elements[1].color = (*pt.srgb("#163a5c"), 1)
mapr = nt.nodes.new("ShaderNodeMapRange"); mapr.inputs["From Min"].default_value = -0.6; mapr.inputs["From Max"].default_value = 0.6
nt.links.new(grad_tc.outputs["Generated"], sep.inputs[0]); nt.links.new(sep.outputs["Z"], mapr.inputs["Value"])
nt.links.new(mapr.outputs["Result"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], bg.inputs[0])
nt.links.new(bg.outputs[0], outn.inputs["Surface"])
vol = nt.nodes.new("ShaderNodeVolumePrincipled")
vol.inputs["Color"].default_value = (*pt.srgb("#7fb6e6"), 1)
vol.inputs["Density"].default_value = 0.0035
vol.inputs["Anisotropy"].default_value = 0.35
nt.links.new(vol.outputs[0], outn.inputs["Volume"])
try:
    ee.volumetric_start = 0.1; ee.volumetric_end = span * 6
except Exception: pass

coll = pt.collection("clip")
def sph(c, r, m):
    return pt.sphere(coll, Vector((0, 0, 0)) if c is None else c, r, m)

atoms = {i: sph(None, radius(clip["elements"][i], i), atom_mat(i, clip["elements"][i])) for i in ids}

bond_keys = []
for st in states:
    for x, y, _ in st["bonds"]:
        k = bkey(x, y)
        if k not in bond_keys: bond_keys.append(k)

def bond_mat(k):
    x, y = k
    if x in FADED and y in FADED: return organic("faded_b", "#36404f", rough=0.6)
    # a bond takes the tint of its atoms' molecule; across molecules, a neutral pearl
    cx, cy = origin.get(x), origin.get(y)
    if x in DYE and y in DYE: return organic("dye_bond", mix_hex(cx, "#ffffff", 0.35))
    col = cx if cx == cy and cx else "#c9d3e0"
    return organic("bond_" + col, mix_hex(col, "#ffffff", 0.35))
sticks = {k: [pt.cylinder(coll, Vector((0, 0, 0)), Vector((0, 0, 1)), 1, bond_mat(k)) for _ in range(3)] for k in bond_keys}
glow_mat = organic("glow", "#ffe2a0", emission=("#ffcf6a", 9.0), rough=0.2)
glows = {k: pt.cylinder(coll, Vector((0, 0, 0)), Vector((0, 0, 1)), 1, glow_mat) for k in bond_keys
         if any(order(states[j], k) != order(states[j + 1], k) for j in range(len(states) - 1))}

def between(o): return 1 < o < 2 and abs(o - 1.5) > 1e-3      # a bond on its way from single to double, not an aromatic one

def stick_params(o):
    # (centre stick r, side stick r, side offset): a double bond is two side sticks, a triple three,
    # an aromatic bond a full stick plus a thin one on the ring's inner side
    pts_ = [(0, (0, 0, 0.0)), (1, (0.10, 0, 0.0)), (1.5, (0.085, 0.05, 0.19)), (2, (0, 0.065, 0.125)), (3, (0.06, 0.06, 0.17))]
    if between(o): return (0, 0.10 - 0.035 * (o - 1), 0.125 * (o - 1))      # one stick parting into two: never three, which would read as a triple bond
    o = max(0, min(3, o))
    for (o0, p0), (o1, p1) in zip(pts_, pts_[1:]):
        if o <= o1:
            t = (o - o0) / (o1 - o0) if o1 > o0 else 0
            return tuple(u + (v - u) * t for u, v in zip(p0, p1))
    return pts_[-1][1]

ember_mat = organic("ember", "#ffb347", emission=("#ff8a1e", 7.0), rough=0.15)
embers = {i: sph(None, 0.22, ember_mat) for i in ids}
halo_mat = bpy.data.materials.new("halo"); halo_mat.use_nodes = True
hn = halo_mat.node_tree; hn.nodes.clear()
ho = hn.nodes.new("ShaderNodeOutputMaterial"); he = hn.nodes.new("ShaderNodeEmission"); htr = hn.nodes.new("ShaderNodeBsdfTransparent")
hm = hn.nodes.new("ShaderNodeMixShader"); hf = hn.nodes.new("ShaderNodeLayerWeight")
he.inputs[0].default_value = (*pt.srgb("#ffb347"), 1); he.inputs[1].default_value = 1.4
hf.inputs["Blend"].default_value = 0.35
hn.links.new(hf.outputs["Facing"], hm.inputs[0]); hn.links.new(he.outputs[0], hm.inputs[1]); hn.links.new(htr.outputs[0], hm.inputs[2])
hn.links.new(hm.outputs[0], ho.inputs[0])
try: halo_mat.surface_render_method = "BLENDED"
except Exception: pass
halos = {i: sph(None, 0.6, halo_mat) for i in ids}

# ---- --radical-sphere: the unpaired electron as a small glossy atom-like sphere ------------
# It sits on its atom along the singly occupied orbital. Between states it is tracked:
#   travel: a radical lost at A while one appears at B <= 3 bonds away (union of both states'
#           bonds) -> the sphere rides along that bond path, crossing a forming bond's midpoint
#           as the bond completes (or a breaking bond's as it splits);
#   emerge: a radical made by a bond breaking at its atom -> it leaves that bond's midpoint;
#   merge:  a radical used up by a bond forming at its atom -> it slides into the midpoint and
#           is absorbed as the bond completes (two spheres meeting there = the new pair);
#   in/out: anything else scales in or out over the middle of the move.
# A bond that forms (order 0 -> n) grows as two half-sticks from its atoms that meet at TF1,
# accelerating into the contact; a bond that breaks (n -> 0) thins while it stretches, then
# splits at its middle and the halves retract to their atoms. Atom positions are untouched.
RS = {"color": "#ff22e0", "glow": 0.7, "r": 0.30, "off": 0.95, "light": 14.0, "pulse": 40.0, "pulse_color": "#ffd8a8"}
if a.env: RS.update({k[8:]: v for k, v in json.load(open(a.env, encoding="utf-8")).get("look", {}).items() if k.startswith("radical_")})
TF0, TF1 = 0.30, 0.82                      # forming: half-sticks grow over this part of a move
HOP0, HOP1 = 0.10, 0.84                    # an electron's flight between molecules
TB0, TB1 = 0.22, 0.70                      # breaking: thins until TB0, splits, halves retract by TB1
def sstep(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)
def bond_times(kb, s0, s1):
    """When, within a move, a bond grows or splits. An atom handed over in one move (Br in ATRP, H in
    disproportionation) starts its new bond before the old one lets go, so it never hangs unbonded."""
    f = order(s0, kb) == 0
    swap = any(set(b[:2]) & set(kb) and bkey(b[0], b[1]) != kb and b[2] > 0 == order(s1 if f else s0, bkey(b[0], b[1])) for b in (s0 if f else s1)["bonds"])
    return ((0.08, 0.60) if f else (0.42, 0.86)) if swap else ((TF0, TF1) if f else (TB0, TB1))
def grow(t, t0, t1): s_ = min(1.0, max(0.0, (t - t0) / (t1 - t0))); return s_ * s_
def shrink(t, t0, t1):
    if t < t0: return 1.0, 1 - 0.45 * sstep(t / t0)
    return (1 - min(1.0, (t - t0) / (t1 - t0))) ** 2, 0.55
def orbital_dir(st, i, P):
    nb = [P[j] - P[i] for j in neighbours(st, i) if j in P]
    if not nb: return Vector((0, 0, 1))
    s = sum((v.normalized() for v in nb), Vector())
    if len(nb) >= 2:
        n = nb[0].cross(nb[1])
        if n.length > 1e-6 and s.length < 0.6: return n.normalized()
    return (-s).normalized() if s.length > 1e-6 else Vector((0, 0, 1))

PH0 = 0.30                                 # when, within a move, light is absorbed or emitted
SPLIT, PLAN, rpool, rlights, pulses, halves = set(), {}, [], [], {}, {}
if a.radical_sphere:
    SPLIT = {k for k in bond_keys if any(order(st, k) == 0 for st in states) and any(order(st, k) > 0 for st in states)}
    halves = {k: [pt.cylinder(coll, Vector((0, 0, 0)), Vector((0, 0, 1)), 1, bond_mat(k)) for _ in range(3)] for k in SPLIT}
    def union_adj(s0, s1):
        adj = {}
        for st in (s0, s1):
            for x, y, o in st["bonds"]:
                if o > 0: adj.setdefault(x, set()).add(y); adj.setdefault(y, set()).add(x)
        return adj
    def bond_path(adj, u, v, maxd=3):
        prev, front = {u: None}, [u]
        for _ in range(maxd):
            nxt = []
            for x in front:
                for y in sorted(adj.get(x, ())):
                    if y not in prev: prev[y] = x; nxt.append(y)
            front = nxt
            if v in prev:
                p = [v]
                while prev[p[-1]] is not None: p.append(prev[p[-1]])
                return p[::-1]
        return None
    def plan_move(k):
        s0, s1 = states[k], states[k + 1]
        R0, R1 = set(s0["radicals"]), set(s1["radicals"])
        D, A = sorted(R0 - R1), sorted(R1 - R0)
        adj = union_adj(s0, s1); tracks = [("stay", i) for i in sorted(R0 & R1)]; used = set()
        for h_ in clip.get("hops", []):            # an electron passed on: it may pair with a radical already there
            if h_["move"] != k: continue
            f_, t_ = h_["from"], h_["to"]; tracks.append(("hop", f_, t_, f_ in D, t_ in A))
            if t_ in D: tracks.append(("meet", t_))
            used |= {f_, t_} & set(D) | {t_} & set(A)
        for _, d_, a_, p in sorted((len(p), d_, a_, p) for d_ in D for a_ in A for p in [bond_path(adj, d_, a_)] if p):
            if d_ in used or a_ in used: continue
            used |= {d_, a_}; tracks.append(("travel", p))
        for d_ in D:
            if d_ in used: continue
            nb = [(j in D, order(s1, bkey(d_, j)) - order(s0, bkey(d_, j)), j) for j in sorted(adj.get(d_, ()))]
            nb = [x for x in nb if x[1] > 0]
            tracks.append(("merge", d_, max(nb)[2]) if nb else ("out", d_))
        for a_ in A:
            if a_ in used: continue
            nb = [(order(s0, bkey(a_, j)) - order(s1, bkey(a_, j)), j) for j in sorted(adj.get(a_, ()))]
            nb = [x for x in nb if x[0] > 0]
            tracks.append(("emerge", a_, max(nb)[1]) if nb else ("in", a_))
        print("radical plan", k, "->", k + 1, tracks)
        return tracks
    PLAN = {k: plan_move(k) for k in range(len(states) - 1)}
    # Which lobe of the singly occupied p orbital the sphere sits on: both are equivalent, so it takes the
    # side of the bond it came from, else the side of the atom it will react with, unless that side is hidden
    # from the camera; the choice then stays with that radical for as long as it lives. An orbital pointing
    # (nearly) at the lens is drawn tilted by up to 30 degrees, so the sphere does not cover its own atom.
    TOCAM = Vector((0.32, -1.0, 0.18)).normalized()          # the direction every wrapper's camera looks from
    SIGN = {}
    def lobe(st, i, P):
        to = [y if x == i else x for x, y, o in st["bonds"] if i in (x, y) and 0 < o < 1] if clip.get("ts") else []
        if len(to) == 1 and to[0] in P: return (P[to[0]] - P[i]).normalized()      # on a half-made bond the sphere sits on its line
        nb = [P[j] - P[i] for j in neighbours(st, i) if j in P]
        n = (nb[1] - nb[0]).cross(nb[2] - nb[0]) if len(nb) >= 3 else nb[0].cross(nb[1]) if len(nb) == 2 else Vector()
        if n.length < 1e-6: return orbital_dir(st, i, P)
        n = n.normalized() * SIGN.get((id(st), i), 1.0); c_ = n.dot(TOCAM); side = n - TOCAM * c_
        side = side.normalized() if side.length > 0.05 else Vector((0, 0, 1))
        return (n + side * 0.58 * sstep((abs(c_) - 0.45) / 0.45)).normalized()
    def partner(k, i, kinds):
        for tr in PLAN.get(k, []):
            if tr[0] == "travel" and "travel" in kinds and tr[1][0] == i: return tr[1][1]
            if tr[0] in kinds and tr[0] != "travel" and tr[1] == i: return tr[2]
    for k, st in enumerate(states):
        S_ = {j: pos(st, j) for j in st["atoms"]}
        for i in st["radicals"]:
            n = lobe(st, i, S_)
            if k and i in states[k - 1]["radicals"]:
                SIGN[(id(st), i)] = 1.0 if n.dot(prev_n[i]) >= 0 else -1.0
            else:
                j = partner(k - 1, i, ("emerge",)); way = None
                if j in S_: way = S_[j] - S_[i]
                else:
                    e_ = k
                    while e_ + 1 < len(states) and i in states[e_ + 1]["radicals"]: e_ += 1
                    j = partner(e_, i, ("travel", "merge"))
                    if j and j in states[e_]["atoms"]: way = pos(states[e_], j) - pos(states[e_], i)
                if way is None or (n.dot(TOCAM) * n.dot(way) < 0 and abs(n.dot(TOCAM)) > 0.75): way = TOCAM
                SIGN[(id(st), i)] = 1.0 if n.dot(way) >= 0 else -1.0
        prev_n = {i: lobe(st, i, S_) for i in st["radicals"]}
    BOW = {}                                     # the side each flight bows to: where its arc stays clearest of the atoms
    for h_ in clip.get("hops", []):
        st = states[h_["move"]]; S_ = {j: pos(st, j) for j in st["atoms"]}; p0_, p1_ = S_[h_["from"]], S_[h_["to"]]; best = None
        w_ = Vector((0, 0, 1)).cross(TOCAM).normalized(); u_ = TOCAM.cross(w_)
        for d in range(0, 360, 30):
            b_ = u_ * math.cos(math.radians(d)) + w_ * math.sin(math.radians(d)); m_ = (p0_ + p1_) / 2 + b_ * (0.28 * (p1_ - p0_).length); room = 9.0
            for u in (0.3, 0.4, 0.5, 0.6, 0.7):
                q = p0_ * (1 - u) ** 2 + m_ * 2 * u * (1 - u) + p1_ * u * u; room = min([room] + [math.hypot((S_[j] - q).dot(w_), (S_[j] - q).dot(u_)) for j in S_])
            if best is None or room > best[0] + 0.05: best = (room, b_, d)
        BOW[h_["move"]] = best[1]; print("hop", h_, "bows", best[2], "room %.2f" % best[0])
    tpool = [sph(None, RS["r"], organic("trail", RS["color"], emission=(RS["color"], 2.5), rough=0.3)) for _ in range(7 if clip.get("hops") else 0)]
    npool = max([len(st["radicals"]) for st in states] + [len(v) for v in PLAN.values()] + [0])
    rad_mat = organic("radical", RS["color"], emission=(RS["color"], RS["glow"]), rough=0.22)
    for n in range(npool):
        rpool.append(sph(None, RS["r"], rad_mat))
        ld = bpy.data.lights.new("radlight", "POINT"); ld.color = pt.srgb(RS["color"]); ld.shadow_soft_size = 0.15
        lo_ = bpy.data.objects.new("radlight", ld); sc.collection.objects.link(lo_); rlights.append(lo_)
    for k in SPLIT:
        ld = bpy.data.lights.new("pulse", "POINT"); ld.color = pt.srgb(RS["pulse_color"]); ld.shadow_soft_size = 0.3
        pulses[k] = bpy.data.objects.new("pulse", ld); sc.collection.objects.link(pulses[k])

def split_stick(kb, n_, sgn, fr, pa, pb, perp, q, o0, o1, t, ok, tb):
    """Draw stick n_ of a bond that forms or breaks somewhere in the clip as two half-sticks."""
    full = o0 + (o1 - o0) * t if clip.get("ts") and min(o0, o1) > 0 else max(o0, o1)      # partial bonds of a transition state thicken smoothly
    rc, rs, off = stick_params(full)
    r_ = (rc, rs, rs if full > 2.5 else rs * min(1.0, max(0.0, (full - 1.5) * 2)))[n_]
    h, thin = (0.0, 1.0) if full == 0 or not ok else (grow(t, *tb), 1.0) if o0 == 0 else shrink(t, *tb) if o1 == 0 else (1.0, 1.0)
    d = pb - pa; L_ = d.length * 0.5 * h
    r = r_ * thin if L_ > 1e-3 and r_ > 0 else 0.0
    shift = perp * off * sgn if n_ else Vector()
    u = d.normalized() if d.length > 1e-6 else Vector((0, 0, 1))
    key(sticks[kb][n_], fr, loc=pa + shift + u * (L_ / 2), scale=(r, r, L_ if r > 0 else 0.0), rot=q)
    key(halves[kb][n_], fr, loc=pb + shift - u * (L_ / 2), scale=(r, r, L_ if r > 0 else 0.0), rot=q)

def chaikin(pts_, n=2):
    for _ in range(n):
        out = [pts_[0]]
        for p, q_ in zip(pts_, pts_[1:]): out += [p * 0.75 + q_ * 0.25, p * 0.25 + q_ * 0.75]
        pts_ = out + [pts_[-1]]
    return pts_

def along(pts_, u):
    """Point at arc fraction u of a polyline (u < 0 extrapolates back along the first segment)."""
    seg = [(p - q_).length for p, q_ in zip(pts_[1:], pts_)]; Ltot = sum(seg) or 1e-9
    if u <= 0: return pts_[0] + (pts_[0] - pts_[1]).normalized() * (-u * Ltot) if seg[0] > 1e-9 else pts_[0]
    s_ = u * Ltot
    for p, q_, l in zip(pts_, pts_[1:], seg):
        if s_ <= l: return p + (q_ - p) * (s_ / l if l > 1e-9 else 0)
        s_ -= l
    return pts_[-1]

def radical_frame(fr, k0, k1, t, s0, s1, P):
    def odir(i, st): return lobe(st, i, P)
    def seat(i, st): return P[i] + odir(i, st) * RS["off"]
    items, lit, trail = [], [], []
    tracks = [("stay", i) for i in s0["radicals"]] if k0 == k1 else PLAN[k0]
    for tr in tracks:
        kind, i = tr[0], tr[1]
        if kind == "stay":
            if i not in P: continue
            dv = (odir(i, s0) * (1 - t) + odir(i, s1) * t); dv = dv.normalized() if dv.length > 1e-6 else odir(i, s1)
            items.append((P[i] + dv * RS["off"], 1.0))
        elif kind == "travel":
            path = i
            if any(j not in P for j in path): continue
            n0, n1 = odir(path[0], s0), odir(path[-1], s1)
            ctrl, times = [seat(path[0], s0)], [0.12]
            for m, (x, y) in enumerate(zip(path, path[1:])):
                f = (m + 0.5) / (len(path) - 1)
                lift = (n0 * (1 - f) + n1 * f); lift = lift.normalized() * RS["off"] * 0.8 if lift.length > 1e-6 else Vector()
                o0_, o1_ = order(s0, bkey(x, y)), order(s1, bkey(x, y))
                ctrl.append((P[x] + P[y]) / 2 + lift)
                bt = bond_times(bkey(x, y), s0, s1)
                times.append(bt[1] if o0_ == 0 < o1_ else sum(bt) / 2 if o1_ == 0 < o0_ else None)
                if y != path[-1]: ctrl.append(P[y] + lift); times.append(None)
            ctrl.append(seat(path[-1], s1)); times.append(0.94)
            seg = [(p - q_).length for p, q_ in zip(ctrl[1:], ctrl)]; cum = [0.0]
            for l in seg: cum.append(cum[-1] + l)
            frac = [c / (cum[-1] or 1) for c in cum]
            knots = [(tt, ff) for tt, ff in zip(times, frac) if tt is not None]
            knots = [knots[0]] + [kn for kn in knots[1:-1] if knots[0][0] < kn[0] < knots[-1][0]] + [knots[-1]]
            u = 0.0
            if t <= knots[0][0]: u = 0.0
            elif t >= knots[-1][0]: u = 1.0
            else:
                for (ta, fa), (tb, fb) in zip(knots, knots[1:]):
                    if ta <= t <= tb:
                        x_ = (t - ta) / (tb - ta)
                        first, last = (ta, fa) == knots[0], (tb, fb) == knots[-1]
                        e_ = x_ * x_ if first and not last else 1 - (1 - x_) ** 2 if last and not first else sstep(x_)
                        u = fa + (fb - fa) * e_; break
            if t < knots[0][0] + 0.12: u -= 0.05 * math.sin(math.pi * min(1.0, max(0.0, (t - 0.0) / (knots[0][0] + 0.12))))   # wind-up
            items.append((along(chaikin(ctrl), u), 1.0))
        elif kind == "hop":                        # through space, in an arc on the camera's side, with a short trail
            j = tr[2]
            if i not in P or j not in P: continue
            p0_ = seat(i, s0) if tr[3] else P[i] + orbital_dir(s0, i, P) * RS["off"]
            p1_ = seat(j, s1) if tr[4] else seat(j, s0) if j in s0["radicals"] else P[j] + orbital_dir(s0, j, P) * RS["off"]
            mid = (p0_ + p1_) / 2 + (TOCAM * 0.8 + BOW[k0]) * (0.28 * (p1_ - p0_).length)
            arc = lambda u: p0_ * (1 - u) ** 2 + mid * 2 * u * (1 - u) + p1_ * u * u
            x_ = min(1.0, max(0.0, (t - HOP0) / (HOP1 - HOP0))); u = sstep(x_)
            items.append((arc(u), (1.0 if tr[3] else sstep(x_ / 0.15)) * (1.0 if tr[4] else 1 - sstep((t - HOP1) / 0.06))))
            for n in range(len(tpool)):
                trail.append((arc(max(0.0, u - 0.035 * (n + 1))), 0.75 * (1 - n / len(tpool)) * math.sin(math.pi * x_)))
        elif kind == "meet":                       # the radical the arriving electron pairs with
            if i in P: items.append((seat(i, s0), 1 - sstep((t - HOP1) / 0.06)))
        elif kind == "emerge":
            j = tr[2]
            if i not in P or j not in P: continue
            t0_, t1_ = bond_times(bkey(i, j), s0, s1)
            v_ = min(1.0, max(0.0, (t - t0_) / (t1_ + 0.1 - t0_)))
            p = ((P[i] + P[j]) / 2).lerp(seat(i, s1), 1 - (1 - v_) ** 2)
            items.append((p, 0.0 if t < t0_ else min(1.0, (t - t0_) / 0.06)))
            lit.append((P[i] + P[j]) / 2)
        elif kind == "merge":
            j = tr[2]
            if i not in P or j not in P: continue
            t0_, t1_ = bond_times(bkey(i, j), s0, s1)
            v_ = min(1.0, max(0.0, (t - (t0_ - 0.1)) / (t1_ - t0_ + 0.1)))
            p = seat(i, s0).lerp((P[i] + P[j]) / 2, v_ * v_)
            items.append((p, 1.0 - sstep((t - (t1_ - 0.04)) / 0.10)))
        else:
            if i not in P: continue
            sc_ = sstep((t - 0.35) / 0.3)
            items.append((seat(i, s1 if kind == "in" else s0), sc_ if kind == "in" else 1 - sc_))
    for n, ob in enumerate(tpool):
        p, w_ = trail[n] if n < len(trail) else (FAR, 0.0); key(ob, fr, loc=p, scale=(RS["r"] * w_,) * 3)
    # each sphere keeps its own electron (closest pairs first): two swapping places would smear in the motion blur
    own = {}
    for _, i, n in sorted(((ob.location - p).length, i, n) for i, (p, _) in enumerate(items[:len(rpool)]) for n, ob in enumerate(rpool)):
        if i not in own and n not in own.values(): own[i] = n
    for n, ob in enumerate([rpool[own[i]] for i in sorted(own)] + [ob for n, ob in enumerate(rpool) if n not in own.values()]):
        p, w_ = items[n] if n < len(items) else (FAR, 0.0)
        pulse = 1.0 + 0.06 * math.sin((fr + a.t0) * 0.35)
        key(ob, fr, loc=p, scale=(RS["r"] * w_ * pulse,) * 3)
        lo_ = rlights[n]; lo_.location = p; lo_.keyframe_insert("location", frame=fr)
        lo_.data.energy = RS["light"] * w_; lo_.data.keyframe_insert("energy", frame=fr)
    for kb, lo_ in pulses.items():
        x, y = kb; o0, o1 = order(s0, kb), order(s1, kb)
        bt = bond_times(kb, s0, s1); tp = bt[1] if o0 == 0 < o1 else bt[0] + 0.05 if o1 == 0 < o0 else None
        e_ = RS["pulse"] * math.exp(-((t - tp) / 0.07) ** 2) if tp is not None and k0 != k1 and x in P and y in P else 0.0
        lo_.location = (P[x] + P[y]) / 2 if x in P and y in P else FAR; lo_.keyframe_insert("location", frame=fr)
        lo_.data.energy = e_; lo_.data.keyframe_insert("energy", frame=fr)

# ---- the reacting centre: what the camera focuses on -----------------------
react = set(clip.get("focus", []))
if not react:
    for k in bond_keys:
        if any(order(states[j], k) != order(states[j + 1], k) for j in range(len(states) - 1)): react.update(k)
    for st in states: react.update(st["radicals"])
def focus_point(P):
    pts_ = [P[i] for i in react if i in P] or list(P.values())
    return sum(pts_, Vector()) / len(pts_)

# ---- camera and light ------------------------------------------------------
cam, centre, dist = pt.camera(allpts, (0.32, -1.0, 0.18), lens=40, margin=1.08, dof=0.12)
fitpts = [Vector(st["atoms"][i][1:4]) for st in states for i in st["atoms"] if i in clip["fit"]] if "fit" in clip else allpts
if a.env:      # a film has no spare frame: centre the whole motion on screen and come as close as it allows
    d0_ = (cam.location - centre).normalized(); d0_.rotate(Quaternion(Vector((0, 0, 1)), math.radians(clip.get("turn", 0)))); tan_h = 18 / cam.data.lens; tan_v = tan_h * a.height / a.width
    def seen(tt):
        d = d0_.copy(); d.rotate(Quaternion(Vector((0, 0, 1)), math.radians(a.orbit) * (tt - 0.5))); m = (-d).to_track_quat("-Z", "Y").to_matrix()
        return [((p - centre).dot(m.col[0]), (p - centre).dot(m.col[1]), (p - centre).dot(d)) for p in fitpts], m
    for _ in range(8):
        dist = max((max((abs(x) + 0.65) * 1.07 / tan_h, (abs(y) + 0.65) * 1.16 / tan_v) + z + 0.45) / (1 - a.dolly * tt) for tt in (0, 0.25, 0.5, 0.75, 1) for x, y, z in seen(tt)[0])
        q_, m = seen(0.5); sx = [x / (dist - z) for x, y, z in q_]; sy = [y / (dist - z) for x, y, z in q_]
        centre = centre + (m.col[0] * (max(sx) + min(sx)) + m.col[1] * (max(sy) + min(sy) - 0.07 * tan_v)) * dist / 2      # a little high: the step label sits below
    cam.location = centre + d0_ * dist; cam.data.dof.focus_distance = dist
cam_vec0 = cam.location - centre
key_l = pt.three_point(centre, span, key=clip.get("key", 1.6))
# strong cool rim from behind, the signature of the look
L = bpy.data.lights.new("rimcool", "AREA"); L.energy = 14.0 * span * span; L.size = span; L.color = (0.55, 0.8, 1.0)
o = bpy.data.objects.new("rimcool", L); o.location = centre + Vector((-0.4, 1.3, 0.7)) * span
o.rotation_mode = "QUATERNION"; o.rotation_quaternion = (centre - o.location).normalized().to_track_quat("-Z", "Y")
sc.collection.objects.link(o)

view = (centre - cam.location).normalized()
cam_right = view.cross(Vector((0, 0, 1))).normalized()
cam_up = cam_right.cross(view).normalized()
ENV = None
if a.env:
    import film_env
    ENV = film_env.Env(a, sc, cam, centre, dist, span, total, organic)
    RS["r"] *= min(1.5, max(1.0, dist / 30.0)); RS["off"] += RS["r"] - 0.30          # wide shots: keep the electron easy to find
    print("ENV camera distance %.1f A" % dist)
    if clip.get("photons"):                    # light in and out of the dye, each at PH0 of its move
        when = lambda k: next(f for f in range(total) if state_at(f)[0] == k and state_at(f)[1] == k + 1 and state_at(f)[2] >= PH0) / fps
        pk = [] if a.hold_state is not None else [(when(p_["move"]), p_["dir"], p_["color"]) for p_ in clip["photons"]]
        ENV.photons_at(pk, [i for i in EXC["atoms"] if clip["elements"][i] != "H"])
        if pk: json.dump({"snap_s": pk[0][0]}, open(a.out + ".meta.json", "w"))
    elif a.activation != "none":               # the first move that breaks a bond is the activated one
        kb_, broken = next((k, b_) for k in range(len(states) - 1) for b_ in [[b for b in bond_keys if order(states[k], b) > 0 == order(states[k + 1], b)]] if b_)
        snap = next(f for f in range(total) if state_at(f)[0] == kb_ and state_at(f)[1] == kb_ + 1 and state_at(f)[2] >= TB0)
        comp_of = {i: n for n, c_ in enumerate(components(states[kb_ + 1])) for i in c_}
        ends = [comp_of[i] for b in broken for i in b]
        frags = []                             # per breaking bond: (atoms that swing, their bonded atom, the atom they swing from)
        for x, y in broken:
            if ends.count(comp_of[x]) > ends.count(comp_of[y]): x, y = y, x
            frags.append(([i for i in comp_of if comp_of[i] == comp_of[x]], x, y))
        ENV.activate(a.activation, snap, frags)
        json.dump({"snap_s": snap / fps}, open(a.out + ".meta.json", "w"))

# ---- drifting background: blurred copies of the reactants ------------------
drift = []
if clip.get("background", True):
    st0 = states[0]
    for n in range(7):
        comp = comps0[n % len(comps0)]
        if len(comp) < 4: continue
        c0 = sum((Vector(st0["atoms"][i][1:4]) for i in comp), Vector()) / len(comp)
        rot = Euler((random.uniform(0, 6.3), random.uniform(0, 6.3), random.uniform(0, 6.3))).to_quaternion()
        # placed inside the camera's view: one close to the lens at the side, the rest 1.6-3x deeper
        depth = random.uniform(0.35, 0.5) if n == 0 else random.uniform(1.6, 3.0)
        half_w = depth * dist * 18 / 40            # 36 mm sensor, 40 mm lens
        lat = random.choice((-1, 1)) * random.uniform(0.85, 1.05) if n == 0 else random.uniform(-0.85, 0.85)
        vert = random.uniform(-0.45, 0.45)
        off = (cam.location + view * depth * dist + cam_right * lat * half_w + cam_up * vert * half_w * 9 / 16) - centre0
        vel = Vector((random.uniform(-0.4, 0.4), random.uniform(-0.2, 0.2), random.uniform(-0.25, 0.25))) * span * 0.25
        spin = Quaternion(Vector((random.random(), random.random(), random.random())).normalized(), random.uniform(0.2, 0.6))
        parent = bpy.data.objects.new("drift", None); coll.objects.link(parent)
        for i in comp:
            el = st0["atoms"][i][0]
            ob = sph(rot @ (Vector(st0["atoms"][i][1:4]) - c0), radius(el), atom_mat(i, el)); ob.parent = parent
        drift.append((parent, centre0 + off, vel, spin))
    spec = organic("speck", "#9fd0ff", emission=("#9fd0ff", 1.2))
    for n in range(70):
        p = centre0 + Vector((random.uniform(-2.5, 2.5), random.uniform(-1.0, 4.0), random.uniform(-1.4, 1.4))) * span
        ob = sph(p, random.uniform(0.02, 0.05) * span / 10, spec)
        v = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-0.5, 0.5))) * span * 0.05
        drift.append((ob, p, v, None))

def key(ob, frame, loc=None, scale=None, rot=None):
    if loc is not None: ob.location = loc; ob.keyframe_insert("location", frame=frame)
    if scale is not None: ob.scale = scale; ob.keyframe_insert("scale", frame=frame)
    if rot is not None:
        ob.rotation_mode = "QUATERNION"; ob.rotation_quaternion = rot; ob.keyframe_insert("rotation_quaternion", frame=frame)

FAR = Vector((0, 0, -9999))
# ---- photochemistry: the dye's glow and the drawn charges ---------------------
if EXC:
    dye_mats = [m for (nm, *_), m in _mcache.items() if nm.startswith("dye_")]
    ld = bpy.data.lights.new("dyeglow", "POINT"); ld.shadow_soft_size = 2.0; ld.use_shadow = False
    dye_light = bpy.data.objects.new("dyeglow", ld); sc.collection.objects.link(dye_light)
def dye_frame(fr, k0, k1, t, P):
    lit_by = any(p_["move"] == k0 for p_ in clip.get("photons", [])) and k0 != k1
    u = sstep((t - PH0) / 0.10) if lit_by else sstep((t - 0.40) / 0.35)
    l0, l1, c0, c1 = EXC["levels"][k0], EXC["levels"][k1], EXC["colors"][k0], EXC["colors"][k1]
    lv = (l0 * (1 - u) + l1 * u) * (1 + 0.07 * math.sin((fr + a.t0) * 0.31) + 0.04 * math.sin((fr + a.t0) * 0.83))
    col = pt.srgb(c1 if l0 < 1e-3 else c0 if l1 < 1e-3 else mix_hex(c0, c1, u))
    for m in dye_mats:
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = GLOW["atoms"] * lv
        b.inputs["Emission Color"].keyframe_insert("default_value", frame=fr); b.inputs["Emission Strength"].keyframe_insert("default_value", frame=fr)
    c_ = [P[i] for i in EXC["atoms"] if i in P]
    dye_light.location = sum(c_, Vector()) / len(c_) + (cam.location - centre).normalized() * 1.5; dye_light.keyframe_insert("location", frame=fr)
    dye_light.data.color = col; dye_light.data.energy = GLOW["light"] * lv
    dye_light.data.keyframe_insert("color", frame=fr); dye_light.data.keyframe_insert("energy", frame=fr)
GLOW = {"atoms": 0.5, "light": 1500.0}
if a.env: GLOW.update({k[4:]: v for k, v in json.load(open(a.env, encoding="utf-8")).get("look", {}).items() if k.startswith("dye_")})
SIGNS, SIGN_AT = {}, {}
if a.env:
    sign_mat = organic("sign", "#ffffff", emission=("#ffffff", 1.6), rough=0.4)
    for i in clip.get("signs", []): SIGNS[i] = [pt.cylinder(coll, Vector((0, 0, 0)), Vector((0, 0, 1)), 1, sign_mat) for _ in range(2)]
def sign_dir(st, i, P, right, up):           # away from the atom's bonds, and from its electron
    out = sum(((P[i] - P[j]).normalized() for j in neighbours(st, i)), Vector())
    if i in st["radicals"]: out = out * 0.4 - lobe(st, i, P) * 1.5
    x, y = out.dot(right), out.dot(up)
    return math.atan2(y, x) if math.hypot(x, y) > 0.15 else math.pi / 4
def sign_turn(i):                            # one turn per sign and clip: the one that keeps it clearest of the other atoms
    w_ = TOCAM.cross(Vector((0, 0, 1))).normalized() * -1; u_ = TOCAM.cross(w_); best = None
    for d in sorted(range(-180, 180, 20), key=abs):
        room = 9.0
        for st in states:
            if not st["charges"].get(i): continue
            S_ = {j: pos(st, j) for j in st["atoms"]}; th = sign_dir(st, i, S_, w_, u_) + math.radians(d); p = S_[i] + (w_ * math.cos(th) + u_ * math.sin(th)) * 1.25
            if i in st["radicals"]: S_["e"] = S_[i] + lobe(st, i, S_) * RS["off"]
            room = min([room] + [math.hypot((S_[j] - p).dot(w_), (S_[j] - p).dot(u_)) for j in S_ if j != i])
        if best is None or room > best[0] + 0.15: best = (room, d)
    print("sign", i, "turned", best[1], "room %.2f" % best[0]); return math.radians(best[1])
SIGN_AT.update({i: sign_turn(i) for i in SIGNS})
def sign_frame(fr, k0, k1, s0, s1, t, P):
    m = cam.rotation_quaternion.to_matrix(); right, up, near = m.col[0], m.col[1], m.col[2]; k_ = min(1.5, max(1.0, dist / 30.0))
    for i, bars in SIGNS.items():
        q0, q1 = s0["charges"].get(i, 0), s1["charges"].get(i, 0); f0 = f1 = sstep((t - 0.35) / 0.3)
        if k0 != k1 and any(h_["move"] == k0 for h_ in clip.get("hops", [])) and q0 != q1:      # a charge changes as the electron leaves or lands
            f0, f1 = sstep((t - (0.0 if q0 < 0 else HOP1 - 0.04)) / 0.12), sstep((t - (0.52 if q1 > 0 else HOP1 - 0.04)) / 0.12)      # a + waits until the electron has cleared it
        w_ = (q0 != 0) * (1 - f0) + (q1 != 0) * f1
        st = s1 if (t > 0.5 or not q0) and q1 else s0; th = sign_dir(st, i, P, right, up) + SIGN_AT[i]; out = right * math.cos(th) + up * math.sin(th)
        p = P[i] + out * (0.45 + 0.45 * k_) + near * 0.6
        for n, ob in enumerate(bars):              # the crossbar, then the upright that only a + has
            ax = up if n else right; on = w_ * (1 if n == 0 or (q1 or q0) > 0 else 0)
            key(ob, fr, loc=p, scale=(0.095 * k_ * on, 0.095 * k_ * on, 0.80 * k_ * on), rot=Vector((0, 0, 1)).rotation_difference(ax))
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
    if ENV: ENV.vibrate(fr, P); ENV.excite(fr, P)
    for i, ob in atoms.items():
        r = radius(clip["elements"][i], i)
        key(ob, fr, loc=P.get(i, FAR), scale=(r * vis.get(i, 0),) * 3)
    for kb, cyls in sticks.items():
        x, y = kb
        o0, o1 = order(s0, kb), order(s1, kb)
        o = o0 * (1 - t) + o1 * t
        rc, rs, off = stick_params(o)
        if x in FADED and y in FADED: rc, rs = rc * 0.55, rs * 0.55
        if x not in P or y not in P: rc = rs = 0
        pa, pb = P.get(x, Vector()), P.get(y, Vector()); d = pb - pa
        st = s0 if t < 0.5 else s1
        ref = next((P[j] for j in neighbours(st, x) if j != y and j in P), None) or next((P[j] for j in neighbours(st, y) if j != x and j in P), None)
        perp = (ref - pa) if ref is not None else Vector((0, 0, 1))
        perp = (perp - d.normalized() * perp.dot(d.normalized())) if d.length > 1e-6 else Vector((0, 0, 1))
        perp = perp.normalized() if perp.length > 1e-6 else Vector((0, 0, 1))
        q = Vector((0, 0, 1)).rotation_difference(d) if d.length > 1e-6 else Quaternion()
        for n_, (r_, sgn) in enumerate(((rc, 0), (rs, 1), (rs if o > 2.5 or between(o) else rs * min(1.0, max(0.0, (o - 1.5) * 2)), -1))):
            shift = perp * off * sgn if n_ else Vector()
            key(cyls[n_], fr, loc=(pa + pb) / 2 + shift, scale=(r_, r_, d.length if r_ > 0 else 0.0), rot=q)
            if kb in SPLIT: split_stick(kb, n_, sgn, fr, pa, pb, perp, q, o0, o1, t, x in P and y in P, bond_times(kb, s0, s1))
        if kb in glows:
            g = math.sin(math.pi * RUN[0]) if o0 != o1 else 0.0
            key(glows[kb], fr, loc=(pa + pb) / 2, scale=(0.09 * g, 0.09 * g, d.length * g), rot=q)
            if kb in SPLIT: key(glows[kb], fr, loc=FAR, scale=(0, 0, 0))   # split bonds show their halves instead
            elif a.radical_sphere: key(glows[kb], fr, scale=(0.035 * g, 0.035 * g, d.length * g))   # a thin thread, so the sticks stay readable
    for i in ids:
        w0 = 1.0 if i in s0["radicals"] else 0.0
        w1 = 1.0 if i in s1["radicals"] else 0.0
        wv = w0 * (1 - t) + w1 * t
        if i in P and wv > 0.001 and not a.radical_sphere:
            dv = orbital_dir(s0 if w0 >= w1 else s1, i, P)
            pulse = 1.0 + 0.12 * math.sin(fr * 0.35)
            key(embers[i], fr, loc=P[i] + dv * 1.0, scale=(0.16 * wv * pulse,) * 3)
            key(halos[i], fr, loc=P[i] + dv * 1.0, scale=(0.55 * wv * pulse,) * 3)
        else:
            key(embers[i], fr, loc=FAR, scale=(0, 0, 0)); key(halos[i], fr, loc=FAR, scale=(0, 0, 0))
    if a.radical_sphere: radical_frame(fr, k0, k1, t, s0, s1, P)
    if EXC: dye_frame(fr, k0, k1, t, P)
    tt = fr / max(1, total - 1)
    if ENV: tt = ENV.orbit_progress(fr)
    for ob, p0, v, spin in drift:
        key(ob, fr, loc=p0 + v * tt, rot=(Quaternion(spin.axis, spin.angle * tt) if spin else None))
    # camera: slow orbit and push-in, focus held on the reacting atoms
    cv = cam_vec0.copy(); cv.rotate(Quaternion(Vector((0, 0, 1)), math.radians(a.orbit) * (tt - 0.5)))
    cv *= (1 - a.dolly * min(tt, 1.0))
    cam.location = centre + cv
    cam.rotation_quaternion = (-cv).to_track_quat("-Z", "Y")
    cam.data.dof.focus_distance = (focus_point(P) - cam.location).length
    cam.keyframe_insert("location", frame=fr); cam.keyframe_insert("rotation_quaternion", frame=fr)
    cam.data.keyframe_insert("dof.focus_distance", frame=fr)
    if SIGNS: sign_frame(fr, k0, k1, s0, s1, t, P)
    if ENV: ENV.frame(fr, P, focus_point(P))

for ob in list(bpy.data.objects) + list(bpy.data.cameras):
    ad = ob.animation_data
    if ad and ad.action:
        try:
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
        except AttributeError:
            pass

out_dir = a.out + "_frames"; os.makedirs(out_dir, exist_ok=True)
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGB"
if a.still >= 0:
    sc.frame_set(a.still); sc.render.filepath = a.out + "_still.png"
    bpy.ops.render.render(write_still=True); print("STILL", a.out + "_still.png")
else:
    sc.render.filepath = os.path.join(out_dir, "####")
    bpy.ops.render.render(animation=True)
    print("FRAMES", out_dir, total)
