# RAFT polymerization of methyl methacrylate mediated by CPADB
# (4-cyano-4-(phenylcarbonothioylthio)pentanoic acid) with AIBN: seven clips.
#   py -3 scripts/blender/mech_raft.py <out_dir>   -> <out_dir>/raft-*.anim.json
#
# Mechanism (Moad, Rizzardo & Thang, Aust. J. Chem. 2005, 58, 379 and 2012, 65,
# 985; Odian, Principles of Polymerization 4th ed., sec. 3-15d, Eqs. 3-241/3-242;
# Moad & Rizzardo (eds.), RAFT Polymerization, Wiley 2021, Scheme 2.1):
#   initiation        (CH3)2C(CN)* + CH2=C(CH3)CO2CH3 -> adds to the CH2 (tail)
#   pre-equilibrium   Pn* + S=C(Ph)S-R <-> Pn-S-C*(Ph)-S-R <-> Pn-S-C(=S)Ph + R*
#   reinitiation      R* + MMA -> R-CH2-C*(CH3)CO2CH3
#   main equilibrium  Pm* + S=C(Ph)S-Pn <-> Pm-S-C*(Ph)-S-Pn <-> Pm-S-C(=S)Ph + Pn*
#   propagation       Pn* + MMA -> Pn+1*  (head-to-tail)
#   termination       Pn* + Pm* -> Pn-Pm  (combination; for MMA disproportionation
#                     is the larger share, Odian sec. 3-5b - said in the caption)
#   end group         R-(MMA)n-S-C(=S)Ph: alpha R from CPADB, omega dithiobenzoate
# The radical adds to the thiocarbonyl SULFUR; the intermediate radical sits on
# the former thiocarbonyl carbon (bonded to Ph and both S). Atom identity: the
# C=S sulfur of CPADB (map T+1) becomes the S bonded to the chain, and the
# S-R sulfur (map T+2) becomes the new C=S - the clips show exactly that.
#
# Chain truncation: a "chain" Pn* is two real MMA repeat units, the first one's
# CH2 capped as CH3 (the methyl stands in for the rest of the chain). No metal
# atoms, no hand-placed atoms: every state is embed() of a mapped SMILES (the
# termination product is then re-minimised with MMFF94 holding its new
# quaternary-quaternary C-C at 1.58 A; see constrained()). Fragments are moved
# only rigidly. Render with mech_raft_render.py (anim.py plus radius-aware
# framing); main equilibrium with --orbit 0 --dolly 0 so its loop is seamless.
import sys, os, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from molecules import embed, merge, align_to, place, clip, save, xyz, kabsch, transform
import numpy as np

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(OUT, exist_ok=True)

# ---- mapped SMILES builders ------------------------------------------------
def unit(b, cap=False):
    """One MMA repeat unit, maps b..b+6; whatever is appended bonds to the
    quaternary carbon b+1. Nothing appended -> b+1 is the radical."""
    head = "[CH3:%d]" % b if cap else "[CH2:%d]" % b
    return head + "[C:%d]([CH3:%d])([C:%d](=[O:%d])[O:%d][CH3:%d])" % tuple(range(b + 1, b + 7))

def unit_rev(b, cap=False):
    """Same unit written from the quaternary carbon outwards (chain B of a coupling)."""
    head = "[CH3:%d]" % b if cap else "[CH2:%d]" % b
    return "[C:%d]([CH3:%d])([C:%d](=[O:%d])[O:%d][CH3:%d])" % tuple(range(b + 1, b + 7)) + head

def monomer(b):
    return "[CH2:%d]=[C:%d]([CH3:%d])[C:%d](=[O:%d])[O:%d][CH3:%d]" % tuple(range(b, b + 7))

def chain(b, n=2):                       # Pn*: methyl cap + n-1 more units, radical on the last C
    return unit(b, cap=True) + "".join(unit(b + 7 * k) for k in range(1, n))

def chain_rad(b, n=2): return b + 7 * (n - 1) + 1

def R(r):                                # cyanovaleric acid group R, (CH3)(NC)C-CH2CH2CO2H, attach/radical at r
    return "[C:%d]([CH3:%d])([C:%d]#[N:%d])([CH2:%d][CH2:%d][C:%d](=[O:%d])[OH:%d])" % tuple(range(r, r + 9))

def R_rad(r):                            # same, as the free radical (3 neighbours on r)
    return "[C:%d]([CH3:%d])([C:%d]#[N:%d])[CH2:%d][CH2:%d][C:%d](=[O:%d])[OH:%d]" % tuple(range(r, r + 9))

def ring(p): return "[c:%d]1[cH:%d][cH:%d][cH:%d][cH:%d][cH:%d]1" % tuple(range(p, p + 6))

# thiocarbonylthio group: C = T, S(T+1) = CPADB's thione S, S(T+2) = CPADB's S-R; ring T+3..T+8
def cpadb(T, r): return "[S:%d]=[C:%d](%s)[S:%d]" % (T + 1, T, ring(T + 3), T + 2) + R(r)
def macro(pre, T, thione):               # pre-S-C(=S)Ph; `thione` = which S is C=S
    other = T + 1 if thione == T + 2 else T + 2
    return pre + "[S:%d][C:%d](=[S:%d])" % (other, T, thione) + ring(T + 3)
def inter(pre1, T, post2):               # pre1-S(T+1)-C*(Ph)-S(T+2)-post2
    return pre1 + "[S:%d][C:%d](%s)[S:%d]" % (T + 1, T, ring(T + 3), T + 2) + post2

INIT = "[CH3:%d][C:%d]([CH3:%d])[C:%d]#[N:%d]"            # 2-cyano-2-propyl radical (from AIBN)
INIT_B = "[CH3:%d][C:%d]([CH3:%d])([C:%d]#[N:%d])"

# ---- geometry helpers --------------------------------------------------------
from clip_check import LEN
def misfits(st):
    """Bonds outside clip_check's ranges. Used to prefer in-range conformers."""
    A, n = st["atoms"], 0
    for a, b, o in st["bonds"]:
        pair = "-".join(sorted((A[a][0], A[b][0]))); r = LEN.get((pair, o))
        if r is None: continue
        d = np.linalg.norm(np.subtract(A[a][1:4], A[b][1:4])); n += not (r[0] <= d <= r[1])
    return n

def heavy_rmsd(a, b):
    ids = [i for i in a["atoms"] if i.startswith("m") and i in b["atoms"]]
    P, Q = xyz(a, ids), xyz(b, ids)
    return float(np.sqrt(((P - Q) ** 2).sum(1).mean()))

def near(st, at, k=2):
    """Heavy atoms within k bonds of atom `at`."""
    ring_ = {at}
    for _ in range(k):
        ring_ |= {y if x in ring_ else x for x, y, _ in st["bonds"] if (x in ring_) != (y in ring_)}
    return [i for i in ring_ if i.startswith("m")]

def fit(smiles, ref, at, seeds=range(1, 25), k=2, extra=lambda st: 0):
    """Embed with the seed whose conformer sits closest to ref once its
    reacting centre (atoms within k bonds of map `at`) is laid exactly on
    ref's - so the reacting atoms line up and only what the chemistry changes
    moves on screen; conformers with every bond length in range come first."""
    best = None
    for s in seeds:
        st = align_to(embed(smiles, seed=s), ref)
        core = [i for i in near(st, "m%d" % at, k) if i in ref["atoms"]]
        R, t = kabsch(xyz(st, core), xyz(ref, core)); transform(st, list(st["atoms"]), R, t)
        d = (misfits(st), extra(st), heavy_rmsd(st, ref))
        if best is None or d < best[0]: best = (d, st)
    return best[1]

def extended(smiles, a, b, seeds=range(1, 25), ok=lambda st: True):
    """Reference geometry: the conformer with atoms a and b farthest apart
    (an open, readable layout), among those with every bond length in range."""
    best = None
    for s in seeds:
        st = embed(smiles, seed=s)
        d = (bool(ok(st)), -misfits(st), np.linalg.norm(xyz(st, ["m%d" % a]) - xyz(st, ["m%d" % b])))
        if best is None or d > best[0]: best = (d, st)
    return best[1]

def clashes(st):
    """Non-bonded pairs clip_check would call a clash (< 0.7 x vdW sum and < 1.6 A)."""
    from clip_check import VDW
    ids = list(st["atoms"]); P = xyz(st, ids); el = [st["atoms"][i][0] for i in ids]
    B = {frozenset(b[:2]) for b in st["bonds"]}
    D = np.linalg.norm(P[:, None] - P[None], axis=2)
    return sum(1 for x in range(len(ids)) for y in range(x + 1, len(ids))
               if D[x, y] < 1.6 and D[x, y] < 0.7 * (VDW.get(el[x], 1.7) + VDW.get(el[y], 1.7))
               and frozenset((ids[x], ids[y])) not in B)

def backed(st, mover, toward, d):
    """Copy of st with the fragment holding atom `mover` pulled straight back
    along the toward->mover line to d angstroms - further, in 0.1 A steps, if
    any atoms would still overlap there."""
    while True:
        s = copy.deepcopy(st)
        place(s, ["m%d" % mover], "m%d" % mover, None, toward="m%d" % toward, distance=d)
        if not clashes(s) or d > 4.5: return s
        d += 0.1

def orient(states):
    """Rotate every state by the same rotation: long axis of the whole clip to
    x (screen width), second to z (screen height), thinnest to y (depth); then
    roll about x so atoms that move travel across the screen rather than into
    it, with the reacting atoms (changing bonds, radicals) on the camera's side
    (anim.py looks from -y) instead of behind a chain."""
    P = np.array([v[1:4] for s in states for v in s["atoms"].values()], float)
    c = P.mean(0); w, V = np.linalg.eigh(np.cov((P - c).T))
    R = np.array([V[:, 2], V[:, 0], V[:, 1]])        # rows: new x, y, z
    if np.linalg.det(R) < 0: R[1] *= -1
    keys = lambda st: {frozenset(b[:2]): b[2] for b in st["bonds"]}
    ks = [keys(st) for st in states]
    hot = {i for a, b in zip(ks, ks[1:]) for k in set(a) | set(b) if a.get(k) != b.get(k) for i in k}
    hot |= {i for st in states for i in st["radicals"]}
    X = [np.array([R @ (np.array(st["atoms"][i][1:4]) - c) for i in states[0]["atoms"]]) for st in states]
    roll = lambda th: np.array([[1, 0, 0], [0, np.cos(th), -np.sin(th)], [0, np.sin(th), np.cos(th)]])
    def score(th):   # atom motion seen across the screen (z) rather than into it (y)
        return sum(np.abs((roll(th) @ (q - p).T)[2]).sum() for p, q in zip(X, X[1:]))
    th = max(np.radians(np.arange(0, 180, 5)), key=score) if len(states) > 1 else 0.0
    if hot:                 # of th and th+180 (same motion score), keep the reacting atoms nearer the camera (-y)
        h = np.mean([R @ (np.array(st["atoms"][i][1:4]) - c) for st in states for i in hot if i in st["atoms"]], 0)
        if (roll(th) @ h)[1] > 0: th += np.pi
    R = roll(th) @ R
    for s in states: transform(s, list(s["atoms"]), R, -R @ c)
    return states

# ---- camera-aware framing (anim.py looks from CV, z up; screen right = RIGHT) ----
CV = np.array([0.32, -1.0, 0.18]); CV /= np.linalg.norm(CV)
RIGHT = np.cross(-CV, [0, 0, 1.0]); RIGHT /= np.linalg.norm(RIGHT)
UP = np.cross(RIGHT, -CV)

def P_(st, i): return np.array(st["atoms"][i][1:4], float)

def orb(st, i):
    """The direction anim.py draws atom i's unpaired electron (its orbital_dir)."""
    nb = [P_(st, y if x == i else x) - P_(st, i) for x, y, _ in st["bonds"] if i in (x, y)]
    s = sum(v / np.linalg.norm(v) for v in nb)
    if len(nb) >= 2:
        n = np.cross(nb[0], nb[1])
        if np.linalg.norm(n) > 1e-6 and np.linalg.norm(s) < 0.6: return n / np.linalg.norm(n)
    return -s / np.linalg.norm(s)

BS = {"H": 0.20, "C": 0.30, "N": 0.30, "O": 0.30, "S": 0.36}   # anim.py ball-and-stick radii

def hidden(states, keys, view=None, own=True):
    """How many atoms sit in front of (camera side of) the key atoms, close
    enough across the line of sight to cover them (ball-and-stick radii).
    own=False skips atoms bonded to the key atom (its own H do not hide it)."""
    CV_ = CV if view is None else view
    n = 0
    for st in states:
        for k in keys:
            pk = P_(st, k); mine = set() if own else {y if x == k else x for x, y, _ in st["bonds"] if k in (x, y)}
            for j, v in st["atoms"].items():
                if j in keys or j in mine: continue
                d = np.array(v[1:4]) - pk; z = d @ CV_
                if z > 0.3 and np.linalg.norm(d - z * CV_) < BS.get(v[0], 0.3) + 0.4: n += 1
    return n

def crowd(states, keys, view=None, r=1.5):
    """Heavy atoms more than two bonds from a key atom whose image lands
    within r A of it, in front or behind: they would read as bonded to it."""
    CV_ = CV if view is None else view
    n = 0
    for st in states:
        adj = {}
        for x, y, _ in st["bonds"]: adj.setdefault(x, set()).add(y); adj.setdefault(y, set()).add(x)
        for k in keys:
            n2 = {k} | adj.get(k, set()); n2 |= {z for q in list(n2) for z in adj.get(q, ())}
            pk = P_(st, k)
            for j, v in st["atoms"].items():
                if j in n2 or v[0] == "H": continue
                d = np.array(v[1:4]) - pk
                if np.linalg.norm(d - (d @ CV_) * CV_) < r: n += 1
    return n

def bond_cover(states, a, b, view=None):
    """Atoms drawn in front of the a-b bond stick (sampled at 1/4, 1/2, 3/4 of
    its length) and close enough across the line of sight to cover it - the
    bond's own end atoms excepted, their substituents not."""
    CV_ = CV if view is None else view
    n = 0
    for st in states:
        pa, pb = P_(st, a), P_(st, b)
        for f in (0.25, 0.5, 0.75):
            m = pa + (pb - pa) * f
            for j, v in st["atoms"].items():
                if j in (a, b): continue
                d = np.array(v[1:4]) - m; z = d @ CV_
                if z > 0 and np.linalg.norm(d - z * CV_) < BS.get(v[0], 0.3) + 0.15: n += 1
    return n

def ember_hidden(states, view=None):
    """Atoms in front of a drawn unpaired electron (anim.py puts it 1 A out
    along orbital_dir, radius about 0.2 A)."""
    CV_ = CV if view is None else view
    n = 0
    for st in states:
        for r in st["radicals"]:
            e = P_(st, r) + orb(st, r)
            for j, v in st["atoms"].items():
                d = np.array(v[1:4]) - e; z = d @ CV_
                if j != r and z > 0.3 and np.linalg.norm(d - z * CV_) < BS.get(v[0], 0.3) + 0.25: n += 1
    return n

def ember_cover(states, keys):
    """Drawn unpaired electrons (with their 0.55 A halo) in front of a key atom."""
    n = 0
    for st in states:
        for r in st["radicals"]:
            e = P_(st, r) + orb(st, r)
            for k in keys:
                d = e - P_(st, k); z = d @ CV
                if k != r and z > 0.3 and np.linalg.norm(d - z * CV) < 0.55 + 0.3: n += 1
    return n

def ember_report(states):
    """cos between the drawn electron (anim.py's orbital_dir) of each radical
    and the atom it is about to bond to (next state) or has just left
    (previous state)."""
    out = []
    for k, st in enumerate(states):
        mine = {frozenset(b[:2]) for b in st["bonds"]}
        for r in st["radicals"]:
            for j in (k - 1, k + 1):
                if not 0 <= j < len(states): continue
                for x, y, _ in states[j]["bonds"]:
                    if r in (x, y) and frozenset((x, y)) not in mine:
                        p = y if x == r else x; v = P_(st, p) - P_(st, r)
                        out.append((k, r, p, round(float(orb(st, r) @ v / np.linalg.norm(v)), 2)))
    return out

def nbs(smiles, c):
    """The first two neighbours of atom c in embed()'s bond list: anim.py
    draws a planar radical's electron along their cross product."""
    i = "m%d" % c
    return [y if x == i else x for x, y, _ in embed(smiles)["bonds"] if i in (x, y)][:2]

def faces_as(st, c, partner, nb):
    """Radical c, laid on st's c and its neighbours nb, would show its
    electron on the side of `partner`."""
    i = "m%d" % c
    return np.cross(P_(st, nb[0]) - P_(st, i), P_(st, nb[1]) - P_(st, i)) @ (P_(st, "m%d" % partner) - P_(st, i)) > 0

def unit_(v): return v / np.linalg.norm(v)

def rot_to(a, b):
    """Rotation taking unit vector a onto unit vector b."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b); v = np.cross(a, b); c = a @ b
    if np.linalg.norm(v) < 1e-9: return np.eye(3) if c > 0 else -np.eye(3) + 2 * np.outer(UP, UP)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)

def roll_about(axis, th):
    K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    return np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * K @ K

def frame(across, score, yaw=0.0):
    """Returns an orient()-style function: lay across(states) along the
    screen's width (either way round), then roll about it, keeping the turn
    (5 deg steps) with the highest score(rotated states). yaw (degrees, either
    way) then swings that axis partly into depth, so a planar monomer attacked
    along it is seen at an angle rather than exactly edge-on."""
    def f(states):
        P = np.array([v[1:4] for s in states for v in s["atoms"].values()], float); c = P.mean(0)
        def turned(sg, th, yw):
            R = roll_about(UP, yw) @ roll_about(RIGHT, th) @ rot_to(sg * across(states), RIGHT); out = copy.deepcopy(states)
            for s in out: transform(s, list(s["atoms"]), R, -R @ c)
            return out
        yaws = sorted({np.radians(yaw), -np.radians(yaw)})
        return turned(*max(((sg, th, yw) for sg in (1, -1) for th in np.radians(np.arange(0, 360, 5)) for yw in yaws),
                           key=lambda a: score(turned(*a))))
    return f

TEAL, VIOLET, BLUE, LIME, AMBER, PINK = "#2ee6c8", "#a08cff", "#4fb6ff", "#b6f05a", "#ffc23d", "#ff6fc0"

def emit(name, states, holds, moves, note, groups=(), turn=None, **opts):
    """groups: (hex, map numbers) - colour atoms (and their H) by the piece
    they belong to, overriding anim.py's colour-by-starting-molecule, so a
    chain keeps one hue whichever molecule it is part of. turn: a frame()
    orientation instead of the generic orient()."""
    c = clip((turn or orient)(states), holds, moves, name=name, note=note)
    hue = {"m%d" % n: h for h, ns in groups for n in ns}
    c["origin_colors"] = {i: hue[i if i.startswith("m") else i[1:].rsplit("-", 1)[0]] for i in c["ids"]
                          if (i if i.startswith("m") else i[1:].rsplit("-", 1)[0]) in hue}
    c.update(opts)
    print("EMBER", name, ember_report(c["states"]))
    c.setdefault("background", False)   # see notes: the near drifting copy of a 30-45 atom chain covers half the frame
    save(os.path.join(OUT, name + ".anim.json"), c)

CONTACT, FAR = 3.2, 6.5        # van der Waals contact (about to bond), and approach/departure

def constrained(st, smiles, a, b, d):
    """Re-minimise an embed() state with MMFF94 holding bond a-b at d
    angstroms (force-field geometry with one distance restraint, no hand edit).
    Atom ids are rebuilt exactly as molecules.embed() makes them."""
    from rdkit import Chem
    from rdkit.Chem import AllChem
    from rdkit.Geometry import Point3D
    m = Chem.AddHs(Chem.MolFromSmiles(smiles)); ids, hc = {}, {}
    for x in m.GetAtoms():
        if x.GetAtomMapNum(): ids[x.GetIdx()] = "m%d" % x.GetAtomMapNum()
    for x in m.GetAtoms():
        if x.GetIdx() in ids: continue
        p = ids[x.GetNeighbors()[0].GetIdx()]; k = hc.get(p, 0); hc[p] = k + 1; ids[x.GetIdx()] = "h%s-%d" % (p, k)
    conf = Chem.Conformer(m.GetNumAtoms())
    for i, n in ids.items(): conf.SetAtomPosition(i, Point3D(*st["atoms"][n][1:4]))
    m.AddConformer(conf, assignId=True)
    ff = AllChem.MMFFGetMoleculeForceField(m, AllChem.MMFFGetMoleculeProperties(m))
    inv = {n: i for i, n in ids.items()}
    ff.MMFFAddDistanceConstraint(inv["m%d" % a], inv["m%d" % b], False, d, d, 1000.0); ff.Minimize(maxIts=5000)
    out = copy.deepcopy(st); q = m.GetConformer()
    for i, n in ids.items(): p = q.GetAtomPosition(i); out["atoms"][n] = [out["atoms"][n][0], p.x, p.y, p.z]
    return out

def addition(name, rad_smi, rad_c, acc_smi, acc_atom, prod_smi, note, ref_pair, groups, prod=None, turn=None, k=2, show=()):
    """Radical rad_c (in rad_smi) adds to acc_atom of acc_smi giving prod_smi."""
    nb = nbs(rad_smi, rad_c)
    prod = prod or extended(prod_smi, *ref_pair, ok=lambda st: faces_as(st, rad_c, acc_atom, nb))
    rad = fit(rad_smi, prod, rad_c, k=1); acc = fit(acc_smi, prod, acc_atom, k=k)   # k=1: the planar radical
    # is laid on its own carbon and three neighbours, so its electron points along the bond it makes
    contact = backed(merge(rad, acc), rad_c, acc_atom, CONTACT)
    far = backed(contact, rad_c, acc_atom, FAR)
    cos = [e[3] for e in ember_report([far, contact, prod]) if e[1] == "m%d" % rad_c]
    assert cos and min(cos) > 0.5, (name, cos)
    keys = ["m%d" % i for i in (rad_c, acc_atom, acc_atom + 1) + tuple(show)]   # radical C, CH2, new alpha-C; show: named atoms
    turn = turn or frame(lambda sts: P_(sts[-1], keys[1]) - P_(sts[-1], keys[0]),   # forming bond across the screen,
                         lambda sts: -hidden(sts, keys, own=False) - ember_hidden(sts) - ember_cover(sts, keys)   # nothing covers it,
                         - 3 * abs(unit_(P_(sts[1], keys[2]) - P_(sts[1], keys[1])) @ CV),   # and the C=C is not seen end-on
                         yaw=35)
    emit(name, [far, contact, prod], [0.7, 0.15, 1.3], [1.3, 1.0], note, groups, turn=turn)

# ---- 1 initiation: 2-cyano-2-propyl radical + MMA ----------------------------
I = (1, 2, 3, 4, 5); M = 10
addition("raft-initiation", INIT % I, 2, monomer(M), M, INIT_B % I + unit(M),
         "2-cyano-2-propyl radical (AIBN) adds to the CH2 of MMA; radical moves to the alpha carbon", (5, M + 6),
         [(AMBER, range(1, 6)), (PINK, range(M, M + 7))], show=(5,))          # the nitrile N

# ---- 2 pre-equilibrium: Pn* + CPADB -> intermediate -> Pn-S-C(=S)Ph + R* ----
A, T, Rg = 1, 40, 60                     # chain A maps 1..14, thiocarbonylthio 40..48, R 60..68
Pn, Pn_c = chain(A), chain_rad(A)
DTB = [T] + list(range(T + 3, T + 9))      # dithiobenzoate C and phenyl (S keep their element colour)
nb_pn, nb_r = nbs(Pn, Pn_c), nbs(R_rad(Rg), Rg)
I2 = extended(inter(Pn, T, R(Rg)), A, Rg + 8, seeds=range(1, 49),
              ok=lambda st: faces_as(st, Pn_c, T + 1, nb_pn) and faces_as(st, Rg, T + 2, nb_r))
s_pn = fit(Pn, I2, Pn_c, k=1); s_cp = fit(cpadb(T, Rg), I2, T + 1)
c_in = backed(merge(s_pn, s_cp), Pn_c, T + 1, CONTACT)
f_in = backed(c_in, Pn_c, T + 1, FAR)
s_r0 = fit(R_rad(Rg), I2, Rg, k=1)            # Pn-S-C(=S)Ph conformer that leaves room for R* at contact distance
s_mac = fit(macro(Pn, T, T + 2), I2, T + 2, extra=lambda st: clashes(backed(merge(st, s_r0), Rg, T + 2, CONTACT)))
s_r = fit(R_rad(Rg), I2, Rg, k=1,              # an R* conformer that clears Pn's ester at contact distance
          extra=lambda st: clashes(backed(merge(s_mac, st), Rg, T + 2, CONTACT)))
c_out = backed(merge(s_mac, s_r), Rg, T + 2, CONTACT)
f_out = backed(c_out, Rg, T + 2, FAR)
PEKEYS = ["m%d" % i for i in (T, T + 1, T + 2, Pn_c, Rg)]
emit("raft-pre-equilibrium", [f_in, c_in, I2, c_out, f_out],
     [0.8, 0.1, 0.6, 0.1, 1.0], [1.2, 0.9, 0.9, 1.2],
     "Pn* adds to the C=S sulfur of CPADB; intermediate radical on the thiocarbonyl carbon; fragments releasing R*",
     [(TEAL, range(A, A + 14)), (BLUE, DTB), (LIME, range(Rg, Rg + 9))],
     turn=frame(lambda sts: P_(sts[2], "m%d" % Rg) - P_(sts[2], "m%d" % Pn_c),    # Pn* in from one side, R* out the other
                lambda sts: -hidden(sts, PEKEYS) - crowd(sts, PEKEYS[:3]) - ember_hidden(sts)))       # C=S, C-S and both radicals in clear view

assert not any(clashes(st) for st in (f_in, c_in, I2, c_out, f_out)), "pre-equilibrium clash"

# ---- 3 reinitiation: R* + MMA ----------------------------------------------
addition("raft-reinitiation", R_rad(Rg), Rg, monomer(M), M, R(Rg) + unit(M),
         "R* (cyanovaleric acid radical, 4-carboxy-2-cyanobutan-2-yl) adds to the CH2 of MMA", (Rg + 8, M + 6),
         [(LIME, range(Rg, Rg + 9)), (PINK, range(M, M + 7))], show=(Rg + 3,))  # the nitrile N

# ---- 4 main equilibrium: Pm* + S=C(Ph)S-Pn <-> intermediate <-> Pm-S-C(=S)Ph + Pn* ----
B = 20                                   # chain B (Pm) maps 20..33
Pm, Pm_c = chain(B), chain_rad(B)
# intermediate Pn-S(T+1)-C*(Ph)-S(T+2)-Pm: chain B written from its radical carbon outwards
Pm_rev = unit_rev(B + 7) + unit_rev(B, cap=True)
SMI4 = inter(Pn, T, Pm_rev)
def faces(st, c, partner):
    """Free chain radical c (neighbours c-1, c+1 come first in its bond list,
    so anim.py draws its electron along their cross product) would show its
    electron on the side facing `partner` - set by the stereocentre in I4."""
    m = lambda i: P_(st, "m%d" % i)
    return np.cross(m(c - 1) - m(c), m(c + 1) - m(c)) @ (m(partner) - m(c)) > 0
def spread(st):
    """Distance between the two chains' heavy-atom centroids, and the angle
    they make at the central carbon (opposite sides of the S-C-S core > 120)."""
    cn, cm, cc = (np.mean([P_(st, "m%d" % i) for i in r], 0) for r in (range(A, A + 14), range(B, B + 14), [T]))
    u, v = cn - cc, cm - cc
    return np.linalg.norm(cn - cm), np.degrees(np.arccos(u @ v / np.linalg.norm(u) / np.linalg.norm(v)))
def core_normal(st):
    """Normal of the best plane through C*, both S and the phenyl ipso carbon,
    on the side anim.py draws the central carbon's unpaired electron."""
    Q = np.array([P_(st, "m%d" % i) for i in (T, T + 1, T + 2, T + 3)]); n = np.linalg.svd(Q - Q.mean(0))[2][2]
    return n if n @ orb(st, "m%d" % T) > 0 else -n
def outward(st, r):
    """Unit vector from the central carbon to chain r's centroid, within the
    core plane. The S-C bond that breaks lies along the SOMO, normal to that
    plane (the stereoelectronic demand of beta-scission, and what 200 force-
    field conformers show), so a chain released along its bond would run
    straight at or away from the camera; it is moved off along this in-plane
    direction instead - its route away from the S is not part of the chemistry."""
    v = np.mean([P_(st, "m%d" % i) for i in r], 0) - P_(st, "m%d" % T); n = core_normal(st)
    v = v - (v @ n) * n; return v / np.linalg.norm(v)
def released(st, mover, toward, d, way):
    """Copy of st with the fragment holding `mover` moved rigidly so that it
    sits d A from `toward` along `way` - further, in 0.1 A steps, while any
    atoms would overlap."""
    while True:
        s = copy.deepcopy(st)
        place(s, ["m%d" % mover], "m%d" % mover, P_(s, "m%d" % toward) + way * d)
        if not clashes(s) or d > 7: return s
        d += 0.1
# I4: every bond in range; both chain radicals (once released) show their electron toward the
# S they left; chains on opposite sides of the core; then the chains farthest apart.
def ring_flat(st):
    """|cos| between the phenyl plane and the S-C(Ph)-S plane: near 1, the
    ring reads as a ring when that plane faces the camera."""
    Q = np.array([P_(st, "m%d" % i) for i in range(T + 3, T + 9)]); n = np.linalg.svd(Q - Q.mean(0))[2][2]
    return abs(n @ core_normal(st))
cands = [embed(SMI4, seed=s) for s in range(1, 201)]
ok4 = [st for st in cands if not misfits(st) and faces(st, Pn_c, T + 1) and faces(st, Pm_c, T + 2)
       and spread(st)[1] > 120]
print("I4 candidates", len(ok4), "phenyl|core cos", sorted(round(ring_flat(st), 2) for st in ok4))
I4 = max(ok4, key=lambda st: (ring_flat(st) > 0.8, spread(st)[0]))      # phenyl near the core plane, chains apart
CORE = ["m%d" % i for i in (T, T + 1, T + 2)]
VIEW4 = core_normal(I4)              # frame() turns this to face the camera
clear = lambda st: crowd([st], CORE, view=VIEW4)   # no ester atom behind/in front of the S-C-S core
SEEDS4 = range(1, 121)                # enough conformers that a clear one also sits close to I4 (small morph)
POP = 5.0                    # a released radical sits 5 A from the S it left: clearly apart, still in frame
pm_off, pn_off = fit(Pm, I4, Pm_c), fit(Pn, I4, Pn_c)
f0_of = lambda on: released(merge(on, pm_off), Pm_c, T + 2, POP, outward(I4, range(B, B + 14)))
f1_of = lambda on: released(merge(on, pn_off), Pn_c, T + 1, POP, outward(I4, range(A, A + 14)))
def shown(st, s_, c_):
    """Dormant state st (chain C c_ on sulfur s_): atoms covering the S-chain
    bond (the one that breaks), the C=S, or the S itself, seen along VIEW4 -
    crowd() never sees the chain's own alpha-methyl, two bonds from the S."""
    S, C, S2 = "m%d" % s_, "m%d" % c_, "m%d" % (2 * T + 3 - s_)
    return (bond_cover([st], S, C, VIEW4) + bond_cover([st], "m%d" % T, S2, VIEW4)
            + hidden([st], [S, C], view=VIEW4, own=False), clear(st))
pn_on = fit(macro(Pn, T, T + 2), I4, T + 2, SEEDS4, extra=lambda st: shown(f0_of(st), T + 1, Pn_c))   # Pn holds the dithiobenzoate
pm_on = fit(macro(Pm, T, T + 1), I4, T + 1, SEEDS4, extra=lambda st: shown(f1_of(st), T + 2, Pm_c))   # Pm holds it, via S(T+2)
f0, f1 = f0_of(pn_on), f1_of(pm_on)
print("ME f0/f1 cover (VIEW4)", shown(f0, T + 1, Pn_c), shown(f1, T + 2, Pm_c))
KEYS4 = ["m%d" % i for i in (T, T + 1, T + 2, Pn_c, Pm_c)]
def chains_across(states):                 # Pn on one side of the screen, Pm on the other
    I = states[1]; c = lambda r: np.mean([P_(I, "m%d" % i) for i in r], 0)
    v = c(range(A, A + 14)) - c(range(B, B + 14)); o = core_normal(I)
    return v - (v @ o) * o                 # in the S-C(Ph)-S plane, so that plane can face the camera
def me_score(states):
    I, f0_, f1_ = states[1], states[0], states[2]
    return (0.87 < core_normal(I) @ CV < 0.94,   # S-C(Ph)-S faces the camera, electron on our side - not dead-on, so C* shows beside its ember
            -(bond_cover([f0_], "m%d" % (T + 1), "m%d" % Pn_c) + bond_cover([f1_], "m%d" % (T + 2), "m%d" % Pm_c)   # breaking S-C bonds
              + bond_cover([f0_], "m%d" % T, "m%d" % (T + 2)) + bond_cover([f1_], "m%d" % T, "m%d" % (T + 1))),   # and the C=S, in clear view
            (P_(I, "m%d" % (T + 3)) - P_(I, "m%d" % T)) @ UP > 0,  # phenyl up, chains left and right
            -hidden(states[:3], KEYS4) - crowd(states[:3], CORE))  # S atoms and radical carbons unobstructed
loop = [f0, I4, f1, copy.deepcopy(I4), copy.deepcopy(f0)]
emit("raft-main-equilibrium", loop, [0.7, 0.8, 1.0, 0.8, 0.3], [1.0, 1.0, 1.0, 1.0],
     "Pm* adds to the C=S sulfur of Pn-S-C(=S)Ph; the intermediate fragments the other way releasing Pn*; Pn* adds back and Pm* leaves (loops)",
     [(TEAL, range(A, A + 14)), (VIOLET, range(B, B + 14)), (BLUE, DTB)], turn=frame(chains_across, me_score))
_me = __import__("json").load(open(os.path.join(OUT, "raft-main-equilibrium.anim.json")))["states"]
print("ME hidden+crowd", hidden(_me[:3], KEYS4), crowd(_me[:3], CORE), "ember-C40 offset %.2f A" % np.linalg.norm(np.cross(orb(_me[1], "m40"), CV)))
print("ME final view: core.CV %.2f, cover f0 S-C %d C=S %d, f1 S-C %d C=S %d" % (core_normal(_me[1]) @ CV,
      bond_cover([_me[0]], "m41", "m9"), bond_cover([_me[0]], "m40", "m42"), bond_cover([_me[2]], "m42", "m28"), bond_cover([_me[2]], "m40", "m41")))

# ---- 5 propagation: Pn* + MMA -> Pn+1* ---------------------------------------
M5 = 30
addition("raft-propagation", Pn, Pn_c, monomer(M5), M5, Pn + unit(M5),
         "Pn* adds head-to-tail to the CH2 of MMA between RAFT exchanges", (A, M5 + 6),
         [(TEAL, range(A, A + 14)), (PINK, range(M5, M5 + 7))])

# ---- 6 termination by combination: Pn* + Pm* -> Pn-Pm ---------------------
# The new bond joins two quaternary carbons (a hexasubstituted ethane). Plain
# MMFF94 makes it 1.62-1.64 A on every conformer; hexamethylethane's central
# C-C is about 1.58 A (gas electron diffraction), so the product is re-minimised
# with MMFF94 holding that one bond at 1.58 A.
SMI_T = Pn + Pm_rev
prod_t = max((st for st in (embed(SMI_T, seed=s) for s in range(1, 49))
              if faces(st, Pn_c, Pm_c) and faces(st, Pm_c, Pn_c)),        # each electron shown facing its partner
             key=lambda st: np.linalg.norm(P_(st, "m%d" % A) - P_(st, "m%d" % B)))
prod_t = constrained(prod_t, SMI_T, Pn_c, Pm_c, 1.58)
TKEYS = ["m%d" % Pn_c, "m%d" % Pm_c]
addition("raft-termination", Pn, Pn_c, Pm, Pm_c, SMI_T,
         "two PMMA radicals combine at their alpha carbons (combination; minor route for MMA)", (A, B),
         [(TEAL, range(A, A + 14)), (VIOLET, range(B, B + 14))], prod=prod_t, k=1,   # k=1: each planar radical
         # laid on its own carbon and three neighbours, so its electron points along the bond it will make
         turn=frame(lambda sts: P_(sts[-1], TKEYS[1]) - P_(sts[-1], TKEYS[0]),   # forming bond across the screen,
                    lambda sts: -hidden(sts, TKEYS)))                           # rolled so nothing covers it

# ---- 7 end group: R-(MMA)4-S-C(=S)Ph -----------------------------------------
# Rendered with --orbit EG_ORBIT; at the last frame the camera has turned
# EG_ORBIT/2 about z, and the S-C(=S)-Ph plane faces it there (shown side-on).
NU, EG_ORBIT = 4, 24.0
poly = R(Rg) + "".join(unit(M + 7 * k) for k in range(NU)) + "[S:%d][C:%d](=[S:%d])" % (T + 1, T, T + 2) + ring(T + 3)
V_END = roll_about(np.array([0, 0, 1.0]), np.radians(EG_ORBIT / 2)) @ CV
EKEYS = ["m%d" % i for i in (T, T + 1, T + 2, T + 3)]
NITRILE = ["m%d" % (Rg + 2), "m%d" % (Rg + 3)]     # the alpha-end C#N named in the caption
def dtb_normal(st):
    c, a_, b_ = (P_(st, k) for k in EKEYS[:3]); n = np.cross(a_ - c, b_ - c); return n / np.linalg.norm(n)
def long_axis(sts):
    P = np.array([v[1:4] for v in sts[0]["atoms"].values()], float); return np.linalg.eigh(np.cov((P - P.mean(0)).T))[1][:, 2]
emit("raft-end-group", [extended(poly, Rg + 8, T + 6)], [6.0], [],
     "RAFT PMMA oligomer: alpha = CPADB R group (cyanovaleric acid), omega = dithiobenzoate S-C(=S)Ph",
     [(LIME, range(Rg, Rg + 9)), (TEAL, range(M, M + 7 * NU)), (BLUE, DTB)],
     turn=frame(long_axis, lambda sts: (round(abs(dtb_normal(sts[0]) @ V_END), 1),
                                        -hidden(sts, EKEYS + NITRILE, view=V_END))))
