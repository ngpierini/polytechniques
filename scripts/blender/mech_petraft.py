# PET-RAFT polymerization of methyl methacrylate with eosin Y (EY) and triethylamine: five clips.
#   py -3 scripts/blender/mech_petraft.py <out_dir>            -> <out_dir>/petraft-*.anim.json
#   py -3 scripts/blender/mech_petraft.py <out_dir> --search   also repeats the layout search (about 10 minutes) and prints its best POSES
#
# Mechanism (the user's scheme; EY is drawn as its dianion, counter-ions left out):
#   excitation     EY + green light -> S1; S1 -> EY + yellow-green light, or S1 -> T1 (what reacts)
#   reductive      EY* + NEt3 -> EY(-.) + NEt3(+.)
#   activation     EY(-.) + Pn-S-C(=S)Ph -> EY + [Pn-S-C.(Ph)-S(-)] -> EY + PhCS2(-) + Pn.
#   deactivation   PhCS2(-) + Pn. + NEt3(+.) -> Pn-S-C(=S)Ph + NEt3
#   oxidative      EY* + Pn-S-C(=S)Ph -> EY(+.) + PhCS2(-) + Pn., and back
# The triplet T1 has two unpaired electrons, drawn on C9 and one xanthene O (its other O and the carboxylate keep
# their minus). NEt3's electron pairs with the one on O, leaving EY(-.) a C9 radical; on the oxidative route the
# C9 electron leaves instead, and O stays the radical of EY(+.) until the dithiobenzoate's electron pairs with it.
# Degenerative transfer, propagation and the end group are the RAFT film's clips.
#
# Atom maps: Pn 1..14 (radical on 9), dithiobenzoate C 40, S 41 (carries the chain), S 42 (thione S), phenyl
# 43..48, EY 100..128 (C9 = 100, xanthene O- = 114/115), NEt3 200..206.
# Which S is minus: the dithioester takes the electron into its C=S, so S42 becomes S(-) and C40 the radical; the
# chain then leaves by beta-scission (C40-S41 becomes the C=S) and S42 simply keeps its charge: no bond flickers.
# In the deactivation clip the minus sits on S41, the S that bonds (the two S of the anion are equivalent).
# Geometry: MMFF94 with the distance restraints named below; after that molecules move only rigidly.
import os, sys, copy
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
# mech_raft.py's builders and camera helpers, without running its clips: only the source above its first clip.
# That part reads sys.argv[1] as OUT, the folder emit() writes to.
exec(compile(open(os.path.join(HERE, "mech_raft.py"), encoding="utf-8").read().split("# ---- 1 initiation")[0], "mech_raft.py", "exec"))
from rdkit import Chem
from rdkit.Chem import AllChem
from rdkit.Geometry import Point3D
from scipy.spatial.transform import Rotation
from clip_check import VAL
from molecules import fragments

m_ = lambda n: "m%d" % n

# ---- molecules ---------------------------------------------------------------
def relax(smi, start, lengths=(), twist=None):
    """MMFF94 minimum nearest to the atom positions of `start` (a state holding at least these atoms), with
    distances held at (a, b, d) and a torsion at twist = (a, b, c, d, degrees). Atom ids are built as molecules.embed() builds them."""
    m = Chem.AddHs(Chem.MolFromSmiles(smi)); ids, hc = {}, {}
    for x in m.GetAtoms():
        if x.GetAtomMapNum(): ids[x.GetIdx()] = m_(x.GetAtomMapNum())
    for x in m.GetAtoms():
        if x.GetIdx() in ids: continue
        p = ids[x.GetNeighbors()[0].GetIdx()]; k = hc.get(p, 0); hc[p] = k + 1; ids[x.GetIdx()] = "h%s-%d" % (p, k)
    conf = Chem.Conformer(m.GetNumAtoms())
    for i, n in ids.items(): conf.SetAtomPosition(i, Point3D(*map(float, start["atoms"][n][1:4])))
    m.AddConformer(conf, assignId=True)
    ff = AllChem.MMFFGetMoleculeForceField(m, AllChem.MMFFGetMoleculeProperties(m)); inv = {n: i for i, n in ids.items()}
    for a, b, d in lengths: ff.MMFFAddDistanceConstraint(inv[m_(a)], inv[m_(b)], False, d, d, 1e5)
    if twist: ff.MMFFAddTorsionConstraint(*(inv[m_(x)] for x in twist[:4]), False, twist[4] - 1, twist[4] + 1, 1e4)
    for _ in range(10):
        if ff.Minimize(maxIts=5000) == 0: break
    q = m.GetConformer(); out = embed(smi, optimise=False)      # for the bonds, radicals and charges
    for i, n in ids.items(): p = q.GetAtomPosition(i); out["atoms"][n] = [m.GetAtomWithIdx(i).GetSymbol(), p.x, p.y, p.z]
    return out

def laid_on(st, ref, ids):
    """st moved rigidly so that atoms `ids` sit on ref's, its hydrogens named after ref's nearest ones."""
    st = align_to(st, ref); R_, t = kabsch(xyz(st, ids), xyz(ref, ids)); transform(st, list(st["atoms"]), R_, t); return st

# Eosin Y dianion, written as one Lewis form. The xanthene really is symmetric: the two forms with the minus on one
# or the other O are equivalent. So every state draws its C-C ring bonds and both outer C-O bonds as 1.5, its ring O as an ether (and both
# carboxylate C-O too), and an electron gained or lost changes no stick of the dye, only its glow and radical mark.
ARYL = "[c:120]%91[cH:121][cH:122][cH:123][cH:124][c:125]%91[C:126](=[O:127])[O-:128]"
EY_SMI = ("[O-:114][c:104]1[c:103]([Br:116])[cH:102][c:101]2[C:100](" + ARYL + ")=[C:113]3[CH:112]=[C:111]([Br:119])"
          "[C:110](=[O:115])[C:109]([Br:118])=[C:108]3[O:107][c:106]2[c:105]1[Br:117]")
XAN = range(100, 114); MIRROR = {100: 100, 107: 107}
for a_, b_ in ((101, 113), (102, 112), (103, 111), (104, 110), (105, 109), (106, 108), (114, 115), (116, 119), (117, 118)):
    MIRROR[a_], MIRROR[b_] = b_, a_
# typical lengths (A) of a delocalised xanthene dianion, held during the minimisation so both halves start out alike
XLEN = {(100, 101): 1.405, (101, 102): 1.425, (102, 103): 1.365, (103, 104): 1.425, (104, 105): 1.425, (105, 106): 1.385,
        (101, 106): 1.415, (106, 107): 1.365, (104, 114): 1.255, (103, 116): 1.905, (105, 117): 1.905}

def eosin():
    lens = [(a, b, d) for (a, b), d in XLEN.items()] + [(MIRROR[a], MIRROR[b], d) for (a, b), d in XLEN.items()]
    st = relax(EY_SMI, embed(EY_SMI, seed=1), lens + [(126, 127, 1.26), (126, 128, 1.26)])
    X = {i: np.array(v[1:4]) for i, v in st["atoms"].items()}
    Q = np.array([X[m_(i)] for i in XAN]); n = np.linalg.svd(Q - Q.mean(0))[2][2]
    y = unit_(X["m100"] - X["m107"]); y = unit_(y - (y @ n) * n); x = np.cross(y, n)      # x along the dye, y through O10 and C9, z its normal
    for i in X: X[i] = np.array([x, y, n]) @ (X[i] - Q.mean(0))
    half = {m_(a): m_(b) for a, b in MIRROR.items()}; half.update({"hm102-0": "hm112-0", "hm112-0": "hm102-0"})
    X.update({a: np.array([(X[a][0] - X[b][0]) / 2, (X[a][1] + X[b][1]) / 2, 0.0]) for a, b in half.items()})   # mirror average, flat
    # the carboxyphenyl as MMFF shaped it, set upright: its axis along y, its plane square to the xanthene
    ar = [i for i in X if i not in half]; u = unit_(X["m123"] - X["m120"]); w = X["m121"] - X["m125"]; w = unit_(w - (w @ u) * u)
    R_ = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]]).T @ np.array([u, w, np.cross(u, w)]); p0 = X["m120"].copy()
    for i in ar: X[i] = X["m100"] + np.array([0, 1.49, 0]) + R_ @ (X[i] - p0)
    for i in X: st["atoms"][i] = [st["atoms"][i][0], *X[i]]
    soft = {m_(i) for i in (*XAN, 114, 115)}; cox = [{"m126", "m127"}, {"m126", "m128"}]
    for b in st["bonds"]:
        if "m107" in b[:2]: b[2] = 1
        elif set(b[:2]) <= soft or {b[0], b[1]} in cox: b[2] = 1.5
    st["charges"] = {}       # real (-2, tracked in NET below) but spread over the whole dye, so not pinned to an atom
    return st
EY = eosin(); EYI = list(EY["atoms"])

TEA_SMI = "[N:200]([CH2:201][CH3:202])([CH2:203][CH3:204])[CH2:205][CH3:206]"
TEA = min((embed(TEA_SMI, seed=s) for s in range(1, 25)), key=lambda st: (misfits(st), np.ptp(xyz(st, [m_(i) for i in range(200, 207)]) @
          orb(st, "m200"))))      # the open propeller: all three ethyls splayed round the lone-pair axis
# radical cation: the N flattens (the electron leaves the lone pair, which becomes a p orbital)
TEAP = relax(TEA_SMI, TEA, [(200, c, 1.45) for c in (201, 203, 205)] + [(a, b, 1.45 * 3 ** 0.5) for a, b in ((201, 203), (203, 205), (201, 205))])
laid_on(TEAP, TEA, [m_(i) for i in range(200, 207)]); TEAP["radicals"], TEAP["charges"] = ["m200"], {"m200": 1}

PN, DORMANT = chain(1), macro(chain(1), 40, 42)
RADAN = PN + "[S:41][C:40]([S-:42])" + ring(43)
CORE_, CHAIN_ = [m_(i) for i in (40, 41, 42, 43)], [m_(i) for i in range(1, 15)]
def family(seed):
    """The dormant chain of one conformer and what becomes of it, each the nearest minimum to the one before, so
    nothing moves that the chemistry does not move. C-S held at 1.855 A to the chain (a bare MMFF tertiary C-S comes
    out 1.87) and, for one resonance form of the dithio group, 1.75 A single and 1.68 A double."""
    d = relax(DORMANT, embed(DORMANT, seed=seed), [(9, 41, 1.855)])
    b0, b1, b2 = (P_(d, b) - P_(d, a) for a, b in (("m42", "m40"), ("m40", "m43"), ("m43", "m44"))); n1, n2 = np.cross(b0, b1), np.cross(b1, b2)
    ph = (42, 40, 43, 44, np.degrees(np.arctan2(np.cross(n1, n2) @ unit_(b1), n1 @ n2)))      # the phenyl keeps its turn: it would spin for no reason
    ra = laid_on(relax(RADAN, d, [(9, 41, 1.855), (40, 41, 1.76), (40, 42, 1.75)], ph), d, CORE_)
    a42 = laid_on(relax("[S:41]=[C:40]([S-:42])" + ring(43), ra, [(40, 41, 1.68), (40, 42, 1.75)], ph), ra, CORE_)
    a41 = laid_on(relax("[S-:41][C:40](=[S:42])" + ring(43), d, [(40, 41, 1.75), (40, 42, 1.68)], ph), d, CORE_)
    return {"d": d, "ra": ra, "a42": a42, "a41": a41, "p": laid_on(relax(PN, ra), ra, CHAIN_), "p4": laid_on(relax(PN, d), d, CHAIN_)}

# ---- layout ------------------------------------------------------------------
# Poses live in the screen frame: x right, y up, z toward the camera; emitted through SCREEN. Each clip's build(p)
# turns one parameter vector into its states; cost() says how well they read. POSES holds the winners of --search.
SCREEN = np.array([RIGHT, UP, CV])
RAD = dict(BS, Br=0.42)
EXC_TURN = (32, 18)          # the lone dye: turned about the screen's vertical, then tipped (degrees)
unit3 = lambda a, b: unit_(np.array([1.0, a, b]))          # a way to the right, tilted up by a and toward the camera by b
rot = lambda q: Rotation.from_quat(q).as_matrix()

def put(st, R_, t, about=(0, 0, 0)):
    """Copy of st turned by R_ about the point (or atom) `about`, which is brought to t."""
    out = {"atoms": {}, "bonds": st["bonds"], "radicals": st["radicals"], "charges": st["charges"]}
    X = xyz(st, list(st["atoms"])); X = (X - (P_(st, about) if isinstance(about, str) else about)) @ R_.T + t
    out["atoms"] = {i: [v[0], *x] for (i, v), x in zip(st["atoms"].items(), X)}
    return out
shift = lambda st, v: put(st, np.eye(3), v)

def normal(st, a, b, c): return unit_(np.cross(P_(st, b) - P_(st, a), P_(st, c) - P_(st, a)))
def rad(st, *who): return dict(st, radicals=list(who))

def pulled(p, anion, d, way=None):
    """The freed chain with its radical carbon d from S41, straight back along the old bond or along `way`."""
    s = P_(anion, "m41"); u = unit_(P_(p, "m9") - s) if way is None else way
    return shift(p, s + u * d - P_(p, "m9"))

def b_reductive(p, _):
    e, way = put(EY, rot(p[:4]), np.zeros(3), "m100"), unit3(*p[11:13]); t = P_(e, "m114") + p[8:11]
    n, c = (put(st, rot(p[4:8]), t, P_(TEA, "m200")) for st in (TEA, TEAP))
    t1, red = rad(e, "m100", "m114"), rad(e, "m100")
    return [merge(t1, shift(n, 3.0 * way)), merge(t1, n), merge(red, c), merge(red, shift(c, 3.0 * way))]

def chain_at(p, f):
    return {k: put(st, rot(p[4:8]), p[8:11], P_(f["d"], "m40")) for k, st in f.items()}

def b_activation(p, f, before=("m100",), after=(), back=False):
    """before, after: the dye's unpaired electrons until and once it has given one away; back: the chain is capped again."""
    e, c, far, off = put(EY, rot(p[:4]), np.zeros(3), "m100"), chain_at(p, f), unit3(*p[11:13]), unit3(*p[13:15])
    start, given = rad(e, *before), rad(e, *after); gone = merge(given, c["a42"], pulled(c["p"], c["a42"], 5.0, off))
    return [merge(start, shift(c["d"], 3.0 * far)), merge(start, c["d"]), merge(given, c["ra"]),
            *([gone, merge(e, c["d"])] if back else [merge(given, c["a42"], pulled(c["p"], c["a42"], CONTACT)), gone])]
b_oxidative = lambda p, f: b_activation(p, f, ("m100", "m114"), ("m114",), True)

def b_deactivation(p, f):
    c, off, way = chain_at(np.r_[p[:4], p[:4], 0, 0, 0], f), unit3(*p[11:13]), unit_(p[13:16])
    R_ = rot(p[4:8]); t = P_(c["d"], "m41") + p[8:11]
    n, q = (put(st, R_, t, P_(TEA, "m200")) for st in (TEA, TEAP))
    return [merge(c["a41"], pulled(c["p4"], c["a41"], 5.5, off), shift(q, 2.5 * way)), merge(c["a41"], pulled(c["p4"], c["a41"], CONTACT), q),
            merge(c["d"], n), merge(c["d"], shift(n, 2.5 * way))]

def ember(st, i):
    """Where anim.py draws the electron of radical i: 0.95 A out on the camera's side of the orbital, or past a lone O."""
    nb = [y if x == i else x for x, y, _ in st["bonds"] if i in (x, y)]
    if len(nb) < 3: return P_(st, i) + 0.95 * unit_(P_(st, i) - P_(st, nb[0]))
    n = normal(st, *nb[:3]); n = n if n[2] > 0 else -n; x = min(1, max(0, (n[2] - 0.45) / 0.45)); side = np.array([n[0], n[1], 0])
    return P_(st, i) + 0.95 * unit_(n + 0.58 * x * x * (3 - 2 * x) * side / (np.linalg.norm(side) + 1e-9))    # it leans out of the line of sight

def sign_at(st, i):
    """Where anim.py draws the + or - of atom i: beside it, away from its bonds and from its own electron."""
    v = sum(unit_(P_(st, i) - P_(st, y if x == i else x)) for x, y, _ in st["bonds"] if i in (x, y))
    if i in st["radicals"]: v = 0.4 * v - 1.5 * unit_(ember(st, i) - P_(st, i))
    return P_(st, i)[:2] + 0.9 * unit_(v[:2])

def piece(i):
    """Which molecule an atom came with: dye, amine, chain or dithiobenzoate."""
    n = int(i[1:] if i[0] == "m" else i[2:].split("-")[0]); return "E" if 100 <= n < 200 else "N" if n >= 200 else "S" if n >= 40 else "P"

class Cost:
    """Scores a clip's states (screen frame): atoms covering the reacting ones, molecules overlapping on screen or in
    space (also on the way between states), the size of the frame, and the clip's own wishes."""
    def __init__(s, sts, keys, kbonds, wish):
        s.ids = ids = list(sts[0]["atoms"]); s.keys, s.wish = keys, wish; el = [sts[0]["atoms"][i][0] for i in ids]
        s.r = np.array([RAD[e] for e in el]); pc = [piece(i) for i in ids]; ix = {i: k for k, i in enumerate(ids)}
        adj = {i: {i} for i in ids}
        for st in sts:
            for a, b, _ in st["bonds"]: adj[a].add(b); adj[b].add(a)
        two = {i: set().union(*(adj[j] for j in adj[i])) for i in ids}; three = {i: set().union(*(adj[j] for j in two[i])) for i in ids}
        I, J, W, C = [], [], [], []
        for a in range(len(ids)):
            for b in range(a + 1, len(ids)):
                if ids[b] in (two if pc[a] == pc[b] else adj)[ids[a]]: continue
                h = (el[a] == "H") + (el[b] == "H"); far_ = pc[a] != pc[b]; split = {pc[a], pc[b]} == {"S", "P"}
                I.append(a); J.append(b); W.append((2.5, 0.8, 0.25)[h] if far_ else (0.3, 0.08, 0.02)[h])
                C.append(1.65 if not far_ or ids[b] in three[ids[a]] else ((3.0, 2.5, 2.0) if split else (3.4, 2.8, 2.3))[h])
        s.I, s.J, s.W, s.C = map(np.array, (I, J, W, C))
        s.kix = [ix[k] for k in keys]; s.near = np.array([[j in adj[k] for j in ids] for k in keys])
        s.kb = [[(ix[a], ix[b]) for a, b in kbonds if any({a, b} == set(x[:2]) for x in st["bonds"])] for st in sts]
    def __call__(s, sts):
        X = np.array([[st["atoms"][i][1:4] for i in s.ids] for st in sts]); c = 0.0
        d = X[:, s.I] - X[:, s.J]; rr = s.r[s.I] + s.r[s.J] + 0.12
        c += (np.maximum(0, rr - np.hypot(d[..., 0], d[..., 1])) / rr * s.W).sum() / len(X)
        mid = np.array([p_ + (q - p_) * f for p_, q in zip(X, X[1:]) for f in (0, 0.25, 0.5, 0.75)] + [X[-1]])
        g = np.linalg.norm(mid[:, s.I] - mid[:, s.J], axis=2); c += 40 * (g < 1.65).sum() + 6 * np.maximum(0, s.C - g).sum(1).max() + 1.0 * np.maximum(0, s.C - g).sum() / len(mid)
        for k, st in enumerate(sts):
            pts = [(X[k, i], s.r[i] + 0.1, nb) for i, nb in zip(s.kix, s.near)]
            for a, b in s.kb[k]:
                own = np.zeros(len(s.ids), bool); own[[a, b]] = True; pts += [(X[k, a] + (X[k, b] - X[k, a]) * f, 0.15, own) for f in (0.35, 0.5, 0.65)]
            em = [(ember(st, i), i) for i in st["radicals"]]; pts += [(e, 0.35, np.array([j == i for j in s.ids])) for e, i in em]
            for q, r_, own in pts:
                v = X[k] - q; g = np.maximum(0, s.r + r_ - np.hypot(v[:, 0], v[:, 1])) / (s.r + r_) * (v[:, 2] > 0.2); c += 2.5 * g[~own].sum() / len(X)
            for i in st["charges"]:            # nothing in front of or behind a drawn charge, or it seems to belong there
                v = X[k, :, :2] - sign_at(st, i); g = np.maximum(0, 1 - np.hypot(*v.T) / (s.r + 0.5)) * np.where(s.r > 0.25, 1, 0.4); g[s.ids.index(i)] = 0; c += 2.5 * g.sum() / len(X)
            for e, i in em:
                for j in s.kix:
                    v = e - X[k, j]; c += 2.5 * (s.ids[j] != i and v[2] > 0) * max(0, 1 - np.hypot(v[0], v[1]) / 0.7) / len(X)
        w, h = np.ptp(X[..., 0]), np.ptp(X[..., 1])
        return c + 1.2 * max((w / 2 + 0.65) * 1.07 * 9 / 16, (h / 2 + 0.65) * 1.16) + s.wish(sts)      # anim.py's frame, half its height

out_of = lambda v, lo, hi: max(0, lo - v) + max(0, v - hi)
def dye_turn(st):
    """A flat dye, not edge-on, held as in the excitation clip: carboxyphenyl up, the O that carries an electron on the right."""
    return (12 * out_of(abs(normal(st, "m100", "m104", "m110")[2]), 0.65, 0.9) + 2 * max(0, 0.7 - unit_(P_(st, "m123") - P_(st, "m100"))[1])
            + 2 * max(0, 0.6 - unit_(P_(st, "m114") - P_(st, "m115"))[0]))
def dtb_turn(st):
    """The C(=S)S group and its phenyl both seen from the side they are flat on."""
    return 8 * out_of(abs(normal(st, "m40", "m42", "m43")[2]), 0.65, 0.95) + 6 * max(0, 0.55 - abs(normal(st, "m43", "m45", "m47")[2]))
gap = lambda st, a, b, lo, hi: 6 * out_of(np.linalg.norm(P_(st, a) - P_(st, b)), lo, hi)
def lone(st, to):
    """How well the amine's lone pair points at atom `to`."""
    return 6 * max(0, 0.85 - orb(st, "m200") @ unit_(P_(st, to) - P_(st, "m200")))
heavy_xy = lambda st, skip="": [(i, np.array(v[1:3])) for i, v in st["atoms"].items() if v[0] != "H" and piece(i) not in skip]
def parted(st):
    """Open background between the dye and the dithiobenzoate on screen: no two heavy atoms nearer than 1.5 A there."""
    a, b = (np.array([x for _, x in heavy_xy(st, o)]) for o in ("PS", "PE")); return 3 * np.maximum(0, 1.5 - np.linalg.norm(a[:, None] - b[None], axis=2)).sum()
def bare(st):
    """The chain's radical carbon, its electron and the way to S41 in plain view, no other heavy atom on top of them."""
    c, s = P_(st, "m9"), P_(st, "m41"); spots = [(c, 0.95), (ember(st, "m9"), 0.8)] + [(c + (s - c) * f, 0.6) for f in (0.35, 0.5, 0.65)]
    return 5 * sum(max(0, d - np.hypot(*(x - q[:2]))) for q, d in spots for i, x in heavy_xy(st) if i not in ("m9", "m41"))
def lone_s(st):
    """Nothing but its own two carbons near the new C-S41 bond on screen, hydrogens included: a methyl H behind S41 reads as a bond."""
    s41 = P_(st, "m41")[:2]; return 6 * sum(max(0, 1.15 - np.hypot(*(np.array(v[1:3]) - s41))) for i, v in st["atoms"].items() if i not in ("m9", "m40", "m41"))
right_of = lambda st, a, b, d: 3 * max(0, d - (P_(st, a) - P_(st, b))[0])

CLIPS = {   # name: (build, has a chain, number of parameters, key atoms, key bonds, wishes)
 "reductive": (b_reductive, False, 13, ("m200", "m100", "m114"), (),
    lambda s: dye_turn(s[1]) + gap(s[1], "m200", "m114", 3.5, 4.1) + lone(s[1], "m114") + right_of(s[1], "m200", "m114", 2.5)),
 "activation": (b_activation, True, 15, ("m40", "m41", "m42", "m9", "m100"), (("m9", "m41"), ("m40", "m41"), ("m40", "m42")),
    lambda s: dye_turn(s[1]) + dtb_turn(s[1]) + gap(s[1], "m40", "m100", 3.5, 6.0) + right_of(s[1], "m9", "m40", 1.5) + parted(s[1]) + parted(s[2]) + parted(s[4])),
 "oxidative": (b_oxidative, True, 15, ("m40", "m41", "m42", "m9", "m100", "m114"), (("m9", "m41"), ("m40", "m41"), ("m40", "m42")),
    lambda s: dye_turn(s[1]) + dtb_turn(s[1]) + gap(s[1], "m40", "m100", 3.5, 6.0) + right_of(s[1], "m9", "m40", 1.5) + parted(s[1]) + parted(s[2])),
 "deactivation": (b_deactivation, True, 16, ("m40", "m41", "m42", "m9", "m200"), (("m9", "m41"), ("m40", "m41"), ("m40", "m42")),
    lambda s: dtb_turn(s[2]) + gap(s[1], "m41", "m200", 3.6, 5.0) + lone(s[2], "m41") + right_of(s[2], "m9", "m41", 1.2) + right_of(s[2], "m40", "m43", 0.5) + bare(s[0]) + bare(s[1]) + lone_s(s[2]) + lone_s(s[3])
              + 4 * abs(unit_(P_(s[0], "m200") - P_(s[1], "m200"))[2])),
}
CONFORMERS = [23, 25, 26, 32, 37, 42, 47, 48, 56, 62, 75, 79, 83, 133, 142, 179, 199]    # of seeds 1..199, those whose heavy atoms move < 1.2 A from form to form

def search(job):
    name, seed, steps = job; build, has, npar, keys, kb, wish = CLIPS[name]; g = np.random.default_rng(seed)
    f = family(CONFORMERS[seed % len(CONFORMERS)]) if has else None; best = None
    quats = [slice(0, 4), slice(4, 8)]
    def tidy(p):
        for q in quats: p[q] /= np.linalg.norm(p[q])
        p[11:13] = np.clip(p[11:13], -0.6, 0.6)
        if npar == 15: p[13:15] = np.clip(p[13:15], -0.6, 0.6)
        return p
    def start():
        p = g.normal(size=npar); p[8:11] = [4, 0, 1] + g.normal(size=3); p[11:15] *= 0.3
        if name != "deactivation": p[:4] = Rotation.from_euler("yx", EXC_TURN, degrees=True).as_quat() + 0.2 * p[:4]
        return tidy(p)
    cost = Cost(build(start(), f), keys, kb, wish); ev = lambda p: cost(build(p, f))
    c, p = min(((ev(q), n, q) for n, q in enumerate(start() for _ in range(60))), key=lambda x: x[:2])[::2]; best = (c, p)
    for n in range(steps):
        T = 1.5 * (1 - n / steps) ** 2 + 1e-3; q = p + g.normal(size=npar) * (0.02 + 0.5 * (1 - n / steps)) * (g.random(npar) < 0.35) * np.r_[np.full(8, 0.35), np.full(npar - 8, 1.0)]
        cq = ev(tidy(q))
        if cq < c or g.random() < np.exp((c - cq) / T): c, p = cq, q
        if c < best[0]: best = (c, p)
    return name, best[0], CONFORMERS[seed % len(CONFORMERS)], [round(float(x), 4) for x in best[1]]

# ---- emit --------------------------------------------------------------------
DYE, AMINE = "#ff5238", "#ffc23d"
GROUPS = [(TEAL, range(1, 15)), (BLUE, [40, *range(43, 49)]), (DYE, range(100, 129)), (AMINE, range(200, 207))]
S1, T1, GROUND = (1.0, "#b8ff4a"), (0.6, "#ffb84a"), (0.0, DYE)
GREEN, YELLOW = "#4dff8c", "#d4ff4a"
POSES = {     # clip: (seed of the chain conformer, layout parameters), found by --search; the last three then polished by the same walk, started there and run cooler
 'reductive': (None, [0.3148, -0.2404, 0.3145, 0.8626, 0.389, -0.1847, -0.7557, -0.4935, 2.5842, -1.2053, 2.8919, 0.6, 0.5765]),
 'activation': (23, [-0.2357, 0.3456, -0.2539, 0.8721, -0.5593, 0.4942, -0.4102, 0.5241, 5.5477, -0.5361, 1.3565, 0.0096, -0.6, 0.3245, -0.3506]),
 'deactivation': (83, [0.5782, 0.3841, -0.7158, -0.0756, -0.8168, 0.4322, 0.307, 0.2277, 1.1782, 3.3582, 2.5769, -0.2426, -0.3818, 9.2049, -1.3899, 0.0588]),
 'oxidative': (23, [-0.2434, 0.3401, -0.2128, 0.8831, -0.5747, 0.4725, -0.3851, 0.546, 5.6612, -0.2581, 1.6008, -0.2804, -0.4798, 0.2336, 0.5296]),
}
NET, MADE = {}, {}           # the dye's own charge in every state, per clip; and the clips, for the checks below

def out(name, states, holds, moves, note, net, glow=None, focus=(), **opts):
    """glow: the dye's (level, colour) per state; net: the dye's charge per state."""
    c = np.mean([v[1:4] for st in states for v in st["atoms"].values()], axis=0)
    sts = [put(st, SCREEN.T, np.zeros(3), c) for st in states]                    # screen frame -> world
    if glow: opts["excited"] = {"atoms": EYI, "levels": [g[0] for g in glow], "colors": [g[1] for g in glow]}
    NET[name] = net; MADE[name] = dict(opts, states=sts, glow=glow or [GROUND] * len(sts))
    return "petraft-" + name, sts, holds, moves, note, GROUPS, lambda s: s, dict(opts, focus=[m_(i) for i in focus])

def posed(name):
    conf, p = POSES[name]
    return CLIPS[name][0](np.array(p), family(conf) if conf else None)

def main():
    if "--search" in sys.argv:
        import multiprocessing as mp
        with mp.Pool(max(1, (os.cpu_count() or 2) // 2)) as pool:
            res = pool.map(search, [(n, s, 4000) for s in range(2 * len(CONFORMERS)) for n in CLIPS], chunksize=1)
        for n in CLIPS: _, _, conf, p = min((r for r in res if r[0] == n), key=lambda r: r[1]); POSES[n] = (conf, p); print(repr(n), (conf, p))
    e = put(EY, Rotation.from_euler("yx", EXC_TURN, degrees=True).as_matrix(), np.zeros(3), "m100")
    clips = [
     out("excitation", [e, e, e, e, rad(e, "m100", "m114")], [1.1, 1.1, 0.5, 0.6, 2.0], [0.7, 0.8, 0.7, 0.8],      # S0 -> T1 is spin-forbidden: the triplet is reached through S1
         "eosin Y absorbs green light (S1) and gives it back as yellow-green fluorescence, or crosses to the triplet (T1, two unpaired electrons) that reacts",
         [-2] * 5, [GROUND, S1, GROUND, S1, T1], (100, 101, 113, 107),
         photons=[{"move": 0, "dir": "in", "color": GREEN}, {"move": 1, "dir": "out", "color": YELLOW}, {"move": 2, "dir": "in", "color": GREEN}]),
     out("reductive", posed("reductive"), [0.7, 0.4, 1.0, 1.4], [1.1, 1.6, 1.1],
         "triethylamine gives the triplet dye one electron, which pairs there: the reduced dye and a flat amine radical cation, one unpaired electron each",
         [-2, -2, -3, -3], [T1, T1, GROUND, GROUND], (100, 114, 200), hops=[{"move": 1, "from": "m200", "to": "m114"}], signs=["m200"]),
     out("activation", posed("activation"), [0.8, 0.4, 0.9, 0.5, 1.5], [1.2, 1.6, 1.2, 1.2],
         "the reduced dye passes its electron to the C=S of the dormant chain; the chain's C-S bond breaks: PhCS2(-) + Pn*",
         [-3, -3, -2, -2, -2], None, (40, 41, 42, 9), hops=[{"move": 1, "from": "m100", "to": "m40"}], signs=["m42"]),
     out("deactivation", posed("deactivation"), [0.9, 0.3, 0.9, 1.4], [1.2, 1.7, 1.0],
         "Pn* bonds to the S(-) of the dithiobenzoate, whose spare electron returns to the amine radical cation",
         None, None, (40, 41, 42, 9, 200), hops=[{"move": 1, "from": "m41", "to": "m200"}], signs=["m41", "m200"]),
     out("oxidative", posed("oxidative"), [0.8, 0.4, 0.8, 0.8, 1.3], [1.2, 1.6, 1.3, 1.7],
         "the triplet dye itself gives the electron; the chain leaves and adds back, and the oxidised dye takes an electron back",
         [-2, -2, -1, -1, -2], [T1, T1, GROUND, GROUND, GROUND], (40, 41, 42, 9), hops=[{"move": 1, "from": "m100", "to": "m40"},
         {"move": 3, "from": "m42", "to": "m114"}], signs=["m42"])]
    check()                  # nothing is written unless every clip passes
    for *args, turn, opts in clips: emit(*args, turn=turn, **opts)

# ---- self-check ----------------------------------------------------------------
# the dye's states as proper Lewis forms: (SMILES, charge, maps of the atoms that carry an unpaired electron)
EY_RED = ("[O-:114][c:104]1[c:103]([Br:116])[cH:102][c:101]2[C:100](" + ARYL + ")[c:113]3[cH:112][c:111]([Br:119])[c:110]([O-:115])"
          "[c:109]([Br:118])[c:108]3[O:107][c:106]2[c:105]1[Br:117]")
EY_FORMS = {-2: (EY_SMI, set()), -1: (EY_SMI.replace("[O-:114]", "[O:114]"), {114}), -3: (EY_RED, {100}),
            "T1": (EY_RED.replace("[O-:114]", "[O:114]"), {100, 114})}
def check():
    for q, (smi, r) in EY_FORMS.items():
        m = Chem.MolFromSmiles(smi); a = {x.GetAtomMapNum(): x for x in m.GetAtoms()}
        assert sorted(a) == list(range(100, 129)) and Chem.GetFormalCharge(m) == (-2 if q == "T1" else q), q
        assert {n for n, x in a.items() for _ in range(x.GetNumRadicalElectrons())} == r, (q, r)
    loose = {m_(i) for i in (*XAN, 114, 115, 126, 127, 128)}        # atoms with a spread-out bond or charge: vouched for by EY_FORMS
    X = {i: P_(EY, i) for i in EYI}; D = lambda a, b: np.linalg.norm(X[m_(a)] - X[m_(b)])
    for a in MIRROR:
        for b in MIRROR: assert abs(D(a, b) - D(MIRROR[a], MIRROR[b])) < 1e-6, ("xanthene symmetry", a, b)
    assert max(abs(X[m_(a)][2]) for a in MIRROR) < 1e-6, "xanthene flat"
    sag = lambda st: abs((P_(st, "m200") - P_(st, "m201")) @ normal(st, "m201", "m203", "m205"))
    assert sag(TEAP) < 0.06 and sag(TEA) > 0.3, (sag(TEA), sag(TEAP))
    Z = Chem.GetPeriodicTable().GetAtomicNumber; home = lambda i: "SP" if piece(i) in "SP" else piece(i)
    for name, c in MADE.items():
        sts, net = c["states"], NET[name]; ids = set(sts[0]["atoms"]); has_dye = "m100" in ids; assert has_dye == bool(net)
        total, sums = set(), []
        for k, st in enumerate(sts):
            at = (name, "state", k); q, rads = st["charges"], st["radicals"]
            assert set(st["atoms"]) == ids and all(st["atoms"][i][0] == sts[0]["atoms"][i][0] for i in ids), at
            bo = dict.fromkeys(ids, 0)
            for a, b, o in st["bonds"]: bo[a] += o; bo[b] += o
            for i in ids - loose:                   # bonds + unpaired electron = valence; a minus uses one up, N(+) has one more
                el = st["atoms"][i][0]; assert bo[i] + (i in rads) == VAL[el] + q.get(i, 0), (*at, i, el, bo[i], q.get(i, 0))
            assert not misfits(st) and not clashes(st), (*at, misfits(st), clashes(st))
            for fr in fragments(st):                # an odd number of electrons in a molecule = an odd number unpaired
                e = sum(Z(st["atoms"][i][0]) - q.get(i, 0) for i in fr) - (net[k] if "m100" in fr else 0)
                assert e % 2 == sum(i in rads for i in fr) % 2, (*at, fr[0])
            if has_dye: assert {i for i in rads if piece(i) == "E"} == {m_(r) for r in EY_FORMS["T1" if c["glow"][k] == T1 else net[k]][1]}, at
            sums.append({g: sum(v for i, v in q.items() if home(i) == g) + (net[k] if g == "E" and has_dye else 0) for g in ("E", "N", "SP")})
            total.add(sum(sums[-1].values()))
        assert len(total) == 1, (name, "charge not conserved", total)
        hops = {h["move"]: (h["from"], h["to"]) for h in c.get("hops", [])}
        for k, (s0, s1) in enumerate(zip(sts, sts[1:])):
            want = dict.fromkeys(sums[k], 0)        # a hop, and nothing else, takes one electron from one molecule to another
            if k in hops:
                f, t = hops[k]; want[home(f)] += 1; want[home(t)] -= 1
                assert f in s0["radicals"] or s0["charges"].get(f, 0) < 0 or f in s1["radicals"], (name, k, f)     # it was there to give
                assert (t in s0["radicals"]) != (t in s1["radicals"]), (name, k, t)                                 # and pairs or sits alone there
            assert {g: sums[k + 1][g] - sums[k][g] for g in want} == want, (name, "move", k, "electrons")
            union = list({frozenset(b[:2]): b for st in (s0, s1) for b in st["bonds"]}.values())
            for x in (0.25, 0.5, 0.75):
                mid = {"atoms": {i: [v[0], *((1 - x) * P_(s0, i) + x * P_(s1, i))] for i, v in s0["atoms"].items()}, "bonds": union}
                assert not clashes(mid), (name, "clash in move", k, x)
        A = np.array([xyz(st, list(sts[0]["atoms"])) for st in sts]) @ SCREEN.T
        P = np.array([home(i) for i in sts[0]["atoms"]]); heavy = np.array([v[0] != "H" for v in sts[0]["atoms"].values()])
        G = [np.linalg.norm(a[(P == g) & heavy][:, None] - a[(P == h) & heavy][None], axis=2).min() for a in A for g, h in (("E", "N"), ("E", "SP"), ("N", "SP"))
             if (P == g).any() and (P == h).any()]
        assert not G or min(G) > 3.0, (name, min(G))
        print("CHECK %-12s ok: %d states, total charge %+d, unpaired electrons %s, frame %.1f x %.1f A, closest approach of two molecules %s" % (name,
              len(sts), total.pop(), [len(st["radicals"]) for st in sts], np.ptp(A[..., 0]), np.ptp(A[..., 1]), "%.2f A" % min(G) if G else "-"))

if __name__ == "__main__": main()
