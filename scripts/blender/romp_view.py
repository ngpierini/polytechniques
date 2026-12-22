# Turns a finished ROMP clip so that its reacting ring is seen face-on and unobstructed.   py -3 scripts/blender/romp_view.py <clip.anim.json> <ids of the ring atoms, Ru first>
# The drawn chain counts too: in every state its atoms should not lie over one another, and what travels far (a molecule arriving or leaving) should travel across the screen.
# (Cover weighs 4: at 1.5 the propagation view left its forming ring 80 % covered. The cycloaddition and termination views were picked at 1.5.)
# All states turn together, so no shape changes. Scored on every state (and halfway between) with the ring atoms within 4.5 A, from anim.py's camera direction.
import sys, json, numpy as np
R = {"H": 0.20, "C": 0.30, "N": 0.30, "O": 0.30, "Cl": 0.40, "Ru": 0.52}
def score(Y, el, ring, fad, bonded):
    CV = np.array([0.32, -1.0, 0.18]); CV /= np.linalg.norm(CV); RT = np.cross(-CV, [0, 0, 1.0]); RT /= np.linalg.norm(RT); UP = np.cross(RT, -CV); s = np.stack([Y @ RT, Y @ UP], -1); z = Y @ CV; bad = 0
    pts = [(s[:, a], z[:, a], {a} | bonded[a]) for a in ring] + [((s[:, a] + s[:, b]) / 2, (z[:, a] + z[:, b]) / 2, {a, b}) for a, b in zip(ring, ring[1:] + ring[:1])]
    pts.append((s[:, ring].mean(1), z[:, ring].mean(1), set(ring), 0.55))      # the open middle of the ring
    for p, h, ex, *r in pts:
        o = [n for n in range(len(el)) if n not in ex]; gap = np.linalg.norm(s[:, o] - p[:, None], axis=2) / (np.array([0.15 if fad[n] else R[el[n]] for n in o]) + (r or [0.25])[0]); bad += np.clip(1.15 - np.where(z[:, o] > h[:, None], gap, 9), 0, None).sum() / len(Y)
    area = [np.linalg.norm(np.cross(q[2] - q[0], q[3] - q[1])) for q in Y[:, ring]]; flat = [abs(np.cross(q[2] - q[0], q[3] - q[1])) for q in s[:, ring]]; wide = max(np.ptp(s[..., 0]), np.ptp(s[..., 1]) * 16 / 9)
    return -4 * bad + 5 * min(0.78, float(np.mean(np.array(flat) / area))) - 0.05 * wide, bad, float(np.mean(np.array(flat) / area)), wide
if __name__ == "__main__":
    import warnings; warnings.filterwarnings("ignore"); path, ring = sys.argv[1], sys.argv[2:]; c = json.load(open(path)); S = c["states"]; ids = list(S[0]["atoms"]); el = [S[0]["atoms"][i][0] for i in ids]; ix = {i: n for n, i in enumerate(ids)}; q = [ix[i] for i in ring]
    X = np.array([[s["atoms"][i][1:4] for i in ids] for s in S], float); mid = X.reshape(-1, 3).mean(0); X -= mid; T = np.concatenate([X, (X[1:] + X[:-1]) / 2]); T = T[[max(np.linalg.norm(t[a] - t[q[0]]) for a in q) < 4.5 for t in T]]
    fad = [i in set(c.get("faded", [])) for i in ids]; keep = [n for n in range(len(ids)) if not (fad[n] and el[n] == "H")]; back = {n: k for k, n in enumerate(keep)}; bonded = {back[a]: {back[m] for s in S for x, y, o in s["bonds"] for n, m in ((ix[x], ix[y]), (ix[y], ix[x])) if n == a and m in back and m in q} for a in q}
    show = [n for n in range(len(ids)) if not fad[n] and el[n] != "H"]; CV = np.array([0.32, -1.0, 0.18]); CV /= np.linalg.norm(CV); RT = np.cross(-CV, [0, 0, 1.0]); RT /= np.linalg.norm(RT); UP = np.cross(RT, -CV)
    def piled(Q): Y = X[:, show] @ Q.T; p = np.stack([Y @ RT, Y @ UP], -1); d = np.linalg.norm(p[:, :, None] - p[:, None], axis=3) + 9 * np.eye(len(show)); return float(np.clip(1 - d.min(2) / 0.9, 0, None).mean())
    W = np.diff(X[:, show], axis=0); far = np.linalg.norm(W, axis=2) > 1.5; W = W[far]
    def across(Q): V = W @ Q.T; return float((np.linalg.norm(np.stack([V @ RT, V @ UP], -1), axis=1) / np.linalg.norm(V, axis=1)).mean()) if len(W) else 1.0
    def f(Q): v = score(T[:, keep] @ Q.T, [el[n] for n in keep], [back[a] for a in q], [fad[n] for n in keep], bonded); return (v[0] - 12 * piled(Q) + 3 * across(Q), *v[1:])
    rng = np.random.default_rng(1); best = (f(np.eye(3)), np.eye(3)); print("now    score %.2f, covered %.2f, face-on %.2f, width %.1f A" % best[0])
    def rot(v): t = np.linalg.norm(v); k = v / t; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]]); return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * K @ K
    top = []
    for _ in range(2500): Q, _r = np.linalg.qr(rng.normal(size=(3, 3))); Q = Q * np.sign(np.linalg.det(Q)); top.append((f(Q), Q))
    for v, Q in sorted(top, key=lambda t: -t[0][0])[:6]:
        for n in range(150):
            P = rot(rng.normal(size=3) * 0.25 * (1 - n / 160)) @ Q; w = f(P)
            if w[0] > v[0]: v, Q = w, P
        if v[0] > best[0][0]: best = (v, Q)
    print("turned score %.2f, covered %.2f, face-on %.2f, width %.1f A" % best[0], "chain over itself %.2f, travel across the screen %.2f" % (piled(best[1]), across(best[1]))); Y = X @ best[1].T
    for s, y in zip(S, Y): s["atoms"] = {i: [e, *(round(float(t), 5) for t in p)] for i, e, p in zip(ids, el, y)}
    json.dump(c, open(path, "w"), indent=0)
