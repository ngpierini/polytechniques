# Emulsion polymerization of styrene: the four mesoscale clips of films/emulsion.json, drawn by meso.py.
#   py -3 scripts/blender/sim_emulsion.py [em-overview em-entry em-interval2 em-interval3]   -> clips/<name>.meso.npz
#
# em-overview, em-interval2 and em-interval3 are schematic: one sphere is a parcel of styrene, not a molecule, and
# droplets, particles and micelles are far closer in size than in life. What is kept real in them:
#   * spheres are conserved. Every one that leaves the droplet crosses the water and arrives in a particle, and every
#     blue unit was a green one, so droplet loss = particle gain (most of those inside a droplet are not drawn). Radii follow from the content: R^3 = sum(r^3) / PACK;
#   * a blue unit is smaller than a green one by the densities, (0.906 / 1.05)^(1/3): particles shrink as they convert;
#   * a particle takes up monomer only to hold its saturation fraction SAT, so growth follows polymerization
#     (the steady state of Interval II), and holds no more than one growing radical (Smith-Ewart zero-one kinetics):
#     a second one that enters combines with the first;
#   * the rate of addition follows the monomer fraction. In Interval III it holds until the fraction is below World.knee
#     (in life the slower termination in a stiffening particle makes up for the falling monomer for a while), then falls;
#   * at most 3 of the 7 particles hold a radical in Interval II and 4 in Interval III, where particles are larger;
#   * with the droplet gone, monomer still passes between particles through the water and evens out;
#   * styrene is a good solvent for polystyrene, so each particle is one mixed body (World.mix: like pushes like away);
#   * surfactant is conserved: what micelles and the shrinking droplet give up adsorbs on the particles.
# Motion: Langevin dynamics with soft repulsion and bonded chains. Entry times and paths are chosen for the eye.
#
# em-entry is close to molecular scale and has its own section below.
import json, os, sys
import numpy as np
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = json.load(open(os.path.join(HERE, "films", "emulsion.json"), encoding="utf-8"))
FPS = 30
GREEN, BLUE, CORAL, YELLOW, RED, IVORY = "#3ddc97", "#4f8dff", "#ff7a59", "#ffd23f", "#ff6f61", "#e9e2cf"
rgb = lambda h: np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255.0
smooth = lambda u: (lambda c: c * c * (3 - 2 * c))(np.clip(u, 0, 1))
norm = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)

def length(clip):
    """(frames in the array, slot in seconds) for a clip, from the film spec."""
    if SPEC["intro"].get("clip") == clip: return round(SPEC["intro"]["slot"] * FPS) + 6, SPEC["intro"]["slot"]
    s = next(s for s in SPEC["steps"] if s["clip"] == clip)
    tail = round(SPEC["outro"]["slot"] * FPS) if s is SPEC["steps"][-1] else 6
    return round(s["slot"] * FPS) + tail, s["slot"]

def save(clip, half, groups, arrays, note):
    path = os.path.join(HERE, "clips", clip + ".meso.npz")
    meta = {"name": clip, "note": note, "half": half, "groups": groups}
    # 0.001 A steps: far below a pixel, and the files compress better
    np.savez_compressed(path, meta=json.dumps(meta), **{k: np.round(v, 3).astype(np.float32) for k, v in arrays.items()})
    print("%-13s %4d frames  %.1f MB" % (clip, length(clip)[0], os.path.getsize(path) / 1e6), flush=True)

# ---- the schematic world ------------------------------------------------------
NS = 5; DT = 1.0 / FPS / NS             # substeps per film frame
R_MON = 2.0; R_POL = R_MON * (0.906 / 1.05) ** (1 / 3)      # densities of styrene and polystyrene, g/mL
PACK, SAT = 0.42, 0.5                   # fraction of a body its spheres fill; monomer fraction of a saturated particle
BOND = 3.5                              # between neighbouring units of a chain
HALF = [88.0, 49.5]
INSIDE, LIQUID = 0.10, 1.7              # share of the monomers just under a droplet's surface that is drawn; opacity of its surface (meso.py's scale: 0.71 face on, 0.9 at the rim)
LIKE, DRAW = 40.0, 500.0               # strength of the mixing of monomer and polymer (World.mix)
WATER = -1                              # host index of anything in the water

class World:
    def __init__(s, seed):
        s.rng = np.random.default_rng(seed); s.t = 0.0
        s.home = np.zeros((0, 3)); s.kind = []; s.R = np.zeros(0); s.sway = np.zeros(0)
        s.wave = np.zeros((0, 3, 3)); s.phase = np.zeros((0, 3, 3)); s.spin = np.zeros((0, 3))
        s.x = np.zeros((0, 3)); s.v = np.zeros((0, 3)); s.host = np.zeros(0, int); s.to = np.zeros(0, int)
        s.blue = np.zeros(0); s.shown = np.zeros(0); s.sulf = np.zeros(0, bool); s.dwell = np.zeros(0)
        s.bonds = []                    # [i, j, rest length at the start, start time, duration]
        s.chains = []                   # {"units": [...], "host": body, "live": bool, "next": time, "kill": chain or None}
        s.e = []                        # electrons: {"p", "w", "chain"}
        s.sp = np.zeros((0, 3)); s.sv = np.zeros((0, 3)); s.sn = np.zeros((0, 3)); s.sa = np.zeros((0, 3))
        s.shost = np.zeros(0, int); s.sb = np.zeros((0, 3)); s.swait = np.zeros(0)
        s.focus = None; s.kadd = 10.0; s.knee = SAT; s.most = 3;      # most particles that may hold a growing radical at once
        s.rec = []; s.box = None; s.roam = None; s.fixed = {}

    # bodies: droplet, particle, micelle
    def body(s, kind, home, R, sway=2.5):
        g = s.rng; s.kind.append(kind); s.home = np.vstack([s.home, home]); s.R = np.append(s.R, R); s.sway = np.append(s.sway, sway)
        s.wave = np.concatenate([s.wave, g.uniform(0.35, 1.1, (1, 3, 3))]); s.phase = np.concatenate([s.phase, g.uniform(0, 6.28, (1, 3, 3))])
        s.spin = np.vstack([s.spin, g.normal(0, 0.13, 3)]); return len(s.kind) - 1
    def centres(s, t):
        """A slow smooth wander about home: a sum of incommensurate waves."""
        return s.home + (np.sin(s.wave * t + s.phase) * np.array([0.5, 0.3, 0.2])).sum(2) * s.sway[:, None]
    def units(s, n, host, pos, blue=0.0, sulf=False, shown=1.0):
        k = len(s.x); s.x = np.vstack([s.x, pos]); s.v = np.vstack([s.v, np.zeros((n, 3))])
        s.host = np.append(s.host, np.full(n, host)); s.to = np.append(s.to, np.full(n, host)); s.blue = np.append(s.blue, np.full(n, blue))
        s.sulf = np.append(s.sulf, np.full(n, sulf)); s.shown = np.append(s.shown, np.full(n, shown)); s.dwell = np.append(s.dwell, np.zeros(n))
        return list(range(k, k + n))
    def ball(s, n, c, R):
        u = norm(s.rng.normal(size=(n, 3))); return c + u * (R * s.rng.uniform(0, 1, n) ** (1 / 3))[:, None]
    def soap(s, n, host, where=None):
        g = s.rng; d = norm(g.normal(size=(n, 3)))
        c = s.centres(s.t)[host] if host >= 0 else None
        p = c + d * s.R[host] if host >= 0 else where
        s.sp = np.vstack([s.sp, p]); s.sv = np.vstack([s.sv, np.zeros((n, 3))]); s.sn = np.vstack([s.sn, d]); s.sa = np.vstack([s.sa, d])
        s.shost = np.append(s.shost, np.full(n, host)); s.sb = np.vstack([s.sb, g.normal(0, 0.3, (n, 3))]); s.swait = np.append(s.swait, np.zeros(n))
    def radius(s, i=slice(None)): return np.where(s.sulf[i], 1.7, R_MON + (R_POL - R_MON) * s.blue[i])
    def oligomer(s, host, pos, axis):
        """A sulfate with two styrene units and an unpaired electron."""
        c = s.units(1, host, pos, sulf=True) + s.units(2, host, np.array([pos + axis * BOND, pos + axis * 2 * BOND]), blue=1.0)
        s.bonds += [[c[0], c[1], BOND, -9, 1], [c[1], c[2], BOND, -9, 1]]
        ch = {"units": c, "host": host, "live": True, "next": s.t + 0.4, "kill": None, "bond": s.bonds[-1]}; s.chains.append(ch)
        s.e.append({"p": s.x[c[-1]] + [0, -1.9, 0], "w": 1.0, "chain": ch, "gone": None}); ch["e"] = s.e[-1]
        return ch

    # content and size
    def fraction(s, b):
        m = (s.host == b) & ~s.sulf; r3 = s.radius(m) ** 3; g = s.blue[m] < 0.5
        return r3[g].sum() / max(r3.sum(), 1e-9)
    def size(s, b): return max(0.0, (s.radius(s.host == b) ** 3).sum() / PACK) ** (1 / 3)

    def avoid(s, p, v, to, c, gap):
        """Steer velocities v of things at p around every body but their own target; keep the view of the focus clear."""
        for b in range(len(c)):
            if s.R[b] < 1: continue
            d = p - c[b]
            if b == s.focus: d = d * np.where(d[:, 1:2] < 0, [[1, 0.0, 1]], [[1, 1, 1]])     # everything in front of it counts as close
            r = np.linalg.norm(d, axis=1); n = d / np.maximum(r, 1e-6)[:, None]; u = np.clip((s.R[b] + gap - r) / gap, 0, 1.5) * (to != b)
            inward = np.minimum((v * n).sum(1), 0)
            v = v - n * (inward * np.minimum(u * 1.6, 1))[:, None] + n * (u ** 2 * 45)[:, None]
        return v

    def step(s):
        g = s.rng; c0 = s.centres(s.t); s.t += DT; c = s.centres(s.t); N = len(s.x)
        s.R += (np.array([s.fixed.get(b) or s.size(b) for b in range(len(s.kind))]) - s.R) * DT / 0.35
        inb = s.host >= 0; h = s.host[inb]
        s.x[inb] += (c - c0)[h] + np.cross(s.spin[h], s.x[inb] - c[h]) * DT      # carried and turned with their body
        a = np.zeros((N, 3)); r = s.radius()
        on = s.shown > 0
        pr = cKDTree(s.x).query_pairs(2 * R_MON, output_type="ndarray")
        if len(pr):
            key = np.array([min(i, j) * N + max(i, j) for i, j, *_ in s.bonds] or [-1])
            pr = pr[on[pr].all(1) & ~np.isin(pr[:, 0] * N + pr[:, 1], key)]
            d = s.x[pr[:, 0]] - s.x[pr[:, 1]]; l = np.linalg.norm(d, axis=1); o = np.maximum(r[pr[:, 0]] + r[pr[:, 1]] - l, 0)
            f = d / np.maximum(l, 1e-6)[:, None] * (900 * o)[:, None]
            np.add.at(a, pr[:, 0], f); np.add.at(a, pr[:, 1], -f)
        if s.bonds:
            B = np.array(s.bonds, float); i, j = B[:, 0].astype(int), B[:, 1].astype(int)
            rest = B[:, 2] + (BOND - B[:, 2]) * smooth((s.t - B[:, 3]) / B[:, 4])
            d = s.x[i] - s.x[j]; l = np.linalg.norm(d, axis=1); f = -d / np.maximum(l, 1e-6)[:, None] * (2600 * (l - rest))[:, None]
            np.add.at(a, i, f); np.add.at(a, j, -f)
        d = s.x[inb] - c[h]; l = np.linalg.norm(d, axis=1); n = d / np.maximum(l, 1e-6)[:, None]
        depth = l - (s.R[h] - r[inb] - 0.2)
        a[inb] -= n * (np.clip(depth, 0, 3) * 700)[:, None]
        su = s.sulf[inb]                                                          # a sulfate stays at the surface
        a[np.where(inb)[0][su]] += n[su] * (np.clip(s.R[h][su] - 0.4 - l[su], 0, 2) * 420)[:, None] + n[su] * (np.clip(depth[su], 0, 3) * 700 - np.clip(l[su] - s.R[h][su] + 0.4, 0, 3) * 700)[:, None]
        if s.box is not None:                                                     # the far side of the overview's droplet is left out
            q = np.where(s.host == s.box[0])[0]; a[q] += (np.clip(s.box[1] - s.x[q], 0, 3) - np.clip(s.x[q] - s.box[2], 0, 3)) * 500
        drop = np.array([k == "droplet" for k in s.kind] + [False])[s.host]              # (the last entry is for the water, host -1)
        fm = np.where(inb & (s.blue == 0) & ~s.sulf & ~drop)[0]                           # free monomer wanders through its body, so that it stays mixed
        a[fm] += 90 * np.sin(np.array([0.61, 0.83, 0.72]) * s.t + fm[:, None] * np.array([2.4, 3.9, 5.1]))
        if drop.any():                                                            # a droplet is one liquid: a slow pair of rolls, each parcel staying at its own depth
            h_ = s.host[drop]; X, Y, Z = ((s.x[drop] - c[h_]) / s.R[h_][:, None]).T
            a[drop] += 12 * 4.0 * np.stack([-2 * X * Z, 0 * X, 3 * X ** 2 + Z ** 2 + Y ** 2 - 1], 1)     # no divergence, and no flow through the surface
        if (s.blue > 0).any(): s.mix(a)
        gam = np.full(N, 12.0); w = np.where(~inb & on)[0]
        if len(w):
            to = s.to[w]; goal = np.where(to[:, None] >= 0, c[np.maximum(to, 0)], s.x[w]); v = norm(goal - s.x[w]) * 46
            busy = {ch["host"] for ch in s.chains if ch["live"] and ch["host"] >= 0}
            if len(busy) >= s.most:
                late = s.sulf[w] | (s.blue[w] == 1); late &= ~np.isin(to, list(busy)) & (np.linalg.norm(goal - s.x[w], axis=1) < s.R[np.maximum(to, 0)] + 13); v[late] *= -0.6
            sw = s.sulf[w] | (s.blue[w] == 1); wig = s.t * 2.1 + 1.7 * to       # a radical does not home in: it meanders
            v[sw] += 26 * np.stack([np.sin(wig), np.cos(1.3 * wig), np.sin(1.7 * wig + 1)], 1)[sw]
            idle = to < 0
            if idle.any(): v[idle] = s.roam_v(s.x[w][idle], w[idle])
            v = s.avoid(s.x[w], v, to, c, 9.0); a[w] += 7 * v; gam[w] = 7.0
            lead = [ch["units"][0] for ch in s.chains if ch["host"] == WATER]; k = np.isin(w, lead); a[w[k]] *= 0.8      # tail first
        for ch in s.chains:
            if ch["live"] and ch["host"] >= 0:                                    # the growing end is kept near the front, where it can be seen
                b = ch["host"]; k = ch["units"][-1]
                q = c[b] + np.array([0, -0.95, 0]) * max(s.R[b] - 2.0, 0)
                if ch["kill"] is not None: q = (c[b] + np.array([0, 1.5 - s.R[b], 0]) + s.x[ch["kill"]["units"][-1]]) / 2      # two growing ends meet at the front
                p = ch["e"]["p"]; o = s.x[:, [0, 2]] - p[[0, 2]]; l = np.linalg.norm(o, axis=1); m = np.where((s.host == b) & (s.x[:, 1] < p[1] + 1) & (l < 3.6))[0]
                m = m[~np.isin(m, ch["units"][-2:])]; a[np.ix_(m, [0, 2])] += (o[m] / np.maximum(l[m], 0.3)[:, None]) * ((3.6 - l[m]) * 160)[:, None]      # nothing hides the electron
                near = fm[(s.host[fm] == b) & (np.linalg.norm(s.x[fm] - s.x[k], axis=1) < 9)]; a[near] += norm(s.x[k] - s.x[near]) * 70      # monomer drifts to where it is used up
                d = q - s.x[k]; a[k] += d * min(1, 5 / max(np.linalg.norm(d), 1e-6)) * (90 if ch["kill"] is None else 220)
        sig = np.where(s.blue > 0, 5.0, np.where(drop, 0.8, 8.0))
        s.v = s.v * np.exp(-gam * DT)[:, None] + a * DT + g.normal(size=(N, 3)) * (sig * np.sqrt(2 * gam * DT))[:, None] * on[:, None]
        sp = np.linalg.norm(s.v, axis=1, keepdims=True); s.v *= np.minimum(1, 70 / np.maximum(sp, 1e-6))
        s.x += s.v * DT * on[:, None]
        into = np.where((s.host == WATER) & (s.to >= 0))[0]                        # arrivals
        into = into[np.linalg.norm(s.x[into] - c[s.to[into]], axis=1) < s.R[s.to[into]] - 0.5]
        whole = {u: ch for ch in s.chains if ch["host"] == WATER for u in ch["units"]}
        for k in into:
            if k in whole:
                ch = whole[k]
                if ch["host"] == WATER and k == ch["units"][-1]: s.enter(ch)
            else: s.host[k] = s.to[k]; s.dwell[k] = s.t
        s.soap_step(c, c0)

    def mix(s, a):
        """Styrene is a good solvent for polystyrene: in a particle both are pushed away from their own kind, so they stay one mixed body."""
        b = np.where((s.host >= 0) & ~s.sulf & np.isin(s.host, s.host[s.blue > 0]))[0]; pol = s.blue[b] > 0
        pr = cKDTree(s.x[b]).query_pairs(6.0, output_type="ndarray"); i, j = b[pr[pol[pr[:, 0]] == pol[pr[:, 1]]]].T
        i, j = i[s.host[i] == s.host[j]], j[s.host[i] == s.host[j]]
        d = s.x[i] - s.x[j]; l = np.maximum(np.linalg.norm(d, axis=1), 0.5); f = d / l[:, None] * ((6.0 - l) * LIKE)[:, None]
        np.add.at(a, i, f); np.add.at(a, j, -f)
        for h in np.unique(s.host[b]):                                            # and as a whole: the two centres of mass are drawn together
            q = b[s.host[b] == h]; p, m = q[s.blue[q] > 0], q[s.blue[q] == 0]
            if len(p) and len(m): d = s.x[p].mean(0) - s.x[m].mean(0); d *= DRAW * min(1, 3 / max(np.linalg.norm(d), 1e-6)) * min(1, len(p) / 8, len(m) / 8); a[m] += d * len(p) / len(q); a[p] -= d * len(m) / len(q)

    def enter(s, ch):
        b = s.to[ch["units"][0]]; ch["host"] = b; s.host[ch["units"]] = b; ch["next"] = s.t + 0.35; ch["in"] = s.t
        other = [q for q in s.chains if q is not ch and q["live"] and q["host"] == b]
        assert len(other) <= 1, "more than one growing radical in a particle"
        if other: ch["kill"] = other[0]; other[0]["kill"] = ch; s.log.append((s.t, "second radical in", b))
        else: s.log.append((s.t, "radical in", b))

    def roam_v(s, p, k):
        """Idle things in the water drift in a slow swirl and stay inside the view."""
        lim = np.array(s.roam or [HALF[0] - 8, 26, HALF[1] - 12]); t = s.t * 0.5 + 2.1 * k      # k: each has its own phase, so that they do not gather
        v = 9 * np.stack([np.sin(p[:, 2] * .06 + t) + np.sin(p[:, 1] * .09 - t), .6 * np.sin(p[:, 0] * .05 + 1.3 * t), np.sin(p[:, 0] * .07 - t + 2) + np.cos(p[:, 1] * .08 + t)], 1)
        return v - 5 * np.sign(p) * np.maximum(np.abs(p) - lim, 0)

    def soap_step(s, c, c0):
        """Surfactant: heads spread over their body's surface and repel; freed ones swim to their new host."""
        g = s.rng; M = len(s.sp); at = s.shost >= 0; h = np.maximum(s.shost, 0)
        s.sb += -s.sb * DT / 0.5 + g.normal(size=(M, 3)) * 0.34 * np.sqrt(2 * DT / 0.5)
        turn = np.cross(s.spin[h], s.sn) * at[:, None]; rep = np.zeros((M, 3))
        pr = cKDTree(s.sp).query_pairs(7.0, output_type="ndarray"); pr = pr[s.shost[pr[:, 0]] == s.shost[pr[:, 1]]]
        d = s.sp[pr[:, 0]] - s.sp[pr[:, 1]]; l = np.maximum(np.linalg.norm(d, axis=1), 0.3); f = d / l[:, None] * (np.maximum(1 / l - 1 / 7, 0) * 60)[:, None]
        np.add.at(rep, pr[:, 0], f); np.add.at(rep, pr[:, 1], -f)
        for e in s.e:                                                             # and none sits right in front of a growing end
            if e["gone"] or e["chain"]["host"] < 0: continue
            o = (s.sp - e["p"]) * [1, 0, 1]; l = np.linalg.norm(o, axis=1); m = np.where((s.shost == e["chain"]["host"]) & (s.sp[:, 1] < e["p"][1]) & (l < 4))[0]
            rep[m] += o[m] / np.maximum(l[m], 0.3)[:, None] * ((4 - l[m]) * 25)[:, None]
        rn = np.maximum(s.R[h], 2)[:, None]; near = np.linalg.norm(s.sp - c[h], axis=1) < s.R[h] + 5
        rep_ = rep * at[:, None]; s.sn = norm(s.sn + (turn + (rep_ / rn + 0.25 * np.roll(s.sb, 1, 1) / np.sqrt(rn)) * at[:, None]) * DT)
        goal = c[h] + s.sn * (s.R[h] + 0.6)[:, None]; d = goal - s.sp; l = np.linalg.norm(d, axis=1)
        go = at & ~near                                                           # on its way: aim for the near face of the host
        s.sn[go] = norm(s.sn[go] + norm(s.sp[go] - c[h[go]]) * 4 * DT)
        v = d * (np.minimum(40 / np.maximum(l, 1e-6), 9.0))[:, None]; v[at] += ((c - c0)[h] / DT)[at]
        fr = ~at; v[fr] = s.roam_v(s.sp[fr], np.where(fr)[0]) + rep[fr] * 2; k = go | fr
        if k.any(): v[k] = s.avoid(s.sp[k], v[k], s.shost[k], c, 8.0)
        v[k] *= np.minimum(1, 45 / np.maximum(np.linalg.norm(v[k], axis=1, keepdims=True), 1e-6))
        s.sv += (v - s.sv) * (1 - np.exp(-np.where(k, 6, 22) * DT))[:, None]; s.sp += s.sv * DT
        out = np.where(at[:, None], norm(s.sp - c[h]), norm(s.sa + 0.5 * np.roll(s.sb, 2, 1) * DT))
        mix = np.where(at & (np.linalg.norm(s.sp - c[h], axis=1) < s.R[h] + 9), 4.5, 1.2)
        s.sa = norm(s.sa + (out - s.sa) * (mix * DT)[:, None])

    # events, once per film frame
    def add(s, ch):
        """The growing end of a chain takes the nearest free monomer in its particle."""
        b, end = ch["host"], ch["units"][-1]
        m = np.where((s.host == b) & (s.blue == 0) & ~s.sulf & (s.t - s.dwell > 0.25))[0]
        if not len(m) or ch["kill"] is not None: return
        l = np.linalg.norm(s.x[m] - s.x[end], axis=1); k = m[np.argmin(l)]
        gap = min(3.0, 1 / (s.kadd * np.clip(s.fraction(b) / s.knee, 0.03, 1))) * s.rng.uniform(0.75, 1.25)
        dur = max(min(gap, 0.35), (l.min() - BOND) / 42); gap = max(gap, dur)     # one from further off takes longer to arrive
        s.bonds.append([end, k, float(np.linalg.norm(s.x[k] - s.x[end])), s.t, dur]); ch["bond"] = s.bonds[-1]
        s.blue[k] = 1e-3; ch["units"].append(k); ch["next"] = s.t + gap
    def stop(s, ch):
        """Two growing ends in one particle combine: one dead chain, no electrons."""
        o = ch["kill"]; i, j = ch["units"][-1], o["units"][-1]; l = float(np.linalg.norm(s.x[i] - s.x[j]))
        if l > 6.0 or s.t - max(ch.get("in", -99), o.get("in", -99)) < 0.6: return      # both are seen in the particle first
        s.bonds.append([i, j, l, s.t, 0.4]); ch["live"] = o["live"] = False; s.log.append((s.t, "terminated", ch["host"]))
        for q in (ch, o): q["e"]["gone"] = (s.t, i, j)
    def frame(s, record):
        for _ in range(NS): s.step()
        s.blue = np.where((s.blue > 0) & (s.blue < 1), np.minimum(1, s.blue + 1 / 9), s.blue)
        for ch in list(s.chains):
            if ch["live"] and ch["kill"] is not None: s.stop(ch)
            elif ch["live"] and ch["host"] >= 0 and s.t >= ch["next"]: s.add(ch)
        for e in s.e:
            u = e["chain"]["units"]
            if e["gone"]:
                t0, i, j = e["gone"]; f = (s.t - t0) / 0.5; goal = (s.x[i] + s.x[j]) / 2 + [0, -1.9, 0]; e["w"] = 1 - smooth((f - 0.35) / 0.65)
                d = goal - e["p"]; e["p"] = e["p"] + d * min(0.35, 2.2 / max(np.linalg.norm(d), 1e-6))
            else:
                b = e["chain"]["bond"]; f = smooth((s.t - b[3]) / b[4]); at = s.x[b[0]] * (1 - f) + s.x[b[1]] * f      # it moves along the bond that is closing
                goal = at + norm(0.5 * norm(s.x[u[-1]] - s.x[u[-2]]) + [0, -1, 0]) * 1.9; e["p"] = e["p"] + at - e.get("at", at); e["at"] = at
                d = goal - e["p"]; e["p"] = e["p"] + d * min(0.4, 1.0 / max(np.linalg.norm(d), 1e-6))
        if record: s.snap()

    def tails(s, L=4.6, K=5):
        u = np.linspace(0, 1, K)[None, :, None]; side = s.sb - (s.sb * s.sa).sum(1, keepdims=True) * s.sa
        return s.sp[:, None] - s.sa[:, None] * L * u + side[:, None] * 1.5 * u ** 2
    def snap(s):
        B = np.array([b[:2] for b in s.bonds], int).reshape(-1, 2); t0 = np.array([b[3] for b in s.bonds])
        col = rgb(GREEN) + (rgb(BLUE) - rgb(GREEN)) * smooth(s.blue)[:, None]; col[s.sulf] = rgb(CORAL)
        s.rec.append(dict(c=s.centres(s.t), R=s.R.copy(), x=s.x.copy(), r=np.where(s.sulf, 1.5, 1.75 - 0.5 * smooth(s.blue)) * smooth(s.shown), col=col, bp=s.x[B], br=0.75 * smooth((s.t - t0) / 0.25),
                          sp=s.sp.copy(), tail=s.tails(), ep=np.array([e["p"] for e in s.e]).reshape(-1, 3), ew=np.array([e["w"] * smooth(s.shown[e["chain"]["units"][-1]]) for e in s.e]),
                          end=np.array([e.get("at", s.x[e["chain"]["units"][-1]]) for e in s.e]).reshape(-1, 3), live=np.array([e["gone"] is None for e in s.e]),
                          ehost=np.array([e["chain"]["host"] for e in s.e], int), host=s.host.copy(), blue=s.blue.copy(), shost=s.shost.copy(), bonds=B, age=s.t - t0))

    def write(s, clip, half, note, blobs):
        """Stack the recorded frames (later ones hold more units, bonds and electrons: missing ones are hidden where they first appear)."""
        R = s.rec; T = len(R)
        def grow(k, fill0=False):
            n = len(R[-1][k]); out = np.zeros((T, n) + R[-1][k].shape[1:])
            for t in range(T - 1, -1, -1):
                m = len(R[t][k]); out[t, :m] = R[t][k]
                if m < n and not fill0: out[t, m:] = out[t + 1, m:]
            return out
        A = {"units.pos": grow("x"), "units.r": grow("r", True), "units.col": grow("col"), "bonds.pos": grow("bp"), "bonds.r": grow("br", True),
             "heads.pos": grow("sp"), "heads.r": np.full(len(s.sp), 1.15), "tails.pos": grow("tail"), "tails.r": np.full(len(s.sp), 0.42)}
        G = [{"id": "units", "kind": "beads", "color": GREEN}, {"id": "bonds", "kind": "tubes", "color": BLUE},
             {"id": "heads", "kind": "beads", "color": YELLOW}, {"id": "tails", "kind": "tubes", "color": IVORY}]
        if not s.bonds: G = [g for g in G if g["id"] != "bonds"]; del A["bonds.pos"], A["bonds.r"]
        if s.e:
            A["electrons.pos"] = grow("ep"); A["electrons.w"] = grow("ew", True); G.append({"id": "electrons", "kind": "electrons", "r": 1.45})
        c, r = np.array([q["c"] for q in R]), np.array([q["R"] for q in R])
        if "droplet" in blobs:
            # The droplet is drawn as liquid: its surface, and a few of the monomers just under it showing through. The others are simulated but not
            # drawn until they break the surface. So the beads in view do not add up to its monomer: its radius comes from the real
            # count (World.size; in the overview, where it loses next to nothing, it is fixed).
            b = s.kind.index("droplet"); up = np.linalg.norm(A["units.pos"] - c[:, b, None], axis=-1) - r[:, b, None]       # height above its surface
            A["units.r"] *= np.where(np.random.default_rng(3).uniform(size=up.shape[1]) < INSIDE, smooth((up + 10) / 4), smooth((up + 1.5) / 6))
            k = (A["units.r"] > 0).any(0); A.update({q: A[q][:, k] for q in ("units.pos", "units.r", "units.col")})
            pop = abs(np.diff(A["units.r"], axis=0)).max(); assert pop < 1, "a monomer pops in: %.2f A in a frame" % pop
        for name, (kinds, color, alpha) in blobs.items():
            k = [b for b, q in enumerate(s.kind) if q in kinds]
            A[name + ".pos"], A[name + ".r"] = c[:, k], np.where(r[:, k] > 1.5, r[:, k], r[:, k] * smooth(r[:, k] / 1.5))
            G.append({"id": name, "kind": "blobs", "color": color, "alpha": alpha})
        assert T == length(clip)[0], (T, length(clip)[0])
        save(clip, half, G, A, note); return A

    # what the clips share
    def feed(s, particles, source):
        """Monomer leaves the droplet for every particle that holds less than its saturation fraction."""
        if not (s.host == source).any():
            f = np.array([s.fraction(b) for b in particles]); hi = particles[int(np.argmax(f))]; c = s.centres(s.t)
            for lo in np.array(particles)[f < f.max() - 0.04]:
                if ((s.host == WATER) & (s.to == lo) & ~s.sulf & (s.blue == 0)).sum() > 3: continue
                own = np.where((s.host == hi) & (s.blue == 0) & ~s.sulf)[0]
                if len(own): k = own[np.argmax((s.x[own] - c[hi]) @ norm(c[lo] - c[hi]))]; s.host[k] = WATER; s.to[k] = lo
            return
        for b in particles:
            m = ~s.sulf & (s.shown > 0) & ((s.host == b) | ((s.host == WATER) & (s.to == b)))
            pol = (s.radius(m & (s.blue > 0)) ** 3).sum(); mon = (s.radius(m & (s.blue == 0)) ** 3).sum()
            if mon >= pol * SAT / (1 - SAT): continue
            own = np.where(s.host == source)[0]
            if not len(own): return
            c = s.centres(s.t); d = s.x[own] - c[source]; k = own[np.argmax(d @ norm(c[b] - c[source]) + s.rng.normal(0, 5, len(own)))]
            s.host[k] = WATER; s.to[k] = b
    def shed(s, source, particles, density):
        """Surfactant that no longer fits on a shrinking surface moves to the particle with the thinnest coat."""
        own = np.where(s.shost == source)[0]
        if len(own) > density * s.R[source] ** 2: s.move_soap(own[s.rng.integers(len(own))], particles)
    def move_soap(s, k, particles):
        n = np.array([(s.shost == b).sum() / s.size(b) ** 2 for b in particles]); far = np.linalg.norm(s.centres(s.t)[particles] - s.sp[k], axis=1)
        b = particles[int(np.argmin(n / n.mean() + far / 150))]; s.shost[k] = b; s.sn[k] = norm(s.sp[k] - s.centres(s.t)[b])

# ---- Intervals II and III: one run, so the particles of the second clip are those of the first ------------------
PARTICLES = [(-8, 0, 3), (-42, 8, 23), (-67, -4, -5), (-34, 6, -22), (21, -2, -20), (22, 20, 27), (58, 2, -17)]    # the first is the focus
MICELLES = [(-18, 12, 31), (40, 8, 0), (-38, -8, 1)]          # the last ones, already coming apart as the clip begins
SIDE = {0: (-1, 0.3), 1: (-1, .9), 2: (-1, -.2), 3: (.9, -1), 4: (.35, -1.2), 5: (-.1, 1.2), 6: (1, -.7)}     # where each one's radicals come from (x, z)
# (time in the clip, particle): a radical enters. In a particle that is growing a chain it ends it, in another it starts one.
ENTRIES2 = [(2.2, 6), (3.6, 4), (3.9, 3), (5.0, 5), (5.0, 1), (6.2, 0), (10.9, 0), (13.5, 0), (14.7, 4), (15.9, 2)]     # quiet but for the focus while the narration tells its story
GROWING2 = [1, 3, 6]                    # particles that hold a growing radical at the start
ENTRIES3 = [(-12.5, 5), (-11.0, 1), (-10.0, 0), (-8.0, 6), (-7.0, 3), (3.0, 1), (4.2, 4), (7.0, 6), (8.2, 0), (12.5, 2), (13.8, 5)]

def call_radicals(s, entries, done, c, shift=0.0):
    """Start each oligomer radical outside the frame, early enough to be at its particle on time."""
    for n, (te, b) in enumerate(entries):
        if n in done: continue
        dx, dz = SIDE[b]; d = norm(np.array([dx, 0.0, dz])); p = d * np.array([HALF[0] * 1.3, 0, HALF[1] * 1.45]) / max(abs(d[0]), abs(d[2])); p[1] = c[b][1] - 3
        if s.t - shift < te - np.linalg.norm(p - c[b]) / 41 - 0.2: continue
        done.add(n); ch = s.oligomer(WATER, p, norm(c[b] - p)); s.to[ch["units"]] = b; s.shown[ch["units"]] = 0.01

def intervals():
    s = World(11); s.log = []; n = len(PARTICLES); P = list(range(n)); g = s.rng; s.focus = 0
    T2, slot2 = length("em-interval2"); T3, slot3 = length("em-interval3"); pre = 60
    s.t = -pre / FPS
    for p in PARTICLES: s.body("particle", p, 7.6)
    drop = s.body("droplet", (64, 12, 21), 22.8, 1.5); mic = [s.body("micelle", p, 4.4, 3.5) for p in MICELLES]
    s.t -= 1.5; c = s.centres(s.t)
    for b in P:
        d = norm(g.normal(size=3)); ch = s.oligomer(b, c[b] + d * 6, -d); s.chains.pop() if b not in GROWING2 else None
        if b not in GROWING2: s.e.pop()
        for k in range(20 if b == 2 else 7):                                                        # a young particle already holds a short chain (the one that waits longest, a longer one)
            u = s.units(1, b, s.ball(1, c[b], 5.0), blue=1.0); s.bonds.append([ch["units"][-1], u[0], BOND, -9, 1]); ch["units"].append(u[0]); ch["bond"] = s.bonds[-1]
        s.units(8, b, s.ball(8, c[b], 5.0)); s.soap(26, b)
    s.units(620, drop, s.ball(620, c[drop], 20.3)); s.soap(103, drop)
    for b in mic: s.units(4, b, s.ball(4, c[b], 2.5)); s.soap(20, b)
    s.soap(6, WATER, np.array([g.uniform(-70, 70, 6), g.uniform(0, 25, 6), g.uniform(-30, 40, 6)]).T)
    dens = 103 / 22.8 ** 2; kadd, s.kadd = s.kadd, 1e-3
    for _ in range(45): s.frame(False)                                            # let the packing settle
    s.kadd = kadd; s.log.clear(); done, brk = set(), {b: -0.7 + 0.35 * k for k, b in enumerate(mic)}
    for ch in s.chains: ch["next"] = s.t + 0.3 * g.uniform()
    def tick(record):
        c = s.centres(s.t); s.feed(P, drop); s.shed(drop, P, dens)
        for b in mic:                                                             # the last micelles come apart, one molecule at a time
            if s.t < brk[b]: continue
            own = np.where(s.shost == b)[0]
            if len(own) and g.uniform() < 0.7: s.move_soap(own[g.integers(len(own))], P)
            if len(own) < 11:
                for k in np.where(s.host == b)[0]: s.host[k] = WATER; s.to[k] = min(P, key=lambda q: s.fraction(q) + np.linalg.norm(c[q] - c[b]) / 400)
        s.shown = np.where((s.shown > 0) & (s.shown < 1), np.minimum(1, s.shown + 0.1), s.shown)
        s.frame(record)
    while s.t < -0.5 / FPS: call_radicals(s, ENTRIES2, done, s.centres(s.t)); tick(False)
    while len(s.rec) < T2: call_radicals(s, ENTRIES2, done, s.centres(s.t)); tick(True)
    two = s.rec, list(s.log); s.rec = []
    blobs = {"particles": (("particle",), "#57b4d8", 0.22), "droplet": (("droplet",), GREEN, LIQUID), "micelles": (("micelle",), GREEN, 0.2)}
    keep = s.bonds, s.e
    s.rec = two[0]; A2 = s.write("em-interval2", HALF, "Schematic. Spheres: styrene parcels (green) and polymer units (blue), conserved. Langevin dynamics; entry times chosen.", blobs)
    # Interval III starts 15 s later; the droplet is used up off screen.
    s.rec = []; done = set(); s.knee, s.kadd = 0.25, 11.0; s.most = 4; t3 = s.t + 15.0; s.log = []; lo = s.t
    while s.t < t3 - 0.5 / FPS: call_radicals(s, ENTRIES3, done, s.centres(s.t), t3); tick(False)
    while len(s.rec) < T3: call_radicals(s, ENTRIES3, done, s.centres(s.t), t3); tick(True)
    blobs.pop("droplet"); blobs.pop("micelles")
    A3 = s.write("em-interval3", HALF, "Schematic, continues em-interval2 after the droplet is used up. Same particles.", blobs)
    return s, two, A2, (s.rec, [(t - t3, *q) for t, *q in s.log]), A3

# ---- the overview ----------------------------------------------------------------------------------------------
SEEN = [60.0, 33.75]
MICS = [(14, -5, 4), (38, 2, 15), (50, 10, -8), (30, 6, -14), (4, 12, 23), (-8, 4, -13), (57, 14, 25), (22, 22, 27), (8, 24, -24), (-12, 20, 8), (66, 26, 6), (40, 30, -27)]

def overview():
    s = World(5); s.log = []; g = s.rng; T, slot = length("em-overview"); s.roam = [44, 16, 24]; s.focus = None
    far = []                                                                      # the intro's camera starts much further back: more micelles out there
    while len(far) < 24:
        p = np.array([g.uniform(-130, 145), g.uniform(-5, 45), g.uniform(-78, 80)])
        if (abs(p[0]) > 72 or abs(p[2]) > 46) and np.linalg.norm((p - [-72, 16, 3])[[0, 2]]) > 62 and all(np.linalg.norm((p - q)[[0, 2]]) > 23 for q in far + [np.array(m) for m in MICS]): far.append(p)
    mic = [s.body("micelle", p, 4.6, 3.0) for p in MICS + far]; big = s.body("droplet", (-72, 16, 3), 44.0, 1.2); s.fixed[big] = 44.0; s.spin[big] = 0      # (turning would bring its empty far side into view)
    s.t = -4.0; c = s.centres(s.t); s.box = (big, np.array([-199.0, -99, -99]), np.array([99.0, 24, 99]))      # its far side, never seen, is left out
    p = s.ball(9000, c[big], 41.5); p = p[p[:, 1] < 24]; n = int(len(p) * 0.74 * (44 / R_MON) ** 3 / 9000)     # packed closer than elsewhere, to fill its curved edge
    s.units(n, big, p[:n]); s.soap(340, big)
    for k, b in enumerate(mic): m = 4 + k % 3; s.units(m, b, s.ball(m, c[b], 2.5)); s.soap(21, b)
    w = np.array([g.uniform(-15, 50, 20), g.uniform(-5, 25, 20), g.uniform(-22, 28, 20)]).T
    s.units(7, WATER, w[:7]); s.soap(13, WATER, w[7:])
    def go(k, to): s.host[k] = WATER if to >= 0 or s.host[k] >= 0 else s.host[k]; s.to[k] = to
    while len(s.rec) < T:
        f = round(s.t * FPS); c = s.centres(s.t)
        if f % 24 == 0:                                                           # styrene and surfactant keep trading places through the water
            b = mic[g.integers(len(mic))]; near = min(mic, key=lambda q: np.linalg.norm(c[q] - c[big]) + g.uniform(0, 45))
            own = np.where(s.host == big)[0]; go(own[np.argmax((s.x[own] - c[big]) @ norm(c[near] - c[big]) + g.normal(0, 2, len(own)))], near)
            full = [q for q in mic if (s.host == q).sum() > 4]
            if full: q = full[g.integers(len(full))]; go(np.where(s.host == q)[0][0], -1)
            free = np.where((s.host == WATER) & (s.to < 0))[0]
            if len(free) > 7: go(free[g.integers(len(free))], big if g.uniform() < 0.6 else b)
        if f % 30 == 12:
            q = mic[g.integers(len(mic))]; own = np.where(s.shost == q)[0]; free = np.where(s.shost == WATER)[0]
            j = free[g.integers(len(free))]; b = min(mic, key=lambda m: (s.shost == m).sum() + np.linalg.norm(c[m] - s.sp[j]) / 20); s.shost[j] = b; s.sn[j] = norm(s.sp[j] - c[b])
            if len(own) > 19: s.shost[own[g.integers(len(own))]] = WATER
        s.frame(s.t > -0.5 / FPS)
    A = s.write("em-overview", SEEN, "Schematic, not to scale. The far side of the droplet is not filled.", {"droplet": (("droplet",), GREEN, LIQUID), "micelles": (("micelle",), GREEN, 0.2)})
    return s, A

# ---- Interval I, close to molecular scale ---------------------------------------------------------------------
# One SDS micelle of 60 surfactants (measured: 56 to 68 at 20-25 C, see below) holding styrene. Tails are united-atom chains
# (one site per CH2) with true bond lengths and angles; styrene and the radical carry every atom, MMFF94 geometry. The
# core's volume is that of its contents: 350 A^3 per dodecyl tail (Tanford), 191 per styrene (0.906 g/mL), 165 per
# polymerized unit (1.05 g/mL). Motion: position-based Langevin dynamics with soft repulsion. Not a force-field
# simulation: the radical's route and the order of events are choreographed, and near the growing end the
# surfactants part a little so that it can be seen. Time is not to scale.
# Aggregation number: 60 at 25 C (light scattering), 65 (SANS), 68 (surface tension), as collected in 10.1002/mrc.5165;
# 62 was used in the MD of 10.1103/PhysRevE.70.061901, which quotes 60-70.
NSDS, NSTY, NEW, GROW = 60, 30, 12, 5   # surfactants; styrenes inside at the start; arriving later; added to the chain
VIEW = [55.0, 30.9]
MID = np.array([5.0, 0.0, 2.6])         # the micelle's centre
V_TAIL, V_STY, V_PS = 350.0, 191.0, 165.0
SHELL = 3.2                             # sulfur sits this far outside the hydrocarbon core

def styrene():
    """MMFF94 styrene: elements, positions (C beta, C alpha, ring C x 6, then H), bonds with order."""
    from rdkit import Chem
    from rdkit.Chem import AllChem
    m = Chem.AddHs(Chem.MolFromSmiles("C=Cc1ccccc1")); assert AllChem.EmbedMolecule(m, randomSeed=3) == 0; AllChem.MMFFOptimizeMolecule(m, maxIters=5000)
    X = m.GetConformer().GetPositions(); B = [(b.GetBeginAtomIdx(), b.GetEndAtomIdx(), b.GetBondTypeAsDouble()) for b in m.GetBonds()]
    return [x.GetSymbol() for x in m.GetAtoms()], X - X.mean(0), B

def polymer():
    """Pair distances of the chain form, from MMFF94 of H-[sulfate]-(styrene)3-H: within a unit, between units, and to the sulfate."""
    from rdkit import Chem
    from rdkit.Chem import AllChem
    m = Chem.AddHs(Chem.MolFromSmiles("[O-]S(=O)(=O)OCC(c1ccccc1)CC(c1ccccc1)CC(c1ccccc1)"))
    assert AllChem.EmbedMolecule(m, randomSeed=3) == 0; AllChem.MMFFOptimizeMolecule(m, maxIters=5000)
    top = Chem.GetDistanceMatrix(m); X = m.GetConformer().GetPositions(); hs = lambda i: [n.GetIdx() for n in m.GetAtomWithIdx(i).GetNeighbors() if n.GetSymbol() == "H"]
    heavy = [[5 + 8 * k + j for j in range(8)] for k in range(3)]                  # SMILES order: C beta, C alpha, ring
    return X, top, heavy, hs

def sphere(n, seed):
    k = np.arange(n) + 0.5; z = 1 - 2 * k / n; a = np.pi * (1 + 5 ** 0.5) * k + seed
    return np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1)

def entry():
    import scipy.sparse as sp
    g = np.random.default_rng(21); T, slot = length("em-entry"); L = 14
    el, XS, BS_ = styrene(); NA = len(el); hy = np.array([e == "H" for e in el])
    hb = {i: [j for a, b, _ in BS_ for j in ((b,) if a == i else (a,) if b == i else ()) if el[j] == "H"] for i in range(8)}
    order = list(range(8)) + [h for i in range(8) for h in hb[i]]                  # H in the order of their carbons: 2 on C beta, 1 on C alpha, 5 on the ring
    re = {o: n for n, o in enumerate(order)}; XS = XS[order]; el = [el[o] for o in order]; BS_ = [(re[a], re[b], o) for a, b, o in BS_]; hy = hy[order]
    DS = np.linalg.norm(XS[:, None] - XS[None], axis=-1)
    PX_, ptop, pheavy, phs = polymer(); pu = [h + phs(h[0])[:2] + phs(h[1])[:1] + [x for c in h[2:] for x in phs(c)] for h in pheavy]; assert all(len(u) == NA for u in pu)
    Dp = lambda a, b: float(np.linalg.norm(PX_[a] - PX_[b]))
    ring = [1, 2, 3, 4, 5, 6, 7] + list(range(11, 16))
    intra = {(i, j): Dp(pu[1][i], pu[1][j]) for i in range(NA) for j in range(i) if ptop[pu[1][i], pu[1][j]] <= 2 or (i in ring and j in ring)}
    inter = {(i, j): Dp(pu[1][i], pu[2][j]) for i in range(NA) for j in range(NA) if ptop[pu[1][i], pu[2][j]] <= 2}
    XR = XS.copy(); u = norm(XS[0] - XS[1]); XR[[0, 8, 9]] += u * (1.49 - DS[0, 1]); DR = np.linalg.norm(XR[:, None] - XR[None], axis=-1)
    flat = [i for i in range(NA) if i not in (8, 9)]                               # the end unit is planar at its radical carbon, conjugated with the ring
    radical = {(i, j): DR[i, j] for i in flat for j in flat if j < i}; radical.update({k: v for k, v in intra.items() if set(k) & {8, 9}})

    # sites: surfactants (S, ester O, 12 C), styrenes, the sulfate of the radical (S, ester O, 3 O)
    nf = 3; nS = NSDS + nf; nM = NSTY + NEW + 2; o1 = nS * L; o2 = o1 + nM * NA; N = o2 + 5; mon = lambda m: o1 + m * NA + np.arange(NA)
    C = {}                                  # constraints: (i, j) -> [from length, to length, from weight, to weight, start, duration]
    for s_ in range(nS):
        b = s_ * L; bl = [1.58, 1.43] + [1.53] * 11
        for k in range(L - 1): C[b + k, b + k + 1] = [bl[k]] * 2 + [1, 1, -99, 1]
        for k in range(L - 2): d = np.sqrt(bl[k] ** 2 + bl[k + 1] ** 2 - 2 * bl[k] * bl[k + 1] * np.cos(np.radians(112 if k else 116))); C[b + k, b + k + 2] = [d] * 2 + [0.7, 0.7, -99, 1]
    def bind(i, j, d, w, t, dur, x=None):
        i, j = (i, j) if i < j else (j, i); now = C.get((i, j)); d0 = float(np.linalg.norm(x[i] - x[j])) if x is not None else d
        C[i, j] = [d0, d, now[3] if now else (0.0 if x is not None else w), w, t, dur]
    M0 = nM - 2                             # the two units the radical brings are monomers M0 and M0 + 1
    so = o2 + np.arange(5); pso = [1, 4, 0, 2, 3]                                  # S, ester O, 3 O of the sulfate in polymer()'s numbering
    for a in range(5):
        for b in range(a): bind(so[a], so[b], Dp(pso[a], pso[b]), 1, -99, 1)
        for j in range(NA):
            if ptop[pso[a], pu[0][j]] <= 2: bind(so[a], mon(M0)[j], Dp(pso[a], pu[0][j]), 1, -99, 1)
    for (i, j), d in intra.items(): bind(mon(M0)[i], mon(M0)[j], d, 1, -99, 1)
    for (i, j), d in inter.items(): bind(mon(M0)[i], mon(M0 + 1)[j], d, 1, -99, 1)
    for (i, j), d in radical.items(): bind(mon(M0 + 1)[i], mon(M0 + 1)[j], d, 1, -99, 1)

    # who repels whom: not within a molecule up to three bonds apart
    mol = np.concatenate([np.repeat(np.arange(nS), L), np.repeat(nS + np.arange(nM), NA), np.full(5, nS + M0)]); mol[mon(M0 + 1)] = nS + M0
    size = np.concatenate([np.tile([2.3, 1.7] + [1.95] * 12, nS), np.tile(np.where(hy, 1.15, 1.75), nM), [2.0, 1.5, 1.5, 1.5, 1.5]])
    isS = np.zeros(N, bool); isS[:o1:L] = True; tail = np.zeros(o1, bool).reshape(nS, L); tail[:, 2:] = True; tail = np.where(tail.ravel())[0]
    chain = [M0, M0 + 1]                    # units of the growing chain, in order

    Rc = (3 * (NSDS * V_TAIL + NSTY * V_STY) / 4 / np.pi) ** (1 / 3)
    # start: heads evenly over the sphere, tails pointing in; free surfactants and incoming styrenes outside the view
    x = np.zeros((N, 3)); d = sphere(NSDS, 0.7)
    for k in range(NSDS):
        z = norm(np.cross(d[k], g.normal(size=3)))
        for j in range(L): x[k * L + j] = MID + d[k] * (Rc + SHELL - 1.0 * j) + z * (0.45 * (-1) ** j)
    for k, (p, q) in enumerate([((-34, 24, -17), (1, .2, .5)), ((50, 30, 24), (-.3, .4, 1)), ((60, 44, -27), (-.8, .3, .4))]):
        for j in range(L): x[(NSDS + k) * L + j] = np.array(p) + norm(np.array(q)) * 1.27 * j + np.array([0, 0.4, 0]) * (-1) ** j
    from scipy.spatial.transform import Rotation
    inside = np.zeros(nM, bool); inside[:NSTY] = True; shown = np.zeros(nM); shown[:NSTY] = 1; arrive = 99 * np.ones(nM)
    for m in range(nM): x[mon(m)] = Rotation.random(random_state=int(g.integers(1e9))).apply(XS) + MID + norm(g.normal(size=3)) * (Rc - 4) * g.uniform() ** (1 / 3)
    for q, m in enumerate(range(NSTY, NSTY + NEW)):                                # they come one by one from the right, top and bottom
        an = np.radians([8, 55, -35, 30, -60, 75, -12, 48, -48, 20, 100, -25][q]); x[mon(m)] = XS + np.array([np.cos(an) * 62 + 5, g.uniform(-4, 16), np.sin(an) * 40]); arrive[m] = 1.5 + 0.62 * q
    # the radical, built straight, off to the left
    X0 = np.vstack([PX_[pu[0]], PX_[pu[1]], PX_[pso]]); ax = norm(PX_[pu[1][1]] - PX_[1]); R_, _ = Rotation.align_vectors([[1, 0, 0]], [ax]); X0 = R_.apply(X0 - X0.mean(0))
    x[np.concatenate([mon(M0), mon(M0 + 1), so])] = X0 + [-47, -9, 12]; shown[[M0, M0 + 1]] = 1
    v = np.zeros_like(x); rest = [m for m in range(nM) if m not in chain]
    # the radical's way: it wanders, touches the micelle, slides off, touches again and stays. (time, centre relative to MID)
    way = [(-9, (-52, -9, 9)), (0, (-50, -9, 9)), (0.9, (-42, -11, 15)), (1.7, (-35, -12, 6)), (2.4, (-27.5, -13, 10)), (3.1, (-30, -15, 17)), (3.9, (-21, -17, 12)), (4.6, (-15, -15, 8))]
    from scipy.interpolate import CubicSpline
    path = CubicSpline([w[0] for w in way], [w[1] for w in way], bc_type="clamped")
    T_IN, ADD = 4.3, [5.5 + 1.2 * k for k in range(GROW)]                          # the tail slips in; each addition begins (approach 0.55 s, bond 0.6 s)
    chosen, done, e, rec, ns = None, 0, None, [], 5; dt = 1 / FPS / ns; t = -4.0; nrm = np.array([0, -1.0, 0]); lastC = None
    while len(rec) < T:
        warm = np.clip((t + 4) / 2.5, 0.05, 1); fade = smooth((t - T_IN) / 0.9)
        own = int(inside[rest].sum()); vol = NSDS * V_TAIL + own * V_STY + fade * 2 * V_PS + (len(chain) - 2) * V_PS
        Rc += ((3 * vol / 4 / np.pi) ** (1 / 3) - Rc) * dt / 0.6
        F = np.zeros((N, 3)); rel = x - MID; r = np.linalg.norm(rel, axis=1); n = rel / np.maximum(r, 1e-6)[:, None]
        act = np.ones(N, bool)
        for m in range(nM): act[mon(m)] = shown[m] > 0
        pr = cKDTree(x).query_pairs(3.9, output_type="ndarray"); i, j = pr.T; same = mol[i] == mol[j]
        near_ = same & np.where(i < o1, np.abs(i - j) <= 3, True)
        # units of the chain repel each other too, but not a unit and the backbone of the next one
        pos_ = np.full(nM, -9); pos_[chain] = range(len(chain)); unit = lambda a: np.where(a >= o2, -1, pos_[np.clip((a - o1) // NA, 0, nM - 1)]); apart = np.abs(unit(i) - unit(j))
        back = lambda a: np.isin((a - o1) % NA, [0, 1, 2, 8, 9, 10])
        near_ &= ~((mol[i] == nS + M0) & ((apart > 1) | ((apart == 1) & ~back(i) & ~back(j))))
        k = ~near_ & act[i] & act[j]; i, j = i[k], j[k]; dv = x[i] - x[j]; l = np.linalg.norm(dv, axis=1); o = np.maximum(size[i] + size[j] - 0.15 - l, 0)
        f = dv / np.maximum(l, 0.3)[:, None] * (warm * 420 * np.minimum(o, 1.2))[:, None]
        np.add.at(F, i, f); np.add.at(F, j, -f)
        # the hydrocarbon stays in the core, the sulfates on its surface
        tl = tail[tail < NSDS * L]; F[tl] -= n[tl] * (np.clip(r[tl] - Rc + 0.6, 0, 4) * 260)[:, None]
        hd = np.arange(NSDS) * L; F[hd] -= n[hd] * ((r[hd] - Rc - SHELL) * 220)[:, None]
        dv = x[hd][:, None] - x[hd][None]; l = np.linalg.norm(dv, axis=-1) + np.eye(NSDS) * 99; F[hd] += (dv / l[..., None] * (np.clip(1 / l - 1 / 14, 0, 0.3) * 2200)[..., None]).sum(1)      # like charges
        com = np.array([x[mon(m)].mean(0) for m in range(nM)]); rm = np.linalg.norm(com - MID, axis=1)
        for m in rest:
            if inside[m]: F[mon(m)] -= (com[m] - MID) / max(rm[m], 1e-6) * np.clip(rm[m] - Rc + 4.0, 0, 5) * 90
            elif t > arrive[m]:
                shown[m] = min(1, shown[m] + dt / 0.4); to = norm(MID - com[m]); wig = t * 2 + m * 1.9
                F[mon(m)] += 8 * (to * 12.5 + 8 * np.array([np.sin(wig), np.cos(1.4 * wig), np.sin(1.2 * wig + 2)]))
                if rm[m] < Rc - 2.5: inside[m] = True
        # the radical
        ids = np.concatenate([mon(M0), mon(M0 + 1), so]); end = mon(chain[-1])
        if t < T_IN + 0.6: F[ids] += (path(min(t, 4.6)) + MID - x[ids].mean(0)) * 30 * (1 - smooth((t - T_IN) / 0.6))
        if t > T_IN - 1.2:
            a_ = smooth((t - T_IN + 1.2) / 1.2)
            F[so[:1]] -= n[so[:1]] * (r[so[0]] - Rc - SHELL) * 260 * a_
            grown = np.clip((t - ADD[0]) / (ADD[-1] + 1.2 - ADD[0]), 0, 1); goal = MID + np.array([-6 + 11 * grown, -11.5 + 1.0 * grown, 4 - 5 * grown]); pull = goal - x[end[1]]
            F[end[:8]] += pull * min(1, 6 / max(np.linalg.norm(pull), 1e-6)) * 26 * smooth((t - T_IN + 0.5) / 1.0)
            # the others part in front of the growing chain, so that it can be seen
            cx = np.concatenate([mon(m)[:3] for m in chain[-4:]]); spect = np.ones(N, bool); spect[np.concatenate([mon(m) for m in chain] + [so])] = False
            if chosen is not None: spect[mon(chosen)] = False
            dd = x[:, None, [0, 2]] - x[None, cx][:, :, [0, 2]]; l = np.linalg.norm(dd, axis=-1); k = l.argmin(1); lm = l.min(1); front = spect & (x[:, 1] < x[cx][k, 1] + 1.0)
            F[front] += np.insert(dd[np.arange(N), k] / np.maximum(lm, 0.5)[:, None], 1, 0, axis=1)[front] * (np.clip(5.5 - lm, 0, 3) * 75 * a_)[front, None]
            if e is not None:                                                     # and wider round the electron
                o = x - e; o[:, 1] = 0; l = np.linalg.norm(o, axis=1); k = spect & (x[:, 1] < e[1] + 1.5) & (l < 8); F[k] += (o[k] / np.maximum(l[k], 0.5)[:, None]) * (np.minimum(8 - l[k], 4) * 80 * a_)[:, None]
                own = np.concatenate([mon(m) for m in chain]); own = own[~np.isin(own, end[:3])]; o = x[own] - e; y = o[:, 1].copy(); o[:, 1] = 0; l = np.linalg.norm(o, axis=1)
                push = (o / np.maximum(l, 0.5)[:, None] + [0, 0.8, 0]) * (np.clip(4.2 - l, 0, 2.5) * (y < 1) * 130 * a_)[:, None]      # nor do the chain's own rings hide it: they turn
                F[own] += push; F[end[:3]] -= push.sum(0) / 3                     # away behind it, and the chain as a whole stays where it is
        # addition: the nearest styrene turns its CH2 to the radical carbon, the new bond closes, the electron moves on
        c_ = x[end[1]]; q = np.cross(x[end[0]] - c_, x[end[2]] - c_); q = norm(q); nrm = norm(nrm * 0.9 + q * np.sign(q @ nrm or 1) * 0.1)
        if done < GROW and chosen is None and t > ADD[done]:
            cand = [m for m in rest if inside[m]]; want = c_ + [1.5, 0.5, -0.5]; chosen = min(cand, key=lambda m: np.linalg.norm(x[mon(m)[0]] - want) + 0.25 * np.linalg.norm(com[m] - want))
            side = np.sign((com[chosen] - c_) @ nrm) or 1.0
        if chosen is not None:
            b = mon(chosen); a_ = smooth((t - ADD[done]) / 0.4); out = norm(norm(c_ - x[end[0]]) * 0.6 + side * nrm)
            F[b[0]] += (c_ + side * nrm * 3.3 - x[b[0]]) * 420 * a_; F[b[1]] += (c_ + side * nrm * 3.5 + norm(out - (out @ nrm) * nrm) * 1.3 - x[b[1]]) * 300 * a_
            if t > ADD[done] + 0.5:
                dur = 0.6; lastC = (end[1], b[1], t, dur)
                for (i, j) in set(radical) | set(intra): bind(end[i], end[j], intra.get((i, j), radical.get((i, j))), 1.0 if (i, j) in intra else 0.0, t, dur, x)
                for (i, j) in {(i, j) for i in range(NA) for j in range(i)}:
                    d = radical.get((i, j)); bind(b[i], b[j], d or DS[i, j], 1.0 if d else 0.0, t, dur, x); C[min(b[i], b[j]), max(b[i], b[j])][2] = 1.0
                for (i, j), d in inter.items(): bind(end[i], b[j], d, 1, t, dur, x)
                mol[b] = nS + M0; chain.append(chosen); rest.remove(chosen); inside[chosen] = False; chosen = None; done += 1
        F -= np.clip(np.linalg.norm(F, axis=1, keepdims=True) - 2500, 0, None) * norm(F)
        # Langevin step, then bond lengths and angles by projection; free styrenes stay rigid
        gam = 9.0; v = v * np.exp(-gam * dt) + F * dt + g.normal(size=(N, 3)) * 7.0 * np.sqrt(2 * gam * dt); v *= np.minimum(1, 32 / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-6))
        p = x + v * dt * act[:, None]
        K_ = np.array(list(C.keys())); Q = np.array(list(C.values())); s_ = smooth((t - Q[:, 4]) / Q[:, 5]); tgt, w_ = Q[:, 0] + (Q[:, 1] - Q[:, 0]) * s_, Q[:, 2] + (Q[:, 3] - Q[:, 2]) * s_
        i, j = K_.T; E = sp.csr_matrix((np.r_[np.ones(len(i)), -np.ones(len(i))], (np.r_[i, j], np.r_[np.arange(len(i)), np.arange(len(i))])), shape=(N, len(i)))
        cnt = np.maximum(abs(E) @ w_, 1.0)[:, None]
        for _ in range(26):
            dv = p[i] - p[j]; l = np.linalg.norm(dv, axis=1); p -= 1.35 * (E @ (dv * (w_ * (l - tgt) / np.maximum(l, 1e-6) * 0.5)[:, None])) / cnt
        B_ = np.array([mon(m) for m in rest]); P_ = p[B_]; cm = P_.mean(1, keepdims=True); U, S_, Vt = np.linalg.svd(np.einsum("mai,aj->mij", P_ - cm, XS)); sg = np.sign(np.linalg.det(U @ Vt)); U[:, :, 2] *= sg[:, None]
        Rm = U @ Vt; p[B_] = np.einsum("mij,aj->mai", Rm, XS) + cm
        v = (p - x) / dt; x = p; t += dt
        # the electron: above the radical carbon, sliding along the new bond's two carbons to the next
        if round(t * FPS * ns) % ns == 0 and t > -0.5 / FPS:
            if lastC and t < lastC[2] + lastC[3] + 0.1: u_ = smooth((t - lastC[2]) / lastC[3]); at = x[lastC[0]] * (1 - u_) + x[lastC[1]] * u_
            else: at = x[mon(chain[-1])[1]]
            goal = at + norm(nrm * np.sign(-nrm[1] or 1) + [0, -0.9, 0]) * 1.5; e = goal if e is None else e + (goal - e) * 0.4
            R4 = np.zeros((nM, 4)); R4[rest] = Rotation.from_matrix(Rm).as_quat()[:, [3, 0, 1, 2]]
            rec.append(dict(x=x.copy(), e=e.copy(), at=at.copy(), q=R4, cm=np.array([x[mon(m)].mean(0) for m in range(nM)]), chain=list(chain), Rc=Rc, shown=shown.copy(), inside=inside.copy(), t=t, last=lastC))
    return rec, dict(mon=mon, nS=nS, L=L, nM=nM, so=so, el=el, XS=XS, B=BS_, C=C, M0=M0, NA=NA)

def entry_write(rec, I):
    """Every atom of the styrenes and of the chain is a sphere and every bond a stick, since colours and bonds change."""
    T, L, nS, NA, nM = len(rec), I["L"], I["nS"], I["NA"], I["nM"]; mon = lambda m: nS * L + m * NA + np.arange(NA); X = np.array([r["x"] for r in rec])
    chain = rec[-1]["chain"]; el = I["el"]; D = X[:, :nS * L].reshape(T, nS, L, 3); g = np.random.default_rng(4)
    # the three O of each head: tetrahedral round S, turning slowly about the S-O bond
    ax = norm(D[:, :, 0] - D[:, :, 1]); ref = D[:, :, 2] - D[:, :, 1]; e1 = norm(ref - (ref * ax).sum(-1, keepdims=True) * ax)
    for t in range(1, T): e1[t] = norm(e1[t - 1] - (e1[t - 1] * ax[t]).sum(-1, keepdims=True) * ax[t])      # carried along, so that the head never spins round at once
    e2 = np.cross(ax, e1)
    ph = g.uniform(0, 6.28, nS) + np.arange(T)[:, None] / FPS * g.uniform(-0.5, 0.5, nS); O3 = []
    for k in range(3): a_ = (ph + k * 2 * np.pi / 3)[..., None]; O3.append(D[:, :, 0] + 1.45 * (0.31 * ax + 0.95 * (np.cos(a_) * e1 + np.sin(a_) * e2)))
    so = X[:, I["so"]]
    A = {"tails.pos": D[:, :, 1:], "tails.r": np.full(nS, 0.42), "sulfur.pos": np.concatenate([D[:, :, 0], so[:, :1]], 1), "sulfur.r": np.full(nS + 1, 0.95),
         "oxygen.pos": np.concatenate(O3 + [so[:, 1:]], 1), "oxygen.r": np.full(3 * nS + 4, 0.62)}
    G = [{"id": "tails", "kind": "tubes", "color": IVORY}, {"id": "sulfur", "kind": "beads", "color": YELLOW}, {"id": "oxygen", "kind": "beads", "color": RED}]
    u = np.zeros((T, nM)); u[:, chain[:2]] = 1; start = {r["last"][1]: r["last"] for r in rec if r["last"]}; clock = np.array([r["t"] for r in rec])
    for m in chain[2:]: _, _, t0, dur = start[mon(m)[1]]; u[:, m] = smooth((clock - t0) / dur)      # how far it has joined, 0 (monomer) to 1
    seen = smooth(np.array([r["shown"] for r in rec])); white = lambda c, f: c + (1 - c) * f
    ap, ar, ac, bp, br, bc = [], [], [], [], [], []
    def stick(p, q, r, c): bp.append(np.stack([p, q], 1)); br.append(r); bc.append(c)
    for m in range(nM):
        Y = X[:, mon(m)]; mid = Y[:, 2:8].mean(1); um = u[:, m]; hue = rgb(GREEN) + (rgb(BLUE) - rgb(GREEN)) * um[:, None]
        w = (1.5 + 0.5 * um) * seen[:, m]                                         # thicker than true ball and stick, which would be lost at this scale
        for a, e in enumerate(el): ap.append(Y[:, a]); ar.append((0.20 if e == "H" else 0.30) * w); ac.append(white(hue, 0.42 if e == "H" else 0))
        for a, b, o in I["B"]:
            p, q, c = Y[:, a], Y[:, b], white(hue, 0.2)
            if o == 2:                                                            # the C=C: two sticks that close up into one
                s_ = norm(np.cross(np.cross(q - p, Y[:, 2] - p), q - p)) * (0.2 * (1 - um))[:, None]
                for sg in (1, -1): stick(p + sg * s_, q + sg * s_, (0.065 + 0.035 * um) * w, c)
            else: stick(p, q, 0.10 * w, c)
            if o == 1.5: s_ = norm(mid - (p + q) / 2) * 0.36; stick(p + s_ + (q - p) * 0.14, q + s_ - (q - p) * 0.14, 0.05 * w, c)
    for k in range(1, len(chain)): stick(X[:, mon(chain[k - 1])[1]], X[:, mon(chain[k])[0]], 0.2 * u[:, chain[k]], np.tile(white(rgb(BLUE), 0.2), (T, 1)))
    coral = np.tile(rgb(CORAL), (T, 1)); stick(so[:, 1], X[:, mon(chain[0])[0]], np.full(T, 0.22), coral)
    A.update({"atoms.pos": np.stack(ap, 1), "atoms.r": np.stack(ar, 1), "atoms.col": np.stack(ac, 1), "sticks.pos": np.stack(bp, 1), "sticks.r": np.stack(br, 1), "sticks.col": np.stack(bc, 1),
              "electrons.pos": np.array([[r["e"]] for r in rec]), "electrons.w": np.ones((T, 1))})
    G += [{"id": "atoms", "kind": "beads", "color": GREEN}, {"id": "sticks", "kind": "tubes", "color": GREEN}, {"id": "electrons", "kind": "electrons", "r": 1.0}]
    save("em-entry", VIEW, G, A, "One SDS micelle (60 surfactants) near molecular scale. MMFF94 geometry, position-based Langevin dynamics, choreographed; not a force-field simulation.")
    return A

# ---- checks ------------------------------------------------------------------------------------------------------
def steady(clip, A, limit):
    """Every array finite, the right number of frames, and nothing that shows moves more than `limit` A in a frame."""
    T = length(clip)[0]; top = 0
    for k in [k for k in A if k.endswith(".pos")]:
        p = A[k]; r = A.get(k[:-3] + "r", A.get(k[:-3] + "w")); assert len(p) == T and np.isfinite(p).all() and np.isfinite(r).all(), k
        d = np.linalg.norm(np.diff(p, axis=0), axis=-1); d = d.max(-1) if d.ndim == 3 else d
        on = np.minimum(r[1:], r[:-1]) > 0.02 if r.ndim == 2 else np.ones_like(d, bool); top = max(top, (d * on).max())
    assert top < limit, "%s: something jumps %.2f A in one frame" % (clip, top)
    return "%s: T %d, fastest item %.2f A/frame" % (clip, T, top)

def check_world(clip, s, rec, log, most=0):
    """Bodies never touch, chains hold together, electrons stay on their chains, droplets and micelles hold no polymer."""
    part = [b for b, k in enumerate(s.kind) if k == "particle"]; rest_ = [b for b, k in enumerate(s.kind) if k != "particle"]
    gap, far, lo, hi, busy, two, apart = 99.0, 0.0, 99.0, 0.0, 0, 0, 0.0
    for r in rec:
        on = np.where(r["R"] > 1.5)[0]; d = np.linalg.norm(r["c"][on][:, None] - r["c"][on][None], axis=-1) - r["R"][on][:, None] - r["R"][on][None] + np.eye(len(on)) * 99
        gap = min(gap, d.min()); assert all(r["R"][b] > 5 for b in part), "a particle is missing"
        assert not np.isin(r["host"][r["blue"] > 0], rest_).any(), "polymer in a droplet or micelle"
        for b in part:                                                            # monomer and polymer are one mixed body (15 of each: enough for a centre of mass to mean something)
            p, m = (r["host"] == b) & (r["blue"] > 0.5), (r["host"] == b) & (r["blue"] < 0.5)
            if min(p.sum(), m.sum()) >= 15: apart = max(apart, np.linalg.norm(r["x"][p].mean(0) - r["x"][m].mean(0)) / r["R"][b])
        if len(r["bonds"]):
            l = np.linalg.norm(r["x"][r["bonds"][:, 0]] - r["x"][r["bonds"][:, 1]], axis=1)[r["age"] > 0.5]; lo, hi = min(lo, l.min()), max(hi, l.max())
        live = r["live"]; n = np.bincount(r["ehost"][live & (r["ehost"] >= 0)], minlength=len(s.kind)) if len(live) else np.zeros(1, int)
        if live.any(): far = max(far, np.linalg.norm(r["ep"][live] - r["end"][live], axis=1).max())
        busy = max(busy, int((n > 0).sum())); two += int((n > 1).sum()); assert n.max() <= 2
    assert gap > 1.0, "bodies touch: gap %.2f" % gap
    if hi: assert lo > 2.6 and hi < 4.4, (lo, hi)
    assert apart < 0.25, "monomer and polymer separate: %.2f R between their centres" % apart
    assert far < BOND, "an electron strays %.2f A from the end of its chain" % far
    pairs = [(t1 - t0) for (t0, a, b) in log if a == "second radical in" for (t1, c, d) in log if c == "terminated" and d == b and 0 <= t1 - t0 < 3]
    assert max(pairs, default=0) < 1.6, pairs
    assert busy <= most, "%d particles hold a radical" % busy
    return "%s: %d particles throughout, bodies at least %.1f A apart; bonds %.2f-%.2f A; electron within %.2f A of its chain end; at most %d particles with a radical; two radicals together for at most %.1f s; centres of monomer and polymer at most %.2f R apart" % (
        clip, len(part), gap, lo, hi, far, busy, max(pairs, default=0), apart) if part else "%s: bodies at least %.1f A apart; no polymer, no radicals" % (clip, gap)

def check_intervals(s, two, A2, three, A3):
    out = [steady("em-interval2", A2, 3.2), steady("em-interval3", A3, 3.2), check_world("em-interval2", s, *two, 3), check_world("em-interval3", s, *three, 4)]
    cnt = lambda r, b, blue: int(((r["host"] == b) & ((r["blue"] > 0) == blue)).sum()); P = range(len(PARTICLES)); D = len(PARTICLES)
    a, z = two[0][0], two[0][-1]; mic = [b for b, k in enumerate(s.kind) if k == "micelle"]
    assert not any(np.isin(r["shost"], mic).any() for r in two[0][round(1.7 * FPS):]) and max(r["R"][mic].max() for r in two[0][round(1.7 * FPS):]) < 1.5, "a micelle is left"
    vol = lambda r: (float((r["R"][:D] ** 3).sum()), float(r["R"][D] ** 3)); assert vol(z)[0] > vol(a)[0] and vol(z)[1] < vol(a)[1]
    out.append("em-interval2: R^3 of the particles %+.0f, of the droplet %+.0f (the rest: micelles, radicals, monomer in the water); droplet R %.1f -> %.1f, particles %s -> %s" % (
        vol(z)[0] - vol(a)[0], vol(z)[1] - vol(a)[1], a["R"][D], z["R"][D], np.round(a["R"][:D], 1).tolist(), np.round(z["R"][:D], 1).tolist()))
    rec = three[0]; end = round(length("em-interval3")[1] * FPS); mono = np.array([(r["blue"] == 0).sum() for r in rec]); rate = lambda p, q: (mono[p] - mono[q]) / (q - p) * FPS
    assert all(r["R"][D] < 0.5 for r in rec), "a droplet is left"; assert rate(end * 3 // 4, end) < 0.8 * rate(0, end // 2), "the rate does not fall"
    R = rec[-1]["R"][:D]; assert R.max() / R.min() < 1.3, R
    out.append("em-interval3: monomer %d at the start, %d at the end of the step, %d at the end of the outro; additions per second %.1f (first half), %.1f (last quarter), %.1f (outro); final radii %s" % (
        mono[0], mono[end], mono[-1], rate(0, end // 2), rate(end * 3 // 4, end), rate(end, len(mono) - 1), np.round(R, 1).tolist()))
    return out

def check_entry(rec, I, A):
    out = [steady("em-entry", A, 1.8)]; C = I["C"]; K = np.array(list(C)); Q = np.array(list(C.values())); mon = lambda m: I["nS"] * I["L"] + m * I["NA"] + np.arange(I["NA"])
    assert len(rec[-1]["chain"]) == 2 + GROW and rec[-1]["chain"][:2] == rec[0]["chain"]
    worst, far, sulf, near = 0, 0, [], 99
    heavy = np.concatenate([np.arange(I["nS"] * I["L"])] + [mon(m)[:8] for m in range(I["nM"])]); mol = np.concatenate([np.repeat(np.arange(I["nS"]), I["L"]), np.repeat(1000 + np.arange(I["nM"]), 8)])
    for r in rec:
        s_ = smooth((r["t"] - Q[:, 4]) / Q[:, 5]); on = (Q[:, 3] >= 1) & (s_ >= 1); l = np.linalg.norm(r["x"][K[on, 0]] - r["x"][K[on, 1]], axis=1)
        worst = max(worst, abs(l - Q[on, 1]).max()); far = max(far, np.linalg.norm(r["e"] - r["at"])); sulf.append(np.linalg.norm(r["x"][I["so"][0]] - MID) - r["Rc"])
    for r in rec[::15]:
        seen = np.concatenate([np.ones(I["nS"] * I["L"], bool), np.repeat(r["shown"] > 0, 8)]); p = r["x"][heavy[seen]]; m = np.where(np.isin(mol[seen] - 1000, r["chain"]), 999, mol[seen])
        j = cKDTree(p).query_pairs(3.0, output_type="ndarray"); j = j[m[j[:, 0]] != m[j[:, 1]]]
        if len(j): near = min(near, np.linalg.norm(p[j[:, 0]] - p[j[:, 1]], axis=1).min())
    late = [q for q, r in zip(sulf, rec) if r["t"] > 5.5]
    assert worst < 0.2 and far < 2.4 and near > 1.9 and max(late) < 7 and min(late) > 0, (worst, far, near, min(late), max(late))
    out.append("em-entry: %d surfactants; bonds and angle distances within %.2f A of MMFF94; electron within %.2f A of its carbon's track; closest heavy atoms of two molecules %.1f A; the radical's sulfur stays %.1f-%.1f A outside the core; core radius %.1f -> %.1f A; chain %d -> %d units" % (
        NSDS, worst, far, near, min(late), max(late), rec[0]["Rc"], rec[-1]["Rc"], len(rec[0]["chain"]), len(rec[-1]["chain"])))
    return out

if __name__ == "__main__":
    want = sys.argv[1:] or ["em-overview", "em-entry", "em-interval2", "em-interval3"]; report = []
    if "em-overview" in want:
        s, A = overview(); report += [steady("em-overview", A, 2.8), check_world("em-overview", s, s.rec, [])]
    if "em-entry" in want:
        rec, info = entry(); report += check_entry(rec, info, entry_write(rec, info))
    if "em-interval2" in want or "em-interval3" in want: report += check_intervals(*intervals())      # one run makes both
    print("\n".join(report)); print("all checks passed")
