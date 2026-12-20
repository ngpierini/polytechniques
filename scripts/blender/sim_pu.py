# The two mesoscale clips of the polyurethane film, as plain data for meso.py.
#
#   py -3 scripts/blender/sim_pu.py [pu-stepgrowth] [pu-segments]
#
# Both are bead-spring chains under Langevin dynamics: stiff bonds, bending stiffness (flexible
# polyether, stiff MDI), a hard repulsive core so strands cannot cross, and a slow swirling flow
# for the liquid to carry them. Units: angstroms and film frames; one bead is about 5 A of chain.
# What is choreographed, not physics: WHEN ends meet (a weak force draws a chosen pair together),
# which slot a hard segment ends up in, and the stretch. Everything is drawn from the simulated
# positions; nothing is placed by hand after the run.
#
# pu-stepgrowth: conversion p = joins / linkable ends, so the number-average length is 1/(1 - p)
#   as long as no ring forms; joins are paced so that early ones and the last few can be followed.
# pu-segments: simulated outwards from the assembled state. Forward gives the stretch; the melting
#   run, with its velocities reversed, gives the assembly (the dynamics are time-reversible in
#   distribution, and the two halves share one state, so position and speed match at the seam).
import json, os, sys
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import linear_sum_assignment
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = json.load(open(os.path.join(HERE, "films", "pu.json"), encoding="utf-8"))
FPS, TAIL, B = 30, 6, 5.0            # frames a second, cross-fade frames, bond length
SUB, DT = 10, 0.1                    # integration steps per film frame
VTH, GAMMA = 0.26, 0.10              # thermal speed per axis (A/frame), friction (1/frame)
AMBER, BLUE, GREEN = "#f2b84b", "#4f8dff", "#3ddc97"
OXY, NIT, LINK, FLASH = "#ff6f61", "#9a7bff", "#f4e6cf", "#ffdf9a"

rgb = lambda h: np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255
unit = lambda v: v / np.linalg.norm(v, axis=-1, keepdims=True)
def smooth(x): x = np.clip(x, 0, 1); return x * x * x * (x * (6 * x - 15) + 10)


class Sim:
    """Beads x with bonds (i, j, rest), angles (i, j, k, stiffness) and bead radii."""
    def __init__(s, x, rad, bonds, angles, rng):
        s.x, s.rad, s.rng = x.copy(), rad, rng
        s.v = rng.normal(size=x.shape) * VTH
        s.bonds, s.angles = [list(b) for b in bonds], [list(a) for a in angles]
        s.flow, s.clock, s.soften = 0.0, 0.0, 0.92
        s.topology()

    def topology(s):
        b = np.array(s.bonds, float); a = np.array(s.angles, float)
        s.bi, s.bj, s.b0 = b[:, 0].astype(int), b[:, 1].astype(int), b[:, 2]
        s.ai, s.aj, s.ak, s.kap = a[:, 0].astype(int), a[:, 1].astype(int), a[:, 2].astype(int), a[:, 3]
        s.bonded = np.unique(np.minimum(s.bi, s.bj) * len(s.x) + np.maximum(s.bi, s.bj))

    def swirl(s):
        """Divergence-free slow flow in the picture plane: the liquid that carries everything."""
        x, z, t = s.x[:, 0], s.x[:, 2], s.clock
        u = np.zeros_like(s.x)
        for kx, kz, w, ph, a in ((.040, .052, .011, 0.3, 1.0), (.071, .038, -.008, 2.1, .7), (.028, .085, .015, 4.0, .6)):
            p = kx * x + ph + w * t; q = kz * z + 1.7 * ph - .6 * w * t
            u[:, 0] += a * np.sin(p) * np.cos(q) * kz / .06
            u[:, 2] -= a * np.cos(p) * np.sin(q) * kx / .06
        return u * s.flow

    def frame(s, external):
        """One film frame. external(sim) -> force per bead, evaluated once per frame-tenth."""
        n = len(s.x)
        pr = cKDTree(s.x).query_pairs(2 * s.rad.max() + 4, output_type="ndarray")
        pr = pr[~np.isin(pr[:, 0] * n + pr[:, 1], s.bonded)]
        i, j = pr[:, 0], pr[:, 1]; sig = s.rad[i] + s.rad[j]
        u = s.swirl(); c1 = np.exp(-GAMMA * DT); c2 = VTH * np.sqrt(1 - c1 * c1)
        for _ in range(SUB):
            F = external(s)
            add = lambda idx, f: np.add.at(F, idx, f)
            d = s.x[j] - s.x[i]; r = np.linalg.norm(d, axis=1); near = r < 2 ** (1 / 6) * sig
            d, r, sg = d[near], r[near], sig[near]
            q = (sg / np.maximum(r, s.soften * sg)) ** 6             # WCA core, energy 0.2; capped so a start-up overlap cannot blow up
            f = (d / r[:, None]) * (4.8 * (2 * q * q - q) / r)[:, None] * (q > .5)[:, None]
            add(j[near], f); add(i[near], -f)
            d = s.x[s.bj] - s.x[s.bi]; r = np.linalg.norm(d, axis=1)
            f = d * (3.0 * (r - s.b0) / r)[:, None]
            add(s.bi, f); add(s.bj, -f)
            e1 = s.x[s.aj] - s.x[s.ai]; e2 = s.x[s.ak] - s.x[s.aj]
            l1 = np.linalg.norm(e1, axis=1)[:, None]; l2 = np.linalg.norm(e2, axis=1)[:, None]
            e1, e2 = e1 / l1, e2 / l2; c = (e1 * e2).sum(1)[:, None]; k = s.kap[:, None]
            fk, fi = k * (e1 - c * e2) / l2, -k * (e2 - c * e1) / l1
            add(s.ak, fk); add(s.ai, fi); add(s.aj, -fi - fk)
            s.v += F * DT
            s.v = u + (s.v - u) * c1 + c2 * s.rng.normal(size=s.v.shape)
            sp = np.linalg.norm(s.v, axis=1, keepdims=True); s.v *= np.minimum(1, 3 / np.maximum(sp, 1e-9))
            s.x += s.v * DT; s.clock += DT


def walls(x, lo, hi, k=0.05):
    return k * (np.maximum(lo - x, 0) - np.maximum(x - hi, 0))

def sampled(P, per):
    """Smooth curve through beads P (T, K, 3), per points per bond."""
    K = P.shape[1]; return CubicSpline(np.arange(K), P, axis=1)(np.linspace(0, K - 1, (K - 1) * per + 1))

def segment_gap(P, Q, R, S):
    """Closest distance between segments PQ and RS (arrays)."""
    d1, d2, r = Q - P, S - R, P - R
    a, e, f = (d1 * d1).sum(-1), (d2 * d2).sum(-1), (d2 * r).sum(-1)
    c, b = (d1 * r).sum(-1), (d1 * d2).sum(-1); den = a * e - b * b
    s = np.where(den > 1e-9, np.clip((b * f - c * e) / np.maximum(den, 1e-9), 0, 1), 0)
    t = np.clip((b * s + f) / e, 0, 1); s = np.clip((b * t - c) / a, 0, 1)
    return np.linalg.norm(P + d1 * s[..., None] - R - d2 * t[..., None], axis=-1)

def strand_clearance(X, bi, bj, live):
    """Smallest centre-line distance between bonds that share no bead and are not bonded neighbours."""
    worst = 9e9
    nb = [set() for _ in range(X.shape[1])]
    for a, b in zip(bi, bj): nb[a].add(b); nb[b].add(a)
    for f in range(0, len(X), 2):
        on = np.flatnonzero(live <= f); P, Q = X[f, bi[on]], X[f, bj[on]]
        pr = cKDTree((P + Q) / 2).query_pairs(11, output_type="ndarray")
        g = segment_gap(P[pr[:, 0]], Q[pr[:, 0]], P[pr[:, 1]], Q[pr[:, 1]])
        for k in np.argsort(g):
            if g[k] >= worst: break
            a, b = on[pr[k, 0]], on[pr[k, 1]]; A, C = {bi[a], bj[a]}, {bi[b], bj[b]}
            if A & C or any(nb[m] & C for m in A): continue
            worst = g[k]
    return worst

def write(name, half, note, groups, arrays):
    meta = {"name": name, "note": note, "half": half, "groups": groups}
    for k, a in arrays.items(): assert np.isfinite(a).all(), k
    path = os.path.join(HERE, "clips", name + ".meso.npz")
    np.savez_compressed(path, meta=json.dumps(meta), **{k: a.astype(np.float32) for k, a in arrays.items()})
    print(f"  wrote {path}  {os.path.getsize(path) / 1e6:.1f} MB")

def frames_for(name):
    k = [s["clip"] for s in SPEC["steps"]].index(name); step = round(SPEC["steps"][k]["slot"] * FPS)
    return step, step + (round(SPEC["outro"]["slot"] * FPS) if k == len(SPEC["steps"]) - 1 else TAIL)


# ---------------------------------------------------------------- 1. step growth
def stepgrowth(seed=138):                                         # this run's last joins are long with long, the last one in plain view (checked below)
    step, T = frames_for("pu-stepgrowth"); rng = np.random.default_rng(seed); PAD = 12
    half = [85.0, 47.8]; lo, hi = np.array([-72, -22, -29.]), np.array([72, 22, 33.])
    NA = NB = 20; KA, KB = 7, 4; N = NA + NB; JOINS = N - 3      # three chains are left when the ends have all but run out
    RT, RE = 2.15, 2.9                                            # tube and end-bead radii
    start, bonds, angles, x = [], [], [], []
    cells = [(a, b) for a in np.linspace(-63, 63, 10) for b in np.linspace(-25, 29, 4)]
    kind = np.array([0, 1] * NA); rng.shuffle(kind)               # 0 diol, 1 diisocyanate
    for m, (cx, cz) in enumerate(cells):
        K = KB if kind[m] else KA; s0 = len(x); start.append(s0)
        d = unit(rng.normal(size=3) * [1, .6, 1]); side = unit(np.cross(d, rng.normal(size=3)))
        c = np.array([cx, rng.uniform(-14, 14), cz])
        x += [c + d * (k - (K - 1) / 2) * 4 + side * 2.2 * (-1) ** k * (kind[m] == 0) for k in range(K)]
        bonds += [(s0 + k, s0 + k + 1, B) for k in range(K - 1)]
        angles += [(s0 + k, s0 + k + 1, s0 + k + 2, 3.0 if kind[m] else 0.12) for k in range(K - 2)]
    x = np.array(x); size = [KB if k else KA for k in kind]; n = len(x)
    ends = [(start[m], start[m] + size[m] - 1) for m in range(N)]
    mol = np.repeat(np.arange(N), size); sim = Sim(x, np.full(n, 3.0), bonds, angles, rng); 
    inner = {e: (e + 1 if e == ends[mol[e]][0] else e - 1) for m in range(N) for e in ends[m]}

    # When each join should happen: the first few one at a time, the last few one at a time.
    a, b = 44, step - 62
    gap = np.r_[np.full(3, 13.), np.full(JOINS - 8, 1.), np.linspace(22, 34, 5)]
    gap[3:-5] = (b - a - gap[:3].sum() - gap[-5:].sum()) / (JOINS - 8); due = a + np.cumsum(gap) - gap[0]

    root = list(range(N))                                         # chains, counting joins already on their way: no rings
    def find(m):
        while root[m] != m: m = root[m]
        return m
    free, pulls, done = {e for p in ends for e in p}, [], []
    def choose(f, late):
        A = [e for e in free if kind[mol[e]] == 0]; C = [e for e in free if kind[mol[e]] == 1]
        pr = [(p, q) for p in sorted(A) for q in sorted(C) if find(mol[p]) != find(mol[q])]
        if not pr: return
        p, q = np.array(pr).T; d = np.linalg.norm(sim.x[p] - sim.x[q], axis=1)
        mid = (sim.x[p] + sim.x[q]) / 2
        weight = np.bincount([find(m) for m in range(N)], minlength=N); both = np.array([weight[find(mol[i])] + weight[find(mol[j])] for i, j in pr])
        cost = d / 9 + both * (.22 + .4 * late) + late * (np.abs(mid[:, 0]) / 30 + (mid[:, 1] + 20) / 25)     # short pieces pair up with each other first, so the last joins are long with long; those near the centre, toward the viewer
        k = int(np.argmin(cost + rng.gumbel(size=len(d)) * (0.2 if late else 1.0)))
        free.difference_update(pr[k]); root[find(mol[p[k]])] = find(mol[q[k]]); pulls.append([pr[k][0], pr[k][1], f])

    def external(s):
        F = walls(s.x, lo, hi, 0.03)
        for p, q, f0 in pulls:
            d = s.x[q] - s.x[p]; r = np.linalg.norm(d)
            push = 0.75 * smooth((s.clock - f0) / 22) * (1 + max(0, s.clock - f0 - 45) / 45) * d / r
            F[p] += push; F[q] -= push
        return F

    warm = 150; sim.clock = -warm - PAD; sim.soften = 0.8
    X = []
    for f in range(-warm - PAD, T + PAD):
        sim.clock = float(f); sim.flow = 0.16 * smooth((f + 50) / 40)
        if f == -40: sim.soften = 0.6
        while len(done) + len(pulls) < JOINS:
            k = len(done) + len(pulls)
            if f < due[k] - (13 if k < JOINS - 5 else 32): break
            late = k >= JOINS - 5
            if late and len(pulls) > 0: break                     # the last ones strictly one after another
            choose(f, float(late))
        if f >= -PAD: X.append(sim.x.copy())
        sim.frame(external)
        for pl in [pl for pl in pulls if pl[2] < f]:
            p, q, f0 = pl; d = np.linalg.norm(sim.x[p] - sim.x[q])
            if d < 6.6:                                           # the two ends touch: this is the reaction
                pulls.remove(pl); done.append((f + 1, p, q, d))
                sim.bonds.append([p, q, d]); sim.angles += [[inner[p], p, q, .25], [p, q, inner[q], .25]]; sim.topology()
        nb0 = n - N                                               # new bonds shorten from contact to bond length, no jump
        for k, (fb, *_, d) in enumerate(done): sim.b0[nb0 + k] = sim.bonds[nb0 + k][2] = d + (B - d) * smooth((f + 1 - fb) / 14)
    X = gaussian_filter1d(np.array(X), 2.0, axis=0)[PAD:PAD + T]
    assert len(done) == JOINS, (len(done), pulls)
    joins = [(f + 2, p, q, d) for f, p, q, d in done]             # drawn two frames on: the smoothing spreads the contact over about that
    fr = np.arange(T)

    # Drawing: the two end beads of a join meet in one small pale bead (the urethane link).
    vis = X.copy(); rad = np.full((T, n), RE); col = np.zeros((T, n, 3)); glow = np.zeros((T, n))
    for m in range(N): col[:, list(ends[m])] = rgb(NIT if kind[m] else OXY)
    # In the crowded middle the flashes are short and small, but for the two nearest the centre (well apart in time): those,
    # and the joins that happen alone at the start and the end, are where to look.
    jf = np.array([j[0] for j in joins]); solo = [*range(3), *range(JOINS - 5, JOINS)]; stars = []
    for k in np.argsort([np.hypot(*X[f + 9, p, ::2]) for f, p, *_ in joins]):
        if k not in solo and len(stars) < 2 and all(abs(jf[k] - jf[m]) > 45 for m in stars): stars.append(int(k))
    halo = []
    for k, (f, p, q, _) in enumerate(joins):
        s = smooth((fr - f) / 16)[:, None]; mid = (X[:, p] + X[:, q]) / 2
        vis[:, p] += s * (mid - X[:, p]); vis[:, q] += s * (mid - X[:, q])
        big = k in solo or k in stars
        g = smooth((fr - f - 2) / 9) * (1 - smooth((fr - f - 13) / 22)) if big else .5 * smooth((fr - f - 2) / 8) * (1 - smooth((fr - f - 9) / 10)); glow[:, p] = glow[:, q] = g; halo.append((mid, g))
        s = s[:, 0]
        rad[:, p] = RE + s * (2.55 - RE) + .55 * g; rad[:, q] = RE + s * (1.2 - RE)
        for e in (p, q):
            c = col[:, e] + s[:, None] * (rgb(LINK) - col[:, e]); col[:, e] = c + g[:, None] * (rgb(FLASH) - c)
    E = [e for p in ends for e in p]; groups, arr = [], {}
    for name, k, K, hexa in (("diol", 0, KA, AMBER), ("mdi", 1, KB, BLUE)):
        ms = [m for m in range(N) if kind[m] == k]; P, C = [], []
        for m in ms:
            idx = np.arange(start[m], start[m] + K); P.append(sampled(vis[:, idx], 3)); M = P[-1].shape[1]
            away = np.arange(M) / 3; w = np.zeros((T, M))         # the flash warms the strand next to the link
            for e, dist in ((idx[0], away), (idx[-1], away[::-1])): w += glow[:, [e]] * np.exp(-(dist / 1.1) ** 2)
            C.append(rgb(hexa) + np.minimum(w, 1)[..., None] * .75 * (rgb(FLASH) - rgb(hexa)))
        arr[name + ".pos"], arr[name + ".col"] = np.stack(P, 1), np.stack(C, 1); arr[name + ".r"] = np.full(len(ms), RT)
        groups.append({"id": name, "kind": "tubes", "color": hexa})
    groups.append({"id": "ends", "kind": "beads", "color": OXY})
    arr["ends.pos"], arr["ends.r"], arr["ends.col"] = vis[:, E], rad[:, E], col[:, E]
    # meso.py draws links as the only things that give off light, so a link of no length is the flash: a warm ball that
    # swells out of the new urethane bead and sinks back into it.
    mid, tip = np.stack([h[0] for h in halo], 1), np.array([.05, 0, 0]); groups.append({"id": "flash", "kind": "links", "color": FLASH, "r": 3.9, "glow": True})
    arr["flash.pos"], arr["flash.w"] = np.stack([mid - tip, mid + tip], 2), np.stack([h[1] for h in halo], 1)

    # ---- self-check
    print("pu-stepgrowth"); assert T == step + TAIL and len(X) == T
    assert (np.diff(jf) >= 0).all() and jf.min() > 33 and jf.max() < step - 33, jf
    for f, p, q, d in joins:
        assert {kind[mol[p]], kind[mol[q]]} == {0, 1} and d < 6.6, "only unlike ends, only in contact"
        assert np.linalg.norm(X[f, p] - X[f, q]) < 7.5, "in contact in the drawn motion too"
    used = [e for _, p, q, _ in joins for e in (p, q)]; assert len(set(used)) == len(used), "an end reacts once"
    r = list(range(N))
    def top(m):
        while r[m] != m: m = r[m]
        return m
    for k, (f, p, q, _) in enumerate(joins):
        P, Q = top(mol[p]), top(mol[q]); assert P != Q, "no rings"; sizes = np.bincount([top(m) for m in range(N)])
        pieces = sizes[P], sizes[Q]; r[P] = Q
        left = len({top(m) for m in range(N)}); conv = 2 * (k + 1) / (2 * N)
        assert abs(N / left - 1 / (1 - conv)) < 1e-9, "number-average length is 1/(1 - p)"
        assert k < JOINS - 5 or min(pieces) >= 3, (k, pieces)      # oligomer meets oligomer; no chain that grows one monomer at a time
        if k in (0, N // 2 - 1, N * 3 // 4 - 1) or k >= JOINS - 5:
            s = np.bincount([top(m) for m in range(N)]); print(f"  {f / FPS:5.1f} s  p={conv:.2f}  Xn={N / left:5.2f}  longest={s.max():2d}  joined {pieces[0]}+{pieces[1]} at {np.round(X[f, p]).astype(int).tolist()}")
    bi = np.array([b[0] for b in sim.bonds]); bj = np.array([b[1] for b in sim.bonds]); live = np.r_[np.zeros(n - N), jf]
    L = np.linalg.norm(X[:, bi] - X[:, bj], axis=2); old = fr[:, None] >= live + 16
    assert 3.7 < L[old].min() and L[old].max() < 5.8, (L[old].min(), L[old].max())
    hop = max(np.linalg.norm(np.diff(arr[k], axis=0), axis=-1).max() for k in arr if k.endswith(".pos")); assert hop < 2.6, hop
    gap_ = strand_clearance(X, bi, bj, live); assert gap_ > 2 * RT, gap_
    def seen(k):                                                  # share of join k's flash with no strand passing in front of it
        ok = []
        for f in range(joins[k][0] + 4, joins[k][0] + 28, 2):
            S = np.concatenate([arr[g][f].reshape(-1, 3) for g in ("diol.pos", "mdi.pos")]) - vis[f, joins[k][1]]
            ok.append(not ((np.hypot(S[:, 0], S[:, 2]) < 4) & (S[:, 1] < -3)).any())
        return np.mean(ok)
    view = [seen(k) for k in range(JOINS - 5, JOINS)]; print("  share of the flash in plain view, last five joins:", np.round(view, 2).tolist())
    assert view[-1] > .9, "the last join must be in plain view"
    W = arr["flash.w"]; lit = (W > .25).sum(1); full = (W[:, stars] > .25).sum(1)
    print(f"  flashes lit at once {lit.max()}, full-size ones among the crowded joins at {[round(float(jf[k]) / FPS, 1) for k in sorted(stars)]} s, {np.round([X[jf[k] + 9, joins[k][1]] for k in sorted(stars)]).astype(int).tolist()}")
    assert len(stars) == 2 and full.max() == 1, "one full-size flash at a time"
    inside = max(np.abs(X[..., 0]).max() / half[0], np.abs(X[..., 2]).max() / half[1])
    print(f"  bonds {L[old].min():.2f}-{L[old].max():.2f} A, largest move {hop:.2f} A/frame, closest strands {gap_:.2f} A (tube {2 * RT:.1f}), extent {inside:.2f} of half-frame, T={T}")
    assert inside < 1.02
    write("pu-stepgrowth", half, "two-ended molecules joining end to end; join times are choreographed, Xn = 1/(1-p) holds", groups, arr)


# ---------------------------------------------------------------- 2. hard and soft segments
def segments(seed=5):
    step, T = frames_for("pu-segments"); rng = np.random.default_rng(seed); PAD = 12
    half = [88.0, 49.5]; T0 = step - 35                                # the assembled frame both runs start from
    HB, SB, RH, RS = 8, 14, 2.3, 1.75                             # beads and tube radii, hard and soft
    RB = 1.04 * RH                                                # the diol a hair thicker than MDI: equal tubes would fight for the same surface where they meet
    PITCH, ROWS = 11.0, 9.5                                       # rods in a sheet, and sheet to sheet
    site = [0, 2.5, 4.5, 7]                                   # urethanes: soft-MDI, MDI-diol, diol-MDI, MDI-soft

    # Three domains, each two sheets of up to three rods, and two hard segments that stay dispersed in the soft phase.
    cen = np.array([[-47, -4, 4.], [1, 4, -4.], [47, -3, 6.], [-24, 8, 23.], [28, 9, -26.]])
    tilt = np.radians([32, -20, 58, 80, -70]); yaw = np.radians([18, -14, 16, 0, 0])
    ax = np.stack([np.sin(tilt), 0 * tilt, np.cos(tilt)], 1)
    row = np.stack([np.cos(tilt) * np.cos(yaw), np.sin(yaw), -np.sin(tilt) * np.cos(yaw)], 1)
    row = unit(row - (row * ax).sum(1)[:, None] * ax); nor = np.cross(ax, row)
    slots = [(d, i, j) for d in range(3) for j in (0, 1) for i in (-1, 0, 1) if (d, i, j) not in ((0, 1, 1), (2, -1, 1))] + [(3, 0, 0), (4, 0, 0)]
    off = np.array([row[d] * PITCH * (i + (.25 if j else -.25)) + nor[d] * ROWS * (j - .5) for d, i, j in slots])
    dom = np.array([s[0] for s in slots]); slide = rng.uniform(-1.6, 1.6, len(slots)); lean = rng.normal(size=(len(slots), 3)) * .06   # no perfect stacking
    rod = unit(ax[dom] + lean); off += rod * slide[:, None]

    # Which domains a chain visits: bridges, two that fold back into the same domain, two with a dispersed hard segment.
    visits = [(0, 1, 2)] * 2 + [(0, 0, 1), (1, 2, 2), (0, 3, 1), (1, 4, 2)]; pool = {d: list(rng.permutation(np.flatnonzero(dom == d))) for d in range(5)}
    x, bonds, angles, chains, hard, tails = [], [], [], [], [], []
    for c, v in enumerate(visits):
        rods = [pool[d].pop() for d in v]; up = rng.choice([-1, 1]); P, hs, ends = [], [], []
        for k, h in enumerate(rods):
            up = -up if k else up                                 # leaves a rod and enters the next on the same side
            mid = cen[dom[h]] + off[h]; ends.append([mid + rod[h] * B * up * (m - 3.5) for m in range(HB)])
        lead = np.array([-112 if v[0] == 0 else -26, rng.uniform(-14, 14), rng.uniform(-26, 30)])
        tail = np.array([112 if v[-1] == 2 else 26, rng.uniform(-14, 14), rng.uniform(-26, 30)])
        def soft(p, q, kb):                                       # a bulging start curve; the springs then space it out
            w = np.linspace(0, 1, kb + 2)[1:-1, None]; u = unit(rng.normal(size=3) * [.6, .6, 1])
            return list(p + (q - p) * w + u * np.sin(np.pi * w) * 14 + rng.normal(size=(kb, 3)))
        P += soft(lead, ends[0][0], SB)
        for k, h in enumerate(rods):
            hs.append(len(P)); P += ends[k]; P += soft(ends[k][-1], ends[k + 1][0] if k < 2 else tail, SB)
        s0 = len(x); ids = np.arange(s0, s0 + len(P)); x += P; chains.append(ids)
        stiff = np.zeros(len(P), bool)
        for k, h in zip(hs, rods): hard.append((h, ids[k:k + HB], c)); stiff[k:k + HB] = True
        bonds += [(i, i + 1, B) for i in ids[:-1]]
        angles += [(i, i + 1, i + 2, (.18, .18, 1.0, 10.0)[stiff[i - s0:i - s0 + 3].sum()]) for i in ids[:-2]]
        if v[0] == 0: tails.append((ids[0], lead))
        if v[-1] == 2: tails.append((ids[-1], tail))
    x = np.array(x); n = len(x); HI = np.array([h[1] for h in hard]); hs = np.array([h[0] for h in hard]); hd = dom[hs]
    sgn = np.sign(((x[HI[:, -1]] - x[HI[:, 0]]) * rod[hs]).sum(1)); ind = hd < 3
    rad = np.full(n, 2.9); rad[HI.ravel()] = 3.5
    ti = np.array([t[0] for t in tails]); tp = np.array([t[1] for t in tails])

    # The stretch: everything the network hangs on moves apart along x and draws in a little across it.
    A0, A1, A2, A3 = step + 22, step + 118, step + 142, step + 236
    def strain(f): return 0.30 * (smooth((f - A0) / (A1 - A0)) - smooth((f - A2) / (A3 - A2)))
    def moved(p, e): return p * np.stack([1 + e, 1 - .3 * e, 1 - .3 * e])
    along = (np.arange(HB) - 3.5) * B
    def home(f):
        return moved(cen, strain(f))[hd][:, None] + off[hs][:, None] + (rod[hs] * sgn[:, None])[:, None] * along[None, :, None]

    # The mixed state: hard segments scattered and turned at random. Each gets a spot about 24 A off: clearly out of place, yet no trip across the frame.
    spots = []
    while len(spots) < len(hs):
        for _ in range(4000):
            p = rng.uniform([-64, -22, -27], [64, 22, 30])
            if all(np.linalg.norm((p - q) * [1, .6, 1]) > 25 - .002 * _ for q in spots): spots.append(p); break
    spots = np.array(spots[:len(hs)]); here = cen[hd] + off[hs]
    cost = np.linalg.norm(here[:, None] - spots[None], axis=2); who = linear_sum_assignment(np.abs(cost - 24))[1]
    turned = unit(rod[hs] * sgn[:, None] + rng.normal(size=(len(hs), 3)) * [1.1, .6, 1.1])
    away = spots[who][:, None] + turned[:, None] * along[None, :, None]
    # Rods leave (in reverse) one after another, in random order, the outer ones of each sheet first.
    order = np.lexsort((rng.random(len(hs)), [abs(slots[h][1]) == 0 for h in hs])); leave = np.empty(len(hs))
    leave[order] = np.linspace(18, 190, len(hs))

    def run(sim, frames, t_of, melting):
        out = []
        for k in range(frames):
            f = t_of(k)
            g = 1 - smooth((k - leave) / 26) if melting else np.ones(len(hs))
            goal = home(f)
            def external(s):
                F = np.zeros_like(s.x); h = s.x[HI]
                F[HI] += (g * np.where(ind, .12, .012))[:, None, None] * np.clip(goal - h, -12, 12)
                if melting:
                    d = away - h; r = np.linalg.norm(d, axis=2, keepdims=True)
                    F[HI] += (smooth((k - leave - 8) / 40))[:, None, None] * .11 * d / (r + 8)
                F[ti] += .05 * (tp * [1 + strain(f), 1, 1] - s.x[ti])    # the chains run on out of frame: those ends move with the stretch
                F += walls(s.x, np.array([-130, -24, -30.]), np.array([130, 24, 34.]), .03)
                return F
            out.append(sim.x.copy()); sim.frame(external); gs.append(g)
        return out
    gs = []
    sim = Sim(x, rad, bonds, angles, rng); sim.soften = .8
    run(sim, 500, lambda k: 0, False)                             # settle the assembled network
    sim.soften = .6; sim.flow = .05; run(sim, 120, lambda k: 0, False)
    x0, v0 = sim.x.copy(), sim.v.copy()
    fwd = Sim(x0, rad, bonds, angles, rng); fwd.v = v0.copy(); fwd.flow, fwd.soften = .05, .6
    F_ = run(fwd, T - T0 + PAD, lambda k: T0 + k, False)
    bwd = Sim(x0, rad, bonds, angles, rng); bwd.v = -v0; bwd.flow, bwd.soften = -.05, .6; gs.clear()
    R_ = run(bwd, T0 + PAD + 1, lambda k: T0 - k, True)
    hold = np.ones((T, len(hs))); hold[:T0 + 1] = np.array(gs)[:T0 + 1][::-1]
    X = np.array(R_[:0:-1] + F_); X = gaussian_filter1d(X, 2.0, axis=0)[PAD:PAD + T]; fr = np.arange(T)

    # Which way each rod's C=O side faces: along the sheet in a domain, carried along without spin outside.
    axis = unit(X[:, HI[:, -1]] - X[:, HI[:, 0]]); face = np.empty_like(axis); want = row[hd]
    for f in [*range(T0, -1, -1), *range(T0 + 1, T)]:
        last = want if f == T0 else face[f + 1] if f < T0 else face[f - 1]
        d = last + .08 * hold[f][:, None] * want; face[f] = unit(d - (d * axis[f]).sum(1)[:, None] * axis[f])

    # Drawing: one smooth curve per chain, cut into soft, MDI and diol pieces that meet exactly.
    per = 4; parts = {"soft": [], "mdi": [], "bdo": []}; sites = np.empty((T, len(hs), 4, 3)); hk = 0
    for c, ids in enumerate(chains):
        cs = CubicSpline(np.arange(len(ids)), X[:, ids], axis=1); at = lambda a, b, m: cs(np.linspace(a, b, m))
        pos = 0
        for k in range(3):
            h0 = hard[hk][1][0] - ids[0]; parts["soft"].append(at(pos, h0, SB * per))
            parts["mdi"] += [at(h0, h0 + 2.5, 11), at(h0 + 4.5, h0 + 7, 11)]; parts["bdo"].append(at(h0 + 2.5, h0 + 4.5, 9))
            sites[:, hk] = cs(h0 + np.array(site)); pos = h0 + 7; hk += 1
        parts["soft"].append(at(pos, len(ids) - 1, SB * per))
    groups, arr = [], {}
    for name, hexa, r in (("soft", AMBER, RS), ("mdi", BLUE, RH), ("bdo", GREEN, RB)):
        arr[name + ".pos"] = np.stack(parts[name], 1); arr[name + ".r"] = np.full(len(parts[name]), r); groups.append({"id": name, "kind": "tubes", "color": hexa})
    ox = sites + face[:, :, None] * (RH + .2); nh = sites - face[:, :, None] * (RH + .2)
    arr["oxygen.pos"], arr["nitrogen.pos"] = ox.reshape(T, -1, 3), nh.reshape(T, -1, 3)
    for name, hexa in (("oxygen", OXY), ("nitrogen", NIT)):
        arr[name + ".r"] = np.full(len(hs) * 4, 1.05); groups.append({"id": name, "kind": "beads", "color": hexa})

    # Hydrogen bonds: within a sheet, each C=O to the N-H facing it on the next rod, once it is near.
    at_slot = {slots[h]: k for k, h in enumerate(hs)}; pairs = []
    for (d, i, j), k in at_slot.items():
        if (d, i + 1, j) in at_slot:
            m = at_slot[(d, i + 1, j)]; pairs += [(k, a, m, a if sgn[k] == sgn[m] else 3 - a) for a in range(4)]
    k, a, m, b = np.array(pairs).T; p, q = ox[:, k, a], nh[:, m, b]; gapv = q - p; gap = np.linalg.norm(gapv, axis=2)
    late = np.vstack([np.repeat(hold[:1], 18, 0), hold[:-18]])    # incompatibility gathers the rods; the bonds follow once they sit side by side
    w = gaussian_filter1d(smooth((9.2 - gap) / 2.2) * np.minimum(late[:, k], late[:, m]), 5, axis=0); w[w < .02] = 0
    u = gapv / gap[..., None]; arr["hbonds.pos"] = np.stack([p + u * .9, q - u * .9], 2); arr["hbonds.w"] = w
    groups.append({"id": "hbonds", "kind": "links", "color": "#ffffff"})

    # ---- self-check
    print("pu-segments"); assert T == step + round(SPEC["outro"]["slot"] * FPS)
    ishard = set(HI.ravel()); assert all(hard[u_][0] != hard[v_][0] for u_, v_ in zip(k, m)), "links join two hard segments"
    for u_, v_ in zip(k, m): assert set(hard[u_][1]) <= ishard and set(hard[v_][1]) <= ishard and dom[hs[u_]] == dom[hs[v_]]
    assert gap[w > .5].max() < 9.6 and w[:round(.35 * step)].max() == 0, (gap[w > .5].max(), w[:round(.35 * step)].max())
    slot_gap = np.stack([np.linalg.norm(X[f][HI].mean(1) - home(f).mean(1), axis=1) for f in range(T)])
    for z in range(len(k)):
        on = np.argmax(w[:, z] > .05); assert w[:, z].max() < .05 or max(slot_gap[on, k[z]], slot_gap[on, m[z]]) < 5, 'rods gather before their bonds form'
    flick = np.abs(np.diff(w, axis=0)).max(); assert flick < .15, flick
    bi = np.array([b_[0] for b_ in bonds]); bj = np.array([b_[1] for b_ in bonds]); L = np.linalg.norm(X[:, bi] - X[:, bj], axis=2)
    assert 3.9 < L.min() and L.max() < 5.9, (L.min(), L.max())
    hop = max(np.linalg.norm(np.diff(arr[g], axis=0), axis=-1).max() for g in arr if g.endswith(".pos") and g != "hbonds.pos"); assert hop < 2.2, hop
    clear = strand_clearance(X, bi, bj, np.zeros(len(bi))); assert clear > RB + RS, clear
    hardgap = strand_clearance(X[:, HI.ravel()], *np.array([(r_ * HB + z, r_ * HB + z + 1) for r_ in range(len(hs)) for z in range(HB - 1)]).T, np.zeros(len(hs) * (HB - 1)))
    assert hardgap > 2 * RB, hardgap
    c_ = X[:, HI].mean(2); dc = np.stack([c_[:, hd == d].mean(1) for d in range(3)], 1); span = dc[:, 2, 0] - dc[:, 0, 0]
    size = lambda f: np.mean([np.linalg.norm(c_[f, hd == d] - dc[f, d], axis=1).mean() for d in range(3)])
    bridge = [(hard[z][1][-1], hard[z + 1][1][0]) for z in range(len(hs) - 1) if hard[z][2] == hard[z + 1][2] and hd[z] != hd[z + 1]]
    reach = lambda f: np.mean([np.linalg.norm(X[f, a_] - X[f, b_]) for a_, b_ in bridge])
    pk = (A1 + A2) // 2
    for nm, f in (("mixed", 0), ("35% in", round(.35 * step)), ("assembled", step - 10), ("stretched", pk), ("relaxed", T - 30)):
        print(f"  {f / FPS:5.1f} s  {nm:9s} rods {size(f):4.1f} A from their domain centre, L-R span {span[f]:5.1f} A, bridges {reach(f):4.1f} A end to end, links on {(w[f] > .5).sum()}/{w.shape[1]}")
    assert size(0) > 1.6 * size(step - 10) and size(round(.35 * step)) > .8 * size(0) and abs(size(pk) - size(step - 10)) < 1.2, "domains form, then hold through the stretch"
    assert reach(pk) > 1.15 * reach(step - 10) and abs(span[T - 30] / span[step - 10] - 1) < .04, "soft segments lengthen, then come back"
    assert np.abs(span[T - 30:] - span[T - 30]).max() < 1.5, "settled for the last second"
    print(f"  bonds {L.min():.2f}-{L.max():.2f} A, largest move {hop:.2f} A/frame, closest strands {clear:.2f} A, closest hard rods {hardgap:.2f} A, largest link change {flick:.2f}/frame, T={T}")
    write("pu-segments", half, "segmented chains; assembly is guided and drawn from a time-reversed melting run", groups, arr)


if __name__ == "__main__":
    todo = sys.argv[1:] or ["pu-stepgrowth", "pu-segments"]
    for name in todo: {"pu-stepgrowth": stepgrowth, "pu-segments": segments}[name]()
