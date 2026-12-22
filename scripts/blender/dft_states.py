# Puts computed transition states into finished mechanism clips.   py -3 scripts/blender/dft_states.py [clip ...]   (default: every clip in STEPS)
#
# clips/<clip>.anim.json holds MMFF94 states (mech_*.py). Each step of STEPS goes through a transition state computed for these films
# (DFT, wB97X-3c, gas phase; dft/<name>.xyz, whose 2nd line names the reacting atoms): a state is added between the two it joins,
# so every approved layout stays as it was. Run again after a mech_*.py run; states it added before are replaced.
#   from DFT     the reacting atoms and everything bonded to them, at the computed distances and angles
#                in ROMP also the whole H2IMes ligand
#   not DFT      the turn about the forming bond (the model's chain end is one methyl, the clip's chain is longer), and all other atoms,
#                which ride rigidly on the DFT atom that carries them. Between states atoms move in straight lines: not a calculated path.
# Radical combination has no barrier and so no transition state; those steps stay as they are.
# Nor has the ethoxy ruthenacyclobutane's opening (ROMP termination) in the gas-phase model: its energy falls all the way from the ring to the Fischer carbene.
import sys, os, json, itertools
import numpy as np
from clip_check import audit, VDW
HERE = os.path.dirname(os.path.abspath(__file__))

# clip: [(state the step leaves from, computed step, {number in the xyz file's 2nd line: atom of the clip})], numbered without added states
STEPS = {
    "romp-ring-opening": [(0, "g3_open", {1: "m1", 2: "m50", 3: "m62", 4: "m63"})],
    "romp-propagation": [(3, "g3_add2", {1: "m1", 2: "m63", 3: "m72", 4: "m73"}), (4, "g3_open2", {1: "m1", 2: "m63", 3: "m72", 4: "m73"})],
    "romp-termination": [(3, "g3_eve", {1: "m1", 2: "m73", 3: "m81", 4: "m82"})],
    "atrp-activation": [(1, "atrp_act", {1: "m60", 2: "m7", 3: "m6"})],
    "atrp-deactivation": [(k, "atrp_act", {1: "m60", 2: "m7", 3: "m21"}) for k in (0, 1)],
    "romp-cycloaddition": [(2, "g3_add", {1: "m1", 2: "m50", 3: "m62", 4: "m63"})],
    "frp-termination-disproportionation": [(1, "mma_disp", {1: "m9", 2: "m90", 3: "m30", 4: "m29"})],
    "atrp-termination": [(1, "mma_disp", {1: "m11", 2: "m90", 3: "m42", 4: "m41"})],
    "petraft-activation": [(2, "pet_frag", {1: "m9", 2: "m41", 3: "m40"})],
    "petraft-deactivation": [(1, "pet_frag", {1: "m9", 2: "m41", 3: "m40"})],
    "petraft-oxidative": [(k, "pet_frag", {1: "m9", 2: "m41", 3: "m40"}) for k in (2, 3)],
    "frp-initiation": [(1, "sty_init", {1: "m2", 2: "m6", 3: "m7"})],
    "frp-propagation": [(1, "sty_prop", {1: "m10", 2: "m17", 3: "m18"}), (3, "sty_prop", {1: "m18", 2: "m25", 3: "m26"})],
    "atrp-propagation": [(1, "mma_prop", {1: "m11", 2: "m20", 3: "m21"})],
    "raft-initiation": [(1, "mma_init", {1: "m2", 2: "m10", 3: "m11"})],
    "raft-reinitiation": [(1, "mma_init", {1: "m60", 2: "m10", 3: "m11"})],
    "raft-pre-equilibrium": [(1, "raft_add", {1: "m9", 2: "m41", 3: "m40"}), (4, "raft_r", {1: "m60", 2: "m42", 3: "m40"})],
    "raft-main-equilibrium": [(k, "raft_add", dict(zip((1, 2, 3), p))) for k, p in ((0, ("m28", "m42", "m40")), (3, ("m9", "m41", "m40")), (4, ("m9", "m41", "m40")), (7, ("m28", "m42", "m40")))],
    "raft-propagation": [(1, "mma_prop", {1: "m9", 2: "m30", 3: "m31"})],
}
# clips whose states were embedded one by one, so that ester groups and chains swung round between them: the other states are
# rebuilt (MMFF94) from the bonded state with this number, which stays as it was
SETTLE = {"frp-initiation": 2, "raft-initiation": 2, "raft-reinitiation": 2, "raft-propagation": 2, "raft-termination": 2}
# a torsion of that bonded state set first to its computed value: the radical adds from above the plane of the C=C, not along its edge
TURN = {"frp-initiation": ("m8", "m7", "m6", "m2", -89)}
# hand-made in-between states that the computed one replaces, taken out first
DROP = {"romp-cycloaddition": [3, 4], "romp-ring-opening": [1, 2], "romp-propagation": [4, 5, 6, 8, 9], "romp-termination": [4, 5]}
# scenes laid out from the computed state outwards: {clip: the state it comes after}
AROUND = {"frp-termination-disproportionation": 1, "atrp-termination": 1, "atrp-deactivation": 1}
# seconds added to the computed step, taken off the last hold so that the narration still fits
LINGER = {"romp-cycloaddition": 0.45}
# the two thiocarbonyl exchanges, laid out anew from their intermediate (state `ref`). In the computed states (and in GFN2-xTB intermediates of the same
# models) the S-C bond being made or broken stands at 99-101 deg to the dithioester plane, the other lies in it (0-4 deg) and the phenyl is turned 30 deg.
# x: 0 = bond a upright, b flat; 1 = the reverse; between them both turn (an even turn, not calculated). path: (old state, x, gap of the free piece, hold, move after it)
POSE = {
    "raft-pre-equilibrium": dict(ref=2, a=("m9", "m41", -40), b=("m60", "m42", 60), path=[(0, 0, 6.5, 0.8, 1.2), (1, 0, 3.5, 0.1, 0.7), (2, 0.25, 0, 0, 0.35), (2, 0.5, 0, 0.6, 0.35), (2, 0.75, 0, 0, 0.7), (3, 1, 3.6, 0.1, 1.2), (4, 1, 6.5, 1.0, 0)]),
    "raft-main-equilibrium": dict(ref=1, a=("m9", "m41", -40), b=("m28", "m42", -40), path=[(0, 1, 5.0, 0.7, 0.8), (1, 0.75, 0, 0, 0.35), (1, 0.5, 0, 0.8, 0.35), (1, 0.25, 0, 0, 0.8), (2, 0, 5.0, 1.0, 0.8), (3, 0.25, 0, 0, 0.35), (3, 0.5, 0, 0.8, 0.35), (3, 0.75, 0, 0, 0.8), (4, 1, 5.0, 0.3, 0)]),
}
R0 = {"CC": 1.54, "CH": 1.09, "CS": 1.82, "BrC": 1.95, "BrCu": 2.40, "CN": 1.47, "NN": 1.25, "CRu": 1.98}
COV = {"H": .31, "C": .76, "N": .71, "O": .66, "S": 1.05, "Br": 1.20, "Cu": 1.32, "Cl": 1.02, "P": 1.07, "Ru": 1.46}
pt = lambda st, i: np.array(st["atoms"][i][1:4], float)
key = lambda a, b: tuple(sorted((a, b)))
orders = lambda st: {key(a, b): o for a, b, o in st["bonds"]}

def model(name):
    """Elements, positions, reacting atoms and bonds of a computed transition state (half-made bonds are not in the bond list)."""
    L = open(os.path.join(HERE, "dft", name + ".xyz")).read().splitlines(); n = int(L[0]); rows = [l.split() for l in L[2:2 + n]]
    el, X = [r[0] for r in rows], np.array([r[1:4] for r in rows], float); k = {int(a): int(b) for a, b in (q.split(":") for q in L[1].split())}
    D = np.linalg.norm(X[:, None] - X[None], axis=2); c = np.array([COV[e] for e in el]); m = np.array([e in ("Cu", "Ru") for e in el]); B = (D < np.where(m[:, None] | m[None], 1.25, 1.2) * (c[:, None] + c[None])) & (D > 0)
    return el, X, k, B

def fit(S, T, w):
    """S turned and shifted onto T (weights w), and the weighted rms left."""
    cs, ct = (w @ S) / w.sum(), (w @ T) / w.sum(); U, _, V = np.linalg.svd(((S - cs) * w[:, None]).T @ (T - ct)); d = np.sign(np.linalg.det(V.T @ U.T))
    Y = (S - cs) @ (V.T @ np.diag([1, 1, d]) @ U.T).T + ct; return Y, float(np.sqrt(w @ ((Y - T) ** 2).sum(1) / w.sum()))

def turned(X, p, u, deg):
    u = u / np.linalg.norm(u); t = np.radians(deg); V = X - p
    return p + V * np.cos(t) + np.cross(u, V) * np.sin(t) + np.outer(V @ u, u) * (1 - np.cos(t))

def h2imes(X, el, B, ru, core, film, Z, s0, s1, near):
    """The computed H2IMes laid where the computation has it relative to the core atoms, matched to the clip's atoms from Ru outwards (like to like, nearest first)."""
    q = next(j for j in np.flatnonzero(B[ru]) if [el[n] for n in np.flatnonzero(B[j])].count("N") == 2); C = X[core]; M = np.linalg.lstsq(C - C.mean(0), Z - Z.mean(0), rcond=None)[0]; Y = (X - C.mean(0)) @ M + Z.mean(0)
    assert np.abs(Y[core] - Z).max() < 1e-6; mid = lambda i: (pt(s0, i) + pt(s1, i)) / 2; at = dict(zip(core, film)); pair, todo = {int(ru): at[ru], int(q): at[q]}, [int(q)]
    while todo:
        j = todo.pop(0); mine = [int(n) for n in np.flatnonzero(B[j]) if n not in pair]; theirs = [i for i in near[pair[j]] if i not in pair.values()]; like = lambda n, i: (el[n], int(B[n].sum())) == (s0["atoms"][i][0], len(near[i]))
        way = [w for w in itertools.permutations(theirs) if len(w) == len(mine) and all(map(like, mine, w))]; assert way, ("H2IMes differs at", pair[j])
        new = dict(zip(mine, min(way, key=lambda w: sum(np.linalg.norm(Y[n] - mid(i)) for n, i in zip(mine, w))))); pair.update(new); todo += new
    assert len(pair) == 50; add = [n for n in pair if n not in core]; return film + [pair[n] for n in add], np.vstack([Z, Y[add]])

def crossing(s0, s1, name, ids, around=False, score=None):
    """The state in which the clip's atoms stand as in the computed transition state, between s0 and s1."""
    el, X, k, B = model(name); b0, b1 = orders(s0), orders(s1); near = {i: [] for i in s0["atoms"]}
    for q in sorted(set(b0) & set(b1)): near[q[0]].append(q[1]); near[q[1]].append(q[0])
    for p, q in itertools.combinations(ids, 2):
        if (key(ids[p], ids[q]) in b0) != (key(ids[p], ids[q]) in b1): B[k[p], k[q]] = B[k[q], k[p]] = False                # being made or broken
    deg = lambda i: len(near[i]); half = lambda q: 0 if q == k[1] or B[q, k[1]] else 1; react = {v: ids[n] for n, v in k.items()}
    core, choices = list(k.values()), []                   # model atoms, and for each reacting atom the ways its neighbours can be matched
    for q in k.values():
        mine = [int(j) for j in np.flatnonzero(B[q]) if j not in react and j not in core]; theirs = [i for i in near[react[q]] if i not in react.values()]
        kind = lambda j: (el[j], int(B[j].sum())); ok = [p for p in itertools.permutations(theirs, len(mine)) if all(kind(j) == (s0["atoms"][i][0], deg(i)) for j, i in zip(mine, p))]
        assert ok and len(mine) == len(theirs), (name, react[q], "neighbours differ", [kind(j) for j in mine], [(s0["atoms"][i][0], deg(i)) for i in theirs])
        core += mine; choices.append(ok)
    S, first = X[core], np.array([half(q) == 0 for q in core]); w = np.array([4.0 if q in react else 1.0 for q in core]); fits = []
    a, b = X[k[1]], X[k[2]]; u = (b - a) / np.linalg.norm(b - a); n = np.cross(u, [0.3, 0.5, 0.8]); n /= np.linalg.norm(n); flip = lambda Y, m: Y if m > 0 else Y - 2 * np.outer((Y - a) @ n, n)
    for pick in itertools.product(*choices):
        film = [react[q] for q in k.values()] + [i for p in pick for i in p]; T = np.array([(pt(s0, i) + pt(s1, i)) / 2 for i in film])
        for m1, m2 in ((1, 1), (-1, -1)) if len(ids) == 4 else itertools.product((1, -1), repeat=2):                # (two bonds at once: only as a whole)  either half as computed or as its mirror image (through a plane holding the forming bond)
            Y = np.where(first[:, None], flip(S, m1), flip(S, m2))
            for t in (0,) if len(ids) == 4 else range(0, 360, 5): Z, r = fit(np.where(first[:, None], Y, turned(Y, a, u, t)), T, w); fits.append((r, t, film, Z))
    fits.sort(key=lambda f: f[0]); best = None
    if name.startswith("g3_"): fits = [(r, t, *h2imes(X, el, B, k[1], core, film, Z, s0, s1, near)) for r, t, film, Z in fits]
    for r, t, film, Z in [f for f in fits if f[1] % 20 == 0] if score else [f for f in fits if around or f[0] < fits[0][0] + 0.6][:150]:
        st = filled(s0, s1, b0, b1, near, film, Z, name); room = min(tightest(st)[0], *(tightest(between(p, q, x))[0] for p, q in ((s0, st), (st, s1)) for x in (0.33, 0.67)))
        if around: room = tightest(st)[0]; r /= 10                   # the states before and after are made from this one: only its own room counts
        cost = r + 10 * max(0, (0.8 if around else 0.72) - room)                         # closer than 0.72 of touching shows as atoms running into each other
        if score: cost = score(st)
        if best is None or cost < best[0]: best = (cost, r, st, film)
    st = chelate(best[2], near); return st if around else (swung(st, s0, s1, near, best[3], best[3][:len(core)]) if name.startswith("g3_") else eased(st, s0, s1, near, best[3])), best[1], best[3]      # (around: s0 and s1 are about to be made anew)

def eased(st, s0, s1, near, film):
    """Groups outside the computed part turned about their own single bonds until nothing is closer than 0.72 of touching, here and on the way; the computed atoms stay."""
    room = lambda q: min(tightest(q), *(tightest(between(a, b, x)) for a, b in ((s0, q), (q, s1)) for x in (0.33, 0.67)))
    turns = []
    for p in near:
        for q in near[p]:
            side, todo = {p, q}, [j for j in near[q] if j != p]; ring = False      # q and all that hangs from it, seen from p
            while todo:
                i = todo.pop()
                if i == p: ring = True; break
                if i not in side: side.add(i); todo += [j for j in near[i] if j != q or i not in near[q]]
            if not ring and not (side - {p, q}) & set(film) and len(side) > 3: turns.append((p, q, sorted(side - {p, q})))
    best = room(st)
    for _ in range(12):
        if best[0] >= 0.72: break
        tries = []
        for p, q, side in turns:
            if not set(best[1:]) & set(side): continue
            a, u = pt(st, q), pt(st, q) - pt(st, p); X = np.array([pt(st, i) for i in side])
            for deg in (5, -5, 10, -10, 15, -15, 20, -20, 30, -30, 45, -45, 60, -60):
                Y = turned(X, a, u, deg); n = dict(st, atoms={**st["atoms"], **{i: [st["atoms"][i][0], *(round(float(x), 5) for x in y)] for i, y in zip(side, Y)}}); g = room(n); tries.append((min(g[0], 0.8) - abs(deg) / 1500, g, n))
        if not tries: break
        top = max(tries, key=lambda t: t[0])
        if top[1][0] <= best[0]: break
        best, st = top[1], top[2]
    return st

def swung(st, s0, s1, near, film, core):
    """The chain outside the computed part turned about its single bonds (all of them together, never a C=C): room of 0.74 of touching here and on the way, with the least swing off the straight way."""
    ids = list(st["atoms"]); ix = {i: n for n, i in enumerate(ids)}; rad = np.array([VDW[st["atoms"][i][0]] for i in ids]); A = np.eye(len(ids), dtype=int); o0, o1 = orders(s0), orders(s1); turns = []
    for a, b in {**o0, **o1}: A[ix[a], ix[b]] = A[ix[b], ix[a]] = 1
    I, J = np.nonzero(np.triu(A @ A == 0)); touch = rad[I] + rad[J]; P0, P1, X = (np.array([q["atoms"][i][1:4] for i in ids], float) for q in (s0, s1, st)); mid = (P0 + P1) / 2; heavy = [n for n, i in enumerate(ids) if i[0] == "m"]
    for p in near:
        for q in near[p]:
            if o0.get(key(p, q)) != 1 or o1.get(key(p, q)) != 1: continue
            side, todo = {q}, [j for j in near[q] if j != p]
            while todo:
                i = todo.pop()
                if i not in side: side.add(i); todo += near[i]
            if p not in side and not side & (set(film) - {q}) and len(side) > 3: turns.append((ix[p], ix[q], sorted(ix[i] for i in side - {q})))
    def cost(Y):
        c = 0
        for Z in (Y, (P0 * 2 + Y) / 3, (P0 + Y * 2) / 3, (P1 * 2 + Y) / 3, (P1 + Y * 2) / 3): q = np.linalg.norm(Z[I] - Z[J], axis=1) / touch; c += 30 * max(0, 0.74 - q.min()) + 20 * (np.clip(0.8 - q, 0, None) ** 2).sum()
        return c + 0.5 * np.linalg.norm(Y - mid, axis=1)[heavy].max()
    def turn(Y, t, deg): p, q, side = turns[t]; Y = Y.copy(); Y[side] = turned(Y[side], Y[q], Y[q] - Y[p], deg); return Y
    rng = np.random.default_rng(1); best = (cost(X), X)
    for start in range(8 if turns else 0):
        Y = X
        for t in range(len(turns) if start else 0): Y = turn(Y, t, rng.uniform(-60, 60))
        now = cost(Y)
        for size in (40, 20, 10, 5, 2) * 3:
            for t in range(len(turns)):
                for deg in (size, -size):
                    while (c := cost(Z := turn(Y, t, deg))) < now - 1e-4: now, Y = c, Z
        if now < best[0]: best = (now, Y)
    Y = best[1]; hard = {ix[i] for i in core}; soft = np.array([n not in hard for n in range(len(ids))]); bond = {tuple(sorted((ix[a], ix[b]))) for a, b in {**o0, **o1}}; nb = {n: {m for q in bond if n in q for m in q} - {n} for n in range(len(ids))}
    ring = lambda a, b: any(c != b and (b in nb[c] or any(d != a and b in nb[d] for d in nb[c]) or any(e != a and b in nb[e] for d in nb[c] - {a} for e in nb[d] - {c})) for c in nb[a])      # in a ring of 3 to 5; the aromatic rings go by order
    stiff = {tuple(sorted(q)) for a, b in bond for q in itertools.product(nb[a] - {b}, nb[b] - {a}) if q[0] != q[1] and ((o0.get(key(ids[a], ids[b]), 1) not in (1, 0) or o1.get(key(ids[a], ids[b]), 1) not in (1, 0)) or ring(a, b))}
    keep = np.array(sorted(bond | {tuple(sorted(q)) for n in nb for q in itertools.combinations(nb[n], 2)} | stiff)); K, L = keep.T; d0 = np.linalg.norm(Y[K] - Y[L], axis=1); Y0 = Y.copy()
    def energy(v):      # what is computed stays; lengths, angles and flat groups elsewhere are held, and what is too close gives way, here and on the way
        Z = Y0.copy(); Z[soft] = v.reshape(-1, 3); G = 0.02 * (Z - Y0); e = 0.01 * ((Z - Y0) ** 2).sum(); d = Z[K] - Z[L]; q = np.linalg.norm(d, axis=1); e += 50 * ((q - d0) ** 2).sum(); g = (100 * (q - d0) / q)[:, None] * d; np.add.at(G, K, g); np.add.at(G, L, -g)
        for P, f in ((Z, 1), ((P0 * 2 + Z) / 3, 1 / 3), ((P0 + Z * 2) / 3, 2 / 3), ((P1 * 2 + Z) / 3, 1 / 3), ((P1 + Z * 2) / 3, 2 / 3)):
            d = P[I] - P[J]; q = np.linalg.norm(d, axis=1); o = np.clip(0.8 - q / touch, 0, None); m = np.flatnonzero(o); e += 60 * (o ** 2).sum(); g = (-120 * f * o[m] / (touch[m] * q[m]))[:, None] * d[m]; np.add.at(G, I[m], g); np.add.at(G, J[m], -g)
        return e, G[soft].ravel()
    from scipy.optimize import minimize
    Y = Y0.copy(); Y[soft] = minimize(energy, Y0[soft].ravel(), jac=True, method="L-BFGS-B", options=dict(maxiter=3000)).x.reshape(-1, 3); best = (cost(Y), Y); hv = [n for n in heavy if soft[n]]
    print("      eased: heavy atoms moved at most %.2f A, lengths and angles off by at most %.3f A" % (np.linalg.norm(Y - Y0, axis=1)[hv].max(), np.abs(np.linalg.norm(Y[K] - Y[L], axis=1) - d0).max()))
    print("      chain turned about %d single bonds: cost %.2f -> %.2f, heavy atoms at most %.1f A off the straight way" % (len(turns), cost(X), best[0], np.linalg.norm(best[1] - mid, axis=1)[heavy].max()))
    return dict(st, atoms={i: [st["atoms"][i][0], *(round(float(v), 5) for v in y)] for i, y in zip(ids, best[1])})

def chelate(st, near):
    """A ligand held by several N: its carbons relaxed (MMFF94) around the N atoms, which stay where the computation put them."""
    from rdkit import Chem; from rdkit.Chem import AllChem
    for cu in [i for i in st["atoms"] if st["atoms"][i][0] == "Cu"]:
        ns = [i for i in near[cu] if st["atoms"][i][0] == "N"]; mine, todo = [], ns[:1]
        while todo:
            i = todo.pop()
            if i not in mine: mine.append(i); todo += [j for j in near[i] if j != cu]
        assert set(ns) <= set(mine); m = Chem.RWMol(); ix = {}; conf = Chem.Conformer(len(mine))
        for i in mine: a = Chem.Atom(st["atoms"][i][0]); a.SetNoImplicit(True); ix[i] = m.AddAtom(a); conf.SetAtomPosition(ix[i], [float(x) for x in st["atoms"][i][1:4]])
        for i in mine:
            for j in near[i]:
                if j in ix and ix[i] < ix[j]: m.AddBond(ix[i], ix[j], Chem.BondType.SINGLE)
        m = m.GetMol(); Chem.SanitizeMol(m); m.AddConformer(conf, assignId=True); ff = AllChem.MMFFGetMoleculeForceField(m, AllChem.MMFFGetMoleculeProperties(m))
        for i in ns: ff.AddFixedPoint(ix[i])
        for i in mine: ff.MMFFAddPositionConstraint(ix[i], 0.5, 20.0)
        for _ in range(20):
            if ff.Minimize(maxIts=2000) == 0: break
        for i in mine: st["atoms"][i][1:4] = [round(float(x), 5) for x in m.GetConformer().GetPositions()[ix[i]]]
    return st

def between(s0, s1, x):
    """The two states a fraction x apart; bonds of either count."""
    return {"atoms": {i: [v[0], *((1 - x) * pt(s0, i) + x * pt(s1, i))] for i, v in s0["atoms"].items()}, "bonds": [[*q, 1] for q in {**orders(s0), **orders(s1)}]}

def tightest(st):
    """Closest pair not bonded to each other or to a common atom: distance over the sum of vdW radii, and the pair."""
    ids = list(st["atoms"]); ix = {i: n for n, i in enumerate(ids)}; X = np.array([st["atoms"][i][1:4] for i in ids], float); r = np.array([VDW[st["atoms"][i][0]] for i in ids]); A = np.eye(len(ids), dtype=int)
    for a, b, _ in st["bonds"]: A[ix[a], ix[b]] = A[ix[b], ix[a]] = 1
    q = np.linalg.norm(X[:, None] - X[None], axis=2) / (r[:, None] + r[None]); q[A @ A > 0] = 9; m = np.unravel_index(q.argmin(), q.shape); return float(q[m]), ids[m[0]], ids[m[1]]

def filled(s0, s1, b0, b1, near, film, Z, name):
    """The whole state, once the DFT atoms (film) stand at Z."""
    put = dict(zip(film, Z)); rest = [i for i in s0["atoms"] if i not in put]
    while rest:                                                    # every other piece rides on the DFT atoms it hangs from
        piece, todo = [], [rest[0]]
        while todo:
            i = todo.pop()
            if i not in piece: piece.append(i); todo += [j for j in near.get(i, []) if j not in put and j not in piece]
            if not todo: todo = [j for i in film if set(near[i]) & set(piece) for j in near[i] if j not in put and j not in piece]      # all that hangs from one atom moves as one
        rest = [i for i in rest if i not in piece]; hang = [i for i in film if set(near[i]) & set(piece)]
        if not hang:                                               # a molecule that takes no part: halfway
            for i in piece: put[i] = (pt(s0, i) + pt(s1, i)) / 2
            continue
        frame = hang + [i for i in film if set(near[i]) & set(hang) and i not in hang]; wf = np.array([20.0 if i in hang else 1.0 for i in frame]); G = np.array([put[i] for i in frame])
        def ride(st):
            F, P = np.array([pt(st, i) for i in frame]), np.array([pt(st, i) for i in piece]); wt = np.concatenate([wf, np.full(len(piece), 1e-9)]); return fit(np.vstack([F, P]), np.vstack([G, P]), wt)[0][len(frame):]
        mid = (ride(s0) + ride(s1)) / 2; H = np.array([pt(s0, i) for i in hang + piece]); out = fit(H, np.vstack([[put[i] for i in hang], mid]), np.concatenate([np.full(len(hang), 50.0 * len(piece)), np.ones(len(piece))]))[0]
        put.update(zip(piece, out[len(hang):]))
    st = {"atoms": {i: [v[0], *(round(float(x), 5) for x in put[i])] for i, v in s0["atoms"].items()}, "bonds": [], "radicals": list(s0["radicals"]), "charges": dict(s0["charges"]), "dft": name}
    for q in dict.fromkeys([key(*x[:2]) for x in s0["bonds"] + s1["bonds"]]):      # the order drawn follows the length, between its values before and after
        o0, o1 = b0.get(q, 0), b1.get(q, 0); o = o0
        if o0 != o1:
            d = lambda s: np.linalg.norm(pt(s, q[0]) - pt(s, q[1])); L = np.linalg.norm(put[q[0]] - put[q[1]])
            if min(o0, o1) > 0: f = (L - d(s0)) / (d(s1) - d(s0)); o = round(o0 + (o1 - o0) * float(np.clip(f, 0.1, 0.9)), 2)
            else: o = round(float(np.clip(np.exp((R0["".join(sorted(s0["atoms"][i][0] for i in q))] - L) / 0.3), 0.1, 0.9)), 2)
            o = 1.49 if o == 1.5 else o                            # anim.py draws 1.5 as aromatic
        st["bonds"].append([*q, o])
    return st

def settled(st, ref, hold=()):
    """st's bonding, started at ref's coordinates: the reacting atoms relax freely, the groups next to them may turn into conjugation
    (0.8 A), the rest stays within 0.3 A."""
    from rdkit import Chem; from rdkit.Chem import AllChem
    T = {1: Chem.BondType.SINGLE, 1.5: Chem.BondType.AROMATIC, 2: Chem.BondType.DOUBLE, 3: Chem.BondType.TRIPLE}
    ids = list(st["atoms"]); ix = {i: n for n, i in enumerate(ids)}; m = Chem.RWMol(); b0, b1 = orders(ref), orders(st)
    for i in ids:
        a = Chem.Atom(st["atoms"][i][0]); a.SetNoImplicit(True); a.SetFormalCharge(int(st["charges"].get(i, 0))); a.SetNumRadicalElectrons(int(i in st["radicals"])); m.AddAtom(a)
    for (a, b), o in b1.items():
        m.AddBond(ix[a], ix[b], T[o])
        if o == 1.5: m.GetAtomWithIdx(ix[a]).SetIsAromatic(True); m.GetAtomWithIdx(ix[b]).SetIsAromatic(True)
    m = m.GetMol(); Chem.SanitizeMol(m); conf = Chem.Conformer(len(ids))
    for i in ids: conf.SetAtomPosition(ix[i], [float(x) for x in ref["atoms"][i][1:4]])
    m.AddConformer(conf, assignId=True); ring = {i: 0 for q in set(b0) | set(b1) if b0.get(q) != b1.get(q) for i in q}; todo = list(ring)
    while todo:
        i = todo.pop(0)
        for q in b1:
            for a, b in (q, q[::-1]):
                if a == i and b not in ring: ring[b] = ring[i] + 1; todo.append(b)
    ff = AllChem.MMFFGetMoleculeForceField(m, AllChem.MMFFGetMoleculeProperties(m))
    for i in ids:
        if ring.get(i, 9): ff.MMFFAddPositionConstraint(ix[i], 0.8 if ring.get(i, 9) in (2, 3, 4) else 0.3, 100.0)
    for q in hold: ff.MMFFAddTorsionConstraint(*(ix[i] for i in q[:4]), False, q[4] - 1, q[4] + 1, 100.0)
    for _ in range(20):
        if ff.Minimize(maxIts=2000) == 0: break
    X = m.GetConformer().GetPositions(); return dict(st, atoms={i: [st["atoms"][i][0], *map(float, X[ix[i]])] for i in ids})

def pieces(st, ref):
    """st's molecules, each kept in its own shape and laid as a whole onto ref (the reacting atoms count four times): for copper, which MMFF94 doesn't know."""
    from molecules import fragments
    hit = {i for q in set(orders(st)) ^ set(orders(ref)) for i in q}; new = {}
    for f in map(sorted, fragments(st)):
        Y, _ = fit(np.array([pt(st, i) for i in f]), np.array([pt(ref, i) for i in f]), np.array([4.0 if i in hit else 1.0 if i[0] == "m" else 0.1 for i in f])); new.update(zip(f, Y))
    return dict(st, atoms={i: [v[0], *map(float, new[i])] for i, v in st["atoms"].items()})

def settle(S, p, own=False):
    """Every state rebuilt from state p outwards; molecules keep the distances and directions at which the old states held them."""
    from molecules import fragments
    new = {p: S[p]}; metal = any(v[0] == "Cu" for v in S[p]["atoms"].values())
    for k in [*range(p - 1, -1, -1), *range(p + 1, len(S))]:
        twin = next((j for j in new if orders(S[j]) == orders(S[k]) and max(np.linalg.norm(pt(S[j], i) - pt(S[k], i)) for i in S[k]["atoms"]) < 1e-6), None)
        if twin is not None: new[k] = dict(S[k], atoms=new[twin]["atoms"]); continue
        j = k + 1 if k < p else k - 1; old, st = new[j], S[k]; same = orders(S[j]) == orders(st); old = new[p] if metal and not same else old; out = st if same else (pieces if metal else settled)(st, old); put = {}
        if same:
            for f in fragments(st):
                A, B = (np.array([pt(q, i) for i in f]) for q in (S[j], st)); d = B.mean(0) - A.mean(0)      # they only drift apart
                for i in f: put[i] = pt(old, i) + d
        else:
            cut = [q for q in orders(old) if q not in orders(st)]; assert len(cut) == 1, cut; fr = sorted(fragments(out), key=len); f = next(f for f in fr if cut[0][0] in f or cut[0][1] in f)
            a, b = cut[0] if cut[0][1] in f else cut[0][::-1]      # the smaller molecule moves off, its atom b from atom a
            way = pt(st, b) - pt(st, a); d = np.linalg.norm(way)
            if own: way = (pt(old, b) - pt(old, a)) * d / np.linalg.norm(pt(old, b) - pt(old, a))      # straight back along the line they meet on
            while True:
                put = {i: pt(out, i) + (pt(out, a) + way / np.linalg.norm(way) * d - pt(out, b) if i in f else 0) for i in out["atoms"]}
                if d > np.linalg.norm(way) + 2 or tightest({"atoms": {i: [v[0], *put[i]] for i, v in out["atoms"].items()}, "bonds": out["bonds"]})[0] > 0.72: break
                d += 0.1
        new[k] = dict(st, atoms={i: [v[0], *(round(float(x), 5) for x in put[i])] for i, v in st["atoms"].items()})
    return [new[k] for k in range(len(S))]

def trip(T):
    """Least room (1 = touching) and longest way of any atom over a run of states."""
    return min(tightest(between(p, q, x))[0] for p, q in zip(T, T[1:]) for x in (0, 0.33, 0.67, 1)), max(np.linalg.norm(pt(p, i) - pt(q, i)) for p, q in zip(T, T[1:]) for i in p["atoms"])

def unswapped(S):
    """Methyl hydrogens numbered the other way round in a later state would pass through each other: two of them trade names."""
    for st in S[1:]:
        for c in st["atoms"]:
            h, o = [sorted(j for q in orders(st) if c in q for j in q if j != c and (j[0] == "h") == x) for x in (True, False)]
            if len(h) == 3 and len(o) == 1:
                v = [np.linalg.det([pt(q, i) - pt(q, o[0]) for i in h]) for q in (S[0], st)]
                if v[0] * v[1] < 0: st["atoms"][h[0]], st["atoms"][h[1]] = st["atoms"][h[1]], st["atoms"][h[0]]
    return S

def torsion(X, q):
    b = X[q[2]] - X[q[1]]; b = b / np.linalg.norm(b); v, w = X[q[0]] - X[q[1]], X[q[3]] - X[q[2]]; v, w = v - v @ b * b, w - w @ b * b; return float(np.degrees(np.arctan2(np.cross(b, v) @ w, v @ w)))

def half(bonds, p, q):
    """The atoms on p's side of the bond p-q."""
    seen, todo = {q, p}, [p]
    while todo: x = todo.pop(); new = {j for k in bonds if x in k for j in k} - seen; seen |= new; todo += new
    return seen - {q}

def rotate(bonds, X, q, deg):
    """q[0]'s side of the bond q[1]-q[2] turned in X until the torsion q is deg."""
    m = sorted(half(bonds, q[1], q[2])); X.update(zip(m, turned(np.array([X[i] for i in m]), X[q[1]], X[q[2]] - X[q[1]], torsion(X, q) - deg))); assert abs((torsion(X, q) - deg + 180) % 360 - 180) < 1e-3

def posed(S, P):
    """The states of POSE, from the intermediate's own MMFF94 shape: turned rigidly about its C-S bonds, then relaxed with those turns held."""
    I = S[P["ref"]]; (a, sa, ta), (b, sb, tb) = P["a"], P["b"]; c, ph, o = "m40", "m43", "m44"; adj = {}
    for p, q in orders(I): adj.setdefault(p, set()).add(q); adj.setdefault(q, set()).add(p)
    side = lambda p, q: half(orders(I), p, q); turn = lambda X, q, deg: rotate(orders(I), X, q, deg)
    fa, fb = (min(i for i in adj[p] if i != q and I["atoms"][i][0] != "H") for p, q in ((a, sa), (b, sb)))
    def rigid(x, s, ka, kb):
        X = {i: pt(I, i) for i in I["atoms"]}; turn(X, (fa, a, sa, c), s * ta + 120 * ka); turn(X, (fb, b, sb, c), s * tb + 120 * kb)
        turn(X, (a, sa, c, sb), s * 100 * (1 - x)); turn(X, (b, sb, c, sa), s * 100 * x); turn(X, (o, ph, c, sa), -s * 30); return X
    def state(k, x, gap, pick):
        s = pick[0]; X = rigid(x, *pick); ref = dict(I, atoms={i: [v[0], *X[i]] for i, v in I["atoms"].items()}); free = a if x == 0 else b; sf = sa if x == 0 else sb; hold = [(o, ph, c, sa, (-s * 30) % 360 if -s * 30 > 0 else -s * 30)]
        if not (gap and free == a): hold.append((a, sa, c, sb, s * 100 * (1 - x)))
        if not (gap and free == b): hold.append((b, sb, c, sa, s * 100 * x))
        if gap:                                                    # the free piece backs off along the bond it makes or has just broken
            u = X[free] - X[sf]; u /= np.linalg.norm(u); m = side(free, sf); shift = lambda st, d: dict(st, atoms={i: [v[0], *(np.array(v[1:4]) + (d * u if i in m else 0))] for i, v in st["atoms"].items()}); L = np.linalg.norm(X[free] - X[sf])
            st = settled(S[k], shift(ref, 8.0), hold); g = gap
            while True:
                out = shift(st, 0); D = pt(st, sf) + u * g - pt(st, free); out = dict(st, atoms={i: [v[0], *(np.array(v[1:4]) + (D if i in m else 0))] for i, v in st["atoms"].items()})
                if tightest(out)[0] > 0.72 or g > gap + 2: return out
                g += 0.1
        return settled(S[k], ref, hold)
    fake = lambda X: {"atoms": {i: [v[0], *X[i]] for i, v in I["atoms"].items()}, "bonds": I["bonds"]}
    picks = sorted(itertools.product((1, -1), range(3), range(3)), key=lambda p: -min(tightest(fake(rigid(x, *p)))[0] for x in (0, 0.25, 0.5, 0.75, 1)))[:6]; best = None
    for p in picks:
        T = []
        for k, x, gap, *_ in P["path"]:
            twin = next((t for t, q in zip(T, P["path"]) if q[1:3] == (x, gap) and orders(S[q[0]]) == orders(S[k])), None); T.append(dict(S[k], atoms=twin["atoms"]) if twin else state(k, x, gap, p))
        room = min(tightest(between(u, v, f))[0] for u, v in zip(T, T[1:]) for f in (0, 0.25, 0.5, 0.75))
        print("      pose", p, "closest contact on the whole path %.2f" % room)
        if best is None or room > best[0]: best = (room, T)
    T = best[1]; keys = [a, sa, c, sb, b]; ids = list(T[0]["atoms"]); X = np.array([[pt(t, i) for i in ids] for t in T]); ix = [ids.index(i) for i in keys]; X -= X.reshape(-1, 3).mean(0)
    CV = np.array([0.32, -1.0, 0.18]); CV /= np.linalg.norm(CV); RT = np.cross(-CV, [0, 0, 1.0]); RT /= np.linalg.norm(RT); UP = np.cross(RT, -CV); rng = np.random.default_rng(1); top = None      # anim.py looks from CV
    others = [n for n in range(len(ids)) if n not in ix and ids[n][0] == "m"]; mid = [n for n, q in enumerate(P["path"]) if q[1] == 0.5][0]
    for _ in range(4000):                                          # the view in which both reacting bonds and the S-C-S core lie across the screen, least covered, largest
        Q, _r = np.linalg.qr(rng.normal(size=(3, 3))); Q *= np.sign(np.linalg.det(Q)); Y = X @ Q.T; sx, sy, sz = Y @ RT, Y @ UP, Y @ CV; flat = np.stack([sx, sy], -1); seen = 0
        for n, q in enumerate(P["path"]):
            for p, r in ((0, 1), (1, 2), (2, 3), (3, 4)):
                v = Y[n, ix[p]] - Y[n, ix[r]]; seen += min(np.linalg.norm(flat[n, ix[p]] - flat[n, ix[r]]) / np.linalg.norm(v), 0.85) / len(T)
        hid = sum(((np.linalg.norm(flat[:, others] - flat[:, [k]], axis=2) < 0.55) & (sz[:, others] > sz[:, [k]])).sum() for k in ix) / len(T); wide = max(np.ptp(sx), np.ptp(sy) * 16 / 9)
        score = 3 * seen - 0.7 * hid - 0.12 * wide + 0.3 * (sx[mid, ix[0]] < sx[mid, ix[4]])
        if top is None or score > top[0]: top = (score, Y, seen, hid, wide)
    print("      view: bonds across the screen %.2f of 3.4, atoms in front %.1f, width %.1f A" % top[2:]); return [dict(t, atoms={i: [t["atoms"][i][0], *(round(float(x), 5) for x in y)] for i, y in zip(ids, Y)}) for t, Y in zip(T, top[1])]

def aibn(c):
    """AIBN splits in two steps, and both computed states hold the whole molecule in the clip's atom order: the clip is laid out anew from them.
    Step 1 breaks m2-m6; step 2 takes N2 off the diazenyl radical (m6, then m8)."""
    from molecules import fragments
    s0, s1 = c["states"][0], c["states"][-1]; heavy = ["m%d" % n for n in range(1, 13)]; ids = heavy + ["hm%d-%d" % (n, j) for n in (1, 3, 9, 10) for j in range(3)]; assert set(ids) == set(s0["atoms"])
    h = np.array([i in heavy for i in ids], float); at = {i: n for n, i in enumerate(ids)}; pos = lambda st: np.array([pt(st, i) for i in ids]); put = lambda st, X: dict(st, atoms={i: [st["atoms"][i][0], *map(float, X[at[i]])] for i in st["atoms"]})
    T = []
    for name in ("aibn", "aibn2"):
        el, X, _, B = model(name); near = {(min(p, q), max(p, q)) for p, q in zip(*np.nonzero(B))}; want = {tuple(sorted((at[a], at[b]))) for a, b in orders(s1)}
        assert el == [s0["atoms"][i][0] for i in ids] and want <= near and near - want <= {(at["m2"], at["m6"]), (at["m7"], at["m8"])}, (name, "bonds differ")
        T.append(X)
    T[0] = fit(T[0], pos(s0), h + 1e-9)[0]; T[1] = fit(T[1], T[0], h + 1e-9)[0]; L = lambda X, a, b: float(np.linalg.norm(X[at[a]] - X[at[b]])); left = [at[i] for i in next(f for f in fragments(s1) if "m2" in f)]; right = [at[i] for i in next(f for f in fragments(s1) if "m8" in f)]
    X0 = T[0].copy(); u = X0[at["m2"]] - X0[at["m6"]]; X0[left] -= u * (1 - 1.47 / np.linalg.norm(u)); start = settled(s0, dict(put(s0, X0), bonds=s1["bonds"]))          # the first bond closed again, then relaxed
    X1 = T[1].copy(); mid = (X1[at["m6"]] + X1[at["m7"]]) / 2; far = np.linalg.norm(pt(s1, "m8") - (pt(s1, "m6") + pt(s1, "m7")) / 2)
    for g, i in ((left, "m2"), (right, "m8")): d = X1[at[i]] - mid; X1[g] += d * (far / np.linalg.norm(d) - 1)
    end = settled(s1, dict(put(s1, X1), bonds=s0["bonds"])); n6, n7 = pt(end, "m6"), pt(end, "m7")      # MMFF has no free N2: its length is set (1.098 A, as measured)
    for i, g in (("m6", 1), ("m7", -1)): end["atoms"][i][1:4] = map(float, (n6 + n7) / 2 + g * 0.549 * (n6 - n7) / np.linalg.norm(n6 - n7))
    out = [start]
    nn = lambda X: round(2 + float(np.clip((L(X, "m6", "m7") - L(pos(start), "m6", "m7")) / (L(pos(end), "m6", "m7") - L(pos(start), "m6", "m7")), 0.1, 0.9)), 2); part = lambda X, a, b: round(float(np.clip(np.exp((R0["CN"] - L(X, a, b)) / 0.3), 0.1, 0.9)), 2)
    out.append(dict(put(s0, T[0]), bonds=[*[b for b in s1["bonds"] if {b[0], b[1]} != {"m6", "m7"}], ["m6", "m7", nn(T[0])], ["m2", "m6", part(T[0], "m2", "m6")], ["m7", "m8", 1]], radicals=[], dft="aibn"))
    out.append(dict(put(s0, T[1]), bonds=[*[b for b in s1["bonds"] if {b[0], b[1]} != {"m6", "m7"}], ["m6", "m7", nn(T[1])], ["m7", "m8", part(T[1], "m7", "m8")]], radicals=["m2", "m6"], dft="aibn2"))
    out.append(end); M = [0.6, 1.1, 0.8]; H = [c["holds"][0], 0.0, 0.0, round(c["holds"][-1] + sum(c["moves"]) - sum(M), 2)]      # slower, so both steps can be seen; the time comes off the last hold
    for st in out:                                                 # all centred on the same spot
        X = pos(st); X -= X.mean(0); st["atoms"] = {i: [st["atoms"][i][0], *(round(float(x), 5) for x in X[at[i]])] for i in ids}
        print("      m2-m6 %.3f  m6-m7 %.3f  m7-m8 %.3f  tightest %.2f (%s %s)" % (L(X, "m2", "m6"), L(X, "m6", "m7"), L(X, "m7", "m8"), *tightest(st)), st["radicals"], [b[2] for b in st["bonds"] if b[2] not in (1, 2, 3)])
    print("      on the way %s" % ["%.2f" % min(tightest(between(p, q, x))[0] for x in (0.25, 0.5, 0.75)) for p, q in zip(out, out[1:])]); return out, H, M

def shift(c, n, d):
    """Cues kept per state or per move, when state n is added (d = 1) or taken out (-1). An electron passed in that step goes in its second half."""
    for h in c.get("hops", []) + c.get("photons", []): h["move"] += d * (h["move"] >= n - (d > 0))
    for v in (c.get("excited", {}).get(q) for q in ("levels", "colors")):
        if v: v.insert(n, v[n - 1]) if d > 0 else v.pop(n)

def rebuild(clip_name):
    path = os.path.join(HERE, "clips", clip_name + ".anim.json"); c = json.load(open(path))
    if clip_name == "frp-decomposition" and c.get("settled"): return print(clip_name, "already laid out")
    old = {b.split(": ", 1)[1] for b in audit(c)["failures"]} if not any("dft" in st for st in c["states"]) else set(c.get("known", [])); c.update({"known": sorted(old)} if old else {}); S, H, M = [], [], []
    for n, st in enumerate(c["states"]):                           # take out what an earlier run put in
        if "dft" in st: M[-1] += c["moves"][n]; shift(c, len(S), -1)
        else: S.append(st); H.append(c["holds"][n]); M += c["moves"][n:n + 1]
    if clip_name == "frp-decomposition": print(clip_name); S, H, M = aibn(dict(c, states=[S[0], S[-1]], holds=[H[0], H[-1]], moves=M)); c["settled"] = True
    if clip_name in SETTLE and not c.get("settled"):
        way = lambda S: ["%.2f" % min(tightest(between(p, q, x))[0] for x in (0.25, 0.5, 0.75)) for p, q in zip(S, S[1:])]; was = way(S); p = SETTLE[clip_name]
        if clip_name in TURN:
            q = TURN[clip_name]; X = {i: pt(S[p], i) for i in S[p]["atoms"]}; rotate(orders(S[p]), X, q[:4], q[4]); S[p] = settled(S[p], dict(S[p], atoms={i: [v[0], *X[i]] for i, v in S[p]["atoms"].items()}), [q])
        S = settle(S, p); c["settled"] = True; print("%-34s settled: closest contact on each move" % clip_name, was, "->", way(S))
    if clip_name in DROP and not c.get("settled"):
        c["settled"] = True; thr = [n for n in c["through"] if n not in DROP[clip_name]]
        for n in DROP[clip_name][::-1]: S.pop(n); H.pop(n); M[n - 1] += M.pop(n)
        c["through"] = [n - sum(d < n for d in DROP[clip_name]) for n in thr]
        if clip_name in LINGER: M[STEPS[clip_name][0][0]] += LINGER[clip_name]; H[-1] = round(H[-1] - LINGER[clip_name], 3)
    if clip_name in POSE and not c.get("settled"):
        P = POSE[clip_name]; S = posed(S, P); H = [q[3] for q in P["path"]]; M = [q[4] for q in P["path"]][:-1]; c["settled"] = True; c["turns"] = [n for n, q in enumerate(P["path"]) if 0.5 != q[1] % 1 > 0]
    for k, name, ids in sorted(STEPS.get(clip_name, []), key=lambda s: -s[0]):
        if AROUND.get(clip_name) == k and not c.get("settled"):
            metal = any(v[0] == "Cu" for v in S[k]["atoms"].values()); S = unswapped(S) if metal else S; lay = lambda st: settle([*S[:k + 1], st, *S[k + 1:]], k + 1, True)
            def score(st): room, far = trip(lay(st)); return 10 * max(0, 0.75 - room) + 0.3 * far      # copper: the way there and back counts too, not only the meeting
            T = lay(crossing(S[k], S[k + 1], name, ids, True, score if metal else None)[0]); S = T[:k + 1] + T[k + 2:]; c["settled"] = True; print("      laid out around it: least room %.2f, longest way %.2f A" % trip(T))
        st, r, film = crossing(S[k], S[k + 1], name, ids); el, X, idx, _ = model(name); D = lambda p, q: np.linalg.norm(pt(st, p) - pt(st, q))
        off = max(abs(D(ids[a], ids[b]) - np.linalg.norm(X[idx[a]] - X[idx[b]])) for a, b in itertools.combinations(ids, 2)); assert off < 0.002, (clip_name, name, off)
        jump = max(np.linalg.norm(pt(st, i) - (pt(S[k], i) + pt(S[k + 1], i)) / 2) for i in st["atoms"])
        tight = tightest(st); way = min(tightest(between(p, q, x)) for p, q in ((S[k], st), (st, S[k + 1])) for x in (0.25, 0.5, 0.75))
        print("%-34s %d>%d %-10s rms %.2f A, farthest atom off the straight way %.2f A, tightest contact %.2f of vdW (%s %s), on the way %.2f (%s %s), was %.2f" % (clip_name, k, k + 1, name, r, jump, *tight, *way, min(tightest(between(S[k], S[k + 1], x))[0] for x in (0.25, 0.5, 0.75))))
        print("      " + "  ".join("%s-%s %.3f" % (ids[a], ids[b], D(ids[a], ids[b])) for a, b in itertools.combinations(sorted(ids), 2) if D(ids[a], ids[b]) < 2.9), " orders", [b[2] for b in st["bonds"] if b[2] not in (1, 1.5, 2, 3)])
        shift(c, k + 1, 1); S.insert(k + 1, st); H.insert(k + 1, 0.0); M[k:k + 1] = [0.5 * M[k], 0.5 * M[k]]
    c.update(states=S, holds=H, moves=M, through=[n for n, (st, h) in enumerate(zip(S, H)) if "dft" in st or h == 0]); c.update({"ts": True} if any("dft" in st for st in S) else {}); bad = [b for b in audit(c)["failures"] if b.split(": ", 1)[1] not in old]; print("      audit:", bad or "clean")
    json.dump(c, open(path, "w"), indent=0, default=float); return bad

if __name__ == "__main__":
    sys.exit(any([rebuild(n) for n in (sys.argv[1:] or list(dict.fromkeys(["frp-decomposition", *SETTLE, *STEPS])))]))
