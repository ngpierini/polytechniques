# Deterministic geometry audit for the Blender models.
#
#   py -3 scripts/blender/geometry_check.py model.geom.json [--targets targets.json]
#
# Every model script writes <out>.geom.json with common.dump_geometry(...):
#   {"kind": "atomistic" | "coarse",
#    "atoms": [[element, x, y, z], ...],          # angstroms (coarse: bead units, see meta)
#    "bonds": [[i, j], ...],
#    "chains": [[i0, i1, ...], ...],              # ordered backbone index lists
#    "stems":  [[i_start, i_end], ...],           # optional: straight crystalline stems
#    "meta": {...}}                               # free-form: what the numbers mean
#
# It reports what the model actually contains, so a judge compares numbers,
# not impressions:
#   bonds      length mean/sd/min/max per element pair
#   angles     bond angle mean/sd/min/max per (end-centre-end) triple
#   torsions   per chain: fraction trans (|tau| > 120), g+ (0..120), g- (-120..0),
#              and the mean |tau| within each state
#   chains     bonds n, mean bond l, contour L, end-to-end R, Rg,
#              C_n = R^2/(n l^2), Rg^2/R^2 (Gaussian: 1/6), and for long
#              chains the C_n estimated from internal distances <R^2(k)>/(k l^2)
#              at k = n/4, n/2 (less noisy than one end-to-end vector)
#   clashes    non-bonded pairs separated by >= 3 bonds that sit closer than
#              0.75 x the sum of van der Waals radii (atomistic) or 0.8 x mean
#              bond length (coarse)
#   stems      nearest-neighbour stem-axis spacings (crystal lattice check)
# With --targets, each target {"metric": dotted.path, "min": a, "max": b}
# is checked and the exit code is 1 if any fails.

import json, math, sys, argparse
import numpy as np
from collections import defaultdict
from scipy.spatial import cKDTree

VDW = {"H": 1.20, "C": 1.70, "N": 1.55, "O": 1.52, "F": 1.47, "Si": 2.10, "S": 1.80, "Cl": 1.75}

def stats(v):
    v = np.asarray(v, float)
    if not len(v): return None
    return {"n": int(len(v)), "mean": round(float(v.mean()), 4), "sd": round(float(v.std()), 4),
            "min": round(float(v.min()), 4), "max": round(float(v.max()), 4)}

def dihedral(p0, p1, p2, p3):
    b0, b1, b2 = p0 - p1, p2 - p1, p3 - p2
    b1n = b1 / np.linalg.norm(b1)
    v = b0 - np.dot(b0, b1n) * b1n
    w = b2 - np.dot(b2, b1n) * b1n
    x = np.dot(v, w); y = np.dot(np.cross(b1n, v), w)
    return math.degrees(math.atan2(y, x))

def audit(g):
    el = [a[0] for a in g["atoms"]]
    X = np.array([a[1:4] for a in g["atoms"]], float)
    bonds = [tuple(b) for b in g["bonds"]]
    coarse = g.get("kind") == "coarse"
    nb = defaultdict(set)
    for i, j in bonds: nb[i].add(j); nb[j].add(i)
    out = {"kind": g.get("kind"), "atoms": len(el), "bonds_n": len(bonds), "meta": g.get("meta", {})}

    by_pair = defaultdict(list)
    for i, j in bonds:
        by_pair["-".join(sorted((el[i], el[j])))].append(float(np.linalg.norm(X[i] - X[j])))
    out["bonds"] = {k: stats(v) for k, v in sorted(by_pair.items())}

    by_angle = defaultdict(list)
    for c in range(len(el)):
        ns = sorted(nb[c])
        for a_ in range(len(ns)):
            for b_ in range(a_ + 1, len(ns)):
                i, j = ns[a_], ns[b_]
                u, v = X[i] - X[c], X[j] - X[c]
                cosv = np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v))
                key = "-".join([min(el[i], el[j]), el[c], max(el[i], el[j])])
                by_angle[key].append(math.degrees(math.acos(max(-1, min(1, cosv)))))
    out["angles"] = {k: stats(v) for k, v in sorted(by_angle.items())}

    chains = []
    for ch in g.get("chains", []):
        P = X[ch]; n = len(ch) - 1
        if n < 1: continue
        seg = np.linalg.norm(np.diff(P, axis=0), axis=1); l = float(seg.mean())
        R = float(np.linalg.norm(P[-1] - P[0])); cm = P.mean(0)
        Rg2 = float(((P - cm) ** 2).sum(1).mean())
        rec = {"bonds": n, "bond_mean": round(l, 4), "contour": round(float(seg.sum()), 3),
               "R": round(R, 3), "Rg": round(math.sqrt(Rg2), 3),
               "C_n": round(R * R / (n * l * l), 3), "Rg2_over_R2": round(Rg2 / (R * R), 4) if R > 0 else None}
        # C(k) = <R^2(k)>/(k l^2) over every window of k bonds. Small k is well
        # averaged even in one chain and climbs towards C_inf; one chain's
        # end-to-end C_n is chi-square noisy (a value 1/3 of the mean is common),
        # so judge the generator by C(k) and the chosen chain by C_n.
        for k in (5, 10, 20, 50, 100, 200):
            if k <= n // 3:
                d2 = ((P[k:] - P[:-k]) ** 2).sum(1).mean()
                rec[f"C_k{k}"] = round(float(d2 / (k * l * l)), 3)
        if n >= 3:
            t = [dihedral(P[i], P[i + 1], P[i + 2], P[i + 3]) for i in range(n - 2)]
            ta = np.array(t)
            tr, gp, gm = ta[np.abs(ta) > 120], ta[(ta > 0) & (ta <= 120)], ta[(ta < 0) & (ta >= -120)]
            rec["torsions"] = {"n": len(t), "trans_frac": round(len(tr) / len(t), 3),
                               "gplus_frac": round(len(gp) / len(t), 3), "gminus_frac": round(len(gm) / len(t), 3),
                               "trans_mean_abs": round(float(np.abs(tr).mean()), 2) if len(tr) else None,
                               "gplus_mean": round(float(gp.mean()), 2) if len(gp) else None,
                               "gminus_mean": round(float(gm.mean()), 2) if len(gm) else None}
        chains.append(rec)
    out["chains"] = chains

    # non-bonded clashes, excluding pairs within 2 bonds of each other
    tree = cKDTree(X)
    lmean = float(np.mean([np.linalg.norm(X[i] - X[j]) for i, j in bonds])) if bonds else 1.0
    cutoff = 0.8 * lmean if coarse else 0.75 * 2 * max(VDW.get(e, 1.7) for e in set(el))
    clashes, worst = 0, None
    for i, j in tree.query_pairs(cutoff):
        if j in nb[i] or nb[i] & nb[j]: continue
        d = float(np.linalg.norm(X[i] - X[j]))
        lim = 0.8 * lmean if coarse else 0.75 * (VDW.get(el[i], 1.7) + VDW.get(el[j], 1.7))
        if d < lim:
            clashes += 1
            if worst is None or d / lim < worst["ratio"]:
                worst = {"i": i, "j": j, "els": f"{el[i]}-{el[j]}", "d": round(d, 3), "limit": round(lim, 3), "ratio": round(d / lim, 3)}
    out["clashes"] = {"count": clashes, "worst": worst}

    if g.get("stems"):
        mids = np.array([(X[a] + X[b]) / 2 for a, b in g["stems"]])
        axes = np.array([(X[b] - X[a]) / np.linalg.norm(X[b] - X[a]) for a, b in g["stems"]])
        ax = axes.mean(0); ax /= np.linalg.norm(ax)
        proj = mids - np.outer(mids @ ax, ax)          # stem positions in the plane normal to the chain axis
        st = cKDTree(proj); d, _ = st.query(proj, k=min(3, len(proj)))
        out["stems"] = {"n": len(g["stems"]), "nn_spacing": stats(d[:, 1]) if d.ndim > 1 else None,
                        "axis_parallelism_deg": stats([math.degrees(math.acos(min(1, abs(float(a @ ax))))) for a in axes])}
    return out

def lookup(d, path):
    for k in path.split("."):
        if isinstance(d, list): d = d[int(k)]
        else: d = d.get(k) if isinstance(d, dict) else None
        if d is None: return None
    return d

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("geom"); ap.add_argument("--targets")
    a = ap.parse_args()
    res = audit(json.load(open(a.geom)))
    failed = []
    if a.targets:
        for t in json.load(open(a.targets)):
            v = lookup(res, t["metric"])
            ok = v is not None and t.get("min", -1e18) <= v <= t.get("max", 1e18)
            t["value"] = v; t["pass"] = ok
            if not ok: failed.append(t)
        res["target_results"] = failed or "all pass"
    print(json.dumps(res, indent=1))
    sys.exit(1 if failed else 0)
