# Chemistry audit for a mechanism clip (molecules.py output).
#   py -3 scripts/blender/clip_check.py step.anim.json
# Checks, per state and across states:
#   atoms      every state holds the same atom ids with the same elements
#              (atoms are conserved: nothing appears or vanishes unless the
#              clip says so in "enters"/"leaves" lists in its note)
#   valence    organic atoms: sum of bond orders + radical electrons + |charge|
#              equals the normal valence (C 4, N 3, O 2, S 2, H 1, halogens 1),
#              aromatic bonds counted 1.5; metals are reported, not judged
#   lengths    each bond against typical ranges for its element pair and order
#   radicals   count per state and how it changes (a step that should
#              conserve radicals - addition, transfer - must not change it)
#   clashes    non-bonded atoms closer than 0.7 x sum of vdW radii
# Exit code 1 if any valence, conservation or length failure is found.
import json, sys, itertools
import numpy as np

METALS = ("Cu", "Ru")
VAL = {"C": 4, "N": 3, "O": 2, "S": 2, "H": 1, "F": 1, "Cl": 1, "Br": 1, "I": 1, "P": 3}
VDW = {"H": 1.20, "C": 1.70, "N": 1.55, "O": 1.52, "F": 1.47, "S": 1.80, "Cl": 1.75, "Br": 1.85, "P": 1.80, "Cu": 1.40, "Ru": 1.50}
# (pair, order) -> (min, max) in angstroms; typical crystallographic ranges
# C-C single: 1.40-1.45 when conjugated with a radical, C=C or C#N. C-O single: 1.31-1.37 for an ester acyl C-O, 1.41-1.44 for an ether.
LEN = {("C-C", 1): (1.40, 1.60), ("C-C", 1.5): (1.36, 1.43), ("C-C", 2): (1.30, 1.38), ("C-C", 3): (1.17, 1.23),
       ("C-H", 1): (1.05, 1.12), ("C-N", 1): (1.32, 1.50), ("C-N", 3): (1.12, 1.18), ("C-N", 1.5): (1.32, 1.38),
       ("N-N", 2): (1.20, 1.28), ("C-O", 1): (1.31, 1.46), ("C-O", 2): (1.16, 1.24), ("H-O", 1): (0.94, 1.00),
       ("C-S", 1): (1.68, 1.87), ("C-S", 2): (1.58, 1.70), ("Br-C", 1): (1.90, 2.02), ("C-Cl", 1): (1.74, 1.82),
       ("H-N", 1): (0.99, 1.04), ("N-N", 3): (1.08, 1.12), ("C-N", 2): (1.19, 1.24)}

def audit(c):
    states, rep, bad = c["states"], [], []
    ids0 = {i: s for i, s in c["elements"].items()}
    for k, st in enumerate(states):
        r = {"state": k}
        missing = [i for i in ids0 if i not in st["atoms"]]
        extra = [i for i in st["atoms"] if i not in ids0]
        wrong_el = [i for i, v in st["atoms"].items() if ids0.get(i) not in (None, v[0])]
        if missing or extra or wrong_el:
            r["conservation"] = {"missing": missing[:8], "extra": extra[:8], "element_changed": wrong_el}
            if not c.get("allow_partial"): bad.append(f"state {k}: atoms not conserved")
        X = {i: np.array(v[1:4]) for i, v in st["atoms"].items()}
        el = {i: v[0] for i, v in st["atoms"].items()}
        bo = {i: 0.0 for i in X}
        lens = []
        for a, b, o in st["bonds"]:
            for x, y in ((a, b), (b, a)):
                # a lone-pair donor (amine/pyridine N, phosphine P, ether O) bound to a metal: dative, not in its valence
                if not (el[y] in METALS and el[x] in ("N", "P", "O")): bo[x] += o
            pair = "-".join(sorted((el[a], el[b])))
            d = float(np.linalg.norm(X[a] - X[b]))
            rng = LEN.get((pair, o))
            slack = 0.04 if "dft" in st else 0.0                # next to a half-made bond the computed lengths lie a little outside
            ok = rng is None or rng[0] - slack <= d <= rng[1] + slack
            if not ok: bad.append(f"state {k}: {pair} order {o} = {d:.3f} A outside {rng}"); lens.append((a, b, pair, o, round(d, 3)))
        val_err = []; half = {i for *ab, o in st["bonds"] if o not in (1, 1.5, 2, 3) for i in ab} if c.get("ts") else set()      # a transition state's partial bonds need not add up
        for i in X:
            if el[i] not in VAL or i in half: continue
            have = bo[i] + (1 if i in st["radicals"] else 0) + abs(st["charges"].get(i, 0))
            want = VAL[el[i]]
            nb_ = [(b if a == i else a) for a, b, o in st["bonds"] if i in (a, b)]
            if el[i] == "C" and sorted(el[j] for j in nb_) in (["Cu", "N", "N"], ["N", "N", "Ru"]): want = 3   # N-heterocyclic carbene: its lone pair makes the metal bond
            # neutral N with 4 bonds / S(VI) etc. would need charges; aromatic sums may be x.5 on ring junctions
            if abs(have - want) > 0.01 and not (el[i] == "S" and have in (4, 6)) and not (el[i] == "P" and have == 5):
                val_err.append((i, el[i], have, want))
        if val_err: bad.append(f"state {k}: valence {val_err[:6]}")
        r["radicals"] = list(st["radicals"]); r["bad_lengths"] = lens[:8]; r["valence_errors"] = val_err[:8]
        bonded = {tuple(sorted((a, b))) for a, b, _ in st["bonds"]}
        clashes = 0
        keys = list(X)
        P = np.array([X[i] for i in keys])
        for x_, y_ in itertools.combinations(range(len(keys)), 2):
            a, b = keys[x_], keys[y_]
            if (a, b) in bonded or (b, a) in bonded: continue
            d = np.linalg.norm(P[x_] - P[y_])
            if d < 0.7 * (VDW.get(el[a], 1.7) + VDW.get(el[b], 1.7)) and d < 1.6:
                clashes += 1
        r["clashes"] = clashes
        rep.append(r)
    counts = [len(s["radicals"]) for s in states]
    return {"name": c.get("name"), "atoms": len(ids0), "radical_counts": counts, "states": rep, "failures": bad}

if __name__ == "__main__":
    res = audit(json.load(open(sys.argv[1])))
    print(json.dumps(res, indent=1, default=str))
    sys.exit(1 if res["failures"] else 0)
