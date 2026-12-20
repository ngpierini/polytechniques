# Emulsion polymerization of styrene with persulfate: the three single-molecule clips.
#   py -3 scripts/blender/mech_emulsion.py <out_dir>            -> <out_dir>/em-*.anim.json
#   py -3 scripts/blender/mech_emulsion.py <out_dir> --dft <sulfate.xyz> <styryl.xyz>   first rebuilds the DFT table below from the two files
#   py -3 scripts/blender/mech_emulsion.py <out_dir> --search   also repeats the conformer and layout search (minutes) and prints its best POSES
#
#   em-decomposition   S2O8(2-) -> 2 SO4(-.): the O-O bond breaks, one electron to each O
#   em-aqueous         SO4(-.) + styrene + styrene -> (-)O3S-O-[CH2-CH(Ph)]-CH2-CH.(Ph), in water
#   em-propagation     a polystyryl radical adds two styrenes, head to tail, inside the particle
# SO4(-.) + styrene gives a benzyl-type radical: pulse radiolysis, Aust. J. Chem. 1979, 32, 2611. Two styrenes
# make it surface active (z = 2 to 3 for styrene with persulfate): Thickett & Gilbert, Polymer 2007, 48, 6965.
#
# Geometry
#   S2O8(2-)   the measured anion of Na2S2O8 (Allan, Acta Cryst. E 2006, 62, i44; COD 2208366): inversion centre, S-O-O-S 180.
#              MMFF94 alone gives O-O 1.467 A, S-O-O 112 and S-O-O-S 155 degrees, so it is not used here.
#   SO4(-.)    C2v, two long S-O 1.501 A at 93.6 degrees, two short 1.443 A at 113.8: wB97X-D3/def2-TZVP in continuum water
#              (Fedunov et al., J. Phys. Chem. A 2023, 127, 4704, SI table S2.4). MMFF94 makes all four alike (1.474 A).
#              The unpaired electron is really shared by the two long O; one Lewis form is drawn, the minus on the other O.
#   the rest   MMFF94 (RDKit) with the restraints in build(). It handles the sulfate ester well (S-O 1.63 and 1.46 A;
#              crystals 1.60-1.63 and 1.44-1.47) and types the radical carbon as sp2, so each ring is held within 20 degrees of it.
#   tacticity  free-radical polystyrene is atactic with a slight syndiotactic lean, so the chain's dyads are set (TACT), not left to the seed.
#   contact    the CH2 of styrene D_CC or D_OC from the radical atom, on the axis of its singly occupied orbital (for O: where the
#              ester bond will be), R...CH2=CH at ATTACK degrees. A drawing choice, near the angle of the transition state.
#   crossing   each addition then passes through a transition state computed for this film (DFT, wB97X-3c, gas phase): sulfate radical
#              + styrene, and PhCH(.)CH3 + styrene for both the polystyryl radical and the second addition in water. At the DFT
#              positions: the attacking atom, the CH2, the CH and everything bonded to them, and the whole sulfate. The rest is MMFF94.
#              One liberty, crossing() explains it: the turn about the forming bond is the clip's, not the computed one.
#              Published values for other carbon radicals: 106-113 degrees at 2.2-2.3 A (Heuts, Handbook of Radical
#              Polymerization, Wiley 2002, ch. 1, tables 1.3 and 1.4). Between the states the atoms move in straight lines: not a calculated path.
import os, sys, copy, json, re
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
src = lambda f, end: compile(open(os.path.join(HERE, f), encoding="utf-8").read().split(end)[0], f, "exec")
exec(src("mech_raft.py", "# ---- 1 initiation"))                                   # emit, embed, merge, clashes, misfits, screen axes ...
FRP = {"__file__": os.path.join(HERE, "mech_frp.py"), "__name__": "frp"}
exec(src("mech_frp.py", "# ---------------------------------------------------------------- 1 decomposition"), FRP)     # derive, extended, torsion
derive, torsion, ph = FRP["derive"], FRP["torsion"], FRP["ph"]
from itertools import permutations
from scipy.spatial.transform import Rotation
from clip_check import VAL, VDW
from molecules import fragments

CORAL, GREEN, CHAIN, GREEN_IN = "#ff7a59", "#3ddc97", "#589fff", "#55e8a6"        # GREEN_IN: the same green, lighter, for inside the green styrene
D_CC, D_OC, ATTACK = 3.2, 3.0, 107.0
SCREEN = np.array([RIGHT, UP, CV])           # layouts are made in screen axes: x right, y up, z toward the camera
m_ = lambda *n: ["m%d" % k for k in n]
X_ = lambda st, ids: xyz(st, ids)
angle = lambda st, a, b, c: float(np.degrees(np.arccos(unit_(P_(st, a) - P_(st, b)) @ unit_(P_(st, c) - P_(st, b)))))
dist = lambda st, a, b: float(np.linalg.norm(P_(st, a) - P_(st, b)))

def moved(st, R_, t, about=None):
    """Copy of st turned by R_ about the point `about` (default: its middle), then shifted by t."""
    X = X_(st, st["atoms"]); c = X.mean(0) if about is None else np.asarray(about, float)
    return dict(st, atoms={i: [v[0], *x] for (i, v), x in zip(st["atoms"].items(), ((X - c) @ np.asarray(R_).T + c + t).tolist())})

def swapped(st, pairs):
    """Copy of st with the places of equivalent atoms exchanged: the two sides of a phenyl, the two H of a CH2."""
    st = copy.deepcopy(st)
    for a, b in pairs: st["atoms"][a], st["atoms"][b] = st["atoms"][b], st["atoms"][a]
    return st

# ---- sulfur species ------------------------------------------------------------
SO4 = "[O-:%d][S:%d](=[O:%d])(=[O:%d])[O:%d]"          # ends on the O that bonds or carries the electron
so4 = lambda b: SO4 % (b + 2, b, b + 3, b + 4, b + 1)

def sulfate_radical(b, ref):
    """The radical anion laid on the sulfate group of ref whose S is number b."""
    a, c = np.radians(93.6 / 2), np.radians(113.8 / 2); s = embed(so4(b), optimise=False)
    for i, p in zip(m_(b, b + 1, b + 2, b + 3, b + 4), ((0, 0, 0), (1.501 * np.sin(a), 1.501 * np.cos(a), 0), (-1.501 * np.sin(a), 1.501 * np.cos(a), 0),
                                                      (0, -1.443 * np.cos(c), 1.443 * np.sin(c)), (0, -1.443 * np.cos(c), -1.443 * np.sin(c)))):
        s["atoms"][i][1:4] = p
    ids = m_(b, b + 1, b + 2, b + 3, b + 4); off = lambda q: ((X_(q, ids) - X_(ref, ids)) ** 2).sum()
    return min((moved(q, R_, t, (0, 0, 0)) for q in (s, swapped(s, [ids[3:]])) for R_, t in [kabsch(X_(q, ids), X_(ref, ids))]), key=off)      # either way round: its two =O are equivalent

def persulfate():
    a, b, c = 4.780, 5.575, 6.091; al, be, ga = np.radians((101.871, 103.337, 97.418))
    cx, cy = c * np.cos(be), c * (np.cos(al) - np.cos(be) * np.cos(ga)) / np.sin(ga)
    M = np.array([[a, b * np.cos(ga), cx], [0, b * np.sin(ga), cy], [0, 0, np.sqrt(c * c - cx * cx - cy * cy)]])
    # S1, O1 (peroxo), O2, O3, O4; O2 is trans to the O-O bond and 97 degrees from O1, the angle that becomes the radical's 93.6
    f = np.array([(.61154, .78124, .24744), (.5785, 1.0388, .4180), (.7722, .8959, .1113), (.3176, .6526, .1263), (.7701, .6451, .3949)])
    st = embed(so4(1) + "[O:12][S:11](=[O:14])(=[O:15])[O-:13]", optimise=False)
    for k in range(5):
        st["atoms"]["m%d" % (k + 1)][1:4] = M @ f[k]; st["atoms"]["m%d" % (k + 11)][1:4] = M @ ([1, 2, 1] - f[k])
    return st

def decomposition():
    p = persulfate(); o = (P_(p, "m2") + P_(p, "m12")) / 2
    x = unit_(P_(p, "m11") - P_(p, "m1")); y = P_(p, "m2") - o; y = unit_(y - (y @ x) * x); p = moved(p, np.array([x, y, np.cross(x, y)]), -o, o)
    p = moved(p, TILT_P.as_matrix(), (0, 0, 0), (0, 0, 0))          # S-O-O-S across the screen, turned a little so that no O hides another
    h = [sulfate_radical(b, p) for b in (1, 11)]
    u = unit_(P_(p, "m12") - P_(p, "m2")); way = unit_(u + [1.6, 0, 0])      # first apart along the bond, then each anion drifts off and turns
    s1 = merge(*(moved(q, np.eye(3), s * 1.1 * way) for q, s in zip(h, (-1, 1))))
    s2 = merge(*(moved(q, Rotation.from_rotvec(np.radians(r)).as_matrix(), s * np.array([2.0, 0.35, 0])) for q, s, r in zip(h, (-1, 1), TURNS)))
    return [p, s1, s2]

# ---- radical additions ---------------------------------------------------------
unit_smi = lambda b: "[CH2:%d][CH:%d](" % (b, b + 1) + ph(b + 2) + ")"
styrene = lambda b: "[CH2:%d]=[CH:%d]" % (b, b + 1) + ph(b + 2)
rings = lambda b: m_(*range(b + 2, b + 8))
conj = lambda b, before: [(before, *m_(b + 1, b + 2, b + 3))]
A, B = 41, 49                                  # the two styrenes: CH2, CH and ring from this map number on
HEADS = {                                       # name: (SMILES ending at the radical atom, backbone, first map number of the end unit)
    "aqueous": (so4(1), m_(1, 2), None),
    "propagation": ("[CH3:1][CH:2](" + ph(3) + ")" + unit_smi(9) + unit_smi(17), m_(1, 2, 9, 10, 17, 18), 17),
}

TACT, CENTRES = "rrm", (2, 10, 18, 42)          # dyads between the chain's neighbouring stereocentres: r racemo, m meso

def tactic(smi):
    """smi with the chain's stereocentres set: every unit is written the same way round, so the same mark twice is a meso dyad."""
    mark = "@"
    for n, d in zip(CENTRES, "m" + TACT):
        mark = mark if d == "m" else {"@": "@@", "@@": "@"}[mark]; smi = re.sub(r"\[CH:%d\]" % n, "[C%sH:%d]" % (mark, n), smi)
    return smi

def dyads(st):
    """The dyads read back from the coordinates, as far as the chain has formed."""
    back = m_(1, 2, 9, 10, 17, 18, A, A + 1, B); hand = []
    for a, c, b in zip(back[::2], back[1::2], back[2::2]):
        if not any({c, b} == set(x[:2]) for x in st["bonds"]): break
        hand.append(np.linalg.det([P_(st, q) - P_(st, c) for q in (a, "m%d" % (int(c[1:]) + 1), b)]) > 0)
    return "".join("rm"[int(x == y)] for x, y in zip(hand, hand[1:]))

def lobe_to(st, r, q):
    """Axis of the singly occupied p orbital of a planar radical carbon, on the side of the point q."""
    nb = [y if x == r else x for x, y, _ in st["bonds"] if r in (x, y)]; n = unit_(np.cross(P_(st, nb[1]) - P_(st, nb[0]), P_(st, nb[2]) - P_(st, nb[0])))
    return n if n @ (q - P_(st, r)) > 0 else -n

def contact(chain, r, mono, b, ref):
    """The styrene with its CH2 in front of radical r, turned about that axis to lie as nearly as it can as it will in `ref`;
    its equivalent atoms are numbered the way round they will be there, so nothing flips over later for no reason."""
    flip = [(p % (b + i), p % (b + j)) for i, j in ((3, 7), (4, 6)) for p in ("m%d", "hm%d-0")]
    e, st = min((faced(chain, r, q, b, ref) for q in (mono, swapped(mono, flip))), key=lambda x: x[0]); hs = ["hm%d-0" % b, "hm%d-1" % b]
    other = swapped(st, [hs]); off = lambda q: ((X_(q, hs) - X_(ref, hs)) ** 2).sum(); return other if off(other) < off(st) else st

def faced(chain, r, mono, b, ref):
    c2, ch = m_(b, b + 1); O = chain["atoms"][r][0] == "O"; p0 = P_(chain, r)
    n = unit_(P_(ref, c2) - P_(ref, r)) if O else lobe_to(chain, r, P_(ref, c2)); t = np.radians(ATTACK)
    ids = [i for i in mono["atoms"] if i[0] == "m"]; X = X_(mono, ids) - P_(mono, c2); a = unit_(P_(mono, ch) - P_(mono, c2))
    k = np.linalg.svd(X - X.mean(0))[2][2]; k = unit_(k - (k @ a) * a); src_ = np.array([a, k, np.cross(a, k)])
    e1 = unit_(np.cross(n, [0.3, 0.5, 0.8])); e2 = np.cross(n, e1); best = None
    for f in np.radians(range(0, 360, 2)):
        s = np.cos(f) * e1 + np.sin(f) * e2; aa = -np.cos(t) * n + np.sin(t) * s          # angle(r - CH2, CH - CH2) = ATTACK
        for sg in (1, -1):
            kk = sg * unit_(n - (n @ aa) * aa); R_ = np.array([aa, kk, np.cross(aa, kk)]).T @ src_
            e = ((X @ R_.T + p0 + n * (D_OC if O else D_CC) - X_(ref, ids)) ** 2).sum()
            if best is None or e < best[0]: best = (e, R_)
    return best[0], moved(mono, best[1], p0 + n * (D_OC if O else D_CC) - P_(mono, c2), P_(mono, c2))

def joined(smi, chain, mono, r, b, d):
    """What has just formed: the bond closed where the two met, the rest hardly moved. MMFF94 with those atoms held near their places."""
    c2, ch = m_(b, b + 1); u = unit_(P_(mono, c2) - P_(chain, r)); st = merge(copy.deepcopy(chain), moved(mono, np.eye(3), P_(chain, r) + d * u - P_(mono, c2)))
    return derive(smi, st, free=[r, c2, ch], soft=rings(b), softer=0.5, loose=0.4, tight=0.12, hfree=None, conj=conj(b, c2))

# ---- transition states --------------------------------------------------------------
# Rows: (index in the xyz file, element, x, y, z). First the attacking side, its radical atom first, then CH2, its two H, CH, its H, its ring C.
ROWS = {"sulfate": (4, 1, 0, 2, 3, 5, 13, 14, 6, 15, 7),                        # O, S, the other three O
        "styryl": (1, 0, 11, 2, 17, 25, 26, 18, 27, 19)}                        # CH, the CH3 that stands for the chain, H, ring C
# --- DFT table, written by --dft ---
DFT = {
 "sulfate": {"file": "sulfate_ts_final.xyz", "rows": [
  (4, 'O', 0.9552, 1.8888, -0.7154),
  (1, 'S', 1.9583, 0.677, -1.0873),
  (0, 'O', 3.2888, 1.2787, -1.2462),
  (2, 'O', 1.7925, -0.127, 0.125),
  (3, 'O', 1.463, 0.0606, -2.3123),
  (5, 'C', 1.3497, 3.6014, -1.8428),
  (13, 'H', 0.8822, 4.136, -1.0316),
  (14, 'H', 2.4122, 3.4269, -1.7633),
  (6, 'C', 0.683, 3.452, -3.012),
  (15, 'H', -0.3612, 3.7416, -3.044),
  (7, 'C', 1.2255, 2.9271, -4.2543),
]},
 "styryl": {"file": "styryl_ts_final.xyz", "rows": [
  (1, 'C', 1.6628, 0.0346, 0.2287),
  (0, 'C', 2.4828, 0.1388, -1.0109),
  (11, 'H', 2.0343, 0.5825, 1.0871),
  (2, 'C', 0.2307, -0.1069, 0.1763),
  (17, 'C', 2.3191, -1.9236, 1.0815),
  (25, 'H', 3.3285, -1.5625, 1.2237),
  (26, 'H', 1.6512, -1.7881, 1.92),
  (18, 'C', 2.0898, -2.8867, 0.1489),
  (27, 'H', 2.874, -3.0977, -0.5689),
  (19, 'C', 0.8429, -3.5961, -0.0614),
]},
}
# --- end of DFT table ---
COORD = lambda kind: np.array([row[2:] for row in DFT[kind]["rows"]], float)
def pauling(r0, d):
    """Bond order to draw for a length, Pauling's n = exp((r0 - d) / 0.3); never 1.5, which anim.py draws as an aromatic bond."""
    n = round(float(np.exp((r0 - d) / 0.3)), 2); return 1.49 if n == 1.5 else n

def table(paths):
    """Put the two transition states into this file, in place of the ones it has."""
    out = {}
    for kind, path in zip(ROWS, paths):
        L = open(path, encoding="utf-8").read().splitlines(); L = [l.split() for l in L[-int(L[0]):]] if len(L) == int(L[0]) + 2 else sys.exit("%s: one geometry expected" % path); X = np.array([l[1:4] for l in L], float); k = ROWS[kind]
        guess = open(os.path.join(os.path.dirname(path), "..", "guess", kind + "_ts0.xyz"), encoding="utf-8").read().splitlines()[1]
        two = len(k) - 6; assert dict(tuple(map(int, q.split(":"))) for q in guess.split()) == {1: k[0], 2: k[two], 3: k[two + 3]}, (path, guess)
        d = lambda a, b: np.linalg.norm(X[k[a]] - X[k[b]]); assert "".join(L[q][0] for q in k) == {"sulfate": "OSOOO", "styryl": "CCHC"}[kind] + "CHHCHC", path
        assert all(d(a, b) < 1.7 for a, b in [(int(kind == "sulfate"), q) for q in range(two) if q != int(kind == "sulfate")] + [(two, two + 1), (two, two + 2), (two, two + 3), (two + 3, two + 4), (two + 3, two + 5)]), (path, "atom order")
        assert 1.9 < d(0, two) < 2.5, (path, "not a transition state of this addition", d(0, two))
        out[kind] = {"file": os.path.basename(path), "rows": [(q, L[q][0], *(round(float(x), 4) for x in X[q])) for q in k]}
    s = open(__file__, encoding="utf-8").read(); a, b = "# --- DFT table, written by --dft ---\n", "# --- end of DFT table ---"
    text = "DFT = {\n" + "".join(' "%s": {"file": "%s", "rows": [\n%s]},\n' % (n, v["file"], "".join("  %s,\n" % (row,) for row in v["rows"])) for n, v in out.items()) + "}\n"
    with open(__file__, "w", encoding="utf-8", newline="\n") as f: f.write(s[:s.index(a) + len(a)] + text + s[s.index(b):])
    DFT.clear(); DFT.update(out)

def crossing(smi, chain, r, mono, b, after):
    """The transition state between the contact (chain, mono) and `after`. The computed structure is laid on the clip in two halves,
    the radical's and the styrene's, each as computed or as its mirror image, with the forming bond and both angles at it as computed.
    Only the turn of one half against the other about that bond is the clip's own: the computed models put the chain gauche to the
    new C-C, the clip's chain is extended, and a third of a turn and back during the reaction would show something that does not happen.
    These atoms stand still while MMFF94 settles the rest."""
    kind = "sulfate" if chain["atoms"][r][0] == "O" else "styryl"; D = COORD(kind); two = len(D) - 6; c2, ch = m_(b, b + 1); p0 = P_(chain, r)
    head = [["m2", "m1", *q] for q in permutations(("m3", "m4", "m5"))] if kind == "sulfate" else None
    if not head:
        nb = [y if x == r else x for x, y, _ in chain["bonds"] if r in (x, y)]; ring = "m%d" % (int(r[1:]) + 1); h = next(q for q in nb if q[0] == "h"); head = [[r, next(q for q in nb if q not in (h, ring)), h, ring]]
    toward = p0 + np.linalg.norm(D[two] - D[0]) * unit_(P_(mono, c2) - p0); fits = []
    for mirror in (1, -1):
        for ids in head:
            S, T = D[:two + 1] * [1, 1, mirror], np.array([*X_(chain, ids), toward]); R_, t = kabsch(S, T); Y = S @ R_.T + t; fits.append((((Y - T) ** 2).sum(), ids, Y))
    off, ids, Y = min(fits, key=lambda q: q[0]); put = dict(zip(ids, Y[:-1])); u = unit_(Y[-1] - Y[0]); fits = []
    for mirror in (1, -1):
        for hs in (["hm%d-0" % b, "hm%d-1" % b], ["hm%d-1" % b, "hm%d-0" % b]):
            ids = [c2, *hs, ch, "hm%d-0" % (b + 1), "m%d" % (b + 2)]; S = (D[two:] - D[two]) * [1, 1, mirror]; v = unit_(D[two] - D[0]) * [1, 1, mirror]
            T = (X_(mono, ids) - P_(mono, c2) + X_(after, ids) - P_(after, c2)) / 2; S = S @ Rotation.align_vectors([u], [v])[0].as_matrix().T
            for turn in np.radians(range(0, 360, 2)): Z = S @ Rotation.from_rotvec(turn * u).as_matrix().T; fits.append((((Z - T) ** 2).sum(), ids, Z + Y[-1]))
    off2, ids, Z = min(fits, key=lambda q: q[0]); put.update(zip(ids, Z)); R_, t = kabsch(X_(mono, ids), Z)
    start = {**{i: P_(chain, i) for i in chain["atoms"]}, **{i: R_ @ P_(mono, i) + t for i in mono["atoms"]}, **put}
    st = embed(smi + "." + styrene(b), seed=1); assert set(st["atoms"]) == set(start) and st["radicals"] == [r]          # embed() lists atoms in RDKit order
    Chem, AllChem = FRP["Chem"], FRP["AllChem"]; mol = Chem.AddHs(Chem.MolFromSmiles(smi + "." + styrene(b))); conf = Chem.Conformer(mol.GetNumAtoms())
    for k, i in enumerate(st["atoms"]): conf.SetAtomPosition(k, [float(x) for x in start[i]])
    mol.RemoveAllConformers(); mol.AddConformer(conf, assignId=True); ff = AllChem.MMFFGetMoleculeForceField(mol, AllChem.MMFFGetMoleculeProperties(mol))
    for k, i in enumerate(st["atoms"]): ff.AddFixedPoint(k) if i in put else ff.MMFFAddPositionConstraint(k, 0.2, 100.0)
    for _ in range(20):
        if ff.Minimize(maxIts=2000) == 0: break
    else: raise RuntimeError("transition state not settled")
    for k, i in enumerate(st["atoms"]): st["atoms"][i][1:4] = list(mol.GetConformer().GetAtomPosition(k))
    st["bonds"] = [[*q[:2], pauling(1.54, dist(st, c2, ch))] if set(q[:2]) == {c2, ch} else q for q in st["bonds"]] + [[r, c2, pauling(1.43 if kind == "sulfate" else 1.54, dist(st, r, c2))]]
    st["fit"] = "%.2f + %.2f" % ((off / (two + 1)) ** 0.5, (off2 / 6) ** 0.5); return st

def build(name, seed):
    """Chain radical, the two contacts, the two transition states, and what each addition gives: just formed (j) and relaxed (p)."""
    head, bb, end = HEADS[name]; r0 = bb[-1]; back = bb + m_(A, A + 1, B, B + 1); tors = [tuple(back[k:k + 4]) for k in range(len(back) - 3)]
    smi1, smi2 = head + unit_smi(A), head + unit_smi(A) + unit_smi(B)
    p2 = FRP["extended"](tactic(smi2) if end else smi2, seed, tors + conj(B, "m%d" % B)); e = FRP["LAST_E"]
    p1 = derive(smi1, p2, free=m_(A + 1), soft=rings(A), softer=1.6, conj=conj(A, "m%d" % A))
    c0 = derive(head, p1, free=[r0], soft=rings(end), softer=1.6, conj=conj(end, "m%d" % end)) if end else sulfate_radical(1, p1)
    sty = lambda b: min((embed(styrene(b), seed=s) for s in (1, 2, 3)), key=lambda s: abs(np.sin(np.radians(torsion(s, *m_(b, b + 1, b + 2, b + 3))))))
    a1 = contact(c0, r0, sty(A), A, p1); j1 = joined(smi1, c0, a1, r0, A, 1.45 if end is None else 1.56)
    b1 = contact(p1, "m%d" % (A + 1), sty(B), B, p2); j2 = joined(smi2, p1, b1, "m%d" % (A + 1), B, 1.56)
    t1 = crossing(head, c0, r0, a1, A, j1); t2 = crossing(smi1, p1, "m%d" % (A + 1), b1, B, j2)
    return {"t1": t1, "t2": t2, "c0": c0, "a1": a1, "j1": j1, "p1": p1, "b1": b1, "j2": j2, "p2": p2, "E": e, "bend": max(180 - abs(torsion(p2, *t)) for t in tors), "name": name}

STAGES = {          # per state: the pieces of build() it shows, seconds held, seconds of the move into it (anim.py stretches moves up to x1.5 to fill the slot)
    "aqueous": [(("c0", "far", "wait"), 1.0, 0), (("c0", "a1", "wait"), 0.1, 1.0), (("t1", "wait"), 0, 0.75), (("j1", "wait"), 0.3, 0.9), (("p1", "b1"), 0.1, 1.1), (("t2",), 0, 0.6), (("j2",), 0.1, 1.0), (("p2",), 1.5, 0.8)],
    "propagation": [(("c0", "far", "wait"), 1.0, 0), (("c0", "a1", "wait"), 0, 1.0), (("t1", "wait"), 0, 0.6), (("j1", "near"), 0, 1.15), (("p1", "b1"), 0, 1.0), (("t2",), 0, 0.6), (("j2",), 1.5, 1.15)],      # no time for a last settling move
}

def staged(g, p):
    """States in screen axes. p: turn of everything (rotation vector), then where styrene A comes from and where B waits,
    each a shift (3) and a turn (3, degrees) relative to its contact place; "near" is B halfway there."""
    R_ = Rotation.from_rotvec(p[:3]).as_matrix(); T = {k: moved(v, R_, (0, 0, 0), (0, 0, 0)) for k, v in g.items() if isinstance(v, dict)}
    for k, at, q in (("far", "a1", p[3:9]), ("wait", "b1", p[9:15]), ("near", "b1", p[9:15] / 2)): T[k] = moved(T[at], Rotation.from_rotvec(np.radians(q[3:])).as_matrix(), q[:3])
    return [merge(*(T[k] for k in row[0])) for row in STAGES[g["name"]]]

def halfway(s0, s1, x=0.5):
    union = list({frozenset(b[:2]): b for st in (s0, s1) for b in st["bonds"]}.values())
    return {"atoms": {i: [v[0], *((1 - x) * P_(s0, i) + x * P_(s1, i))] for i, v in s0["atoms"].items()}, "bonds": union, "radicals": [], "charges": {}}

def squeeze(s0, s1):
    """The most a kept bond shortens in a move (length over the shorter end value): atoms run in straight lines, so a bond that turns far shrinks on the way."""
    b0, b1 = ({frozenset(b[:2]) for b in st["bonds"]} for st in (s0, s1)); mids = [halfway(s0, s1, x) for x in (0.25, 0.5, 0.75)]
    return min(dist(mid, *b) / min(dist(s0, *b), dist(s1, *b)) for b in b0 & b1 for mid in mids)

def reacting(st):
    """The pair with a half-made bond, attacking atom first, or None: crossing() writes it in that order."""
    half = [b[:2] for b in st["bonds"] if 0 < b[2] < 1]; assert len(half) < 2; return half[0] if half else None

# ---- layout search ---------------------------------------------------------------
RAD = {"H": 0.20, "C": 0.30, "O": 0.30, "S": 0.36}
def electron(sts, k, i):
    """Where anim.py will draw the unpaired electron of atom i in state k: on a carbon, the lobe that faces the CH2 it adds to
    later, or the camera if it adds to nothing, leaning out of the line of sight."""
    st = sts[k]; p = P_(st, i)
    if reacting(st): return p + 0.95 * unit_(P_(st, reacting(st)[1]) - p)          # on the forming bond
    if st["atoms"][i][0] == "O": return p + 0.95 * orb(st, i)
    e = max(j for j in range(k, len(sts)) if i in sts[j]["radicals"]); new = [b for b in sts[e + 1]["bonds"] if i in b[:2] and set(b[:2]) not in [set(x[:2]) for x in sts[e]["bonds"] if x[2] >= 1]] if e + 1 < len(sts) else []
    n = lobe_to(st, i, p + (P_(sts[e], next(j for j in new[0][:2] if j != i)) - P_(sts[e], i) if new else [0, 0, 1])); t = min(1, max(0, (abs(n[2]) - 0.45) / 0.45))
    side = n * [1, 1, 0]; return p + 0.95 * unit_(n + 0.58 * t * t * (3 - 2 * t) * side / (np.linalg.norm(side) + 1e-9))

class Cost:
    """How badly a set of states reads: discs (atoms, bond middles, electrons, the minus sign) lying over one another on screen,
    molecules touching, rings seen edge-on, and the size of the frame."""
    def __init__(s, sts, keys):
        full = sts + [halfway(a, b) for a, b in zip(sts, sts[1:])]; s.n = len(sts); s.ids = ids = list(sts[0]["atoms"]); ix = {i: k for k, i in enumerate(ids)}; N = len(ids)
        el = [sts[0]["atoms"][i][0] for i in ids]; r = np.array([RAD[e] for e in el]); h = np.array([e == "H" for e in el]); s.apart = []; s.vdw = np.array([VDW[e] for e in el])
        I, J = np.triu_indices(N, 1); s.I, s.J = I, J; key = np.array([i in keys for i in ids]); s.maps = []
        base = np.where(h[I] & h[J], 0.25, np.where(h[I] | h[J], 0.7, 1.0)) * np.where(key[I] | key[J], 2.5, 1.0)
        for st in full:
            adj = np.zeros((N, N), bool)
            for a, b, _ in st["bonds"]: adj[ix[a], ix[b]] = adj[ix[b], ix[a]] = True
            s.apart.append(~(adj | (adj.astype(int) @ adj > 0))[I, J])          # more than two bonds away from each other
            lab = np.zeros(N, int)
            for k, f in enumerate(fragments(st)): lab[[ix[i] for i in f]] = k
            bonds = np.array([(ix[a], ix[b]) for a, b, _ in st["bonds"]]); hb = np.array([h[a] or h[b] for a, b in bonds])
            own = np.zeros((len(bonds), N), bool); own[np.arange(len(bonds)), bonds[:, 0]] = own[np.arange(len(bonds)), bonds[:, 1]] = True
            other = lab[I] != lab[J]                    # two molecules also want open water between them
            s.maps.append((np.where(adj[I, J], 0.30, r[I] + r[J] + 0.08 + 0.45 * other), base * np.where(other, 2.0, 1.0), other, bonds, own, np.where(hb, 0.4, 1.0)[:, None] * np.where(h, 0.4, 1.0)[None]))
        s.r = r; s.rings = [[ix[i] for i in rings(b)] for b in ((1, 9, 17, A, B) if "m20" in ix else (A, B))]; s.ix = ix
    def __call__(s, sts):
        c = 0.0; full = sts + [halfway(a, b) for a, b in zip(sts, sts[1:])]; every = []
        for k, (st, (rr, w, other, bonds, own, wb)) in enumerate(zip(full, s.maps)):
            X = X_(st, s.ids); w_ = 1.0 if k < s.n else 0.6; d = X[s.I] - X[s.J]; q = np.hypot(d[:, 0], d[:, 1])
            c += w_ * ((np.maximum(0, rr - q) / rr) * w).sum()
            if other.any(): c += 8 * w_ * np.maximum(0, 0.92 * (s.vdw[s.I] + s.vdw[s.J]) - np.linalg.norm(d, axis=1))[other].sum() * (k < s.n)
            M = X[bonds].mean(1); g = np.hypot(*(M[:, None, :2] - X[None, :, :2]).transpose(2, 0, 1)); c += w_ * 0.8 * (np.maximum(0, s.r + 0.12 - g) / (s.r + 0.12) * wb * ~own).sum()
            if k < s.n:
                every.append(X)
                spots = [(electron(sts, k, i), i, 0.45) for i in st["radicals"]] + [(P_(st, i) + 0.9 * unit_(orb(st, i) * [1, 1, 0]), i, 0.35) for i in st["charges"]]
                for e, i, re in spots:
                    v = np.hypot(X[:, 0] - e[0], X[:, 1] - e[1]); g = np.maximum(0, s.r + re - v) / (s.r + re); g[s.ix[i]] *= 0.4; c += 3.0 * g.sum()
                    if i in st["radicals"]: c += 12.0 * max(0, v[s.ix[i]] + 0.25 - np.delete(v, s.ix[i]).min())          # nearer its own atom than any other
                for ring_ in s.rings:
                    Q = X[ring_]; c += 3.0 * max(0, 0.6 - abs(unit_(np.cross(Q[2] - Q[0], Q[4] - Q[0]))[2]))
        for k, (X, Y) in enumerate(zip(every, every[1:])):            # and nothing brushes past anything on the way
            for x in (0.2, 0.4, 0.6, 0.8):
                Z = X + (Y - X) * x; c += 10 * np.maximum(0, 2.0 - np.linalg.norm(Z[s.I] - Z[s.J], axis=1))[s.apart[s.n + k]].sum()
        E = np.concatenate(every); w, h = np.ptp(E[:, 0]), np.ptp(E[:, 1])
        return c / s.n + 0.9 * max((w / 2 + 0.65) * 9 / 16, h / 2 + 0.65)

def search(job):
    name, seed = job
    try: g = build(name, seed)
    except (RuntimeError, IndexError, KeyError): return name, 1e9, seed, None
    sts = staged(g, np.zeros(15)); turn = 30 * max(0, 0.94 - min(squeeze(a, b) for a, b in zip(sts, sts[1:])))      # a new unit that must swing far to settle
    if turn > 3: return name, 1e9, seed, None
    keys = {HEADS[name][1][-1], *m_(A, A + 1, B, B + 1)}; rng = np.random.default_rng(seed); ax = unit_(P_(g["p2"], "m%d" % (B + 1)) - P_(g["p2"], HEADS[name][1][0]))
    e1 = unit_(np.cross(ax, [0.31, 0.53, 0.79])); e2 = np.cross(ax, e1); home = np.r_[2.2, 1.6, 0.5, 0, 0, 20, 5.5, 2.0, 0.5, 0, 0, 20]; cost = None; pool = []
    tidy = lambda p: np.r_[p[:3], np.clip(p[3:6], [-1, -4, -1.5], [6, 5, 1.5]), np.clip(p[6:9], -28, 28), np.clip(p[9:12], [-2, -6, -2], [10, 7, 2]), np.clip(p[12:15], -28, 28)]
    def full(p):
        """The layout, plus: the styrenes start well clear of the place where they react, and the chain lies level, left to right."""
        sts = staged(g, p); v = unit_(P_(sts[-1], "m%d" % (B + 1)) - P_(sts[-1], HEADS[name][1][0]))
        return cost(sts) + 6 * max(0, 3.2 - np.linalg.norm(p[3:6])) + 6 * max(0, 4.0 - np.linalg.norm(p[9:12])) + 3 * max(0, abs(v[1]) - 0.25) + 3 * max(0, 0.85 - v[0])
    for th in np.radians(range(0, 360, 12)):                     # the chain along the screen, rolled about its axis
        for sy in (1, -1):
            z = np.cos(th) * e1 + np.sin(th) * e2; R_ = np.array([ax, np.cross(z, ax), z]); p = np.r_[Rotation.from_matrix(R_).as_rotvec(), home]; p[[4, 10]] *= sy
            if cost is None: cost = Cost(staged(g, p), keys)
            pool.append((full(p), len(pool), p))
    best = None
    for c, _, p in sorted(pool, key=lambda x: x[:2])[:3]:
        top = (c, p)
        for n in range(700):
            f = 1 - n / 700; q = p + rng.normal(size=15) * np.r_[np.full(3, 0.25), np.full(3, 1.2), np.full(3, 10), np.full(3, 1.8), np.full(3, 10)] * (0.05 + f) * (rng.random(15) < 0.35)
            q[:3] = (Rotation.from_rotvec(q[:3] - p[:3]) * Rotation.from_rotvec(p[:3])).as_rotvec(); q = tidy(q); cq = full(q)
            if cq < c or rng.random() < np.exp((c - cq) / (0.4 * f * f + 1e-3)): c, p = cq, q
            if c < top[0]: top = (c, p)
        if best is None or top[0] < best[0]: best = top
    return name, best[0] + turn, seed, [round(float(x), 4) for x in best[1]]

# ---- emit --------------------------------------------------------------------------
TILT_P = Rotation.from_euler("xyz", (23, 44, 28), degrees=True)            # persulfate: the view in which no atom comes nearer another on screen than 1.1 A
TURNS = ((-3, 5, -25), (-5, 2, -20))                                       # degrees each sulfate turns as it drifts off
POSES = {                                                                  # clip: (conformer seed, layout), found by --search
 "aqueous": (11, [1.4331, -0.6198, -1.5896, 2.3657, -1.9351, 1.096, -12.4791, 1.6531, -28.0, 3.5528, -0.4796, 1.9954, -6.116, 12.8451, 2.943]),
 "propagation": (4, [0.5577, -0.2954, 1.2119, 0.2573, 4.8451, 0.4163, -11.3412, 14.8345, 25.1703, 3.0348, -3.2024, 1.3762, -21.8982, -2.0502, 10.3881]),
}
MADE = {}

def opened(sts):
    """Both S=O seen as two sticks: anim.py lays a double bond in the plane of its first atom's first other neighbour, so the
    order of the S bonds is the one that turns neither pair edge-on to the camera in any state (layouts in screen axes)."""
    for s in [i for i, v in sts[0]["atoms"].items() if v[0] == "S"]:
        mine = [b for b in sts[0]["bonds"] if s in b[:2]]; far = lambda b: b[b[0] == s]; dbl = [far(b) for b in mine if b[2] == 2]
        def gap(st, o, ref):
            v, w = (P_(st, j) - P_(st, s) for j in (o, ref)); w = unit_(w - (w @ unit_(v)) * unit_(v)); return abs(v[0] * w[1] - v[1] * w[0]) / np.hypot(v[0], v[1])
        best = max(permutations(far(b) for b in mine), key=lambda p: min(gap(st, o, next(j for j in p if j != o)) for st in sts for o in dbl))
        sts = [dict(st, bonds=sorted((b for b in st["bonds"] if s in b[:2]), key=lambda b: best.index(far(b))) + [b for b in st["bonds"] if s not in b[:2]]) for st in sts]
    return sts

def out(name, states, holds, moves, note, groups, **opts):
    c = np.mean([v[1:4] for st in states for v in st["atoms"].values()], axis=0)
    sts = [moved(st, SCREEN.T, -c, c) for st in opened(states)]                 # screen axes -> world
    MADE[name] = dict(opts, states=sts); return "em-" + name, sts, holds, moves, note, groups, lambda s: s, opts

SOURCE = (". Geometry: in each transition state the attacking atom, the CH2 and CH of styrene and the atoms bonded to them are from DFT, wB97X-3c, gas phase (%s), "
          "apart from the turn about the forming bond, which is the clip's; %sall other atoms and states are MMFF94")
def main():
    if "--dft" in sys.argv: table(sys.argv[sys.argv.index("--dft") + 1:][:2])
    if "--search" in sys.argv:
        import multiprocessing as mp
        with mp.Pool(max(1, (os.cpu_count() or 2) // 2)) as pool: res = pool.map(search, [(n, s) for s in range(1, 25) for n in HEADS], chunksize=1)
        for n in HEADS:
            for r in sorted((r for r in res if r[0] == n), key=lambda r: r[1])[:4]: print(n, "%.3f" % r[1], (r[2], r[3]))
            POSES[n] = min((r for r in res if r[0] == n), key=lambda r: r[1])[2:4]
    g = {n: build(n, POSES[n][0]) for n in HEADS}; lay = {n: staged(g[n], np.array(POSES[n][1])) for n in HEADS}
    sty = [(GREEN, range(A, A + 16))]
    times = lambda n: ([row[1] for row in STAGES[n]], [row[2] for row in STAGES[n][1:]])
    clips = [
     out("decomposition", decomposition(), [1.0, 0.0, 1.5], [1.1, 1.05], "heat breaks the O-O bond of peroxodisulfate: two sulfate radical anions, one unpaired electron each",
         [(CORAL, range(1, 16))], signs=m_(3, 13)),
     out("aqueous", lay["aqueous"], *times("aqueous"), "a sulfate radical adds to the CH2 of styrene, and the benzylic radical to the CH2 of the next" + SOURCE % ("sulfate radical + styrene, then PhCH(.)CH3 + styrene", "the free sulfate radical is from Fedunov et al. 2023, wB97X-D3; "),
         [(CORAL, range(1, 6))] + sty, signs=["m3"], ts=True),
     out("propagation", lay["propagation"], *times("propagation"), "a polystyryl radical adds two styrenes in turn, head to tail" + SOURCE % ("model: PhCH(.)CH3 + styrene", ""), [(CHAIN, range(1, 25)), (GREEN_IN, range(A, A + 16))],
         key=2.6, ts=True, faded=["m1", "hm1-0", "hm1-1", "hm1-2"])]                  # the chain goes on here: not a real CH3 end
    check(g)                 # nothing is written unless every clip passes
    for *args, turn, opts in clips: emit(*args, turn=turn, **opts)
    for n in HEADS: written(os.path.join(sys.argv[1], "em-%s.anim.json" % n))

# ---- self-check ----------------------------------------------------------------------
def written(path):
    """The computed distances and angle, read back from the finished clip."""
    c = json.load(open(path, encoding="utf-8")); seen = []
    for k, st in enumerate(c["states"]):
        if not reacting(st): continue
        r, b = reacting(st); ch = "m%d" % (int(b[1:]) + 1); kind = "sulfate" if st["atoms"][r][0] == "O" else "styryl"; D = COORD(kind); two = len(D) - 6; seen.append(kind)
        w = np.degrees(np.arccos(unit_(D[0] - D[two]) @ unit_(D[two + 3] - D[two]))); got = dist(st, r, b), dist(st, b, ch), angle(st, r, b, ch); want = np.linalg.norm(D[0] - D[two]), np.linalg.norm(D[two + 3] - D[two]), w
        assert max(abs(got[0] - want[0]), abs(got[1] - want[1])) < 0.03 and abs(got[2] - want[2]) < 1, (path, k, got, want)
        print("TS %s state %d (%s): forming bond %.3f A (DFT %.3f), C=C %.3f (%.3f), attack %.1f deg (%.1f), drawn orders %s" % (c["name"], k, DFT[kind]["file"], got[0], want[0], got[1], want[1], got[2], want[2], [q[2] for q in st["bonds"] if q[2] not in (1, 1.5, 2)]))
    assert seen == ["sulfate" if "aqueous" in path else "styryl", "styryl"], seen

def near(value, want, tol, what): assert abs(value - want) <= tol, (what, value, want)

def check(g):
    p, _, s2 = MADE["decomposition"]["states"]
    for what, v, w, t in (("O-O", dist(p, "m2", "m12"), 1.479, 0.004), ("S-O peroxo", dist(p, "m1", "m2"), 1.639, 0.003), ("S-O", dist(p, "m1", "m4"), 1.441, 0.003),
                          ("S-O-O", angle(p, "m1", "m2", "m12"), 106.26, 0.2), ("S-O-O-S", abs(torsion(p, "m1", "m2", "m12", "m11")), 180, 0.1)): near(v, w, t, what)
    for k in (0, 10): near(angle(s2, *m_(2 + k, 1 + k, 3 + k)), 93.6, 0.1, "SO4 radical"); near(angle(s2, *m_(2 + k, 1 + k, 4 + k)), 111.9, 0.1, "C2v closes on the paper's third angle")
    for name, c in MADE.items():
        sts = c["states"]; ids = set(sts[0]["atoms"]); q0 = sum(sts[0]["charges"].values()); assert q0 == {"decomposition": -2, "aqueous": -1, "propagation": 0}[name]
        for k, st in enumerate(sts):
            at = (name, "state", k); bo = dict.fromkeys(ids, 0.0); assert set(st["atoms"]) == ids and sum(st["charges"].values()) == q0, at
            for a, b, o in st["bonds"]: bo[a] += o; bo[b] += o
            for i in ids - {i for b in st["bonds"] if b[2] not in (1, 1.5, 2) for i in b[:2]}:        # half-made bonds do not add up to whole valences
                el = st["atoms"][i][0]; assert bo[i] + (i in st["radicals"]) - st["charges"].get(i, 0) == (6 if el == "S" else VAL[el]), (*at, i, bo[i])
            assert len(st["radicals"]) == (0 if (name, k) == ("decomposition", 0) else 2 if name == "decomposition" else 1), at
            assert not misfits(st) and not clashes(st), (*at, misfits(st), clashes(st))
            for s in (i for i in ids if st["atoms"][i][0] == "S"):
                nb = [y if x == s else x for x, y, _ in st["bonds"] if s in (x, y)]; assert len(nb) == 4
                assert all(90 < angle(st, a, s, b) < 120 for a in nb for b in nb if a < b), (*at, "tetrahedral S")
                one = [o for o in nb if sum(o in b[:2] for b in st["bonds"]) == 2]        # the O that bonds to something else too
                assert all(1.60 <= dist(st, s, o) <= 1.65 and min(dist(st, s, o) - dist(st, s, t) for t in nb if t != o) > 0.12 for o in one), (*at, "S-O lengths")
            lab = {i: n for n, f in enumerate(fragments(st)) for i in f}; pairs = [(dist(st, a, b) / (VDW[st["atoms"][a][0]] + VDW[st["atoms"][b][0]]), a, b) for a in ids for b in ids if a < b and lab[a] != lab[b]]
            if pairs: c.setdefault("gaps", []).append(min(pairs)[0]); assert min(pairs)[0] > 0.88, (*at, "contact", min(pairs))
            if name == "propagation": assert TACT.startswith(dyads(st)) and (k < len(sts) - 1 or dyads(st) == TACT), (*at, "tacticity", dyads(st))
            for i in ids: assert st["atoms"][i][0] != "C" or i in c.get("faded", ()) or sum(i in b[:2] and "h" in b[0] + b[1] for b in st["bonds"]) < 3, (*at, i, "reads as a methyl chain end")
        for k, (s0, s1) in enumerate(zip(sts, sts[1:])):
            b0, b1 = ({frozenset(b[:2]) for b in st["bonds"]} for st in (s0, s1))
            assert squeeze(s0, s1) > 0.93, (name, "move", k, squeeze(s0, s1)); c.setdefault("squeeze", []).append(squeeze(s0, s1))
            for x in (0.25, 0.5, 0.75): assert not clashes(halfway(s0, s1, x)), (name, "clash in move", k, x)
            assert name == "decomposition" or not b0 - b1, (name, k, "a bond was lost")
            for new in b1 - b0:                  # contact -> transition state: the CH2 in front of the radical's orbital, the electron still the radical's, on the forming bond
                (r,), b = s0["radicals"], next(iter(new - set(s0["radicals"]))); n = int(b[1:]); assert n in (A, B) and s1["radicals"] == [r] and reacting(s1) == [r, b] and b1 - b0 == {new}, (name, k, new)
                assert sum(b in x[:2] and "h" in x[0] + x[1] for x in s0["bonds"]) == 2; w = angle(s0, r, b, "m%d" % (n + 1)); d = dist(s0, r, b); dev = None
                assert 105 <= w <= 110 and 2.9 < d < 3.3, (name, k, w, d)
                if s0["atoms"][r][0] == "C": dev = np.degrees(np.arccos(min(1, lobe_to(s0, r, P_(s0, b)) @ unit_(P_(s0, b) - P_(s0, r))))); assert dev < 2
                print("CONTACT em-%s move %d: %s...CH2 %.2f A, %s...CH2=CH %.1f deg, %s" % (name, k, s0["atoms"][r][0], d, s0["atoms"][r][0], w,
                      "S-O...C %.1f deg" % angle(s0, "m1", r, b) if dev is None else "%.1f deg off the radical's orbital axis" % dev))
            if reacting(s0):                     # transition state -> product, head to tail: the electron moves on to that monomer's CH
                r, b = reacting(s0); n = int(b[1:]); assert b1 == b0 and s0["radicals"] == [r] and s1["radicals"] == m_(n + 1) and not reacting(s1), (name, k)
                assert 103 < angle(s0, r, b, "m%d" % (n + 1)) < 113 and dist(s1, r, b) < 1.6; print("CLOSED em-%s move %d: new bond %.3f A" % (name, k, dist(s1, r, b)))
        A_ = np.array([X_(st, sorted(ids)) for st in sts]) @ SCREEN.T
        print("CHECK em-%s ok: %d atoms, %d states, charge %+d, unpaired electrons %s, frame %.1f x %.1f A, closest pair of two molecules per state, / vdW sum: %s; bonds keep %.2f of their length in a move" % (name, len(ids), len(sts), q0,
              [len(st["radicals"]) for st in sts], np.ptp(A_[..., 0]), np.ptp(A_[..., 1]), [round(x, 2) for x in c.get("gaps", [])], min(c["squeeze"])))
    e = MADE["aqueous"]["states"][-1]
    print("SULFATE ESTER S-O(C) %.3f, S-O %.3f, O-C %.3f A, S-O-C %.1f deg, S-O-C-C %.0f deg" % (dist(e, "m1", "m2"), dist(e, "m1", "m3"), dist(e, "m2", "m%d" % A), angle(e, "m1", "m2", "m%d" % A), torsion(e, "m1", "m2", *m_(A, A + 1))))
    for n in g: print("CHAIN", n, "seed", POSES[n][0], "MMFF94 %.1f kcal/mol, backbone within %.0f deg of anti; the DFT halves (radical, styrene) lie on it to %s and %s A rms" % (g[n]["E"], g[n]["bend"], g[n]["t1"]["fit"], g[n]["t2"]["fit"]))

if __name__ == "__main__": main()
