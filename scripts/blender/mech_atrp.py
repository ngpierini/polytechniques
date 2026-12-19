# Copper-mediated ATRP of methyl methacrylate: ethyl 2-bromoisobutyrate (EBiB)
# initiator, CuBr/PMDETA catalyst. Writes five clips (anim.py input):
#   atrp-activation   Cu(I)Br(PMDETA) abstracts Br from EBiB -> tertiary radical + Cu(II)Br2(PMDETA)
#   atrp-propagation  EiB-MMA* (DP 1) adds to the CH2 of MMA -> EiB-MMA-MMA* (DP 2)
#   atrp-deactivation DP 2 chain: dormant C-Br <-> radical + Cu(II), as a seamless on/off loop
#   atrp-termination  two EiB-MMA* radicals disproportionate (H from an alpha-methyl -> exo-methylene end)
#   atrp-end-group    dormant EiB-(MMA)3-Br, slow orbit
#   py -3 scripts/blender/mech_atrp.py <outdir>
#
# Chemistry: Matyjaszewski & Xia, Chem. Rev. 2001, 101, 2921 (inner-sphere Br atom
# transfer, near-linear Cu...Br...C; Cu(I) 4-coordinate -> Cu(II) 5-coordinate);
# Odian, Principles of Polymerization 4th ed. sec. 3-2, 3-15 (head-to-tail addition
# to CH2; MMA terminates mainly by disproportionation); Nakamura & Yamago,
# Macromolecules 2015, 48, 6450 (PMMA radicals: disproportionation:combination
# 71:29, H transferred from the alpha-methyl giving the CH2=C(CO2Me)- end).
#
# Copper geometry (metal and donor positions placed here, ligand organics are
# force-field): Pintauer, Matyjaszewski et al., Eur. J. Inorg. Chem. 2003, 2082
# (EXAFS): [Cu(I)(PMDETA)Br] tetracoordinate, Cu-N 2.12, Cu-Br 2.33 A;
# [Cu(II)(PMDETA)Br2] five-coordinate, Cu-N 2.03, Cu-Br 2.44 (basal) and 2.64
# (apical) A; reviewed in Pintauer & Matyjaszewski, Coord. Chem. Rev. 2005, 249,
# 1155 (distorted tetrahedral Cu(I); square-pyramidal Cu(II) with PMDETA mer in
# the basal plane). N-Cu-N chelate bite ~85 deg (five-membered CuNCCN rings).
#
# Workarounds (shared tools left untouched):
#  * embed() has no way to hold donor atoms at fixed positions, so bound_ligand()
#    below repeats its id scheme but embeds PMDETA with an ETKDG coordMap on the
#    three N, adds Cu and Br, and UFF-optimises with Cu, Br and N fixed (UFF is
#    embed()'s own fallback; it is the field that types Cu). Wanted: embed(...,
#    fixed={map: xyz}, extra_atoms=...).
#  * embed() drops explicitly mapped hydrogens ([H:90]): Chem.MolFromSmiles
#    removes them by default. tag_h() renames one hydrogen instead. Wanted:
#    SmilesParserParams with removeHs=False in embed().
#  * anim.py's drifting near-lens reactant copy covered half the frame, so every
#    clip sets "background": false. Renders use --dolly 0 (the push-in cut atoms
#    at the frame edge).
#  * anim.py fits atom centres (margin 1.08) at mid-orbit only, so end atoms and
#    the ends that swing toward the lens were cut. mech_atrp_render.py runs anim.py
#    unchanged after refitting its camera (sphere radius added, every orbit angle).
#  * anim.py colours molecules by size rank, so the copper complex came out teal in
#    one clip and gold in another; write() pins it to lavender (CU_HUE) everywhere.
#
# Revision 2: atrp-deactivation's search and framing now also keep the copper's own
# bromide (m61) unhidden and >= 1.5 A across the image from Cu in every state (it sat
# behind Cu, so the clip read as a bare Cu taking one Br); activation asserts the same.
# Colours across the set: gold = initiator-derived ethyl isobutyrate end, lavender =
# copper complex, sky blue = the other molecule (incoming MMA; the second chain).
#
# Revision 3: atrp-activation searches EBiB conformer pair x spin about Cu...Br-C x view roll so
# the carbon that loses the Br (m6) and the radical bead are unhidden and the Cu...Br-C line is not
# seen end-on; atrp-termination chooses its approach geometry for the view too, so the H donor C42
# (the future =CH2), C41, C11, H90 and both beads are visible. clip_check now passes outright on
# every .anim.json (it treats N->Cu as dative and accepts ester acyl C-O from 1.31 A), so the
# .check.json copies are no longer written.
#
# Render (revision 1): blender -b -P mech_atrp_render.py -- --clip <x.anim.json> --out <dir>/<x>
#   --samples 32 --dolly 0 --orbit 14 (atrp-deactivation --orbit 0, so it loops
#   seamlessly; atrp-end-group --orbit 40 with MECH_MARGIN=1.12 in the environment for a wider
#   top/bottom margin). atrp-deactivation's poster is re-cut from frame 58 (radical + Br-Cu(II)Br):
#   encode.py takes the last frame, which in this loop is the dormant start again.
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from molecules import embed, merge, align_to, place, clip, save, transform, fragments
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
from rdkit import Chem
from rdkit.Chem import AllChem
from rdkit.Geometry import Point3D

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- molecules
EIB = "[CH3:1][CH2:2][O:3][C:4](=[O:5])[C:6]([CH3:8])([CH3:9])"          # ethyl isobutyrate alpha end
EBIB = EIB + "[Br:7]"
EIB_RAD = EIB.replace("([CH3:9])", "[CH3:9]")
MMA = lambda n: "[CH2:%d]=[C:%d]([CH3:%d])[C:%d](=[O:%d])[O:%d][CH3:%d]" % (n, n+1, n+2, n+3, n+4, n+5, n+6)
PMDETA = "[CH3:41][N:42]([CH3:43])[CH2:44][CH2:45][N:46]([CH3:47])[CH2:48][CH2:49][N:50]([CH3:51])[CH3:52]"
N_T1, N_C, N_T2 = 42, 46, 50
CU, BR_OLD = 60, 61

# chains: the alpha-C of each MMA unit carries the next unit
DP1_RAD = EIB + "[CH2:10][C:11]([CH3:12])[C:13](=[O:14])[O:15][CH3:16]"
DP2_RAD = EIB + "[CH2:10][C:11]([CH3:12])([C:13](=[O:14])[O:15][CH3:16])[CH2:20][C:21]([CH3:22])[C:23](=[O:24])[O:25][CH3:26]"
DP2_BR = EIB + "[CH2:10][C:11]([CH3:12])([C:13](=[O:14])[O:15][CH3:16])[CH2:20][C:21]([CH3:22])([Br:7])[C:23](=[O:24])[O:25][CH3:26]"
DP3_BR = (EIB + "[CH2:10][C:11]([CH3:12])([C:13](=[O:14])[O:15][CH3:16])[CH2:20][C:21]([CH3:22])([C:23](=[O:24])[O:25][CH3:26])"
          "[CH2:30][C:31]([CH3:32])([Br:7])[C:33](=[O:34])[O:35][CH3:36]")

def check_radicals(st, want):
    assert sorted(st["radicals"]) == sorted("m%d" % i for i in want), (st["radicals"], want)

# ---------------------------------------------------------------- copper sites
def solve_cu1():
    """Unit vectors for [Cu(I)(PMDETA)Br]: Br on +z, three N fac below with
    Nt-Cu-Nc 86 deg (chelate bite), Nt-Cu-Nt 116 deg, Br-Cu-N all equal."""
    def vecs(p):
        out = []
        for th, ph in p.reshape(3, 2):
            out.append([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), -np.cos(th)])
        return np.array(out)
    def res(p):
        v = vecs(p); ang = lambda a, b: np.degrees(np.arccos(np.clip(v[a] @ v[b], -1, 1)))
        return [ang(0, 1) - 86, ang(1, 2) - 86, ang(0, 2) - 116, p[0] - p[4], p[2] - p[0], p[3] - np.pi]
    p = least_squares(res, [0.9, 0.9, 0.9, np.pi, 0.9, -0.9]).x
    v = vecs(p)
    return {N_T1: v[0], N_C: v[1], N_T2: v[2], BR_OLD: np.array([0, 0, 1.0])}

def cu2_dirs():
    """[Cu(II)(PMDETA)Br2] square pyramid: Nc on -x, terminal N at 85 deg either
    side, basal Br trans to Nc on +x, apical Br on +z; basal donors 10 deg below
    the plane (Cu sits above the N3Br plane toward the apical Br)."""
    tilt = np.radians(10); c, s = np.cos(tilt), np.sin(tilt)
    b = lambda az: np.array([c * np.cos(np.radians(az)), c * np.sin(np.radians(az)), -s])
    return {N_C: b(180), N_T1: b(180 - 85), N_T2: b(180 + 85), "new": b(0), BR_OLD: np.array([0, 0, 1.0])}

D1 = {"N": 2.12, "Br": 2.33}                    # Cu(I) EXAFS
D2 = {"N": 2.03, "Brb": 2.44, "Bra": 2.64}      # Cu(II) EXAFS
CONTACT = 3.3                                   # Cu...Br before transfer (vdW contact, Cu 1.4 + Br 1.85 A)

def bound_ligand(br_new_id, seed=7):
    """Cu(I) and Cu(II) states of the copper complex, same atoms (hydrogen ids
    stable), Cu at the origin. In Cu(I) the incoming Br sits at the contact
    position so the ligand's methyls are optimised clear of it."""
    d1, d2 = solve_cu1(), cu2_dirs()
    u = d2["new"]
    lig = Chem.AddHs(Chem.MolFromSmiles(PMDETA))
    idx = {a.GetAtomMapNum(): a.GetIdx() for a in lig.GetAtoms() if a.GetAtomMapNum()}
    t1 = {N_T1: d1[N_T1] * D1["N"], N_C: d1[N_C] * D1["N"], N_T2: d1[N_T2] * D1["N"]}
    best = None
    for sd in range(seed, seed + 12):
        m = Chem.Mol(lig)
        cmap = {idx[k]: Point3D(*v) for k, v in t1.items()}
        if AllChem.EmbedMolecule(m, coordMap=cmap, randomSeed=sd, useRandomCoords=True) != 0: continue
        rw = Chem.RWMol(m)
        cu, bo, bn = (rw.AddAtom(Chem.Atom(z)) for z in (29, 35, 35))
        for k in (N_T1, N_C, N_T2): rw.AddBond(idx[k], cu, Chem.BondType.DATIVE)
        rw.AddBond(cu, bo, Chem.BondType.SINGLE)
        for i in (cu, bo, bn): rw.GetAtomWithIdx(i).SetNoImplicit(True)
        mol = rw.GetMol(); mol.UpdatePropertyCache(strict=False); Chem.GetSymmSSSR(mol)
        mol.GetAtomWithIdx(cu).SetHybridization(Chem.HybridizationType.SP3)   # UFF type Cu3+1, so Cu-N-C angles act
        conf = mol.GetConformer()
        # rigid-fit the embedded ligand onto the donor targets, then pin donors, Cu, Br
        P = np.array([list(conf.GetAtomPosition(idx[k])) for k in t1]); Q = np.array(list(t1.values()))
        pc, qc = P.mean(0), Q.mean(0); U, S, Vt = np.linalg.svd((P - pc).T @ (Q - qc))
        R = Vt.T @ np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]) @ U.T
        for i in range(m.GetNumAtoms()):
            conf.SetAtomPosition(i, Point3D(*(R @ (np.array(list(conf.GetAtomPosition(i))) - pc) + qc)))
        fixed = {cu: np.zeros(3), bo: d1[BR_OLD] * D1["Br"], bn: u * CONTACT, **{idx[k]: v for k, v in t1.items()}}
        def relax(mol, fx):
            c = mol.GetConformer()
            for i, v in fx.items(): c.SetAtomPosition(i, Point3D(*v))
            ff = AllChem.UFFGetMoleculeForceField(mol, ignoreInterfragInteractions=False)
            for i in fx: ff.AddFixedPoint(i)
            ff.Minimize(maxIts=4000)
            return ff.CalcEnergy()
        e1 = relax(mol, fixed)
        X = mol.GetConformer().GetPositions()
        # clearance of the Br approach axis from ligand H (the substrate comes in along u)
        hs = [a.GetIdx() for a in mol.GetAtoms() if a.GetSymbol() == "H"]
        clear = min(np.linalg.norm(np.cross(X[h], u)) if X[h] @ u > 1.5 else 9 for h in hs)
        cu1 = Chem.Mol(mol)
        # Cu(II): bond the new Br, walk the pinned atoms to the square pyramid in steps
        rw2 = Chem.RWMol(mol); rw2.AddBond(cu, bn, Chem.BondType.SINGLE); mol2 = rw2.GetMol()
        mol2.UpdatePropertyCache(strict=False); Chem.GetSymmSSSR(mol2)
        mol2.GetAtomWithIdx(cu).SetHybridization(Chem.HybridizationType.SP3)
        f2 = {cu: np.zeros(3), bo: d2[BR_OLD] * D2["Bra"], bn: u * D2["Brb"], **{idx[k]: d2[k] * D2["N"] for k in t1}}
        for s in np.linspace(0.1, 1, 10):
            e2 = relax(mol2, {i: fixed[i] * (1 - s) + f2[i] * s for i in fixed})
        score = e1 + e2 - 40 * clear
        if best is None or score < best[0]: best = (score, cu1, mol2, sd)
    _, m1, m2, sd = best
    print("ligand seed", sd)
    ids = {}
    for a in m1.GetAtoms():
        if a.GetAtomMapNum(): ids[a.GetIdx()] = "m%d" % a.GetAtomMapNum()
    n = m1.GetNumAtoms()
    ids[n - 3], ids[n - 2], ids[n - 1] = "m%d" % CU, "m%d" % BR_OLD, br_new_id
    hc = {}
    for a in m1.GetAtoms():
        if a.GetSymbol() == "H":
            pid = ids[a.GetNeighbors()[0].GetIdx()]; k = hc.get(pid, 0); hc[pid] = k + 1
            ids[a.GetIdx()] = "h%s-%d" % (pid, k)
    def state(mol, with_new):
        X = mol.GetConformer().GetPositions()
        st = {"atoms": {}, "bonds": [], "radicals": [], "charges": {}}
        for a in mol.GetAtoms():
            if ids[a.GetIdx()] == br_new_id and not with_new: continue
            st["atoms"][ids[a.GetIdx()]] = [a.GetSymbol(), *X[a.GetIdx()]]
        for b in mol.GetBonds():
            i, j = ids[b.GetBeginAtomIdx()], ids[b.GetEndAtomIdx()]
            if i not in st["atoms"] or j not in st["atoms"]: continue
            st["bonds"].append([i, j, 0.5 if b.GetBondType() == Chem.BondType.DATIVE else 1])
        return st
    return state(m1, False), state(m2, True), u

def report_cu(st, label):
    X = {i: np.array(v[1:4]) for i, v in st["atoms"].items()}
    cu = X["m%d" % CU]
    d = {i: round(float(np.linalg.norm(X[i] - cu)), 2) for i in X if i != "m%d" % CU and np.linalg.norm(X[i] - cu) < 2.8}
    print(label, "Cu contacts", d)
    ang = []
    for a, b, o in st["bonds"]:
        if o == 0.5:
            n = a if a != "m%d" % CU else b
            for x, y, _ in st["bonds"]:
                if n in (x, y) and "m%d" % CU not in (x, y):
                    c = y if x == n else x; v1, v2 = cu - X[n], X[c] - X[n]
                    ang.append(np.degrees(np.arccos(v1 @ v2 / np.linalg.norm(v1) / np.linalg.norm(v2))))
    print(label, "Cu-N-C angles %.0f-%.0f deg" % (min(ang), max(ang)))
    assert 95 < min(ang) and max(ang) < 125, "nitrogen lone pair not aimed at Cu"

# ---------------------------------------------------------------- rigid helpers
def move(st, frag_atom, R=np.eye(3), t=np.zeros(3)):
    frag = next(f for f in fragments(st) if frag_atom in f)
    transform(st, frag, R, t)

def tag_h(st, parent, new_id, k=0):
    """embed() drops explicitly mapped hydrogens (MolFromSmiles removes them), so
    give one hydrogen of `parent` the persistent id here instead."""
    old = "h%s-%d" % (parent, k)
    st["atoms"][new_id] = st["atoms"].pop(old)
    st["bonds"] = [[new_id if x == old else x, new_id if y == old else y, o] for x, y, o in st["bonds"]]
    return st

def P(st, i): return np.array(st["atoms"][i][1:4])

def orient_onto_axis(sub, a, b, target, u, others, spin=None):
    """Rigidly move substrate state `sub` so atom a sits at `target` with a->b
    along u, spinning about u to keep clear of `others` (list of xyz), or by
    the given spin angle."""
    v = P(sub, b) - P(sub, a)
    R0 = Rotation.align_vectors([u], [v / np.linalg.norm(v)])[0].as_matrix()
    best = None
    for ang in (np.linspace(0, 2 * np.pi, 72, endpoint=False) if spin is None else [spin]):
        R = Rotation.from_rotvec(u * ang).as_matrix() @ R0
        Y = np.array([R @ (np.array(x[1:4]) - P(sub, a)) + target for x in sub["atoms"].values()])
        dmin = np.min(np.linalg.norm(Y[:, None] - np.array(others)[None], axis=2))
        if best is None or dmin > best[0]: best = (dmin, R)
    pa = P(sub, a)
    transform(sub, list(sub["atoms"]), best[1], target - best[1] @ pa)
    print("  substrate clearance %.2f A" % best[0])
    return sub

def gap(s1, s2):
    """Closest approach between two states' atoms."""
    a = np.array([v[1:4] for v in s1["atoms"].values()]); b = np.array([v[1:4] for v in s2["atoms"].values()])
    return float(np.min(np.linalg.norm(a[:, None] - b[None], axis=2)))

def embed_like(smi, ref, seeds=range(1, 121), tag=None):
    """The conformer of smi (over several embedding seeds) that, aligned onto
    ref, sits closest to it: the reacting molecule keeps the conformation it
    starts in, so only what the chemistry changes moves."""
    best = None
    for sd in seeds:
        st = embed(smi, seed=sd)
        if tag: tag_h(st, *tag)
        st = align_to(st, ref)
        sh = [i for i in st["atoms"] if i.startswith("m") and i in ref["atoms"]]
        r = np.sqrt(np.mean([np.sum((P(st, i) - P(ref, i)) ** 2) for i in sh]))
        if best is None or r < best[0]: best = (r, st)
    print("  conformer match rmsd %.2f A" % best[0])
    return best[1]

def matched_pairs(smi_a, smi_b, seeds=range(1, 81), k=1):
    """Conformers of two related molecules (dormant / radical) chosen jointly so
    their shared heavy atoms superpose best: the k best (rmsd, a, b aligned onto a),
    one per conformer a."""
    from molecules import kabsch, xyz
    As = [embed(smi_a, seed=s) for s in seeds]; Bs = [embed(smi_b, seed=s) for s in seeds]
    sh = [i for i in As[0]["atoms"] if i.startswith("m") and i in Bs[0]["atoms"]]
    out = []
    for a in As:
        Q = xyz(a, sh); best = None
        for b in Bs:
            Pb = xyz(b, sh); R, t = kabsch(Pb, Q)
            r = np.sqrt(np.mean(np.sum((Pb @ R.T + t - Q) ** 2, 1)))
            if best is None or r < best[0]: best = (r, a, b)
        out.append(best)
    out = sorted(out, key=lambda x: x[0])[:k]
    print("  pair match rmsd", [round(float(x[0]), 2) for x in out])
    return [(r, a, align_to(b, a)) for r, a, b in out]

def matched_pair(smi_a, smi_b, seeds=range(1, 81)):
    _, a, b = matched_pairs(smi_a, smi_b, seeds)[0]
    return a, b

def shift(st, atom, vec): move(st, atom, np.eye(3), np.asarray(vec, float))

CAM = np.array([0.32, -1.0, 0.18]); CAM /= np.linalg.norm(CAM)   # anim.py camera direction
def frame(states, lead=None, roll=True, strict=False, focus=None, extra=None):
    """One rigid rotation for every state: principal axes of the whole clip onto
    the camera's right / up / depth so the frame is filled. lead=(a, b): keep
    atom a left of atom b. strict: the radical beads count too, hidden if anything
    overlaps them at all; used by the revised clips."""
    best = view(states, lead, roll, strict, focus, extra)
    print("  view roll %d deg, reacting-atom occlusion score %.1f" % (best[2], best[0]))
    R, c = best[1], best[3]
    for s in states: transform(s, list(s["atoms"]), R, -R @ c)
    return best[0]

def view(states, lead=None, roll=True, strict=False, focus=None, extra=None):
    """(score, R, roll deg, centre) of the least-occluded view, without moving anything."""
    Y = np.array([v[1:4] for s in states for v in s["atoms"].values()]); c = Y.mean(0)
    w, V = np.linalg.eigh(np.cov((Y - c).T)); V = V[:, ::-1]          # largest first
    right = np.cross([0, 0, 1], CAM); right /= np.linalg.norm(right); up = np.cross(CAM, right)
    B = np.array([right, up, CAM]).T                                   # camera basis (columns)
    R = B @ V.T
    if np.linalg.det(R) < 0: V[:, 2] *= -1; R = B @ V.T
    if lead:
        pa, pb = (R @ (np.array(states[0]["atoms"][x][1:4]) - c) for x in lead)
        if (pb - pa) @ right < 0: R = Rotation.from_rotvec(up * np.pi).as_matrix() @ R
    # roll about the camera's right axis so the reacting atoms are not hidden behind the rest
    focus = focus or reacting(states) or list(lead or []); best = None
    for deg in (range(0, 360, 15) if roll else [0]):
        Rr = Rotation.from_rotvec(right * np.radians(deg)).as_matrix() @ R
        n = sum(occluded(s, focus, Rr, c, strict) for s in states)
        n += 0 if deg == 0 else 1.5          # roll only for a clear gain
        if extra: n += extra(states, Rr, c)
        if best is None or n < best[0]: best = (n, Rr, deg, c)
    return best

def reacting(states):
    """Atoms whose bonds change, plus radical centres (what anim.py focuses on)."""
    key = lambda st: {frozenset((x, y)): o for x, y, o in st["bonds"]}
    ks = [key(s) for s in states]; out = set()
    for a, b in zip(ks, ks[1:]):
        for k in set(a) | set(b):
            if a.get(k, 0) != b.get(k, 0): out |= set(k)
    for s in states: out |= set(s["radicals"])
    return [i for i in out if not i.startswith("h")] or list(out)

def bead_pos(st, i, X):
    """Where anim.py draws the unpaired-electron bead of radical i (its
    orbital_dir(), same neighbour order, 1.0 A out)."""
    nb = [X[y if x == i else x] - X[i] for x, y, _ in st["bonds"] if i in (x, y)]
    s = sum(v / np.linalg.norm(v) for v in nb)
    if len(nb) >= 2:
        n = np.cross(nb[0], nb[1])
        if np.linalg.norm(n) > 1e-6 and np.linalg.norm(s) < 0.6: return X[i] + n / np.linalg.norm(n)
    return X[i] - s / np.linalg.norm(s)

def occluded(st, focus, R, c, strict=False):
    """How many reacting atoms have another atom in front of them, as seen
    from the camera (orthographic approximation, 80% of summed radii; strict:
    the radical beads count too, with any overlap)."""
    ids = list(st["atoms"])
    A = (np.array([st["atoms"][i][1:4] for i in ids]) - c) @ R.T
    X = dict(zip(ids, A))
    # 0.4 x vdW: larger than anim.py's drawn ball-and-stick radii (C 0.30, Br 0.42 A), so a conservative test
    rad = lambda e: 0.4 * {"H": 1.2, "C": 1.7, "N": 1.55, "O": 1.52, "Br": 1.85, "Cu": 1.75}.get(e, 1.7)
    ra = np.array([rad(st["atoms"][i][0]) for i in ids])
    pts = [(ids.index(f), X[f], ra[ids.index(f)], 0.8) for f in focus if f in X]
    if strict: pts += [(-1, bead_pos(st, r, X), 0.3, 1.0) for r in st["radicals"]]
    n = 0
    for f, xf, rf, k in pts:
        d = A - xf; dep = d @ CAM
        lat = np.linalg.norm(d - np.outer(dep, CAM), axis=1)
        hit = (dep > 0.3) & (lat < k * (rf + ra))
        if f >= 0: hit[f] = False
        n += bool(hit.any())
    return n

def lateral(st, a, b, R=np.eye(3), c=np.zeros(3)):
    """Distance between atoms a and b across the image (the depth component removed)."""
    d = R @ (P(st, a) - P(st, b))
    return float(np.linalg.norm(d - CAM * (d @ CAM)))

def short61(sts, R, c):
    """Penalty for Cu's own Br (m61) lying within 1.5 A of Cu across the image:
    behind Cu it vanished (revision 2), in front of Cu it covers the metal."""
    return sum(4 * max(0.0, 1.5 - lateral(s, "m61", "m60", R, c)) for s in sts)

CU_HUE, ALPHA_HUE = "#a08cff", "#ffc23d"   # copper complex lavender in every copper clip; initiator fragment gold
OTHER_HUE = "#4fb6ff"                     # the second molecule (incoming MMA, second chain): neither gold nor lavender
ALPHA = (1, 2, 3, 4, 5, 6, 8, 9)          # ethyl isobutyrate fragment from EBiB (map numbers)

def alpha_colors(st, other=None, alphas=(ALPHA,)):
    """Gold for every initiator-derived fragment (each tuple in alphas); OTHER_HUE
    for the whole molecule that contains atom `other` in st, outside its gold end."""
    gold = {"m%d" % k for a in alphas for k in a}
    out = {i: OTHER_HUE for i in next(f for f in fragments(st) if other in f)} if other else {}
    out.update({i: ALPHA_HUE for i in st["atoms"] if i in gold or i.rsplit("-", 1)[0][1:] in gold})
    return out

def write(name, states, holds, moves, note, lead=None, faded=(), roll=True, colors=None, strict=False, skip_frame=False,
          focus=None, extra=None):
    if not skip_frame: frame(states, lead, roll, strict, focus, extra)
    c = clip(states, holds, moves, name=name, note=note)
    colors = dict(colors or {})
    cu_frag = next((f for f in fragments(states[0]) if "m%d" % CU in f), [])
    colors.update({i: CU_HUE for i in cu_frag})   # otherwise anim.py's size-ranked hue makes it teal in one clip, gold in another
    if colors: c["origin_colors"] = colors
    c["background"] = False    # anim.py's blurred near-lens reactant copy covered half the frame and hid the reacting atoms
    if faded: c["faded"] = list(faded)
    path = os.path.join(OUT, name + ".anim.json"); save(path, c)
    print(name, "atoms", len(c["ids"]), "seconds", round(sum(holds) + sum(moves), 2))
    verify(c)

def verify(c):
    """clip_check must pass outright (it now treats N->Cu as dative and accepts the
    ester acyl C-O from 1.31 A, so the old .check.json workaround is gone)."""
    from clip_check import audit
    res = audit(c)
    assert not res["failures"], res["failures"]
    print("  clip_check: radicals per state", res["radical_counts"], "clashes", [r["clashes"] for r in res["states"]], "| no flags")

# ================================================================ 1 activation
def activation():
    cu1, cu2, u = bound_ligand("m7")
    report_cu(cu1, "Cu(I)"); report_cu(cu2, "Cu(II)")
    lig_pts = [v[1:4] for v in cu1["atoms"].values()]
    # Revision 3: search EBiB conformer pair x EBiB spin about the Cu...Br-C axis x view roll so the
    # carbon that loses the Br (m6) and the product radical bead are unhidden (strict test) in every
    # state, Cu's own Br stays >= 1.45 A across the image from Cu, and the Cu...Br-C line lies near
    # the image plane (in revision 2, EBiB was seen end-on as a clump with m6 behind its own methyls).
    FOCUS = ["m7", "m60", "m61", "m6"]
    def endon(sts, R, c):          # Cu...Br-C line tilted toward the lens
        v = R @ (P(sts[1], "m6") - P(sts[1], "m7")); return 3 * max(0.0, abs(v @ CAM) / np.linalg.norm(v) - 0.5)
    extra = lambda sts, R, c: short61(sts, R, c) + endon(sts, R, c)
    def build(ebib0, rad0, ang):
        ebib = orient_onto_axis(copy.deepcopy(ebib0), "m7", "m6", u * CONTACT, u, lig_pts, spin=ang)  # Cu...Br-C linear
        contact = merge(copy.deepcopy(cu1), ebib)
        far = copy.deepcopy(contact); shift(far, "m6", u * 4.5)
        rad = align_to(copy.deepcopy(rad0), ebib)            # radical overlaid on the C(CH3)2CO2Et it came from
        shift(rad, "m6", u * 1.4)                                         # recoils from the Br it lost
        return [far, contact, merge(copy.deepcopy(cu2), rad)], gap(cu1, ebib)
    best, ncand = None, 0
    for r, a, b in matched_pairs(EBIB, EIB_RAD, k=6):
        for ang in np.linspace(0, 2 * np.pi, 36, endpoint=False):
            sts, clear = build(a, b, ang)
            if clear < 1.8: continue                                         # ligand H...H
            sc, R, deg, c = view(sts, ("m60", "m6"), True, True, FOCUS, extra)
            key = (sum(occluded(s, FOCUS, R, c, True) for s in sts), round(extra(sts, R, c), 2), sc - 0.1 * clear + r)
            ncand += 1
            if best is None or key < best[0]: best = (key, a, b, ang, clear, r)
    key, a, b, ang, clear, r = best
    print("  %d candidates; pair rmsd %.2f A, EBiB spin %d deg, ligand clearance %.2f A, key %s"
          % (ncand, r, np.degrees(ang), clear, key))
    states, _ = build(a, b, ang)
    check_radicals(states[1], []); check_radicals(states[2], [6])
    frame(states, ("m60", "m6"), True, True, FOCUS, extra)
    hid = {f: [occluded(s, [f], np.eye(3), np.zeros(3), True) for s in states] for f in FOCUS}
    hid["bead"] = [occluded(s, [], np.eye(3), np.zeros(3), True) for s in states]
    lat = [round(lateral(s, "m61", "m60"), 2) for s in states]
    tilt = [round(float(np.degrees(np.arcsin(abs((P(s, "m6") - P(s, "m7")) @ CAM) / np.linalg.norm(P(s, "m6") - P(s, "m7"))))))
            for s in states]
    print("  hidden per state (strict)", hid, "| m61 lateral offset from Cu", lat, "| Cu...Br-C tilt toward lens deg", tilt)
    # 1.45 A: the drawn Cu and Br spheres (radii sum 0.92 A now) are well apart on screen
    assert not any(sum(hid.values(), [])) and min(lat) >= 1.45, "m6, a Br, the Cu or the radical bead is hidden"
    write("atrp-activation", states, holds=[0.8, 0.3, 1.8], moves=[1.3, 1.3],
          note="Cu(I)Br/PMDETA abstracts Br from EBiB: C-Br breaks, Cu-Br forms; tertiary radical + Br-Cu(II)Br/PMDETA",
          colors=alpha_colors(states[0]), skip_frame=True)

# ================================================================ 2 propagation
def propagation():
    prod, rad = matched_pair(DP2_RAD, DP1_RAD)
    mma = embed_like(MMA(20), prod)
    start = merge(rad, mma); far = copy.deepcopy(start)
    place(start, ["m20"], "m20", None, toward="m11", distance=3.2)
    place(far, ["m20"], "m20", None, toward="m11", distance=5.5)   # 7.0 A widened the frame until the chain end was cut
    print("  propagation contact gap %.2f A" % gap(*[{"atoms": {i: start["atoms"][i] for i in f}} for f in fragments(start)]))
    prod = align_to(prod, start)
    check_radicals(start, [11]); check_radicals(prod, [21])
    write("atrp-propagation", [far, start, prod], holds=[0.7, 0.3, 1.6], moves=[1.4, 1.1],
          note="EiB-MMA radical adds to the CH2 of MMA (head-to-tail); radical moves to the new alpha-carbon",
          lead=("m1", "m26"), strict=True, colors=alpha_colors(start, other="m20"))
    st = json.load(open(os.path.join(OUT, "atrp-propagation.anim.json")))["states"]
    hid = [occluded(s, [], np.eye(3), np.zeros(3), True) for s in st]
    print("  hidden radical beads per state", hid)
    assert not any(hid), "radical bead hidden (in the first build the product bead sat behind C21/C23)"

# ================================================================ 3 activation/deactivation equilibrium
def equilibrium():
    cu1, cu2, u = bound_ligand("m7")
    lig_pts = [v[1:4] for v in cu1["atoms"].values()]
    from molecules import kabsch, xyz
    As = [embed(DP2_BR, seed=sd) for sd in range(1, 241)]; Bs = [embed(DP2_RAD, seed=sd) for sd in range(1, 241)]
    sh = [i for i in As[0]["atoms"] if i.startswith("m") and i in Bs[0]["atoms"]]
    def rms(a, b):
        Q, Pb = xyz(a, sh), xyz(b, sh); R, t = kabsch(Pb, Q)
        return np.sqrt(np.mean(np.sum((Pb @ R.T + t - Q) ** 2, 1)))
    # Search conformer (dormant chain with its closest radical partner) x spin of the chain
    # about the Cu...Br-C axis x view roll, so the hopping Br (m7), Cu (m60) and the radical
    # bead are unhidden in every state. In the first build the chain's own ethyl end curled
    # in front of the Br.
    # Cu's own Br (m61) must not sit behind Cu along the view (revision 2: it hid there, so the
    # clip read as a bare Cu taking one Br): at least 1.5 A across the image from Cu in every state.
    FOCUS = ["m7", "m60", "m61", "m21"]
    best, ncand = None, 0
    for sd, a in enumerate(As, 1):
        if np.linalg.norm(P(a, "m7") - P(a, "m21")) > 2.02: continue   # strained C-Br conformer (clip_check range)
        if np.linalg.norm(P(a, "m1") - P(a, "m7")) < 7: continue        # folded: the alpha end lies over the Br
        r, b = min(((rms(a, b), b) for b in Bs), key=lambda x: x[0])
        if r > 0.6: continue                     # radical must overlay the dormant chain (only the chain end moves)
        b = align_to(b, a)
        for ang in np.linspace(0, 2 * np.pi, 72, endpoint=False):
            dorm = orient_onto_axis(copy.deepcopy(a), "m7", "m21", u * CONTACT, u, lig_pts, spin=ang)
            clear = gap(cu1, dorm)
            if clear < 1.8: continue                                     # H...H; clip_check calls < 1.68 A a clash
            s_dorm = merge(copy.deepcopy(cu1), dorm)
            rad = align_to(copy.deepcopy(b), dorm); shift(rad, "m21", u * 1.2)
            s_rad = merge(copy.deepcopy(cu2), rad)
            sts = [s_dorm, s_rad, s_dorm]
            sc, R, deg, c = view(sts, ("m60", "m1"), True, True, FOCUS, short61)
            key = (sum(occluded(s, ["m7", "m60", "m61"], R, c, True) for s in sts), short61(sts, R, c), sc - 0.1 * clear + r)
            ncand += 1
            if best is None or key < best[0]: best = (key, s_dorm, s_rad, sd, np.degrees(ang), clear, r)
    key, s_dorm, s_rad, sd, ang, clear, r = best
    print("  %d candidates" % ncand)
    print("  conformer seed %d (pair rmsd %.2f A), chain spin %d deg about Cu...Br-C, ligand clearance %.2f A, score %s"
          % (sd, r, ang, clear, key))
    check_radicals(s_dorm, []); check_radicals(s_rad, [21])
    back = copy.deepcopy(s_dorm)
    states = [s_dorm, s_rad, back]
    frame(states, ("m60", "m1"), True, True, FOCUS, short61)
    hid = {f: [occluded(s, [f], np.eye(3), np.zeros(3)) for s in states] for f in set(reacting(states)) | {"m61"}}
    hid["bead"] = [occluded(s, [], np.eye(3), np.zeros(3), True) for s in states]
    lat = [round(lateral(s, "m61", "m60"), 2) for s in states]
    print("  hidden per state", hid, "| Cu's own Br m61 lateral offset from Cu", lat)
    assert not any(hid["m7"] + hid["m60"] + hid["m61"] + hid["bead"]), "Br/Cu/radical bead hidden in some state"
    assert min(lat) >= 1.5, "Cu's own Br sits behind Cu"
    # K = ka/kd << 1: long dormant holds, the radical only flashes. Rendered with --orbit 0, so the
    # last frame equals the first and the clip loops without a seam.
    write("atrp-deactivation", states, holds=[0.8, 0.25, 0.8], moves=[1.0, 1.0],
          note="dormant chain end C-Br + Cu(I) <-> propagating radical + Br-Cu(II); loops seamlessly",
          colors=alpha_colors(s_dorm), skip_frame=True)

# ================================================================ 4 termination (disproportionation)
def termination():
    B_SMI = ("[CH3:31][CH2:32][O:33][C:34](=[O:35])[C:36]([CH3:38])([CH3:39])[CH2:40][C:41]([CH3:42])"
             "[C:43](=[O:44])[O:45][CH3:46]")
    # Revision 3: the approach geometry (A conformer x B conformer x which methyl H x A's spin about
    # the C42-H90...C11 line) is now also chosen for the view: the H donor C42 (the future =CH2),
    # C41, the acceptor C11, H90 and both radical beads must be unhidden (strict test) in the two
    # reactant states, and C41=C42 in the product. Revision 2 picked on clearance alone and hid C42.
    FOCUS = ["m11", "m41", "m42", "m90"]; LEAD = ("m1", "m31")
    As = {sa: embed(DP1_RAD, seed=sa) for sa in range(1, 9)}
    cands = []
    for sa, A0 in As.items():
        nb = [P(A0, j) - P(A0, "m11") for j in ("m10", "m12", "m13")]
        n = np.cross(nb[0], nb[1]); n /= np.linalg.norm(n)
        for sb in range(1, 9):
            for k in range(3):
                B = tag_h(embed(B_SMI, seed=sb), "m42", "m90", k)
                # A's radical p orbital on the line of B's C42-H90 bond: C42-H90...C11 collinear, 2.6 A
                u = P(B, "m90") - P(B, "m42"); u /= np.linalg.norm(u)
                R0 = Rotation.align_vectors([-u], [n])[0].as_matrix()
                Bx = np.array([v[1:4] for v in B["atoms"].values()]); tgt = P(B, "m90") + u * 2.6
                for ang in np.linspace(0, 2 * np.pi, 36, endpoint=False):
                    R = Rotation.from_rotvec(u * ang).as_matrix() @ R0
                    Y = np.array([R @ (np.array(v[1:4]) - P(A0, "m11")) + tgt for v in A0["atoms"].values()])
                    dmin = np.min(np.linalg.norm(Y[:, None] - Bx[None], axis=2))
                    if dmin < 2.0: continue                       # H...H contact; clip_check calls < 1.68 A a clash
                    A = copy.deepcopy(A0); transform(A, list(A["atoms"]), R, tgt - R @ P(A, "m11"))
                    contact = merge(A, copy.deepcopy(B))
                    far = copy.deepcopy(contact); shift(far, "m11", u * 3.5)
                    sc, Rv, deg, c = view([far, contact], LEAD, True, True, FOCUS)
                    cands.append((sc - 0.2 * dmin, dmin, sa, sb, k, A, B, u, far, contact))
    cands.sort(key=lambda x: x[0])
    print("  %d approach candidates, best scores" % len(cands), [round(x[0], 2) for x in cands[:8]])
    for sc, dmin, sa, sb, k, A, B, u, far, contact in cands[:12]:
        A2 = embed_like(DP1_RAD.replace("[C:11]", "[CH:11]"), A, tag=("m11", "m90"))
        B2 = embed_like(B_SMI.replace("[C:41]([CH3:42])", "[C:41](=[CH2:42])"), B)
        shift(A2, "m11", u * 1.3)                                        # saturated chain drifts off with its new H
        prod = merge(A2, B2)
        states = [copy.deepcopy(far), copy.deepcopy(contact), prod]
        frame(states, LEAD, True, True, FOCUS)
        hid = {f: [occluded(s, [f], np.eye(3), np.zeros(3), True) for s in states[:2]] for f in FOCUS}
        hid["beads"] = [occluded(s, [], np.eye(3), np.zeros(3), True) for s in states[:2]]
        hid["C41=C42 product"] = [occluded(prod, ["m41", "m42"], np.eye(3), np.zeros(3))]
        print("  A seed %d, B seed %d, H %d: clearance %.2f A, product gap %.2f A, hidden %s"
              % (sa, sb, k, dmin, gap(A2, B2), hid))
        if not any(sum(hid.values(), [])) and gap(A2, B2) > 1.8: break
    else:
        raise AssertionError("no termination view keeps C42, C41, C11, H90 and both beads visible")
    check_radicals(contact, [11, 41]); check_radicals(prod, [])
    write("atrp-termination", states, holds=[0.7, 0.3, 1.8], moves=[1.3, 1.2],
          note="disproportionation: chain A abstracts an alpha-methyl H from chain B; A saturated, B gains CH2=C(CO2Me)- end",
          colors=alpha_colors(states[0], other="m41", alphas=(ALPHA, tuple(k + 30 for k in ALPHA))), skip_frame=True)

# ================================================================ 5 end groups
def end_group():
    # the most extended of 60 conformers (C-Br within clip_check's range), so both ends read on screen
    def reach(s):
        if np.linalg.norm(P(s, "m7") - P(s, "m31")) > 2.02: return 0
        return np.linalg.norm(P(s, "m1") - P(s, "m7"))
    st = max((embed(DP3_BR, seed=sd) for sd in range(1, 61)), key=reach)
    print("  end-to-end C1...Br %.1f A" % np.linalg.norm(P(st, "m1") - P(st, "m7")))
    # initiator-derived atoms (ethyl isobutyrate fragment, carbons/oxygens 1-6, 8, 9 and their H) in the second hue
    colors = alpha_colors(st)
    write("atrp-end-group", [st], holds=[4.5], moves=[],
          note="dormant EiB-(MMA)3-Br: initiator fragment alpha end, C-Br omega end", lead=("m1", "m7"), colors=colors)

if __name__ == "__main__":
    which = sys.argv[2:] or ["activation", "propagation", "equilibrium", "termination", "end_group"]
    for w in which: globals()[w]()
