# Conventional free-radical polymerisation of styrene initiated by AIBN: five
# atom-mapped clips (py -3, RDKit).   py -3 mech_frp.py <out_dir> [clip names]
#
#   frp-decomposition                 AIBN -> 2 (CH3)2C(.)CN + N2; both C-N bonds break
#   frp-initiation                    2-cyano-2-propyl radical adds to styrene CH2
#   frp-propagation                   benzylic chain end adds two styrenes, head-to-tail
#   frp-termination-combination       two polystyryl ends couple (head-to-head C-C)
#   frp-termination-disproportionation two PMMA ends: one takes an alpha-methyl H
#                                      from the other -> saturated + CH2=C(CO2Me)CH2~ end
#
# Chemistry: Odian, Principles of Polymerization 4th ed.: sec. 3-4a-1 (AIBN
# homolysis to N2 and two 2-cyano-2-propyl radicals); sec. 3-4h (the primary
# radical adds to the CH2, "tail addition", exclusively so for AIBN + styrene);
# sec. 3-2 (head-to-tail propagation through the benzylic radical); sec. 3-5b
# (polystyrene terminates almost entirely by coupling; PMMA by disproportionation
# and coupling, disproportionation 67% at 25 C to 80% at 80 C). Which MMA
# hydrogen moves: Nakamura & Yamago, Macromolecules 2015, 48, 6450 (PMMA end
# radicals disproportionate by alpha-methyl H transfer, giving the
# methacrylate-type vinylidene end); Tanaka et al., J. Polym. Sci. A 1989, 27,
# 1741 (reactivity of that CH2=C(CO2Me)CH2~ end).
#
# Chain truncation (real atoms only): a growing chain is its last monomer unit
# plus the penultimate unit's substituted carbon, the penultimate CH2 being
# capped as a methyl:  CH3-CH(Ph)-CH2-CH(.)Ph,  CH3-C(CH3)(CO2Me)-CH2-C(.)(CH3)CO2Me.
#
# Geometry. Every state is embed() of a mapped SMILES. The product of each step
# is embedded (for AIBN, the propagation product and the coupled dead chain,
# extended(): backbone or nitrile torsions set anti and the force field relaxes
# it, so chains read as zig-zags instead of folding onto their rings); each
# earlier state is then DERIVED from it (derive()):
# embed() supplies the ids, bonds and radicals, the coordinates start from the
# product's (each H takes the place of a product H on the same parent), and the
# force field (MMFF94, UFF fallback, as embed() uses) relaxes it with position
# restraints - atoms whose bonding changes are free, their H and neighbours may
# move 0.3 A, everything else 0.05 A. So spectators keep their conformation through
# the whole clip and only the reacting centres re-hybridise (no ring flips,
# no methyl spins). Fragments then separate rigidly along the forming bond.
# Odian sections and the Nakamura & Yamago result re-checked 18 Dec 2026 (Odian
# text; ACS abstract and SI: PMMA D/C 73/27 at 25 C, vinylidene end by 1H NMR).
# A rigid rotation of every state together (layout()) is searched so the
# forming bonds run across the screen, embers, rings and vinyl planes face the
# camera, the reacting atoms and forming bonds are not hidden, and atoms of
# different molecules overlap on screen as little as possible.
#
# Workarounds for the shared tools (not edited here):
#  - molecules.embed has no way to pin atoms; derive() reproduces its output
#    and adds coordinate start + restraints. Needed: embed(..., coords=, fixed=).
#  - embed() loses explicit [H:n] atoms (RDKit's SMILES parser removes mapped H
#    by default), so the moving H is embedded unmapped and renamed to m90
#    (rename()). Fix: parse with SmilesParserParams, removeHs = False.
#  - MMFF94 gives N#N 1.46 A, so N2 is embedded with optimise=False (ETKDG 1.11 A).
#  - anim.py's camera fit ignores atom radii and embers; render through
#    mech_frp_render.py (fit in mech_frp_fit.py, which pads by anim.py's
#    ball-and-stick radii), with --dolly 0 --orbit 4.
#  - anim.py's camera cannot move between states; emit(follow=True) writes the
#    move into the data instead (reframe(): each whole state translated rigidly).
import sys, os, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from molecules import embed, merge, kabsch, transform, fragments, clip, save
from mech_frp_fit import CAM, RAD, pads, fit, ember_dir, basis
import numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem, rdMolTransforms

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
ONLY = sys.argv[2:]
ORBIT = 4.0
CONJ_TOL = float(os.environ.get('FRP_CONJ_TOL', 20))   # benzylic radical: ring within 20 deg of coplanar (cos^2 20 = 0.88 of full overlap)

def ph(n):  # phenyl with map numbers n..n+5, ipso first
    return "[c:%d]1[cH:%d][cH:%d][cH:%d][cH:%d][cH:%d]1" % tuple(range(n, n + 6))

def ring(n): return ["m%d" % k for k in range(n, n + 6)]

def P(st, i): return np.array(st["atoms"][i][1:4], float)
def unit(v): return v / np.linalg.norm(v)

def rename(st, old, new):
    """Give a hydrogen a map id (embed() drops explicit [H:n]; see header)."""
    f = lambda i: new if i == old else i
    st["atoms"] = {f(i): v for i, v in st["atoms"].items()}
    st["bonds"] = [[f(a), f(b), o] for a, b, o in st["bonds"]]
    return st

def h_parents(st):
    el = lambda i: st["atoms"][i][0]
    return {(a if el(a) == "H" else b): (b if el(a) == "H" else a) for a, b, _ in st["bonds"] if "H" in (el(a), el(b))}

def derive(smi, ref, free, skip=(), soft=(), tight=0.05, loose=0.3, softer=0.5, conj=(), hfree=0.5, fix=()):
    """State for smi whose atoms start at ref's coordinates; force field with
    restraints: `free` atoms unrestrained, their H within `hfree` A (None: free),
    heavy neighbours within `loose` A, `soft` atoms (a ring that must turn into conjugation with a new
    radical or C=C) and their H within `softer` A, all others within `tight` A.
    `skip`: ref H not to reuse. `conj`: (a, b, c, d) torsions held within CONJ_TOL
    degrees of coplanar (a benzylic radical conjugated with its ring). `fix`:
    (a, b, c, d, deg) torsions held within 2 degrees of deg."""
    st = embed(smi, seed=1)                        # ids, bonds, radicals; coordinates replaced
    ids = list(st["atoms"])                        # embed() lists atoms in RDKit index order
    m = Chem.AddHs(Chem.MolFromSmiles(smi))
    assert [a.GetSymbol() for a in m.GetAtoms()] == [st["atoms"][i][0] for i in ids]
    pool = {}
    for h, p in sorted(h_parents(ref).items()):
        if h not in skip: pool.setdefault(p, []).append(h)
    par = h_parents(st)
    ren = {i: pool[par[i]].pop(0) for i in ids if i in par}   # KeyError/IndexError = H with no ref place
    conf = Chem.Conformer(m.GetNumAtoms())
    for k, i in enumerate(ids): conf.SetAtomPosition(k, [float(x) for x in ref["atoms"][ren.get(i, i)][1:4]])
    m.RemoveAllConformers(); m.AddConformer(conf, assignId=True)
    nbr = {b if a in free else a for a, b, _ in st["bonds"] if (a in free) != (b in free)}
    def cat(i):   # H on a free atom stays near its old place, so a flattening centre moves its carbon, not its H
        j = par.get(i, i)
        return (hfree if i in par else None) if j in free else (softer if j in soft else loose if j in nbr else tight)
    mmff = AllChem.MMFFHasAllMoleculeParams(m)
    if mmff:
        ff = AllChem.MMFFGetMoleculeForceField(m, AllChem.MMFFGetMoleculeProperties(m)); add = ff.MMFFAddPositionConstraint
    else:
        ff = AllChem.UFFGetMoleculeForceField(m); add = ff.UFFAddPositionConstraint
    for k, i in enumerate(ids):
        if cat(i) is not None: add(k, cat(i), 100.0)   # (hfree=None reaches here as None: unrestrained)
    for q in conj:
        ix = [ids.index(a) for a in q]
        d = rdMolTransforms.GetDihedralDeg(m.GetConformer(), *ix); t = 0.0 if abs(d) < 90 else 180.0 * np.sign(d)
        (ff.MMFFAddTorsionConstraint if mmff else ff.UFFAddTorsionConstraint)(*ix, False, t - CONJ_TOL, t + CONJ_TOL, 200.0)
    for *q, t in fix:
        (ff.MMFFAddTorsionConstraint if mmff else ff.UFFAddTorsionConstraint)(*[ids.index(a) for a in q], False, t - 2.0, t + 2.0, 200.0)
    ff.Initialize(); ff.Minimize(maxIts=10000)
    global LAST_E; LAST_E = ff.CalcEnergy()
    X = np.array(ff.Positions()).reshape(-1, 3)
    f = lambda i: ren.get(i, i)
    st["atoms"] = {f(i): [st["atoms"][i][0], *X[k]] for k, i in enumerate(ids)}
    st["bonds"] = [[f(a), f(b), o] for a, b, o in st["bonds"]]
    st["radicals"] = [f(i) for i in st["radicals"]]
    return st

def extended(smi, seed, tors, fix=()):
    """embed(smi), then set each backbone torsion in `tors` to 180 (anti) and
    relax freely with the force field, holding them within CONJ_TOL of anti:
    an extended zig-zag chain instead of the folded gauche one ETKDG gives."""
    st = embed(smi, seed=seed); ids = list(st["atoms"])
    m = Chem.AddHs(Chem.MolFromSmiles(smi)); conf = Chem.Conformer(m.GetNumAtoms())
    for k, i in enumerate(ids): conf.SetAtomPosition(k, [float(x) for x in st["atoms"][i][1:4]])
    m.RemoveAllConformers(); m.AddConformer(conf, assignId=True); c = m.GetConformer()
    for q in tors: rdMolTransforms.SetDihedralDeg(c, *[ids.index(a) for a in q], 180.0)
    for *q, t in fix: rdMolTransforms.SetDihedralDeg(c, *[ids.index(a) for a in q], t)
    for k, i in enumerate(ids): st["atoms"][i][1:4] = list(c.GetAtomPosition(k))
    return derive(smi, st, free=[i for i in ids if st["atoms"][i][0] != "H"], hfree=None, conj=tors, fix=fix)

def torsion(st, a, b, c, d):
    p = [P(st, x) for x in (a, b, c, d)]; b1 = unit(p[2] - p[1])
    v, w = p[0] - p[1], p[3] - p[2]; v, w = v - (v @ b1) * b1, w - (w @ b1) * b1
    return float(np.degrees(np.arctan2(np.cross(b1, v) @ w, v @ w)))

def twist(st, a, b, c, d):
    """Angle (0-90) between the a-b-c and b-c-d planes, ignoring which side: 0 = coplanar."""
    p = [P(st, x) for x in (a, b, c, d)]; b1 = unit(p[2] - p[1])
    v, w = p[0] - p[1], p[3] - p[2]; v, w = v - (v @ b1) * b1, w - (w @ b1) * b1
    t = abs(np.degrees(np.arctan2(np.cross(b1, v) @ w, v @ w)))
    return min(t, 180 - t)

def twist_penalty(items):
    """A benzylic radical is conjugated with its ring (planar, twist ~0); MMFF
    with the ring restrained cannot always reach that from the product's
    conformer, so seeds are penalised 1 per 5 degrees of twist beyond 15."""
    tw = [twist(*it) for it in items]
    print("  benzylic twists", [round(t) for t in tw])
    return sum(max(0.0, t - 15) / 5 for t in tw)

def shift(st, frag_atom, vec):
    frag = next(f for f in fragments(st) if frag_atom in f)
    transform(st, frag, np.eye(3), np.asarray(vec, float))
    return st

def apart(a, b, ia, ib, d):
    """Merge fragments a and b (bonded ia-ib in the product frame) and pull them
    apart symmetrically along that bond until ia...ib = d A."""
    st = merge(copy.deepcopy(a), copy.deepcopy(b))
    u = unit(P(st, ib) - P(st, ia)); e = (d - np.linalg.norm(P(st, ib) - P(st, ia))) / 2
    shift(st, ia, -e * u); shift(st, ib, e * u)
    return st

def contacts(states, ignore=()):
    """inter-fragment heavy-atom pairs closer than 3.0 A, sampled along every move."""
    n = 0
    for s0, s1 in zip(states, states[1:]):
        frs = fragments(s0) if len(fragments(s0)) >= len(fragments(s1)) else fragments(s1)
        if len(frs) < 2: continue
        lab = {i: k for k, f in enumerate(frs) for i in f}
        ids = [i for i in s0["atoms"] if s0["atoms"][i][0] != "H"]
        for t in np.linspace(0, 1, 6):
            X = {i: P(s0, i) * (1 - t) + P(s1, i) * t for i in ids}
            for a in range(len(ids)):
                for b in range(a + 1, len(ids)):
                    x, y = ids[a], ids[b]
                    if lab[x] == lab[y] or {x, y} in ignore: continue
                    if np.linalg.norm(X[x] - X[y]) < 3.0: n += 1
    return n

def layout(states, axis=None, embers=(), planes=(), across=(), keys=(), verbose=True, tilts=(0,), full=0, sref=None, horiz=(), wov=0.0, need=(), own_h=False, pneed=()):
    """Rotate all states together. `axis` (default: longest principal axis) is
    laid along screen-right; the turn about it and its sense are searched for the
    best score: radical embers facing the camera, `planes` (atom triples) facing
    it (or ((a, b, c), t): the plane's |cos| to the view near t), `across` bonds lying across the view, `horiz` bonds lying along screen-x,
    `keys` (atoms, or (a, b) bond midpoints) and the embers not hidden behind other
    atoms, the largest scale under mech_frp_fit's frame fit, and (weight `wov`) the
    fewest atoms whose drawn discs overlap, on screen, a disc of another molecule
    of origin (anim.py colours by the molecules of state 0). `need`: (state, (a, b), c)
    bonds whose |cos| to the view must stay below c, `pneed`: (state, (a, b, c), m) planes whose
    |cos| to the view must be at least m (others are rejected). Entries are
    (state index, atom or atoms). full=n: instead, score n uniformly random
    orientations (no fixed axis)."""
    X = np.array([v[1:4] for s in states for v in s["atoms"].values()], float)
    c = X.mean(0)
    if axis is None:
        w, V = np.linalg.eigh(np.cov((X - c).T)); axis = V[:, -1]
    h0 = unit(np.asarray(axis, float))
    e2 = unit(np.cross(h0, [0.31, 0.53, 0.79]))
    cam = np.column_stack(basis(CAM))
    def visible(st, p, rp, v, skip):
        for j, a in st["atoms"].items():
            if j in skip: continue
            q = np.array(a[1:4], float) - p; dz = q @ v
            if dz > 0.2 and np.linalg.norm(q - dz * v) < 0.8 * (rp + RAD.get(a[0], 0.30)) + 0.2: return 0.0   # +0.2: the sticks hide too
        return 1.0
    def key_pt(st, i):   # an atom, or the midpoint of a bond
        if isinstance(i, tuple): return (P(st, i[0]) + P(st, i[1])) / 2, 0.45, set(i)   # a half-covered bond counts as hidden
        own = {h for h, p_ in h_parents(st).items() if p_ == i} if own_h else set()   # own_h: a CH2/CH3 key is not hidden by its own H
        return P(st, i), RAD[st["atoms"][i][0]], {i} | own
    comp = {i: n for n, f in enumerate(fragments(states[0])) for i in f}
    ov = []                                      # per state: pair differences, drawn-radius sums, mask
    for st in states:
        ids = list(st["atoms"]); A = np.array([P(st, i) for i in ids])
        D = A[:, None] - A[None]; rr = np.array([RAD.get(st["atoms"][i][0], 0.30) + 0.1 for i in ids])   # +0.1: sticks
        mask = (np.array([comp[i] for i in ids])[:, None] != np.array([comp[i] for i in ids])[None]) & (np.linalg.norm(D, axis=2) > 2.6)
        ov.append((D, 0.85 * (rr[:, None] + rr[None]), mask, (D ** 2).sum(2)))
    def overlap(v):
        f = []
        for D, rs, mask, d2 in ov:
            if not mask.any(): continue
            dz = D @ v; hit = mask & (d2 - dz ** 2 < rs ** 2)
            f.append(hit.any(1).mean())
        return float(np.mean(f)) if f else 0.0
    Rs = []
    for sgn in (1, -1):
        h = sgn * h0
        for th, ph_ in [(t, p) for t in np.radians(np.arange(0, 360, 10)) for p in np.radians(tilts)]:
            v0 = np.cos(th) * e2 + np.sin(th) * np.cross(h, e2)       # camera direction, molecule frame
            hh, v = np.cos(ph_) * h + np.sin(ph_) * v0, np.cos(ph_) * v0 - np.sin(ph_) * h   # axis tilted toward the camera by ph_
            Rs.append(cam @ np.column_stack([hh, np.cross(v, hh), v]).T)
    if full:
        from scipy.spatial.transform import Rotation
        Rs = list(Rotation.random(full, random_state=7).as_matrix())
    Xs, r = pads(states)
    res, rej = [], {"need": 0, "pneed": 0}
    for R in Rs:
            v = R.T @ cam[:, 2]                                        # camera direction, molecule frame
            rt = R.T @ cam[:, 0]                                       # screen right, molecule frame
            em = [abs(ember_dir(states[k], i) @ v) for k, i in embers]
            nv = lambda k, a, b, cc: abs(unit(np.cross(P(states[k], b) - P(states[k], a), P(states[k], cc) - P(states[k], a))) @ v)
            pl = [nv(k, *q) if len(q) == 3 else 1 - abs(nv(k, *q[0]) - q[1]) for k, q in planes]   # q = atoms, or (atoms, target |cos|)
            ac = [1 - abs(unit(P(states[k], b) - P(states[k], a)) @ v) for k, (a, b) in across]
            ac += [abs(unit(P(states[k], b) - P(states[k], a)) @ rt) for k, (a, b) in horiz]
            vis = [visible(states[k], pp, rp, v, sk) for k, i in keys for pp, rp, sk in [key_pt(states[k], i)]]
            for k, i in embers:                                       # face_embers turns a planar ember to the camera
                n = ember_dir(states[k], i); n = -n if planar(states[k], i) and n @ v < 0 else n
                vis.append(visible(states[k], P(states[k], i) + n, 0.3, v, {i}))
            _, _, scale = fit((Xs - c) @ R.T, r, CAM, ORBIT)
            hid = [kk for kk, x in zip(list(keys) + ["ember %s" % (e,) for e in embers], vis) if not x]
            if any(abs(unit(P(states[k], b) - P(states[k], a)) @ v) > cmax for k, (a, b), cmax in need): rej["need"] += 1; continue
            if any(nv(k, *q) < cmin for k, q, cmin in pneed): rej["pneed"] += 1; continue
            res.append([np.mean(vis or [1]), np.mean(em or [1]), np.mean(pl + ac or [1]), scale, R, hid, overlap(v) if wov else 0.0])
    if not res: print("  no orientation of %d meets the hard limits; rejected by" % len(Rs), rej); return -1.0, states
    smax = sref or max(x[3] for x in res)      # sref: fixed scale reference, so scores compare across seeds
    # ember facing is reported but barely weighted: a planar radical's ember seen side-on (sticking out of
    # the radical plane) reads as clearly as one seen face-on; what matters is that nothing hides it
    for x in res: x.append(0.35 * x[0] + 0.05 * x[1] + 0.2 * x[2] + 0.4 * min(1, x[3] / smax) - wov * x[6])
    best = max(res, key=lambda x: x[7])
    if verbose and best[0] < 1: print("  hidden:", best[5])
    if verbose: print("  layout: visible %.2f ember %.2f planes %.2f scale %.1f px/A (max %.1f) overlap %.2f score %.3f" % (*best[:4], smax, best[6], best[7]))
    for s in states: transform(s, list(s["atoms"]), best[4], -best[4] @ c)
    return best[7], states

def planar(st, i):
    return np.linalg.norm(sum(unit(P(st, b if a == i else a) - P(st, i)) for a, b, _ in st["bonds"] if i in (a, b))) < 0.6

def face_embers(states, toward=None):
    """anim.py draws a radical's electron along n = b1 x b2 of its first two
    listed bonds (planar centre), so the sign of n follows bond order. Reorder
    those two bonds so the ember sits on the camera side, not behind the atom,
    or, for (state index, radical) in `toward`, on the side facing that atom
    (an attacking radical's lobe pointing at the CH2 it is about to bond)."""
    for k_, st in enumerate(states):
        for i in st["radicals"]:
            t_ = (toward or {}).get((k_, i))
            f = unit(P(st, t_) - P(st, i)) if t_ else unit(CAM)
            idx = [k for k, b in enumerate(st["bonds"]) if i in b[:2]]
            if len(idx) < 2: continue
            nb = [P(st, b[1] if b[0] == i else b[0]) - P(st, i) for b in (st["bonds"][k] for k in idx)]
            if np.linalg.norm(sum(unit(v) for v in nb)) >= 0.6: continue   # pyramidal: not this rule
            if np.cross(nb[0], nb[1]) @ f < 0:
                a, b = idx[0], idx[1]; st["bonds"][a], st["bonds"][b] = st["bonds"][b], st["bonds"][a]
    return states

def spectator_motion(states, ALL=False):
    """Per move and per fragment of the later state: Kabsch RMSD and max shift of
    atoms not bonded to an atom whose bonding or radical state changes."""
    out = []
    for s0, s1 in zip(states, states[1:]):
        key = lambda st: {tuple(sorted(b[:2])): b[2] for b in st["bonds"]}
        b0, b1 = key(s0), key(s1)
        react = {i for k in set(b0) ^ set(b1) | {k for k in b0 if k in b1 and b0[k] != b1[k]} for i in k}
        react |= set(s0["radicals"]) ^ set(s1["radicals"]) | (set(s0["radicals"]) & set(s1["radicals"]))
        near = react | {j for st in (s0, s1) for a, b, _ in st["bonds"] for i, j in ((a, b), (b, a)) if i in react}
        rms, mx = 0.0, 0.0
        f0, f1 = fragments(s0), fragments(s1)
        grp = {}
        for i in s0["atoms"]:
            if i in s1["atoms"] and (i not in near or ALL):
                grp.setdefault((next(k for k, f in enumerate(f0) if i in f), next(k for k, f in enumerate(f1) if i in f)), []).append(i)
        for ids in grp.values():
            if len(ids) < 3: continue
            A, B = np.array([P(s0, i) for i in ids]), np.array([P(s1, i) for i in ids])
            R, t = kabsch(A, B); d = np.linalg.norm(A @ R.T + t - B, axis=1)
            rms, mx = max(rms, float(np.sqrt(np.mean(d ** 2)))), max(mx, float(d.max()))
        out.append((round(rms, 2), round(mx, 2)))
    return out

def reframe(states):
    """A camera move written into the data: each whole state is translated rigidly
    (no atom moves relative to another) so that, seen from the one camera the
    renderer fits, it fills the frame as the final state does. Lateral shift =
    pan, shift along the view = dolly; the renderer eases it with the chemistry."""
    d = unit(CAM)
    cd = [fit(*pads([st]), CAM, ORBIT)[:2] for st in states]
    cN, dN = cd[-1]
    for st, (c_, d_) in zip(states, cd):
        transform(st, list(st["atoms"]), np.eye(3), cN - c_ + d * (dN - d_))
    return states

def emit(name, states, holds, moves, note, focus=None, follow=False, toward=None):
    face_embers(states, toward)
    if follow: reframe(states)
    X, r = pads(states); _, _, s = fit(X, r, CAM, ORBIT)
    print("%s: %.1f px/A, spectator motion per move (RMSD, max A): %s; all atoms: %s" % (name, s, spectator_motion(states), spectator_motion(states, True)))
    path = os.path.join(OUT, name + ".anim.json")
    c = clip(states, holds, moves, name=name, note=note)
    if focus: c["focus"] = focus      # anim.py depth-of-field target
    c["background"] = False   # anim.py's near-lens reactant copy hid the reacting atoms in every test frame
    save(path, c)

def want(n): return not ONLY or n in ONLY

# ---------------------------------------------------------------- 1 decomposition
if want("frp-decomposition"):
    AIBN = "[CH3:1][C:2]([CH3:3])([C:4]#[N:5])/[N:6]=[N:7]/[C:8]([CH3:9])([CH3:10])[C:11]#[N:12]"
    best = None
    for seed in range(1, 7):
        # each nitrile anti to the far azo N: MMFF's lowest AIBN conformer (52.5 vs 53.9-54.0 kcal/mol for
        # the gauche ones ETKDG gives), and by AIBN's inversion symmetry the two nitriles then point opposite
        # ways in the azo plane, so both can lie across the view with the C2...C8 axis in the image plane
        a = extended(AIBN, seed, [("m7", "m6", "m2", "m4"), ("m6", "m7", "m8", "m11")])
        r1 = derive("[CH3:1][C:2]([CH3:3])[C:4]#[N:5]", a, free=["m2"])
        r2 = derive("[CH3:9][C:8]([CH3:10])[C:11]#[N:12]", a, free=["m8"])
        n2 = embed("[N:6]#[N:7]", seed=1, optimise=False)   # MMFF94 mistypes N2 (1.46 A); ETKDG gives 1.11 A (expt 1.098)
        R, t = kabsch(np.array([P(n2, "m6"), P(n2, "m7")]), np.array([P(a, "m6"), P(a, "m7")]))
        transform(n2, ["m6", "m7"], R, t)                   # N2 on the old N=N axis, centred
        p = merge(r1, r2, n2)
        for c_, n_ in (("m2", "m6"), ("m8", "m7")):         # radicals recoil along the broken C-N
            u = unit(P(a, c_) - P(a, n_)); shift(p, c_, 3.6 * u)
        sts = [a, p]
        sc, sts = layout(sts, axis=P(p, "m8") - P(p, "m2"), tilts=(0,), embers=[(1, "m2"), (1, "m8")],
                         across=[(1, ("m4", "m5")), (1, ("m11", "m12")), (0, ("m6", "m7")), (1, ("m6", "m7"))],
                         keys=[(0, "m6"), (0, "m7"), (1, "m6"), (1, "m7"), (1, "m5"), (1, "m12"), (1, "m4"), (1, "m11"), (1, "m2"), (1, "m8")], sref=80)
        if best is None or sc > best[0]: best = (sc, sts)
    emit("frp-decomposition", best[1], [1.0, 1.8], [1.7],
         "AIBN homolysis: both C-N bonds break; N2 and two 2-cyano-2-propyl radicals", focus=["m2", "m8", "m6", "m7"], follow=True,
         toward={(1, "m2"): "m6", (1, "m8"): "m7"})   # ember stays on the broken C-N side, so it cannot flip as the carbon flattens

# ---------------------------------------------------------------- 2 initiation
if want("frp-initiation"):
    R_ = "[CH3:1][C:2]([CH3:3])[C:4]#[N:5]"
    STY = "[CH2:6]=[CH:7]" + ph(8)
    PROD = "[CH3:1][C:2]([CH3:3])([C:4]#[N:5])[CH2:6][CH:7]" + ph(8)
    KW = dict(embers=[(1, "m2"), (2, "m7")], planes=[(1, ("m6", "m7", "m8")), (2, ("m8", "m10", "m12"))],
              across=[(1, ("m2", "m6")), (2, ("m2", "m6")), (2, ("m4", "m5"))], wov=0.3,
              keys=[(1, "m2"), (1, "m6"), (1, "m7"), (2, "m2"), (2, "m6"), (2, "m7"), (1, ("m2", "m6")), (2, ("m2", "m6")),
                    (1, ("m2", "m6")), (2, ("m2", "m6"))])   # the forming bond counted twice: it is the point of the clip
    best = None
    for seed in range(1, 13):
        prod = embed(PROD, seed=seed)
        r, s = derive(R_, prod, free=["m2"]), derive(STY, prod, free=["m6", "m7"], soft=ring(8))
        sts = [apart(r, s, "m2", "m6", 5.0), apart(r, s, "m2", "m6", 3.2), prod]
        n = contacts(sts, ignore=[{"m2", "m6"}])
        sc, sts = layout(sts, verbose=False, **KW)
        print("initiation seed", seed, "contacts", n, "score %.3f" % sc)
        if best is None or sc - 0.01 * n > best[0]: best = (sc - 0.01 * n, sts)
    layout(best[1], **KW)
    emit("frp-initiation", best[1], [0.7, 0.3, 1.6], [1.3, 1.1],
         "2-cyano-2-propyl radical adds to the CH2 of styrene (tail addition); radical moves to the benzylic carbon",
         toward={(0, "m2"): "m6", (1, "m2"): "m6"})   # the attacking lobe faces the CH2

# ---------------------------------------------------------------- 3 propagation
PEN_TOR = float(os.environ.get("FRP_PEN_TOR", 160))
CHAIN = "[CH3:1][C@@H:2](" + ph(3) + ")[CH2:9][CH:10]" + ph(11)      # radical on C10
if want("frp-propagation"):
    STA, STB = "[CH2:17]=[CH:18]" + ph(19), "[CH2:25]=[CH:26]" + ph(27)
    I1 = "[CH3:1][C@@H:2](" + ph(3) + ")[CH2:9][CH:10](" + ph(11) + ")[CH2:17][CH:18]" + ph(19)
    P2 = "[CH3:1][C@@H:2](" + ph(3) + ")[CH2:9][CH:10](" + ph(11) + ")[CH2:17][CH:18](" + ph(19) + ")[CH2:25][CH:26]" + ph(27)
    BB = ["m1", "m2", "m9", "m10", "m17", "m18", "m25", "m26"]                     # backbone, methyl cap to the new end
    TOR = [tuple(BB[k:k + 4]) for k in range(len(BB) - 3)]                          # all anti: a zig-zag growing left to right
    TOR_I1 = [t for t in TOR if "m25" not in t and "m26" not in t]
    RING26 = ("m25", "m26", "m27", "m28")                                           # the new end radical conjugated with its ring
    KW = dict(embers=[(1, "m10"), (3, "m18"), (4, "m26")],
              planes=[(1, ("m17", "m18", "m19")), (3, ("m25", "m26", "m27")), (4, (("m9", "m17", "m25"), 0.7)), (4, (("m2", "m10", "m18"), 0.7)), (2, (("m2", "m10", "m18"), 0.7)),
                      # the zig-zag plane ~45 deg to the view: its zig-zag shows, and the alternating rings do not stack
                      (0, ("m19", "m21", "m23")), (2, ("m27", "m29", "m31")), (4, ("m19", "m21", "m23")), (4, ("m27", "m29", "m31"))]
                     + [(k, ("m3", "m5", "m7")) for k in range(5)],   # the penultimate ring, not an edge-on column
              across=[(1, ("m10", "m17")), (3, ("m18", "m25")), (0, ("m10", "m17")), (2, ("m18", "m25")),
                      (4, ("m26", "m27")), (4, ("m26", "m27"))],   # C26 beside its ring on screen, so its ember sits clear of the ring
              horiz=[(4, ("m2", "m26"))], wov=0.5,
              keys=[(k, i) for k, ids in ((0, "17 18 19 22"), (1, "10 11 14 17 18 19 22"), (3, "18 25 26 27 30"), (4, "10 18 26 27 30"))
                    for i in ("m" + n for n in ids.split())] + [(1, ("m10", "m17")), (3, ("m18", "m25")), (4, ("m18", "m25"))])
    best = None
    for seed in range(1, 13):
        # the penultimate ring turned from MMFF's minimum (C9-C2-C3-C4 118 deg) so that it and the benzylic
        # ring can both face the camera: the extended P2 is held at 160 deg (+1.5 kcal/mol), and after the
        # restatements the delivered product has 149 deg and the same single-point MMFF94 energy as the
        # unturned build (96.7 vs 97.0 kcal/mol, measured 18 Dec 2026); tried 130, 145, 160
        p2 = extended(P2, seed, TOR + [RING26], fix=[("m9", "m2", "m3", "m4", PEN_TOR)]); e = LAST_E
        print("propagation seed", seed, "extended P2: E %.1f kcal/mol, backbone torsions" % e, [round(torsion(p2, *t)) for t in TOR])
        i1 = derive(I1, p2, free=["m18"], soft=ring(19), softer=1.6, conj=[("m17", "m18", "m19", "m20")])
        b = derive(STB, p2, free=["m25", "m26"], soft=ring(27), softer=1.6, conj=[RING26])        # styrene held near planar
        c = derive(CHAIN, i1, free=["m10"], soft=ring(11), softer=1.6, conj=[("m9", "m10", "m11", "m12")])
        aa = derive(STA, i1, free=["m17", "m18"], soft=ring(19), softer=1.6, conj=[("m17", "m18", "m19", "m20")])
        # restate each product from its own reactants (only the new bond's atoms free), so a ring
        # turned into conjugation in a radical stays turned in the product instead of swinging back
        i1 = derive(I1, merge(copy.deepcopy(c), copy.deepcopy(aa)), free=["m10", "m17"], conj=[("m17", "m18", "m19", "m20")] + TOR_I1, hfree=None, loose=0.5)
        p2 = derive(P2, merge(copy.deepcopy(i1), copy.deepcopy(b)), free=["m18", "m25"], conj=TOR + [RING26], hfree=None, loose=0.5)
        def mono_at(chain, mono, ic, im, d):   # monomer backed off along the forming bond; chain stays
            st = merge(copy.deepcopy(chain), copy.deepcopy(mono))
            shift(st, im, (d - np.linalg.norm(P(st, im) - P(st, ic))) * unit(P(st, im) - P(st, ic)))
            return st
        # in a zig-zag the two forming bonds are parallel, so both monomers backed off along them would
        # sit on top of each other: the second waits further along the chain axis until its turn
        ax = unit(P(p2, "m26") - P(p2, "m2"))
        for wait in (2.0, 3.0, 4.0, 5.0, 6.0):
            s2 = shift(mono_at(i1, b, "m18", "m25", 5.5), "m25", wait * ax)
            bfar = {k: v for k, v in s2["atoms"].items() if k in b["atoms"]}
            def with_b(st):
                st = merge(st, copy.deepcopy(b))
                for k, v in bfar.items(): st["atoms"][k] = list(v)
                return st
            sts = [with_b(mono_at(c, aa, "m10", "m17", 5.5)), with_b(mono_at(c, aa, "m10", "m17", 3.2)), s2, mono_at(i1, b, "m18", "m25", 3.2), p2]
            n = contacts(sts[0:2]) + contacts(sts[2:4])   # the approaches (bond-forming moves always bring 1-3 neighbours within 3 A)
            if n == 0: break
        print("  second styrene waits %.1f A along the chain axis; contacts %d" % (wait, n))
        n += twist_penalty([(c, "m9", "m10", "m11", "m12"), (i1, "m17", "m18", "m19", "m20")])
        sc, sts = layout(sts, axis=ax, tilts=(0,), sref=60, **KW)   # chain axis in the image plane
        print("propagation seed", seed, "contacts", n, "score %.3f" % sc)
        dev = max(180 - abs(torsion(sts[4], *t)) for t in TOR)        # a backbone held at the edge of the anti window wants to fold
        print("  backbone: max %.0f deg from anti" % dev)
        sc -= 0.01 * n + 0.01 * e + 0.01 * max(0.0, dev - 8)   # prefer the unstrained zig-zag
        if best is None or sc > best[0]: best = (sc, sts, seed)
    print("propagation: seed", best[2])
    # Every ring of the extended chain lies nearly across the chain, so no side view shows all four
    # face-on; and a turn that shows the penultimate ring can put C25 in front of C18 (repair round 2).
    # The view is therefore solved on the states themselves (40000 random directions): hard limits are
    # C10-C17 and C18-C25 at least 0.7 of their length on screen in the product, the chain axis at
    # least 0.75, C10, C17, C18, C25 and both bond midpoints not
    # behind another atom (approach and product), and no two atoms of different molecules of origin
    # more than 3.3 A and 4 bonds apart drawn within 0.2 A of touching in any state or move midpoint (a far
    # H of one ring meeting a far H of another lines their sticks up into a false ring-to-ring bond). Of those,
    # the one whose least legible ring is most legible wins: legibility is the smallest on-screen distance
    # between two unbonded carbons of a ring. Ring legibility and the crossings are measured in
    # perspective (screen()). The chain axis then runs along screen-x.
    sts = best[1]; st4 = sts[4]; Q = lambda i: P(st4, i)
    org = {i: k for k, f in enumerate(fragments(sts[0])) for i in f}
    mids = [{"atoms": {i: [a["atoms"][i][0], *((P(a, i) + P(b, i)) / 2)] for i in a["atoms"]}, "bonds": a["bonds"] + b["bonds"]}
            for a, b in zip(sts, sts[1:])]
    def hops(st, ids):   # bonds between every pair (99: not connected)
        nb = {i: set() for i in ids}
        for a, b, _ in st["bonds"]: nb[a].add(b); nb[b].add(a)
        T = np.full((len(ids), len(ids)), 99); ix = {i: k for k, i in enumerate(ids)}
        for i in ids:
            seen, fr, d_ = {i}, [i], 0
            while fr:
                for j in fr: T[ix[i], ix[j]] = d_
                fr = [y for x in fr for y in nb[x] if y not in seen]; seen |= set(fr); d_ += 1
        return T
    chk = []
    for s_ in sts + mids:
        ids = list(s_["atoms"]); X = np.array([P(s_, i) for i in ids]); rr = np.array([RAD[s_["atoms"][i][0]] for i in ids])
        o = np.array([org[i] for i in ids])
        chk.append((ids, X, rr, (o[:, None] != o[None]) & (np.linalg.norm(X[:, None] - X[None], axis=2) > 3.3) & (hops(s_, ids) > 4)))
    def behind(k, pt, rp, skip, v):
        ids, X, rr, _ = chk[k]; q = X - pt; dz = q @ v
        return any(dz[j] > 0.2 and np.linalg.norm(q[j] - dz[j] * v) < 0.8 * (rp + rr[j]) + 0.2 and ids[j] not in skip for j in range(len(ids)))
    def hidden(v):
        for k, a, b in ((4, "m10", "m17"), (4, "m18", "m25"), (1, "m10", "m17"), (3, "m18", "m25")):
            pa, pb = P(sts[k], a), P(sts[k], b)
            if behind(k, pa, 0.3, {a}, v) or behind(k, pb, 0.3, {b}, v) or behind(k, (pa + pb) / 2, 0.45, {a, b}, v): return True
        return False
    lat = lambda w, v: np.linalg.norm(unit(w) - (unit(w) @ v) * v)
    nr = {n: unit(np.cross(Q("m%d" % (n + 2)) - Q("m%d" % n), Q("m%d" % (n + 4)) - Q("m%d" % n))) for n in (3, 11, 19, 27)}
    ax = Q("m26") - Q("m2")
    X4 = np.array([a[1:4] for a in st4["atoms"].values()], float)
    RC = [np.array([Q("m%d" % (n + k)) for k in range(6)]) for n in (3, 11, 19, 27)]
    PR = [(a, b) for a in range(6) for b in range(a + 2, 6) if (a, b) != (0, 5)]
    def screen(Xs, Xframe, v, DIST=24.6):
        """On-screen positions (A at the framed centre) of the arrays Xs, seen in perspective from a camera
        DIST A out along v from the centre of Xframe's projected extents, as reframe() frames each state.
        DIST: mech_frp_render's fitted camera distance for the product (24.6-25.4 A); the renderer's 40 mm
        lens sees a ring 5 A off-centre ~15 deg obliquely (|cos| 0.42 orthographic was 0.23 in a render)."""
        e1 = unit(np.cross(v, [0.3, 0.5, 0.8])); e2 = np.cross(v, e1); p1, p2 = Xframe @ e1, Xframe @ e2
        cam = e1 * (p1.max() + p1.min()) / 2 + e2 * (p2.max() + p2.min()) / 2 + v * ((Xframe @ v).mean() + DIST)
        return [np.c_[(X - cam) @ e1, (X - cam) @ e2] / -((X - cam) @ v)[:, None] * DIST for X in Xs]
    def crossings(v):
        n = 0
        for ids, X, rr, mask in chk:
            Y = screen([X], X, v)[0]
            n += int(np.triu(mask & (np.linalg.norm(Y[:, None] - Y[None], axis=2) < rr[:, None] + rr[None] + 0.2)).sum())
        return n
    def legible(v):
        return [min(np.linalg.norm(y[a] - y[b]) for a, b in PR) for y in screen(RC, X4, v)]
    from scipy.spatial.transform import Rotation
    cand = []
    for v in Rotation.random(40000, random_state=5).apply([0, 0, 1.0]):
        if lat(ax, v) < 0.75 or lat(Q("m17") - Q("m10"), v) < 0.7 or lat(Q("m25") - Q("m18"), v) < 0.7: continue
        if hidden(v) or crossings(v): continue
        cand.append((min(legible(v)), tuple(v)))
    v = np.array(max(cand)[1])
    print("propagation view: %d of 40000 directions pass; rings |cos| (orthographic)" % len(cand), [round(float(abs(nr[n] @ v)), 2) for n in nr],
          "legibility (A)", [round(float(x), 2) for x in legible(v)],
          "C10-C17 %.2f, C18-C25 %.2f, chain axis %.2f on screen" % (lat(Q("m17") - Q("m10"), v), lat(Q("m25") - Q("m18"), v), lat(ax, v)))
    xp = unit(unit(ax) - (unit(ax) @ v) * v); M = np.column_stack([xp, np.cross(v, xp), v]); T = np.column_stack(basis(CAM))
    cen = np.array([a[1:4] for a in st4["atoms"].values()], float).mean(0)
    for s_ in sts: transform(s_, list(s_["atoms"]), T @ M.T, -(T @ M.T) @ cen)
    emit("frp-propagation", best[1], [0.6, 0.15, 0.5, 0.15, 1.5], [1.0, 0.9, 1.0, 0.9],
         "polystyryl radical adds head-to-tail to two styrenes in turn", follow=True,
         toward={(0, "m10"): "m17", (1, "m10"): "m17", (2, "m18"): "m25", (3, "m18"): "m25"})   # follow: the waiting styrene must not set the final framing; each attacking lobe faces its CH2

# ---------------------------------------------------------------- 4 combination
if want("frp-termination-combination"):
    CH_B = "[CH3:41][CH:42](" + ph(43) + ")[CH2:49][CH:50]" + ph(51)   # C42's configuration comes from the product's coordinates
    # coupling of two planar radicals sets C10 and C50 at random, and chain B's penultimate C42 is atactic,
    # so every configuration is a real product; each is tried and the low-strain one whose rings do not stack
    # wins (it alternates the four rings across the extended backbone)
    PRODS = ["[CH3:1][C@@H:2](" + ph(3) + ")[CH2:9][C%sH:10](" % t10 + ph(11) + ")"
             "[C%sH:50](" % t50 + ph(51) + ")[CH2:49][C%sH:42](" % t42 + ph(43) + ")[CH3:41]"
             for t10 in ("@", "@@") for t50 in ("@", "@@") for t42 in ("@", "@@")]
    RINGS = lambda k: [(k, ("m%d" % n, "m%d" % (n + 2), "m%d" % (n + 4))) for n in (3, 11, 43, 51)]
    KW = dict(embers=[(1, "m10"), (1, "m50")],
              keys=[(k, "m" + n) for k, ids in ((0, "10 50 11 14 51 54 9 49"), (1, "10 50"), (2, "10 50 9 49 14 54")) for n in ids.split()]
                   + [(2, ("m10", "m50")), (2, ("m10", "m50"))],
              planes=RINGS(0) + RINGS(2) + [(k, ("m%d" % n, "m%d" % (n + 2), "m%d" % (n + 4))) for k in (0, 1, 2) for n in (11, 51)],  # every ring, the benzylic ones x2
              across=[(0, ("m10", "m50")), (1, ("m10", "m50"))],   # the radicals meet along their p orbitals: keep that line across the view
              horiz=[(1, ("m10", "m50")), (2, ("m10", "m50"))], wov=0.5)
    BBC = ["m1", "m2", "m9", "m10", "m50", "m49", "m42", "m41"]                     # the dead chain's backbone, end to end
    TORC = [tuple(BBC[k:k + 4]) for k in range(len(BBC) - 3)]
    best = None
    for seed, PROD in [(sd, pp) for pp in PRODS for sd in (1, 2, 3)]:
        pr = extended(PROD, seed, TORC); e = LAST_E                # extended, so neither chain folds onto its rings
        ra = derive(CHAIN, pr, free=["m10"], soft=ring(11), softer=1.6, conj=[("m9", "m10", "m11", "m12")])
        rb = derive(CH_B, pr, free=["m50"], soft=ring(51), softer=1.6, conj=[("m49", "m50", "m51", "m52")])
        pr = derive(PROD, merge(copy.deepcopy(ra), copy.deepcopy(rb)), free=["m10", "m50"], hfree=None, loose=0.8, soft=ring(11) + ring(51), softer=0.8, conj=TORC)   # restated from its reactants
        sts = [apart(ra, rb, "m10", "m50", 6.0), apart(ra, rb, "m10", "m50", 3.4), pr]
        n = contacts(sts, ignore=[{"m10", "m50"}])
        n += twist_penalty([(ra, "m9", "m10", "m11", "m12"), (rb, "m49", "m50", "m51", "m52")])
        n += 100 * (np.linalg.norm(P(pr, "m10") - P(pr, "m50")) > 1.59)   # restated product strained: skip this seed
        sc, sts = layout(sts, axis=P(pr, "m41") - P(pr, "m1"), tilts=(0,), sref=65, **KW)   # the dead chain along screen-x
        dev = max(180 - abs(torsion(sts[2], *t)) for t in TORC)
        print("combination C10/C50/C42", *[PROD.split(":%d]" % k)[0][-4:] for k in (10, 50, 42)], "seed", seed, "contacts", n, "E %.1f, backbone max %.0f deg from anti, score %.3f" % (e, dev, sc))
        sc -= 0.01 * n + 0.01 * e + 0.01 * max(0.0, dev - 8)
        if best is None or sc > best[0]: best = (sc, sts, PROD, seed)
    print("combination: chosen", best[2], "seed", best[3])
    # Every ring of an extended polystyrene chain lies across the chain (normals 0.94-1.0 along its axis,
    # measured), so a side view shows all four edge-on and a view down the chain stacks them. The view is
    # therefore solved on the dead chain: the benzylic rings as face-on as possible (twice their min |cos|
    # + half the min over all four rings), less twice the fraction of chain-A atoms drawn within 0.9 A of
    # a chain-B atom (approach and product) and twice the fraction of ring carbons drawn within 0.9 A of
    # any atom outside their ring, with the chain axis and C10-C50 at least 0.6 of their length on screen; the chain axis
    # then runs along screen-x.
    st = best[1][2]; Pc = lambda i: P(st, i)
    rc = [np.array([Pc("m%d" % (n + k)) for k in range(6)]) for n in (3, 11, 43, 51)]
    nr = [unit(np.cross(X[2] - X[0], X[4] - X[0])) for X in rc]
    bd, ax = unit(Pc("m50") - Pc("m10")), unit(Pc("m41") - Pc("m1"))
    lat = lambda u, v: np.linalg.norm(u - (u @ v) * v)
    fa, fb = fragments(best[1][0])
    def crowd(v):
        f = []
        for s_ in (best[1][0], st):
            a_, b_ = [np.array([P(s_, i) for i in fr]) for fr in (fa, fb)]
            a_, b_ = a_ - np.outer(a_ @ v, v), b_ - np.outer(b_ @ v, v)
            f.append((np.linalg.norm(a_[:, None] - b_[None], axis=2).min(1) < 0.9).mean())
        return np.mean(f)
    rids = [["m%d" % (n + k) for k in range(6)] for n in (3, 11, 43, 51)]
    hp = h_parents(st)
    others = [np.array([Pc(j) for j in st["atoms"] if j not in r and hp.get(j) not in r]) for r in rids]
    def stack(v):   # ring carbons drawn within 0.9 A of any atom outside the ring (its own H excepted)
        f = lambda X: X - np.outer(X @ v, v)
        return np.mean([(np.linalg.norm(f(X)[:, None] - f(O)[None], axis=2).min(1) < 0.9).mean() for X, O in zip(rc, others)])
    from scipy.spatial.transform import Rotation
    cand = [(2 * min(abs(nr[1] @ v), abs(nr[3] @ v)) + 0.5 * min(abs(n @ v) for n in nr) - 2 * crowd(v) - 2 * stack(v), v)
            for v in Rotation.random(6000, random_state=1).apply([0, 0, 1.0]) if lat(ax, v) >= 0.6 and lat(bd, v) >= 0.6]
    v = max(cand, key=lambda x: x[0])[1]
    print("combination view: benzylic rings |cos| %.2f %.2f, others %.2f %.2f, chain axis %.2f, C10-C50 %.2f on screen, crowding %.2f, ring stacking %.2f"
          % (abs(nr[1] @ v), abs(nr[3] @ v), abs(nr[0] @ v), abs(nr[2] @ v), lat(ax, v), lat(bd, v), crowd(v), stack(v)))
    xp = unit(ax - (ax @ v) * v); M = np.column_stack([xp, np.cross(v, xp), v]); T = np.column_stack(basis(CAM))
    cen = np.array([a[1:4] for a in st["atoms"].values()], float).mean(0)
    for s_ in best[1]: transform(s_, list(s_["atoms"]), T @ M.T, -(T @ M.T) @ cen)
    emit("frp-termination-combination", best[1], [0.9, 0.2, 1.6], [1.3, 1.1],
         "two polystyryl radicals couple head-to-head into one C-C bond", follow=True)   # the dead chain fills the final hold

# ---------------------------------------------------------------- 5 disproportionation (MMA)
if want("frp-termination-disproportionation"):
    EST = lambda c, o1, o2, m: "[C:%d](=[O:%d])[O:%d][CH3:%d]" % (c, o1, o2, m)
    A_R = "[CH3:1][C:2]([CH3:3])(" + EST(4, 5, 6, 7) + ")[CH2:8][C:9]([CH3:10])" + EST(11, 12, 13, 14)
    A_P = "[CH3:1][C:2]([CH3:3])(" + EST(4, 5, 6, 7) + ")[CH2:8][CH:9]([CH3:10])" + EST(11, 12, 13, 14)
    B_R = "[CH3:21][C:22]([CH3:23])(" + EST(24, 25, 26, 27) + ")[CH2:28][C:29]([CH3:30])" + EST(31, 32, 33, 34)
    B_P = "[CH3:21][C:22]([CH3:23])(" + EST(24, 25, 26, 27) + ")[CH2:28][C:29](=[CH2:30])" + EST(31, 32, 33, 34)
    def rot(axis, ang):
        axis = unit(axis); K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
        return np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * K @ K
    def turn(v, w):  # rotation taking unit v to unit w
        v, w = unit(v), unit(w); x = np.cross(v, w); s = np.linalg.norm(x)
        return np.eye(3) if s < 1e-9 else rot(x, np.arctan2(s, v @ w))
    VDW, CC = {"H": 1.1, "C": 1.7, "O": 1.52}, 3.2       # CC: C9(A)...C30(B) at the moment of transfer
    def closest(X, Y, skip):  # closest X-Y approach as a fraction of the van der Waals sum
        return min(np.linalg.norm(P(X, x) - P(Y, y)) / (VDW[X["atoms"][x][0]] + VDW[Y["atoms"][y][0]])
                   for x in X["atoms"] for y in Y["atoms"] if x not in skip and y not in skip)
    pairs = []
    for aseed in range(1, 5):   # product A and the radical A derived from it, in A's own frame
        aP0 = rename(embed(A_P, seed=aseed), "hm9-0", "m90")
        pairs.append((aseed, aP0, derive(A_R, aP0, free=["m9"], skip=["m90"])))
    top = {}
    for seed in range(1, 9):
      for hk in range(3):                                   # which of the three methyl H moves
        bR = rename(embed(B_R, seed=seed), "hm30-%d" % hk, "m90")
        u = unit(P(bR, "m90") - P(bR, "m30"))
        n29 = unit(np.cross(P(bR, "m28") - P(bR, "m29"), P(bR, "m31") - P(bR, "m29")))
        if abs(u @ n29) < 0.85: continue    # stereoelectronics: the C-H that breaks lies along the SOMO of C29
        for aseed, aP0, aR0 in pairs:
            R0 = turn(P(aP0, "m90") - P(aP0, "m9"), -u)
            for ang in np.radians(np.arange(0, 360, 15)):
                R = rot(u, ang) @ R0
                t = P(bR, "m30") + CC * u - R @ P(aR0, "m9")   # the radical's C9 (flattened, so 0.2 A behind the product's)
                aP, aR = copy.deepcopy(aP0), copy.deepcopy(aR0)
                for st in (aP, aR): transform(st, list(st["atoms"]), R, t)
                sc = min(closest(aR, bR, ("m9", "m30", "m90")), closest(aP, bR, ("m9", "m30", "m90")))
                if (seed, hk) not in top or sc > top[(seed, hk)][0]: top[(seed, hk)] = (sc, seed, hk, aseed, ang, aP, aR, copy.deepcopy(bR), u)
    # B's own conformer decides whether its new =CH2 can be seen: lay out the best-packed pair of each
    # (B seed, H) and keep the best layout
    best = None
    for sc, seed, hk, aseed, ang, aP, aR, bR, u in sorted(top.values(), key=lambda x: -x[0])[:8]:
        if sc < 1.0: continue                                              # nothing inside the van der Waals sum
        bP = derive(B_P, bR, free=["m29", "m30"], skip=["m90"])
        s1 = merge(copy.deepcopy(aR), copy.deepcopy(bR))                      # C9(A)...H-C30(B), C...C 3.2 A
        s0 = shift(merge(copy.deepcopy(aR), copy.deepcopy(bR)), "m9", 3.5 * u)
        s2 = merge(copy.deepcopy(aP), copy.deepcopy(bP))                      # H now on C9(A)
        s3 = shift(merge(copy.deepcopy(aP), copy.deepcopy(bP)), "m9", 2.5 * u)
        sts = [s0, s1, s2, s3]
        h30 = [h for h, p_ in h_parents(s3).items() if p_ == "m30"]          # the new =CH2 hydrogens
        ls, sts = layout(sts, embers=[(1, "m9"), (1, "m29")],
               across=[(1, ("m30", "m90")), (2, ("m9", "m90")), (3, ("m29", "m30"))], need=[(3, ("m29", "m30"), 0.35)],   # the new C=C within 20 deg of the image plane
               pneed=[(3, ("m28", "m29", "m30"), 0.75)],   # and its sp2 plane facing the camera, so both C=C sticks show
               planes=[(3, ("m28", "m29", "m30")), (3, ("m28", "m29", "m30")), (3, ("m31", "m32", "m33"))],   # the vinylidene and its ester face the camera
               keys=[(1, "m90"), (1, "m9"), (1, "m30"), (2, "m90"), (2, "m29"), (2, "m30"), (3, "m29"), (3, "m30"), (3, "m32"), (3, "m33"),
                     (3, ("m29", "m30"))] + [(3, h) for h in h30]
                    + 3 * [(1, "m90"), (2, "m90"), (1, ("m30", "m90")), (2, ("m9", "m90"))],   # the moving H matters most
               wov=0.3, axis=P(s1, "m30") - P(s1, "m9"), tilts=(0, 10, 20, 30, 40), sref=67, own_h=True)   # the H-transfer line along screen-x; the turn about it
                                                                                  # brings the new C29=C30 (roughly perpendicular) across the view
        print("disproportionation seeds", seed, hk, aseed, "angle", round(np.degrees(ang)), "closest contact %.2f x vdW sum, layout %.3f" % (sc, ls))
        if best is None or ls > best[0]: best = (ls, sts, seed, hk, aseed)
    print("disproportionation: chosen B seed %d, H %d, A seed %d" % best[2:])
    sts = best[1]
    emit("frp-termination-disproportionation", sts, [0.8, 0.2, 0.3, 1.6], [1.2, 0.9, 1.0],
         "PMMA radical A abstracts an alpha-methyl H from PMMA radical B: saturated end + CH2=C(CO2Me)CH2~ end",
         toward={(0, "m9"): "m90", (1, "m9"): "m90"})   # A's lobe faces the H it takes
