# clip_check.py plus two things it lacks.
#   py -3 scripts/blender/mech_romp_check.py x.anim.json
# 1. A conjugated C-O range: a C-O single bond on an sp2 carbon (vinyl ether =CH-O ~1.35-1.37 A;
#    Fischer carbene M=C-O shorter still) is not an sp3 ether. Also waived on a carbon whose blended
#    order exceeds 1 (an interpolation keyframe between the Fischer carbene and its metallacycle). clip_check's own audit runs unchanged;
#    only C-O order-1 failures between 1.32 and 1.38 A on a doubly bonded carbon are waived.
# 2. A MID-MOVE audit of what anim.py actually draws: it moves each atom in a straight line with
#    ease(t) = 6t^5 - 15t^4 + 10t^3. At t = 0.25, 0.5 and 0.75 of every move, after that ease, each bond
#    present in both states must stay within 85-115 % of its (interpolated) length, and no two heavy
#    atoms bonded in neither state may come closer than 1.2 A. A failure here is an atom passing
#    through another, or a ring collapsing, between two individually correct states.
# 3. A HELD-STATE contact audit (clip_check only counts d < 1.6 A): in every state the viewer rests on
#    (not in the clip's "through" list), for atoms neither bonded nor sharing a neighbour (non-1,3),
#    hidden cyclohexyl H included: H...Cl >= 2.4 A, H...H >= 1.8 A, H...other heavy >= 2.3 A,
#    heavy...heavy >= 2.8 A (para carbons of one benzene ring, 2.79 A by geometry, excepted).
import sys, os, json, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import clip_check

def ease(t): return t * t * t * (t * (t * 6 - 15) + 10)

def midmove(c, lo=0.85, hi=1.15, contact=1.2):
    out = []
    S = c["states"]
    for k in range(len(S) - 1):
        a, b = S[k], S[k + 1]
        ids = [i for i in a["atoms"] if i in b["atoms"]]
        A = np.array([a["atoms"][i][1:4] for i in ids], float); B = np.array([b["atoms"][i][1:4] for i in ids], float)
        ix = {i: n for n, i in enumerate(ids)}
        ba = {tuple(sorted(x[:2])) for x in a["bonds"]}; bb = {tuple(sorted(x[:2])) for x in b["bonds"]}
        both = [(ix[x], ix[y]) for x, y in ba & bb]
        either = ba | bb
        heavy = [n for n, i in enumerate(ids) if a["atoms"][i][0] != "H"]
        worst_b, worst_c = (9.0, None), (9.0, None)
        for t in (0.25, 0.5, 0.75):
            s = ease(t); X = A + (B - A) * s
            for x, y in both:
                ref = (1 - s) * np.linalg.norm(A[x] - A[y]) + s * np.linalg.norm(B[x] - B[y])
                r = np.linalg.norm(X[x] - X[y]) / ref
                if -abs(np.log(r)) < worst_b[0]: worst_b = (-abs(np.log(r)), (ids[x], ids[y], round(float(r), 3), t))
            H = X[heavy]; d = np.linalg.norm(H[:, None] - H[None], axis=2); np.fill_diagonal(d, 9)
            for p, q in zip(*np.where(d < contact)):
                if p < q and tuple(sorted((ids[heavy[p]], ids[heavy[q]]))) not in either:
                    if d[p, q] < worst_c[0]: worst_c = (float(d[p, q]), (ids[heavy[p]], ids[heavy[q]], t))
                    out.append("move %d t=%.2f: %s...%s %.2f A (non-bonded heavy atoms)" % (k, t, ids[heavy[p]], ids[heavy[q]], d[p, q]))
            for x, y in both:
                ref = (1 - s) * np.linalg.norm(A[x] - A[y]) + s * np.linalg.norm(B[x] - B[y])
                r = np.linalg.norm(X[x] - X[y]) / ref
                if not lo <= r <= hi: out.append("move %d t=%.2f: bond %s-%s at %.0f %%" % (k, t, ids[x], ids[y], 100 * r))
        print("  move %d: worst retained bond %s, closest non-bonded heavy pair %s" % (
            k, "%.0f %% %s" % (100 * worst_b[1][2], worst_b[1][:2]) if worst_b[1] else "-",
            "%.2f A %s" % (worst_c[0], worst_c[1][:2]) if worst_c[1] else ">= %.1f A" % contact))
    return out

HELD_MIN = {"H-Cl": 2.4, "H-H": 1.8, "H-X": 2.3, "X-X": 2.8}
def held_contacts(c):
    out = []
    thr = set(c.get("through", []))
    for k, st in enumerate(c["states"]):
        if k in thr: continue
        ids = list(st["atoms"]); el = [st["atoms"][i][0] for i in ids]; ix = {i: n for n, i in enumerate(ids)}
        X = np.array([st["atoms"][i][1:4] for i in ids], float)
        A = np.zeros((len(ids), len(ids)), bool)
        for a, b, _ in st["bonds"]: A[ix[a], ix[b]] = A[ix[b], ix[a]] = True
        near = A | (A.astype(int) @ A.astype(int) > 0); np.fill_diagonal(near, True)
        d = np.linalg.norm(X[:, None] - X[None], axis=2)
        arom = {i for a, b, o in st["bonds"] if o == 1.5 for i in (a, b)}
        for p, q in zip(*np.where(~near & (d < 2.8))):
            if p > q or (ids[p] in arom and ids[q] in arom): continue   # benzene para C...C is 2.78-2.80 A by construction
            e = sorted((el[p], el[q]), key=lambda x: x != "H")
            key = "H-H" if e == ["H", "H"] else "H-Cl" if e == ["H", "Cl"] else "H-X" if e[0] == "H" else "X-X"
            if d[p, q] < HELD_MIN[key]: out.append((round(float(d[p, q]), 2), k, key, ids[p], ids[q]))
    return sorted(out)

if __name__ == "__main__":
    c = json.load(open(sys.argv[1]))
    res = clip_check.audit(c)
    keep, waived = [], []
    for f in res["failures"]:
        m = re.match(r"state (\d+): C-O order 1(?:\.0)? = ([\d.]+) A", f)
        if m and 1.32 <= float(m.group(2)) <= 1.38:
            st = c["states"][int(m.group(1))]
            el = {i: v[0] for i, v in st["atoms"].items()}
            X = {i: np.array(v[1:4]) for i, v in st["atoms"].items()}
            sp2 = {i for a, b, o in st["bonds"] if o > 1 for i in (a, b)}   # incl. blended orders of interpolation keyframes
            if any({el[a], el[b]} == {"C", "O"} and o == 1 and (a in sp2 or b in sp2)
                   and abs(np.linalg.norm(X[a] - X[b]) - float(m.group(2))) < 1.5e-3 for a, b, o in st["bonds"]):
                waived.append(f); continue
        keep.append(f)
    res["failures"], res["waived_conjugated_C_O"] = keep, waived
    print(json.dumps({k: res[k] for k in ("name", "atoms", "radical_counts", "failures", "waived_conjugated_C_O")}, indent=1))
    print("clashes per state:", [s["clashes"] for s in res["states"]])
    mm = midmove(c)
    print("mid-move failures: %d" % len(mm)); [print("  " + x) for x in mm[:12]]
    hc = held_contacts(c)
    print("held-state contacts under %s: %d" % (HELD_MIN, len(hc))); [print("  %.2f A state %d %s %s...%s" % x) for x in hc[:12]]
    sys.exit(1 if keep or mm or hc else 0)
