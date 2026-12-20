# Polyurethane formation from 4,4'-MDI, a short poly(tetramethylene oxide) diol and 1,4-butanediol: three clips.
#   py -3 scripts/blender/mech_pu.py <out_dir>            -> <out_dir>/pu-*.anim.json
#   py -3 scripts/blender/mech_pu.py <out_dir> --search   also repeats the layout search (slow: tens of minutes) and prints its best POSES
#
#   addition    an OH of the polyether diol adds across the C=N of one isocyanate while a butanediol relays the proton: it
#               gives its own H to N and takes the H of the attacking OH (ring of six: C, N, H, O, H, O)
#   capping     HO-[(CH2)4O]3-H + 2 MDI, one end after the other
#   extension   two isocyanate ends + one butanediol -> MDI-butanediol-MDI, the hard segment; each prepolymer's polyether is cut off after -O-(CH2)4-O-, its next two carbons dimmed
# In the last two the relay is a trimmed alcohol, HO-CH3 standing for the end of another diol. The addition is concerted: no
# state has a free proton, an ion or a radical. A direct O-to-N jump is not shown because calculations give that path little
# weight where alcohol is at hand (RWTH Aachen, publications.rwth-aachen.de/record/815216).
#
# Geometry, DFT: only the ten reacting atoms of each transition state (DFT_TS below), computed for phenyl isocyanate + 2 CH3OH
# in the gas phase with wB97X-3c: not for MDI, not for these diols, not in solvent. They are placed, never adjusted.
# Geometry, MMFF94: every other atom of those states and all atoms of all other states, with these restraints:
#   isocyanate        C-N 1.39, N=C 1.21, C=O 1.17 A, C-N=C 136.5, N=C=O 173 deg, as in phenyl isocyanate (its rotational spectrum
#                     and MP2/aug-cc-pVTZ coordinates: 1.399, 1.214, 1.178 A, 136.5, 172.8 deg; doi 10.1021/acs.jpca.8b11877)
#   urethane          C-N 1.35, C=O 1.21, C-O 1.35, aryl C-N 1.41 A, trans and flat: close to the averages of MDI-diol model
#                     crystals, 1.35 / 1.20 / 1.35 / 1.44 A (Blackwell & Nagarajan 1981, doi 10.1016/0032-3861(81)90199-3)
#   about to react    C...O 3.0 A: 3.03-3.18 A in computed complexes of PhNCO with methanol (PMC8747140; real.mtak.hu/221815)
# Colours: MDI blue, polyether amber, butanediol green; every hydrogen keeps the tint of the molecule it came from.
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem
from rdkit.Geometry import Point3D
from scipy.optimize import linear_sum_assignment
from scipy.spatial.transform import Rotation
import clip_check
from molecules import clip, save, fragments, ORDER

m_ = lambda n: "m%d" % n
unit = lambda v: v / np.linalg.norm(v)
CV = unit(np.array([0.32, -1.0, 0.18])); RIGHT = unit(np.cross(-CV, [0, 0, 1.0])); UP = np.cross(RIGHT, -CV)      # anim.py's camera
SCREEN = np.array([RIGHT, UP, CV])           # all layouts are made in the screen frame: x right, y up, z toward the camera

# ---- molecules ---------------------------------------------------------------
# Atom maps. MDI with base b: N b+1, C b+2, O b+3 (first group), ring b+4..9, CH2 b+10, ring b+11..16, N b+17, C b+18, O b+19.
# Link bonds are written as ring closures (%n), so a molecule keeps its text from state to state; moving H are mapped.
def group(b, link, h, first):                # an NCO group, or the urethane it becomes once linked
    n, c, o = (b + 1, b + 2, b + 3) if first else (b + 17, b + 18, b + 19)
    if link is None: return ("[O:%d]=[C:%d]=[N:%d]" if first else "[N:%d]=[C:%d]=[O:%d]") % ((o, c, n) if first else (n, c, o))
    return "[O:%d]=[C:%d]%%%d[N:%d]([H:%d])" % (o, c, link, n, h) if first else "[N:%d]([H:%d])[C:%d]%%%d=[O:%d]" % (n, h, c, link, o)
def mdi(b, one=(None, 0), two=(None, 0)):
    r = [b + k for k in range(4, 17)]
    return (group(b, *one, True) + "[c:%d]1[cH:%d][cH:%d][c:%d]([CH2:%d][c:%d]2[cH:%d][cH:%d][c:%d](" % (*r[:4], *r[6:10], r[10]) + group(b, *two, False)
            + ")[cH:%d][cH:%d]2)[cH:%d][cH:%d]1" % (*r[11:], *r[4:6]))
def end_o(o, link, h): return "[O:%d]" % o + ("%%%d" % link if link else "([H:%d])" % h)      # an OH, or the O of a urethane
def c4(b): return "".join("[CH2:%d]" % k for k in range(b, b + 4))

def named(smi):
    """RDKit molecule with explicit H, and its atom ids (as molecules.embed names them)."""
    ps = Chem.SmilesParserParams(); ps.removeHs = False
    m = Chem.AddHs(Chem.MolFromSmiles(smi, ps)); ids, hc = {}, {}
    for x in m.GetAtoms():
        if x.GetAtomMapNum(): ids[x.GetIdx()] = m_(x.GetAtomMapNum())
    for x in m.GetAtoms():
        if x.GetIdx() in ids: continue
        p = ids[x.GetNeighbors()[0].GetIdx()]; k = hc.get(p, 0); hc[p] = k + 1; ids[x.GetIdx()] = "h%s-%d" % (p, k)
    return m, [ids[k] for k in range(m.GetNumAtoms())]

ISO = {"CN": 1.39, "NC": 1.21, "CO": 1.17, "CNC": 136.5, "NCO": 173.0}
URE = {"CN": 1.41, "NC": 1.35, "CO": 1.21, "OC": 1.35, "CNC": 126.0, "NCO": 126.0, "NCOx": 109.5}

def groups_of(m, ids):
    """(aryl C, N, C, O, alcohol O or None, H or None) of every isocyanate and urethane."""
    out = []
    for hit in m.GetSubstructMatches(Chem.MolFromSmarts("cNC=O")) + m.GetSubstructMatches(Chem.MolFromSmarts("cN=C=O")):
        nb = [x.GetIdx() for x in m.GetAtomWithIdx(hit[2]).GetNeighbors() if x.GetIdx() not in hit]
        h = [x.GetIdx() for x in m.GetAtomWithIdx(hit[1]).GetNeighbors() if x.GetSymbol() == "H"]
        out.append((*hit, nb[0] if nb else None, h[0] if h else None))
    return out

# The transition state, the only DFT geometry here: wB97X-3c, gas phase, phenyl isocyanate + 2 CH3OH through the ring of six.
# These ten atoms go into every clip exactly as computed, or as their mirror image, which is the same structure.
DFT_TS = np.array([
    (  -3.3575,    0.2927,   -1.5074),   # C ring C on N
    (  -2.9237,    0.2950,   -2.8407),   # N N
    (  -1.9124,    1.0018,   -3.2263),   # C C
    (  -1.1173,    1.7868,   -2.7978),   # O O of C=O
    (  -1.0256,    1.6217,   -5.5313),   # C C on the attacking O
    (  -1.7180,    0.6797,   -4.7199),   # O attacking O
    (  -2.6186,    0.1480,   -5.1162),   # H its H
    (  -4.8749,    0.1728,   -5.5574),   # C C on the relay O
    (  -3.7323,   -0.5227,   -5.0901),   # O relay O
    (  -3.6417,   -0.3972,   -4.0640),   # H its H
])
DFT_LEN = {(1, 2): 1.293, (2, 3): 1.197, (2, 5): 1.540, (5, 6): 1.118, (6, 8): 1.300, (8, 9): 1.038, (9, 1): 1.578}      # rows of DFT_TS: A
# bond orders to draw there: Pauling's n = exp((r0 - r) / 0.3). N=C is 1.49 and not 1.5, which anim.py draws as an aromatic bond.
TS_ORDER = {(1, 2): 1.49, (2, 3): 2, (2, 5): 0.6, (5, 6): 0.6, (6, 8): 0.35, (8, 9): 0.75, (9, 1): 0.2}

def settle(smi, start, dist=(), angles=(), keep=0.25, relay=(), site=None, flat=(), fixed=(), again=1):
    """MMFF94 minimum nearest to the positions `start` {id: xyz}: isocyanates and urethanes held at the values above,
    dist (a, b, d) and angles (a, b, c, deg) too; heavy atoms stay within `keep` A of the start, those in `relay`, with their C-H, within 0.35 A;
    everything more than 8 A from atom `site`, the H of an OH too, stays where it is.
    flat: four atoms held anti and in one plane (the OH comes in beside the N, in the plane of the bent aryl-N=C).
    fixed: atoms that do not move at all. Done twice, the second time held to the places found first: that takes out the strain of being held."""
    m, ids = named(smi); inv = {n: k for k, n in enumerate(ids)}; assert set(ids) == set(start), set(ids) ^ set(start)
    cf = Chem.Conformer(m.GetNumAtoms())
    for k, n in enumerate(ids): cf.SetAtomPosition(k, Point3D(*map(float, start[n])))
    m.AddConformer(cf, assignId=True); Chem.SanitizeMol(m)
    ff = AllChem.MMFFGetMoleculeForceField(m, AllChem.MMFFGetMoleculeProperties(m), ignoreInterfragInteractions=False); ff.Initialize()
    D = lambda a, b, d, k=2e4: ff.MMFFAddDistanceConstraint(a, b, False, d, d, k)
    A = lambda a, b, c, x: ff.MMFFAddAngleConstraint(a, b, c, False, x, x, 500.0)
    T = lambda a, b, c, d, x: ff.MMFFAddTorsionConstraint(a, b, c, d, False, x - 2, x + 2, 100.0)
    held = {tuple(a[:3]): a[3] for a in angles}
    for ar, n, c, o, ox, h in groups_of(m, ids):
        if ids[n] in fixed: continue         # a restraint on fixed atoms only adds a huge constant, and the minimiser then stops too early
        g = ISO if ox is None else URE; at = (ids[n], ids[c]); D(ar, n, g["CN"]); D(n, c, g["NC"]); D(c, o, g["CO"])
        A(ar, n, c, held.get((ids[ar], *at), g["CNC"])); A(n, c, o, held.get((*at, ids[o]), g["NCO"]))
        if ox is None: T(ar, n, c, o, 0.0 if (*at, ids[o]) in held else 180.0)      # under attack the C=O bends away from the incoming O
        else: D(c, ox, g["OC"]); A(n, c, ox, g["NCOx"]); T(ar, n, c, ox, 180.0); T(ar, n, c, o, 0.0); T(h, n, c, ox, 0.0)
    for a, b, d in dist: D(inv[a], inv[b], d, 1000.0)
    for a, b, c, x in angles: A(inv[a], inv[b], inv[c], x)
    if flat: T(*(inv[x] for x in flat), 180.0)
    for o, h in m.GetSubstructMatches(Chem.MolFromSmarts("[O][H]")):
        if ids[o] not in fixed: D(o, h, 0.97)
    for k, n in enumerate(ids):
        idle = site and np.linalg.norm(start[n] - start[site]) > 8
        if (idle and n[0] == "m") or m.GetAtomWithIdx(k).GetSymbol() != "H" or (n in relay and n[0] == "h"): ff.MMFFAddPositionConstraint(k, 0.05 if idle else 0.35 if n in relay else keep, 50.0)
    for n in fixed: ff.AddFixedPoint(inv[n])
    for _ in range(20):
        if ff.Minimize(maxIts=5000) == 0: break
    q = m.GetConformer().GetPositions()
    for x in m.GetAtoms():                   # the hydrogens of one carbon are alike: each keeps the name of the one it stands nearest to
        h = [y.GetIdx() for y in x.GetNeighbors() if y.GetSymbol() == "H" and ids[y.GetIdx()][0] == "h"]
        if len(h) > 1:
            k, j = linear_sum_assignment(np.linalg.norm(q[h][:, None] - np.array([start[ids[y]] for y in h])[None], axis=2))
            q[np.array(h)[j]] = q[np.array(h)[k]]
    if again: return settle(smi, dict(zip(ids, q)), dist, angles, keep, relay, site, flat, fixed, again - 1)
    return {"atoms": {n: [m.GetAtomWithIdx(k).GetSymbol(), *q[k]] for k, n in enumerate(ids)},
            "bonds": [[ids[b.GetBeginAtomIdx()], ids[b.GetEndAtomIdx()], ORDER[b.GetBondType()]] for b in m.GetBonds()], "radicals": [], "charges": {}}

pos_of = lambda st: {i: np.array(v[1:4]) for i, v in st["atoms"].items()}

# ---- the finished product of each clip, and its layout --------------------------
# Every clip is built backwards from its last state: that molecule is laid out once, and the states before it are its
# pieces, each the nearest minimum to the one after, so nothing moves on screen that the chemistry does not move.
A, B, FREE = 0, 100, (None, 0)               # bases of the two MDI; a group that has not reacted
def smiles(name, done):
    """The clip's molecules once `done` of its isocyanate groups have reacted."""
    a, b = done > 0, done > 1
    if name == "addition":
        return ".".join([mdi(A, (91, 71) if a else FREE), end_o(31, 91 * a, 70) + c4(32) + "[O:36]" + c4(37) + "[O:41][H:72]",
                         end_o(51, 0, 70 if a else 71) + c4(52) + "[O:56][H:73]"])
    relays = [end_o(61, 0, 70 if a else 71) + "[CH3:62]", end_o(161, 0, 170 if b else 171) + "[CH3:162]"]
    if name == "capping":
        return ".".join([mdi(A, (91, 71) if a else FREE), end_o(31, 91 * a, 70) + c4(32) + "[O:36]" + c4(37) + "[O:41]" + c4(42) + end_o(46, 92 * b, 170),
                         mdi(B, (92, 171) if b else FREE)] + relays)
    return ".".join([mdi(A, (93, 80), (91, 71) if a else FREE), "[O:31]%93" + c4(32) + "[O:36][CH2:37][CH3:38]", end_o(51, 91 * a, 70) + c4(52) + end_o(56, 92 * b, 170),
                     mdi(B, (92, 171) if b else FREE, (94, 180)), "[O:131]%94" + c4(132) + "[O:136][CH2:137][CH3:138]"] + relays)
SMI = {"addition": smiles("addition", 1), "capping": smiles("capping", 2), "extension": smiles("extension", 2)}
def run(*ids): return [(*ids[k:k + 4], "c") for k in range(len(ids) - 3)]
def rings(b):                                # the turns of an MDI's urethanes against its rings, and of the rings about its CH2
    return [(b + 2, b + 1, b + 4, b + 5, "n"), (b + 6, b + 7, b + 10, b + 11, "r"), (b + 7, b + 10, b + 11, b + 12, "r"), (b + 13, b + 14, b + 17, b + 18, "n")]
def tail(c, o, *rest): return [(c, o, rest[0], rest[1], "e")] + run(o, *rest)         # a chain from the urethane carbon c on
def relay(n, ha, o): return [(n, ha, o, o + 1, "f")]      # its turn about the hydrogen bond, measured from N: O-H...O is straight
TORS = {"addition": rings(A) + tail(2, 31, *range(32, 42)) + relay(1, 70, 51) + [(70, 51, 52, 53, "c")] + run(*range(51, 57)),
        "capping": rings(A) + tail(2, 31, *range(32, 47)) + [(44, 45, 46, B + 2, "e")] + rings(B) + relay(1, 70, 61) + relay(B + 1, 170, 161),
        "extension": rings(A) + tail(2, 31, *range(32, 39)) + tail(A + 18, 51, *range(52, 57)) + [(54, 55, 56, B + 2, "e")] + rings(B)
                     + tail(B + 18, 131, *range(132, 139)) + relay(17, 70, 61) + relay(B + 1, 170, 161)}
WELL = {"c": (180, 65, -65), "e": (180, 88, -88), "n": (0, 180), "r": (60, -60, 120, -120), "f": (0, 90, 180, 270)}
SLACK = {"c": 12, "e": 12, "n": 35, "r": 30, "f": 45}          # how far (deg) a torsion may sit from its well
# per clip: the atom that stays put, and the reactions: N, C, O of the NCO; O and H that attack; the H that N receives and the relay's O
CORE = {"addition": (1, [(1, 2, 3, 31, 70, 71, 51)]), "capping": (38, [(1, 2, 3, 31, 70, 71, 61), (101, 102, 103, 46, 170, 171, 161)]),
        "extension": (53, [(17, 18, 19, 51, 70, 71, 61), (101, 102, 103, 56, 170, 171, 161)])}
num = lambda i: int(i[1:] if i[0] == "m" else i[2:].split("-")[0])
def ten_of(site):
    """The atoms of a reaction, (N, C, O, attacking O, its H, the H that N receives, relay O), in the order of DFT_TS."""
    n, c, o, ox, ha, hn, r = [num(x) if isinstance(x, str) else x for x in site]
    return [m_(x) for x in (n + (3 if n % 100 == 1 else -3), n, c, o, ox + (1 if ox in (31, 51) else -1), ox, ha, r + 1, r, hn)]
def home(name, i):
    """The starting molecule an atom came with: MDI "A" or "B" (in the extension with its polyether), diol "D", relay "R" or "S"."""
    n = num(i); k = n % 100; two = n >= B
    if name == "addition": return "A" if n < 30 else "D" if n < 50 or n in (70, 72) else "R"
    if k in (61, 62, 71): return "S" if two else "R"
    if k == 70 or (30 < n < 50 if name == "capping" else 50 < n < 60): return "D"
    return "B" if two else "A"
def tail_end(name, i): return name == "extension" and 31 < num(i) % 100 < 50      # the polyether of a prepolymer past its urethane: it may leave the frame

def base(name):
    """The product with sound bond lengths and angles, in any conformation, each relay hydrogen-bonded to the urethane it made."""
    m, ids = named(SMI[name]); AllChem.EmbedMolecule(m, randomSeed=3); AllChem.MMFFOptimizeMolecule(m, maxIters=5000)
    X = pos_of(settle(SMI[name], dict(zip(ids, m.GetConformer().GetPositions())), keep=9.0))
    for n, _, _, ox, ha, hn, o in [map(m_, g) for g in CORE[name][1]]:        # the relay: its O in the urethane's plane, 2.95 A from N, its H at the new C-O
        g = [i for i in ids if home(name, i) == home(name, o) and i != hn] + [ha]; to = X[n] + 2.95 * unit(X[hn] - X[n])
        R_ = Rotation.align_vectors([unit(X[ox] - to)], [unit(X[ha] - X[o])])[0].as_matrix(); o0 = X[o].copy()
        for i in g: X[i] = to + R_ @ (X[i] - o0)
    return X

def dihedral(p, q, r, s):
    b0, b1, b2 = p - q, unit(r - q), s - r; v, w = b0 - (b0 @ b1) * b1, b2 - (b2 @ b1) * b1
    return np.degrees(np.arctan2(np.cross(b1, v) @ w, v @ w))

class Layout:
    """Turns a vector (torsions of TORS, then a view quaternion) into atom positions in the screen frame, and scores how well they read."""
    def __init__(s, name):
        s.name = name; X = base(name); m, s.ids = named(SMI[name]); n = len(s.ids); ix = s.ix = {i: k for k, i in enumerate(s.ids)}
        s.X0 = np.array([X[i] for i in s.ids]); s.el = [a.GetSymbol() for a in m.GetAtoms()]; s.who = np.array(["ABDRS".index(home(name, i)) for i in s.ids]); s.fit = [not tail_end(name, i) for i in s.ids]
        adj = {k: set() for k in range(n)}
        for b in m.GetBonds(): p, q = b.GetBeginAtomIdx(), b.GetEndAtomIdx(); adj[p].add(q); adj[q].add(p)
        s.bonds = [(p, q) for p in adj for q in adj[p] if p < q]
        for _, _, _, ox, ha, _, _ in CORE[name][1]: adj[ix[m_(ox)]].add(ix[m_(ha)]); adj[ix[m_(ha)]].add(ix[m_(ox)])      # the hydrogen bond that carries a relay
        root = ix[m_(CORE[name][0])]; s.tors = []
        for a, b, c, d, kind in TORS[name]:
            q = [ix[m_(x)] for x in (a, b, c, d)]; seen, todo = {q[1], q[2]}, [q[2]]
            while todo:
                for k in adj[todo.pop()]:
                    if k not in seen: seen.add(k); todo.append(k)
            side = seen - {q[1]}; flip = root in side
            s.tors.append((q, np.array(sorted(set(range(n)) - side if flip else side)), -1 if flip else 1, kind))
        s.n = len(s.tors); s.kinds = [t[3] for t in s.tors]
        bdo, rest = {"addition": (0.8, 0.5), "capping": (0.1, 0.1), "extension": (1.5, 0.1)}[name]       # gauche turns cost a little; the butanediol stays open
        s.bend = [0.0 if t[4] not in "ce" else bdo if t[1] in (51, 52, 53, 54, 70) else rest for t in TORS[name]]
        hop = np.full((n, n), 9)
        for k in range(n):
            front = {k}; hop[k, k] = 0
            for d in range(1, 5): front = {y for x in front for y in adj[x] if hop[k, y] == 9 and y != k}; hop[k, list(front)] = d
        passed = {m_(x) for g in CORE[name][1] for x in g[4:6]}; moving = np.array([i in passed for i in s.ids])
        I, J = np.triu_indices(n, 1); ok = ~moving[I] & ~moving[J]; s.I, s.J = I, J = I[ok], J[ok]
        h = np.array([e == "H" for e in s.el]); s.heavy = ~h; nh = h[I].astype(int) + h[J]; r = np.where(h, 0.20, 0.30); hp = hop[I, J]
        s.rr = np.where(hp == 1, 0.42, r[I] + r[J] + 0.12); s.w = np.array([1.0, 0.7, 0.5])[nh] * np.where(hp == 1, 0.5, np.where(hp == 2, 0.4, 1.0))
        core = {ix[m_(x)] for g in CORE[name][1] for x in g}; react = np.array([k in core for k in range(n)])
        os_ = np.array([k in {ix[m_(g[q])] for g in CORE[name][1] for q in (3, 6)} for k in range(n)]); own = (hp == 1) & (nh == 0) & (os_[I] | os_[J])
        s.rr = np.where(own, 0.85, s.rr); s.w = np.where(own, 4.0, s.w)                  # an O that hands over or takes a hydrogen is never hidden by its own carbon
        s.rr = np.where((s.who[I] > 2) & (s.who[J] > 2) & (s.who[I] != s.who[J]), 1.6, s.rr)      # nor do the two relays end up on each other
        s.far = (hp > 3) & ~(react[I] & react[J]); s.lim = np.array([3.4, 2.75, 2.2])[nh]
        s.key = np.where((react[I] ^ react[J]) & (hp > 2), 3.0, 1.0) * np.where((s.who[I] != s.who[J]) & ((s.who[I] > 2) | (s.who[J] > 2)), 4.0, 1.0)
        hb = s.bonds; s.S = np.array(hb); P, Q = np.triu_indices(len(hb), 1); ok = [not set(hb[p]) & set(hb[q]) for p, q in zip(P, Q)]; s.cp, s.cq = P[ok], Q[ok]
        s.cw = np.array([1.5 if all(s.heavy[x] for x in (*hb[p], *hb[q])) else 0.4 for p, q in zip(s.cp, s.cq)])        # sticks that cross on screen
    def place(s, v):
        X = s.X0.copy()
        for (q, side, sg, _), want in zip(s.tors, v):
            d = np.radians((want - dihedral(*X[q])) * sg); u = unit(X[q[2]] - X[q[1]]); Y = X[side] - X[q[1]]
            X[side] = X[q[1]] + Y * np.cos(d) + np.cross(u, Y) * np.sin(d) + np.outer(Y @ u, u) * (1 - np.cos(d))
        n, c, o = (X[s.ix[m_(CORE[s.name][1][0][k])]] for k in (0, 1, 3)); x = unit(o - n); z = unit(np.cross(x, c - n))
        return (X - c) @ (Rotation.from_quat(v[s.n:]).as_matrix() @ np.array([x, np.cross(z, x), z])).T      # the view is measured from the first urethane
    def shifts(s, X):
        """How far each starting molecule stands off in every state: one {piece: vector} per state."""
        p = lambda k: X[s.ix[m_(k)]]; a, up = [], []
        for n, c, _, ox, _, _, o in CORE[s.name][1]: a.append(unit(p(c) - p(ox))); up.append(unit(p(o) - (p(n) + p(ox)) / 2))
        if s.name == "addition": a, up = -a[0], up[0]; return [{"D": 4.2 * a, "R": 2.6 * up}, {"D": 1.65 * a, "R": 0.8 * a}, {"D": 0.2 * a, "R": 0.1 * a}, {}, {"R": 1.8 * up}]
        (a, b), (u, v) = a, up                   # apart, contact, transition state, urethane; then contact, transition state, urethane at the other end
        return [{"A": 2.9 * a, "B": 2.9 * b, "R": 0.8 * a + 2.2 * u, "S": 0.8 * b + 2.4 * v}, {"A": 1.65 * a, "B": 2.7 * b, "R": 0.8 * a + 0.2 * u, "S": 0.8 * b + 2.1 * v},
                {"A": 0.2 * a, "B": 2.6 * b, "R": 0.1 * a, "S": 0.8 * b + 1.95 * v}, {"B": 2.5 * b, "S": 0.8 * b + 1.8 * v}, {"B": 1.65 * b, "R": 1.5 * u, "S": 0.8 * b + 0.2 * v},
                {"B": 0.2 * b, "R": 1.65 * u, "S": 0.1 * b}, {"R": 1.8 * u, "S": (0.45 if s.name == "capping" else 0.0) * v}]      # in the capping the last relay backs off from the polyol
    def __call__(s, v, parts=False):
        X = s.place(v); sh = s.shifts(X); sh = sh if s.name == "addition" else sh[::3]; n = len(sh)
        st = np.array([X + np.array([d.get(h, np.zeros(3)) for h in "ABDRS"])[s.who] for d in sh]); d = st[:, s.I] - st[:, s.J]; q = d * d; flat = q[..., 0] + q[..., 1]
        k, p = np.nonzero(flat < s.rr ** 2); lie = 1.5 * ((1 - np.sqrt(flat[k, p]) / s.rr[p]) * s.w[p] * s.key[p]).sum() / n      # atoms on top of each other on screen
        e = np.concatenate([q.sum(-1), (((d[1:] + d[:-1]) / 2) ** 2).sum(-1)]); k, p = np.nonzero((e < s.lim ** 2) & s.far); g = np.sqrt(e[k, p])
        hit = 6 * (s.lim[p] - g).sum() / len(e) + 8 * (g < 1.7).sum()                                                      # and in space, half-way too
        a, b = st[:, s.S[:, 0], :2], st[:, s.S[:, 1], :2]; 
        cr = lambda p, q, r: (q[..., 0] - p[..., 0]) * (r[..., 1] - p[..., 1]) - (q[..., 1] - p[..., 1]) * (r[..., 0] - p[..., 0])
        a0, b0, a1, b1 = a[:, s.cp], b[:, s.cp], a[:, s.cq], b[:, s.cq]
        cross = (((cr(a0, b0, a1) * cr(a0, b0, b1) < 0) & (cr(a1, b1, a0) * cr(a1, b1, b0) < 0)) @ s.cw).sum() / n
        X_ = st[:, s.fit]; size = max((np.ptp(X_[..., 0]) / 2 + 0.65) * 1.07 * 9 / 16, (np.ptp(X_[..., 1]) / 2 + 0.65) * 1.16)        # anim.py's frame, half its height
        face, p = 0.0, lambda k: X[s.ix[m_(k)]]
        for na, c, o, ox, *_ in CORE[s.name][1]: z = abs(unit(np.cross(p(na) - p(c), p(ox) - p(c)))[2]); face += 12 * (max(0, 0.80 - z) + max(0, z - 0.94))
        for b_ in (A, B):
            for r in ((4, 6, 8), (11, 13, 15)):
                if m_(b_ + r[0]) in s.ix: face += 8 * max(0, 0.45 - abs(unit(np.cross(p(b_ + r[1]) - p(b_ + r[0]), p(b_ + r[2]) - p(b_ + r[0])))[2]))
        for n_, o in ((1, 3), (17, 19), (B + 1, B + 3), (B + 17, B + 19)):              # no isocyanate seen end-on
            if m_(n_) in s.ix: face += 4 * max(0, 1.7 - np.hypot(*(p(n_) - p(o))[:2]))
        face += 0.15 * np.ptp(X[:, 2])                                                 # and nothing so deep that it looks small
        bend = sum(b for b, x in zip(s.bend, v) if abs(x) < 120)
        c = (lie, hit, cross, {"addition": 1.3, "capping": 1.7, "extension": 4.0}[s.name] * size, face, bend); return c if parts else sum(c)

def search(job):
    """Simulated annealing over the torsions and the view; with a starting vector, a cooler walk from there."""
    name, seed, steps, *start = job; L = Layout(name); g = np.random.default_rng(seed); slack = np.array([SLACK[k] for k in L.kinds])
    vec = lambda w, e, q: np.r_[w + e, q / np.linalg.norm(q)]; best = None
    if start:
        v = np.array(start[0]); gap = lambda x, w: (x - w + 180) % 360 - 180; w = np.array([min(WELL[k], key=lambda y: abs(gap(x, y))) for k, x in zip(L.kinds, v)], float)
        e = np.clip(gap(v[:L.n], w), -slack, slack); q = v[L.n:]; best = (L(vec(w, e, q)), w, e, q)
    for _ in range(0 if start else 40):
        w = np.array([g.choice(WELL[k], p=[0.6, 0.2, 0.2] if k in "ce" else None) for k in L.kinds], float); e = np.zeros(L.n); q = g.normal(size=4); c = L(vec(w, e, q))
        if best is None or c < best[0]: best = (c, w, e, q)
    c, w, e, q = best; hot = 0.3 if start else 1.0
    for n in range(steps):
        f = hot * (1 - n / steps); T = 2.5 * f * f + 1e-3; w1, e1, q1 = w.copy(), e.copy(), q / np.linalg.norm(q)
        if g.random() < 0.3 * f + 0.03: k = g.integers(L.n); w1[k] = g.choice(WELL[L.kinds[k]])
        if g.random() < 0.7: e1 = np.clip(e1 + g.normal(size=L.n) * slack * (0.05 + 0.5 * f) * (g.random(L.n) < 0.2), -slack, slack)
        if g.random() < 0.6: q1 = q1 + g.normal(size=4) * (0.01 + 0.4 * f * f)
        c1 = L(vec(w1, e1, q1))
        if c1 < c or g.random() < np.exp((c - c1) / T): c, w, e, q = c1, w1, e1, q1
        if c < best[0]: best = (c, w, e, q)
    return name, float(best[0]), [round(float(x), 3) for x in vec(*best[1:])]

# ---- states ------------------------------------------------------------------
POSES = {     # the torsions of TORS in order, then the view; chosen by eye among the best few that --search finds
 'addition': [215.0, -49.645, 131.389, 185.585, 182.575, 177.17, 63.027, 171.366, 186.516, 168.137, 184.957, 182.078, 180.362, -109.833, 168.0, 183.172, 168.112, 178.432, 0.914, 0.251, -0.246, 0.201],
 'capping': [-35.0, 59.813, -86.928, -33.111, 94.056, 189.81, 71.429, 169.931, 189.836, -77.0, 189.027, 184.379, 168.0, 185.414, 172.161, 77.0, 192.0, -58.89, 168.106, 215.0, 59.22, 90.0, 160.636, 105, -105, -0.306, 0.079, 0.348, 0.883],
 'extension': [35.0, -86.167, 132.256, 35.0, 183.072, 71.569, 184.152, 74.169, 168.127, 185.349, 187.624, 68.619, 171.104, 69.622, 173.909, 215.0, 50.97, 82.506, 215.0, 178.963, 179.925, 184.892, 168.713, 191.948, 169.244, 271.447, 272.958, 0.9116, -0.2639, -0.3049, -0.08],
}
def build(name):
    L = Layout(name); X = L.place(np.array(POSES[name])); sh = L.shifts(X); X = dict(zip(L.ids, X)); relay = [i for i in L.ids if home(name, i) in "RS"]
    def moved(Y, k, j):                      # positions of state j, its molecules standing where state k wants them
        return {i: x + sh[k].get(home(name, i), 0) - sh[j].get(home(name, i), 0) for i, x in Y.items()}
    def slid(st, k, j):                      # the same, for finished geometry: every molecule of st moves as one piece
        X_ = pos_of(st); out = {}
        for fr in fragments(st):
            h = home(name, next(i for i in fr if st["atoms"][i][0] == "C")); v = sh[k].get(h, 0) - sh[j].get(h, 0); out.update({i: X_[i] + v for i in fr})
        return dict(st, atoms={i: [v[0], *out[i]] for i, v in st["atoms"].items()})
    sites = [[m_(x) for x in g] for g in CORE[name][1]]
    def unreacted(st, done, k, j, site, co, hb, angles=()):    # one reaction back: both O-H whole again, the NCO linear, C...O and the two H...O/N held
        n, c, o, ox, ha, hn, r = site; Y = moved(pos_of(st), k, j)
        u = Y[ox] - Y[n]; d = np.linalg.norm(u); u = u / d; w = Y[r] - Y[n]; w = unit(w - (w @ u) * u)
        p, q = hb[1] + 0.93, hb[0] + 0.93; t = (d * d + p * p - q * q) / (2 * d)
        go = Y[n] + t * u + max(p * p - t * t, 0.5) ** 0.5 * w - Y[r]                # the relay moves over whole, to where its O is one hydrogen bond from N and from the other O
        Y.update({i: Y[i] + go for i in relay if home(name, i) == home(name, r)})
        Y[ha] = Y[ox] + 0.97 * unit(Y[r] - Y[ox]); Y[hn] = Y[r] + 0.97 * unit(Y[n] - Y[r])
        return settle(smiles(name, done), Y, [(c, ox, co), (ha, r, hb[0]), (hn, n, hb[1])], angles, keep=0.4, relay=relay, site=c,
                      flat=(m_(num(n) + (3 if num(n) % 100 == 1 else -3)), n, c, ox))
    def crossing(st, done, k, j, site):      # the transition state on the way to st: ten atoms as in DFT_TS, laid over the ones st has, and MMFF94 for the rest
        ten = ten_of(site); Y = moved(pos_of(st), k, j); T = np.array([Y[i] for i in ten]); w = np.array([1.0 if home(name, i) in sh[k - 1] else 3.0 for i in ten])
        mid = lambda P: (w[:, None] * P).sum(0) / w.sum(); fits = [(*Rotation.align_vectors(T - mid(T), D - mid(D), weights=w), D) for D in (DFT_TS, DFT_TS * [1, 1, -1])]
        turn, off, D = min(fits, key=lambda f: f[1]); D = turn.apply(D - mid(D)) + mid(T); print("  state %d: DFT atoms laid over the urethane, weighted rms %.2f A" % (k, off / w.sum() ** 0.5))
        for h in {home(name, i) for i in ten} & set(sh[k - 1]):                 # a molecule that has just come in stands where its DFT atoms are
            by = np.mean([D[q] - T[q] for q in (0, 1, 2, 3, 4, 5, 7, 8) if home(name, ten[q]) == h], axis=0); Y.update({i: x + by for i, x in Y.items() if home(name, i) == h})
        Y.update(zip(ten, D)); out = settle(smiles(name, done), Y, keep=0.4, relay=relay, site=ten[2], fixed=ten, again=5)
        part = [[ten[p], ten[q], o] for (p, q), o in TS_ORDER.items()]; half = [set(b[:2]) for b in part]
        out["bonds"] = [b for b in out["bonds"] if set(b[:2]) not in half] + part; return out
    bound = [(ha, ox, 1.95) for _, _, _, ox, ha, _, _ in sites] + [(hn, r, 1.95) for _, _, _, _, _, hn, r in sites]
    last = settle(SMI[name], X, bound, relay=relay)
    if name == "addition":
        s2 = crossing(last, 0, 2, 3, sites[0]); s1 = unreacted(s2, 0, 1, 2, sites[0], 3.0, (1.85, 2.0)); return [slid(s1, 0, 1), s1, s2, last, slid(last, 4, 3)]
    sh.append({}); s6 = slid(last, 6, -1); s5 = crossing(s6, 1, 5, 6, sites[1]); s4 = unreacted(s5, 1, 4, 5, sites[1], 3.0, (1.85, 2.0))
    spent = [i for i in relay if home(name, i) == "R" and i != sites[0][5]] + [sites[0][4]]
    for st, k in ((s5, 5), (s4, 4)): st["atoms"].update({i: slid(s6, k, 6)["atoms"][i] for i in spent})      # the relay of the first reaction leaves as it stood there
    s3 = slid(s4, 3, 4); s2 = crossing(s3, 0, 2, 3, sites[0]); s1 = unreacted(s2, 0, 1, 2, sites[0], 3.0, (1.85, 2.0)); return [slid(s1, 0, 1), s1, s2, s3, s4, s5, s6]

# ---- self-check ----------------------------------------------------------------
# bonds clip_check.py has no range for yet: the C-N of a urethane (to C=O and to the ring) and the N=C=O of an isocyanate
clip_check.LEN.update({("C-N", 1): (1.33, 1.50), ("C-N", 2): (1.19, 1.24), ("C-O", 2): (1.16, 1.24)})
def angle(X, a, b, c): return np.degrees(np.arccos(unit(X[a] - X[b]) @ unit(X[c] - X[b])))
def near(st):                                # the closest pairs that are not bonded, for the message
    X = pos_of(st); link = {frozenset(b[:2]) for b in st["bonds"]}; I = list(X)
    return sorted((round(float(np.linalg.norm(X[p] - X[q])), 2), p, q) for k, p in enumerate(I) for q in I[:k] if {p, q} not in link and np.linalg.norm(X[p] - X[q]) < 1.6)
def check(name, sts, c):
    stage = [[next((b[2] for b in st["bonds"] if set(b[:2]) == {m_(g[1]), m_(g[3])}), 0) for g in CORE[name][1]] for st in sts]      # order of each C-O bond: 0, 0.6 or 1
    assert stage == ([[0], [0], [0.6], [1], [1]] if name == "addition" else [[0, 0], [0, 0], [0.6, 0], [1, 0], [1, 0], [1, 0.6], [1, 1]]), stage
    rep = clip_check.audit(c); bad = [f for f in rep["failures"] if not (": valence" in f and 0.6 in stage[int(f.split()[1][:-1])])]      # half-made bonds do not add up to whole valences
    assert not bad, (name, bad); assert not any(st["radicals"] or st["charges"] for st in sts), name
    pair = {frozenset(map(m_, g[4:6])) for g in CORE[name][1]}                       # the two H on their way stand 1.57 A apart in the transition state
    assert [len(fragments(st)) for st in sts] == ([3, 3, 1, 2, 2] if name == "addition" else [5, 5, 3, 4, 4, 2, 3]), name
    for k, st in enumerate(sts):
        X = pos_of(st); D = lambda p, q: np.linalg.norm(X[p] - X[q]); n_ = [q for q in near(st) if frozenset(q[1:]) not in pair]; assert not n_, (name, k, "clash", n_)
        for g, done in zip(CORE[name][1], stage[k]):
            ar, n, c_, o, cx, ox, ha, cr, r, hn = ten = ten_of(g); tw = abs(dihedral(X[ar], X[n], X[c_], X[ox])); cnc, nco = angle(X, ar, n, c_), angle(X, n, c_, o)
            print("  state %d %-10s  aryl-N %.3f  N-C %.3f  C=O %.3f  C-N-C %.1f  N-C-O %.1f  C..O %.3f  N-C..O %.0f  Ar-N-C..O %.0f  attacker's H to its O %.3f, to the relay %.3f;  relay's H to its O %.3f, to N %.3f" % (
                  k, {0: "isocyanate", 0.6: "DFT TS", 1: "urethane"}[done], D(ar, n), D(c_, n), D(c_, o), cnc, nco, D(c_, ox), angle(X, n, c_, ox), tw, D(ha, ox), D(ha, r), D(hn, r), D(hn, n)))
            to = {h: {(y if x == h else x): q for x, y, q in st["bonds"] if h in (x, y)} for h in (ha, hn)}
            if done == 0.6:
                assert all(abs(D(ten[p], ten[q]) - d) < 0.03 for (p, q), d in DFT_LEN.items()), (name, k, "not the DFT distances")
                assert to == {ha: {ox: 0.6, r: 0.35}, hn: {r: 0.75, n: 0.2}}, (name, k, to)      # the attacker's H is further on its way than the relay's
            else:
                assert to == ({ha: {r: 1}, hn: {n: 1}} if done else {ha: {ox: 1}, hn: {r: 1}}), (name, k, to)
                if done: assert tw > 170 and abs(nco - 126) < 3 and abs(cnc - 126) < 3 and D(c_, ox) < 1.38, (name, k)
                else: assert 135 < cnc < 138 and 171 < nco < 175 and D(c_, ox) > 2.9, (name, k)
    for k, (s0, s1) in enumerate(zip(sts, sts[1:])):           # between states nothing touches and no bond is squeezed by a turn
        X0, X1 = pos_of(s0), pos_of(s1); union = list({frozenset(b[:2]): b for st in (s0, s1) for b in st["bonds"]}.values())
        both = {frozenset(b[:2]) for b in s0["bonds"]} & {frozenset(b[:2]) for b in s1["bonds"]}
        twins = lambda p, q: p[0] == q[0] == "h" and num(p) == num(q)          # two H of one carbon: the test on bond lengths below looks after them
        for x in (0.25, 0.5, 0.75):
            M = {i: (1 - x) * X0[i] + x * X1[i] for i in X0}; mid = {"atoms": {i: [v[0], *M[i]] for i, v in s0["atoms"].items()}, "bonds": union}; d = lambda Y, a, b: np.linalg.norm(Y[a] - Y[b])
            n_ = [q for q in near(mid) if not twins(*q[1:]) and frozenset(q[1:]) not in pair]; assert not n_, (name, "move", k, x, n_)
            worst = min((d(M, a, b) / min(d(X0, a, b), d(X1, a, b)), a, b) for a, b in both); assert worst[0] > 0.80, (name, "move", k, worst)
        for g in CORE[name][1]:
            for h in map(m_, g[4:6]):              # an H is never loose: it keeps one bond through every move, and the nearer of its partners stays near
                assert any(h in b for b in both), (name, "move", k, h, "bonded to nothing")
                own = {y for st in (s0, s1) for b in st["bonds"] if h in b[:2] for y in b[:2] if y != h}
                if len(own) > 1:
                    gap = max(min(np.linalg.norm((1 - x) * (X0[h] - X0[o]) + x * (X1[h] - X1[o])) for o in own) for x in np.linspace(0, 1, 21))
                    print("  move %d: %s between %s, at most %.2f A from the nearer one" % (k, h, " and ".join(sorted(own)), gap)); assert gap < 1.4, (name, gap)
    for i, e in c["elements"].items():
        if e == "C" and home(name, i) not in "RS" and sum(i in b[:2] and any(c["elements"][x] == "H" for x in b[:2]) for b in sts[0]["bonds"]) == 3: assert i in c["faded"], (name, i, "an undimmed methyl: a cut chain that looks like a real end")
    P = np.array([[pos_of(st)[i] for i in c.get("fit", c["ids"])] for st in sts]); print("CHECK %-10s ok: %d atoms, neutral, no unpaired electrons, frame %.1f x %.1f A" % (name, len(c["ids"]), *np.ptp(P.reshape(-1, 3), 0)[:2]))

# ---- emit --------------------------------------------------------------------
BLUE, AMBER, GREEN = "#589fff", "#f2b84b", "#3ddc97"
def hue(name, i):
    h = home(name, i); n = num(i) % 100
    if name == "extension": return GREEN if h in "DRS" else AMBER if n > 30 else BLUE
    return BLUE if h in "AB" else GREEN if name == "addition" and h == "R" else AMBER
CLIPS = {
 "addition": ([1.4, 0.4, 0.5, 0.9, 2.4], [1.6, 2.2, 1.9, 1.2],          # 12.5 s: transition state 5.6 to 6.1 s in, hydrogens through by 8.0 s
   "an OH of the polyether diol adds across the C=N of an MDI isocyanate while a butanediol relays the proton to nitrogen: a urethane, and the butanediol back"),
 "capping": ([1.1, 0.15, 0.15, 0.6, 0.15, 0.15, 2.4], [1.2, 1.1, 0.9, 1.1, 1.1, 0.9],       # 11.0 s
   "both OH ends of a short polyether diol add to one MDI each, a short alcohol relaying each proton; a free isocyanate is left at each far end"),
 "extension": ([1.1, 0.1, 0.15, 0.3, 0.1, 0.15, 2.4], [1.0, 1.05, 0.85, 0.9, 1.05, 0.85],        # 10.0 s
   "one butanediol joins two isocyanate-ended prepolymers: MDI-butanediol-MDI, the hard segment, between polyether ends")}
SOURCE = (". Geometry: in each transition state the ten reacting atoms (ring C, N, C, O, the two alcohol O with their H and C) are from DFT, wB97X-3c, gas phase, "
          "for phenyl isocyanate + 2 methanol; everything else, and every other state, is MMFF94 with isocyanate and urethane held at literature bond lengths and angles")

def main():
    if "--search" in sys.argv:
        import multiprocessing as mp
        with mp.Pool(max(1, (os.cpu_count() or 2) // 2)) as pool:
            res = pool.map(search, [(n, s, 12000) for s in range(12) for n in SMI], chunksize=1)
            top = [r for n in SMI for r in sorted((r for r in res if r[0] == n), key=lambda r: r[1])[:4]]
            res = pool.map(search, [(r[0], k, 6000, r[2]) for k, r in enumerate(top)], chunksize=1)
        for n in SMI: POSES[n] = min((r for r in res if r[0] == n), key=lambda r: r[1])[2]; print(repr(n) + ":", POSES[n])
    made = []
    for name, (holds, moves, note) in CLIPS.items():
        sts = build(name); c0 = np.mean([p for st in sts for p in pos_of(st).values()], axis=0)
        world = [dict(st, atoms={i: [v[0], *(SCREEN.T @ (np.array(v[1:4]) - c0))] for i, v in st["atoms"].items()}) for st in sts]
        c = clip(world, holds, moves, name="pu-" + name, note=note + SOURCE); dim = [i for i in c["ids"] if name == "extension" and num(i) % 100 in (37, 38)]      # where a cut polyether goes on
        c.update(accents={"N": "#c07bff"}, origin_colors={i: hue(name, i) for i in c["ids"]}, focus=[m_(x) for g in CORE[name][1] for x in g[:4]], faded=dim, key=2.4, ts=True, background=False)
        if name == "extension": c["fit"] = [i for i in c["ids"] if not tail_end(name, i)]
        check(name, sts, c); made.append(c)
    for c in made: save(os.path.join(sys.argv[1], c["name"] + ".anim.json"), c)          # nothing is written unless every clip passes

if __name__ == "__main__": main()
