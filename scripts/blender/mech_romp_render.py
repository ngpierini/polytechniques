# Render a ROMP clip through the shared anim.py with ball-and-stick drawing (Blender).
#   blender -b -P scripts/blender/mech_romp_render.py -- --clip x.anim.json --out <dir>/<name> [anim.py args]
#
# anim.py is shared and is not edited. This wrapper reads its source, applies the
# replacements below in memory (each must match exactly once, or the render stops), and runs it:
#   * aromatic bonds as one stick plus a short inner stick (anim.py's 1.5 look reads as a C=C);
#   * "faded" spectators (PCy3 cyclohexyls): their H are left out of the rendered copy of the
#     clip (the audited .anim.json keeps them), their C are small and their sticks thin;
#   * O drawn deep red, so an ether O cannot be mistaken for an origin hue;
#   * "through" states (multi-step swings) run as one eased motion instead of stopping at each step;
#   * camera fitted to EVERY state (held and through: a straight-line move stays inside the box of its two
#     ends, so no atom can cut the frame edge mid-move) with atom radii over the whole orbit and dolly path
#     (pt.camera fits atom centres at the mid-orbit pose only); shallower depth of field;
#   * "exposure" (clip JSON, stops) lifts clips whose longer chain puts the camera further back.
import sys, os, json

HERE = os.path.dirname(os.path.abspath(__file__))
ANIM = os.path.join(HERE, "anim.py")
argv = sys.argv
k = argv.index("--clip") + 1
c = json.load(open(argv[k]))
faded = set(c.get("faded", []))
hide = {i for i in c["ids"] if i in faded and c["elements"][i] == "H"}
c["ids"] = [i for i in c["ids"] if i not in hide]
c["elements"] = {i: e for i, e in c["elements"].items() if i not in hide}
for st in c["states"]:
    st["atoms"] = {i: v for i, v in st["atoms"].items() if i not in hide}
    st["bonds"] = [b for b in st["bonds"] if b[0] not in hide and b[1] not in hide]
# reacting atoms: ends of every bond whose order changes; the frame is centred part-way toward them
def order(st, x, y):
    return next((o for a, b, o in st["bonds"] if {a, b} == {x, y}), 0)
react = set()
for s0, s1 in zip(c["states"], c["states"][1:]):
    for a, b, _ in s0["bonds"] + s1["bonds"]:
        if order(s0, a, b) != order(s1, a, b): react.update((a, b))
pts = [st["atoms"][i][1:4] for st in c["states"] for i in react if i in st["atoms"]]
RC = [sum(p[n] for p in pts) / len(pts) for n in range(3)] if pts else None
out = argv[argv.index("--out") + 1]
os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
render_json = out + ".render.json"
json.dump(c, open(render_json, "w"))
argv[k] = render_json

src = open(ANIM, encoding="utf-8").read()
def sub(old, new, n=1):
    global src
    assert src.count(old) == n, "anim.py changed; wrapper replacement not found: " + old[:60]
    src = src.replace(old, new)

sub('ACCENT = {"O": "#ff6f61",', 'ACCENT = {"O": "#e0302a",')
sub('organic("faded", "#3c4658" if el != "H" else "#56607a", rough=0.6)', 'organic("faded", "#8793ab", rough=0.6)')
sub('organic("faded_b", "#36404f", rough=0.6)', 'organic("faded_b", "#7c8ea8", rough=0.6)')
sub('cam, centre, dist = pt.camera(allpts, (0.32, -1.0, 0.18), lens=40, margin=1.08, dof=0.12)',
    'cam, centre, dist = fit_camera(allpts, (0.32, -1.0, 0.18), lens=40, margin=1.03, dof=0.3)')
sub('sc.view_settings.look = "AgX - Punchy"', 'sc.view_settings.look = "AgX - Punchy"; sc.view_settings.exposure = float(clip.get("exposure", 0.0))')

# "through": states passed without a hold; the moves on either side run as ONE eased motion
# (piecewise-linear path, single ease), so a multi-step swing does not stop at each step.
sub('''    segments.append(("hold", k, max(1, round(holds[k] * fps))))''',
    '''    if k not in THROUGH: segments.append(("hold", k, max(1, round(holds[k] * fps))))''')
sub('''segments = []
for k in range(len(states)):''', '''RUN = [0.0]
THROUGH = set(clip.get("through", []))
segments = []
for k in range(len(states)):''')
sub('''def state_at(frame):
    f = frame
    for kind, k, n in segments:
        if f < n:
            return (k, k, 0.0) if kind == "hold" else (k, k + 1, ease(f / n))
        f -= n
    return (len(states) - 1, len(states) - 1, 0.0)''', '''def state_at(frame):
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
    return (len(states) - 1, len(states) - 1, 0.0)''')

sub('g = math.sin(math.pi * t) if o0 != o1 else 0.0', 'g = math.sin(math.pi * RUN[0]) if o0 != o1 else 0.0')

# bond drawing: anim.py's order-1.5 look (a centre stick plus a full-length side stick) reads as a second
# C=C, so every phenyl looked like six double bonds. Here an aromatic bond (1.5 in both states) is one full
# single-bond stick plus a thin, shortened stick on the ring's inner side; a double bond stays two equal
# sticks; a bond part-way between single and double (a half-formed C=C, 1.49 in keyframes) is a single
# stick splitting into two, so it reads as neither.
sub("""        rc, rs, off = stick_params(o)
        if x in FADED and y in FADED: rc, rs = rc * 0.55, rs * 0.55
        if x not in P or y not in P: rc = rs = 0""", """        rc, rs, off = stick_params(o)
        r3 = rs if o > 2.5 else rs * min(1.0, max(0.0, (o - 1.5) * 2))
        arom = o0 == 1.5 and o1 == 1.5
        if arom: rc, rs, off, r3 = 0.10, 0.045, 0.20, 0.0
        elif between(o): r3 = rs
        if x in FADED and y in FADED: rc, rs, r3 = rc * 0.75, rs * 0.75, r3 * 0.75
        if x not in P or y not in P: rc = rs = r3 = 0""")
sub("""        perp = (ref - pa) if ref is not None else Vector((0, 0, 1))""",
    """        if arom: ref = next((P[j] for j in neighbours(st, x) if j != y and j in P and order(st, bkey(x, j)) == 1.5), ref)   # ring's inner side
        perp = (ref - pa) if ref is not None else Vector((0, 0, 1))""")
sub("""(rs if o > 2.5 or between(o) else rs * min(1.0, max(0.0, (o - 1.5) * 2)), -1)""", """(r3, -1)""")
sub("""scale=(r_, r_, d.length if r_ > 0 else 0.0), rot=q)""", """scale=(r_, r_, (d.length * (0.62 if arom and n_ else 1.0)) if r_ > 0 else 0.0), rot=q)""")

FIT = '''
RC = %r
def fit_camera(points, direction, lens=40, margin=1.04, dof=None, pad=0.45, pull=0.15):
    """pt.camera, but every atom (centre + pad) stays in frame over the whole orbit and dolly."""
    lo, hi = pt.bounds(points); centre = (lo + hi) / 2
    if RC: centre = centre * (1 - pull) + Vector(RC) * pull
    d0 = Vector(direction).normalized()
    tan_h = 18 / lens; tan_v = tan_h * a.height / a.width
    dist = 0
    for n in range(13):
        tt = n / 12; d = d0.copy(); d.rotate(Quaternion(Vector((0, 0, 1)), math.radians(a.orbit) * (tt - 0.5)))
        rot = (-d).to_track_quat("-Z", "Y").to_matrix(); right, up = rot.col[0], rot.col[1]
        need = 0
        for p in points:
            v = p - centre; x, y, z = v.dot(right), v.dot(up), v.dot(d)
            need = max(need, (abs(x) + pad) * margin / tan_h + z + pad, (abs(y) + pad) * margin / tan_v + z + pad)
        dist = max(dist, need / (1 - a.dolly * tt))
    cd = bpy.data.cameras.new("cam"); cd.lens = lens; cd.sensor_fit = "AUTO"
    cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
    cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = (-d0).to_track_quat("-Z", "Y")
    cam.location = centre + d0 * dist
    if dof: cd.dof.use_dof = True; cd.dof.focus_distance = dist; cd.dof.aperture_fstop = dof
    return cam, centre, dist
''' % (RC,)
sub('# ---- camera and light ------------------------------------------------------',
    '# ---- camera and light ------------------------------------------------------' + FIT)

exec(compile(src, ANIM, "exec"), {"__name__": "__main__", "__file__": ANIM})
