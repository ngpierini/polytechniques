# Visibility audit of the RENDERED held states of a ROMP clip, from the camera mech_romp_render.py builds.
#   py -3 scripts/blender/mech_romp_viewcheck.py <x.render.json> [--orbit 8 --dolly 0.03]
# For every held state (not "through"), at the frame where its hold ends (the last frame = the poster),
# the reacting atoms (ends of every bond whose order changes in the clip) and the midpoints of those bonds
# that exist in the state are projected through the real perspective camera (fit_camera + orbit + dolly).
# Reported per key: the worst ratio (screen gap) / (drawn radius of key + drawn radius of a NEARER atom not
# bonded to it); < 1.0 means the nearer atom covers the key's centre region. Also: how far each changing
# double bond's two sticks separate on screen (|offset . view| < 0.7 means they do), and the phenyl tilt.
import sys, json, math
import numpy as np

a = sys.argv[1:]; path = a[0]
orbit = float(a[a.index("--orbit") + 1]) if "--orbit" in a else 8.0
dolly = float(a[a.index("--dolly") + 1]) if "--dolly" in a else 0.03
c = json.load(open(path)); S = c["states"]; th = set(c.get("through", [])); FAD = set(c.get("faded", []))
BS = {"H": 0.20, "C": 0.30, "N": 0.30, "O": 0.30, "P": 0.36, "Cl": 0.40, "Ru": 0.52}
rad = lambda i, el: 0.15 if i in FAD else BS.get(el, 0.30)
U = lambda v: v / np.linalg.norm(v)
def order(st, x, y): return next((o for p, q, o in st["bonds"] if {p, q} == {x, y}), 0)
def zrot(v, deg):
    t = math.radians(deg); return np.array([v[0] * math.cos(t) - v[1] * math.sin(t), v[0] * math.sin(t) + v[1] * math.cos(t), v[2]])
# timeline (through states get no hold)
fps = 30; f = 0; endf = {}
for k in range(len(S)):
    if k not in th: f += max(1, round(c["holds"][k] * fps)); endf[k] = f - 1
    if k < len(c["moves"]): f += max(1, round(c["moves"][k] * fps))
total = f
chg = set(); react = set()
for s0, s1 in zip(S, S[1:]):
    for x, y, _ in s0["bonds"] + s1["bonds"]:
        if order(s0, x, y) != order(s1, x, y): chg.add(tuple(sorted((x, y)))); react.update((x, y))
allp = np.array([v[1:4] for st in S for v in st["atoms"].values()])
lo, hi = allp.min(0), allp.max(0); cen = (lo + hi) / 2
rp = [st["atoms"][i][1:4] for st in S for i in react if i in st["atoms"]]
if rp: cen = cen * 0.85 + np.mean(rp, 0) * 0.15
d0 = U(np.array((0.32, -1.0, 0.18))); tan_h = 18 / 40; tan_v = tan_h * 720 / 1280; dist = 0
def basis(d):
    fwd = -d; right = U(np.cross(fwd, (0, 0, 1))); up = np.cross(right, fwd); return fwd, right, up
for n in range(13):
    tt = n / 12; d = zrot(d0, orbit * (tt - 0.5)); fwd, right, up = basis(d); need = 0
    for p in allp:
        v = p - cen; x, y, z = v @ right, v @ up, v @ d
        need = max(need, (abs(x) + 0.45) * 1.03 / tan_h + z + 0.45, (abs(y) + 0.45) * 1.03 / tan_v + z + 0.45)
    dist = max(dist, need / (1 - dolly * tt))
ph = ["m51", "m52", "m53", "m54", "m55", "m56"]
for k in sorted(endf):
    st = S[k]; fr = endf[k]; tt = fr / max(1, total - 1)
    cv = zrot(d0 * dist, orbit * (tt - 0.5)) * (1 - dolly * tt); cam = cen + cv; fwd, right, up = basis(U(cv))
    ids = [i for i in st["atoms"] if not (i in FAD and st["atoms"][i][0] == "H")]   # cyclohexyl H are not drawn
    X = {i: np.array(st["atoms"][i][1:4]) for i in ids}
    def proj(p):
        v = p - cam; z = v @ fwd; return np.array((v @ right, v @ up)) / z, z
    PJ = {i: proj(X[i]) for i in ids}
    nb = {i: set() for i in ids}
    for x, y, _ in st["bonds"]:
        if x in nb and y in nb: nb[x].add(y); nb[y].add(x)
    keys = [(i, X[i], rad(i, st["atoms"][i][0]), {i} | nb[i]) for i in sorted(react) if i in X]
    keys += [("%s-%s" % b, (X[b[0]] + X[b[1]]) / 2, 0.12, set(b)) for b in sorted(chg) if order(st, *b) and all(i in X for i in b)]
    worst = []
    for name, p, r, ex in keys:
        (sp, z) = proj(p); w = (9.0, None)
        for j in ids:
            if j in ex: continue
            sj, zj = PJ[j]
            if zj < z - 0.05:   # nearer the lens
                ratio = np.linalg.norm(sj - sp) / (r / z + rad(j, st["atoms"][j][0]) / zj)
                if ratio < w[0]: w = (ratio, j)
        worst.append((round(w[0], 2), name, w[1]))
    worst.sort()
    dbl = []
    for x, y in sorted(chg):
        if order(st, x, y) == 2 and x in X and y in X:
            ref = next((j for p_, q_, _ in st["bonds"] for j in ((q_,) if p_ == x else (p_,) if q_ == x else ()) if j != y), None) or \
                  next((j for p_, q_, _ in st["bonds"] for j in ((q_,) if p_ == y else (p_,) if q_ == y else ()) if j != x), None)
            dv = U(X[y] - X[x]); pp = U((X[ref] - X[x]) - dv * ((X[ref] - X[x]) @ dv))
            dbl.append("%s=%s %.2f" % (x, y, abs(pp @ fwd)))
    pht = ""
    if all(i in X for i in ph):
        P = np.array([X[i] for i in ph]); nrm = np.linalg.svd(P - P.mean(0))[2][-1]; pht = " phenyl |n.view| %.2f" % abs(nrm @ fwd)
    print("state %d (frame %d): closest key/nearer-atom ratios %s | double-bond stick offset |.view| %s%s" % (k, fr, [(float(r_), n_, j_) for r_, n_, j_ in worst[:3]], dbl, pht))
