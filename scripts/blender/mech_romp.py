# ROMP of norbornene with Grubbs third-generation catalyst RuCl2(H2IMes)(py)2(=CHPh),
# quenched with ethyl vinyl ether: six atom-mapped clips.
#   py -3 scripts/blender/mech_romp.py <outdir>      -> <outdir>/romp-*.anim.json
#
# Chemistry (all steps):
#   Dissociative pathway: both pyridines leave (one is largely off already in solution, and the species
#   of the rate-determining step carries none: Walsh et al., JACS 2017, 139, 13644), and the 14-electron
#   RuCl2(H2IMes)(=CHR) binds olefin trans to H2IMes. [2+2] gives a ruthenacyclobutane (rate-determining
#   for this catalyst: Hyatt et al., JACS 2019, 141, 17918), cleaved productively. Norbornene reacts on
#   its exo face (the face syn to the C7 bridge); ring opening gives cis-1,3-cyclopentylene vinylene units.
#   The new C=C are drawn trans; this catalyst makes both, about 60 % cis (Macromolecules 2025, 58, 10094).
#   Ethyl vinyl ether gives Ru=CHOEt and a vinyl (=CH2) chain end.
# Metal geometry, placed here (organic atoms all come from RDKit force-field geometry):
#   RuCl2(H2IMes)(py)2(=CHPh): octahedral, at the X-ray distances and angles (Sanford, Love & Grubbs,
#   Organometallics 2001, 20, 5314, Table 2): Ru=C 1.873, Ru-C(H2IMes) 2.033, Ru-N 2.203 trans to H2IMes and
#   2.372 trans to the benzylidene, C-Ru-C 93.6 deg; Ru-Cl 2.39 (X-ray 2.400/2.423). The pyridine with the longer
#   bond is drawn leaving first. Pyridine-free species: square pyramid, alkylidene apical, Ru=C 1.84,
#   C-Ru-C(H2IMes) 99.5 deg, C-Ru-Cl 96 deg, Ru=C-C(ipso) 136 deg, vacated site trans to H2IMes (frame of the X-ray
#   structure of Schwab, Grubbs & Ziller, JACS 1996, 118, 100). The benzylidene is turned about Ru=C until
#   it clears the sphere.
#   H2IMes: dft/h2imes.xyz, GFN1-xTB inside the complex; its N-C-N lies in the plane of Ru=C and Ru-C(H2IMes),
#   within 15 deg, as in the relaxed models of all five transition states.
#   Ruthenacyclobutane: trigonal bipyramid, Cl axial and mutually trans, metallacycle equatorial and
#   trans to the spectator ligand (Romero & Piers, JACS 2005, 127, 5032); Ru-Calpha 1.98 A (DFT range
#   1.94-2.02 A, reviewed in Dalton Trans. 2016, DOI 10.1039/C5DT02801A); a flat ring with a short
#   transannular Ru...Cbeta (~2.3 A here; DFT 2.17-2.27 A).
#   Olefin pi-contact before cycloaddition: nearest Ru...C 2.3 A.
#   Ru=CHOEt (Louie & Grubbs, Organometallics 2002, 21, 2153) taken at the benzylidene Ru=C distance
#   (1.84 A; a Caltech thesis table, thesis.caltech.edu/404 ch. 3 Table 3.5, lists 1.812(5) A for
#   (PCy3)2Cl2Ru=CH(OEt), so the model is 0.03 A long), its carbene C-O held at 1.32 A (O-to-C pi
#   donation of a Fischer carbene; the X-ray C-O of that paper was not found).
#   Termination: the retro-[2+2] ends on a short separation (both broken bonds ~3 A, order 0), and the
#   polymer's drift away is a separate move with no bond drawn between the fragments.
#   Each Cl may lean up to 8 deg off its ideal axis (Ru-Cl kept 2.39 A) where that clears a contact.
# C(H2IMes)->Ru and N->Ru are dative bonds (clip_check counts them so): no formal charges.
# Modelling choices (organic atoms are never hand-placed):
#   * UFF in RDKit has no working Ru term, so Ru is held at the origin during minimisation and then
#     set at 1.84 A in the alkylidene's plane (benzylidene: Ru=C-C 136 deg; otherwise the sp2 bisector); metallacycles are embedded as
#     silacyclobutanes (SiH2 in Ru's place) with RDKit distance constraints on Calpha...Calpha (2.70
#     target, ~2.66 A minimised) and Calpha-Cbeta (~1.58 A), so the ring is flat and Ru...Cbeta ~2.3 A,
#     and the SiH2 is replaced by Ru at 1.98 A from both Calpha.
#   * MOTION FIRST. anim.py moves each atom in a straight line, so every state is built from the one
#     before it: embed_near() (ETKDG with a coordMap) and embed_from() (the previous heavy-atom
#     coordinates under the new bonding, H added from that geometry, then MMFF94/UFF) start each
#     product where the previous state left it, and hold atoms 3+ bonds from the reacting carbons
#     with a harmonic restraint (0.25 A flat bottom) so bonds and angles relax but the conformer stays.
#     Every choice is gated by lerp_cost(): retained bonds within 88-114 % and no two heavy atoms
#     within 1.35 A at t = 0.25/0.5/0.75 of the eased move (the audit in mech_romp_check.py uses
#     85-115 % and 1.2 A). The phenyl ortho/meta pairs are symmetry-equivalent and labelled so the
#     ring turns the short way about C50-C51 instead of inside-out.
#   * Bond changes follow relaxation walks: in each ring opening the new alkylidene carbon walks to the
#     apex in 0.4 A steps (each minimised from the last), and those steps are kept as through-waypoints
#     with bond orders blended (valence exact), so the opening follows a force-field path.
#   * After each ring opening the chain still fills the site trans to H2IMes where the next olefin binds
#     (it sits where the old cage was). Clips 4 and 5 are built product-first: the metallacycle is
#     embedded freely (exo cage, clear of Cl/H2IMes), the carbene that starts the clip is built in place
#     from it, and the previous clip ends with a morph from its opened carbene to that carbene in
#     INTERNAL coordinates (Z-matrix on a spanning tree from Ru: lengths and angles interpolated between
#     force-field values, dihedrals the short way, geminal H permuted to turn least; a light restrained
#     polish where a ring-closure C-C leaves 1.40-1.60 A). No C=C or stereocentre can change on the way.
#   * Where a move still turned a C-H by > ~60 deg, an interpolation keyframe is inserted (heavy atoms
#     at the renderer's own straight-line positions, each H turned about its carbon by slerp). These
#     keyframes, the waypoints and the morph steps are "through" states: mech_romp_render.py plays
#     each run as one eased motion.
#   * The turn of each ligand about its bond to Ru is searched once (choose_twists), and H2IMes is settled once
#     against Cl and the cores in the SP, TBP and alkylidene-down frames, then reused in every state.
#   * STERICS. Every choice (benzylidene turn, metallacycle seed/rock, opened carbene, start carbene,
#     morph) is scored by sphere_pen(): summed overlap with the Cl/H2IMes sphere beyond H...Cl 2.5,
#     H...H 1.9, H...X 2.35, X...X 2.85 A. Then every held state is settled inside the WHOLE complex
#     (settle(): UFF with Ru as a fixed Si surrogate and Cl as a Br-sized sphere; Ru, P, the ipso C and
#     the Ru-bound carbons fixed; only atoms near a remaining contact move; a result is kept only if every
#     C=C, stereocentre, bond length and angle survives). States on a clip boundary are settled once and
#     copied. mech_romp_check.py audits the held states at H...Cl 2.4, H...H 1.8, H...X 2.3, X...X 2.8 A.
#   * The metallacycle SMILES carry the chain's own stereocentres (stereo_smiles), so a free embedding
#     cannot return a ring unit as its mirror image (a morph would then have to invert it).
#   * SWING. After each ring opening the chain turns about Ru=C out of the open site; the next
#     metallacycle is chosen so that turn is small (centroid azimuth path penalised above 75 deg).
#   * Continuity: clip 4 is built in the Rx frame (180 deg about x) of clips 3 and 5, and starts on
#     clip 3's last carbene exactly; clip 5 terminates clip 4's two-unit carbene.
#   * Views: each clip (a separate video) gets its own view, searched over a sphere of directions and
#     rolls, plus a rigid turn of up to 40 deg (<= 15 deg per move) from its first to its last state.
#     Scored in the renderer's perspective (mech_romp_render.fit_camera) with: a HARD term on every held
#     state (each atom of a bond whose order changes, and each such bond's midpoint, clears every nearer
#     non-bonded atom by 1.2 x the summed drawn radii; changing bonds and the Fischer C-O not within
#     45 deg of the line of sight; the two sticks of a changing C=C/Ru=C not overlapping; the benzylidene
#     phenyl open to the lens), plus the soft terms (Ru, Cl, P and reacting atoms unhidden mid-move,
#     metallacycles face-on, frame filled). mech_romp_viewcheck.py audits the rendered result.
#     Clips 3 and 4: the poster's newest cyclopentylene must be within ~50 deg of face-on and clear of the Ru, Cl, P
#     spheres and Ru-ligand sticks (weighted 3x), the held states are scored from the orbiting camera, and the final
#     view is searched first among the few directions where the poster reads. Clip 3 ends on the ring-opened carbene
#     (no view of the swung conformer reads; see finish()); clip 4 opens on the swung conformer.
#   * After the views (finish()): bond orders follow distance through each reacting run (dist_orders: a breaking
#     bond <= 0.33 past ~2.8 A and 0 by ~3.2 A, keyframes added where needed, valence exact); the turning Ru=C in
#     the [2+2] keyframes is set to its interpolated length (fix_ruc); clip 4's incoming norbornene is turned about
#     its approach axis until its C=C draws as two sticks (twist_olefin).
#   * Render with mech_romp_render.py (ball-and-stick, two-stick double bonds, mesityl H not
#     drawn, camera fitted to every state over the orbit, through-states); audit with
#     mech_romp_check.py (clip_check + conjugated C-O waiver + mid-move audit + held-state contacts).
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial.transform import Rotation, Slerp
from molecules import embed, merge, align_to, clip, save
from rdkit import Chem
from rdkit.Chem import AllChem
from rdkit.Geometry import Point3D

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
U = lambda v: np.asarray(v, float) / np.linalg.norm(v)
D = lambda a, b: float(np.linalg.norm(np.asarray(a) - np.asarray(b)))
RU, CL1, CL2, PA, PB, PC = "m1", "m2", "m3", "m10", "m33", "m40"   # PA: carbene C of H2IMes; PB, PC: N of the pyridines trans to it and to the alkylidene
DONORS = (CL1, CL2, PA, PB, PC)
RUC, RUCL, RUCA, PI = 1.84, 2.39, 1.98, 2.3
RUD = {PA: 2.033, PB: 2.203, PC: 2.372}   # X-ray, Sanford, Love & Grubbs 2001, Table 2
RUC_OCT = 1.873                           # Ru=C of the six-coordinate precatalyst, same table

def pos(st, i): return np.array(st["atoms"][i][1:4], float)
def setpos(st, i, p): st["atoms"][i] = [st["atoms"][i][0], *map(float, p)]
def nbrs(st, i): return [b if a == i else a for a, b, _ in st["bonds"] if i in (a, b)]
def apply(st, R, t, ids=None):
    for i in (ids or list(st["atoms"])): setpos(st, i, R @ pos(st, i) + t)
def frame(e1, e2):
    e1 = U(e1); e2 = U(e2 - e1 * (e1 @ e2)); return np.array([e1, e2, np.cross(e1, e2)]).T
def rot_between(a, b):
    a, b = U(a), U(b); v = np.cross(a, b); c = a @ b
    if np.linalg.norm(v) < 1e-9: return np.eye(3) if c > 0 else -np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)
def axis_rot(ax, ang):
    ax = U(ax); K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * K @ K

# ---- least-motion embedding ------------------------------------------------------
def embed_near(smiles, seed=1, near=None, cons=(), fixed=(), hold=()):
    """molecules.embed() (same ETKDG v3 + MMFF94 / UFF fallback, same atom ids) with three RDKit
    options it lacks (suggested for molecules.embed):
      near  {id: xyz}       coordMap: these heavy atoms start where the previous state had them, so the
                            force field relaxes into the conformer nearest the previous state (least motion)
      cons  [(id, id, d)]   distance constraints kept during minimisation (ruthenacyclobutane ring)
      fixed [id]            held still during minimisation (Ru, which UFF cannot type and lets drift)
      hold  [id]            atoms of near kept within 0.25 A of their start by a harmonic position
                            restraint: bonds and angles relax fully, the conformer (torsions) is held"""
    m = Chem.AddHs(Chem.MolFromSmiles(smiles))
    idx = {"m%d" % a.GetAtomMapNum(): a.GetIdx() for a in m.GetAtoms() if a.GetAtomMapNum()}
    p = AllChem.ETKDGv3(); p.randomSeed = seed; p.useRandomCoords = True
    near = {i: x for i, x in (near or {}).items() if i in idx}; hold = [i for i in hold if i in idx]   # atoms of other molecules ignored
    if near:
        cmap = {idx[i]: Point3D(*map(float, x)) for i, x in near.items()}
        p.SetCoordMap(cmap)
    if AllChem.EmbedMolecule(m, p) != 0: raise RuntimeError("embedding failed")
    if near and hold:   # the embedder can leave coordMap atoms off target; start them on it
        conf_ = m.GetConformer()
        for i in near: conf_.SetAtomPosition(idx[i], cmap[idx[i]])
    mmff = AllChem.MMFFHasAllMoleculeParams(m)
    ff = AllChem.MMFFGetMoleculeForceField(m, AllChem.MMFFGetMoleculeProperties(m)) if mmff else AllChem.UFFGetMoleculeForceField(m)
    for a_, b_, d_ in cons: (ff.MMFFAddDistanceConstraint if mmff else ff.UFFAddDistanceConstraint)(idx[a_], idx[b_], False, d_, d_, 5000.0)
    for i in fixed: ff.AddFixedPoint(idx[i])
    for i in hold: (ff.MMFFAddPositionConstraint if mmff else ff.UFFAddPositionConstraint)(idx[i], 0.25, 100.0)
    ff.Initialize(); ff.Minimize(maxIts=6000)
    conf = m.GetConformer(); ids, hcount = {}, {}
    for a in m.GetAtoms():
        if a.GetAtomMapNum(): ids[a.GetIdx()] = "m%d" % a.GetAtomMapNum()
    for a in m.GetAtoms():
        if a.GetIdx() in ids: continue
        pid = ids[a.GetNeighbors()[0].GetIdx()]; k = hcount.get(pid, 0); hcount[pid] = k + 1
        ids[a.GetIdx()] = "h%s-%d" % (pid, k)
    st = {"atoms": {}, "bonds": [], "radicals": [], "charges": {}}
    for a in m.GetAtoms():
        q = conf.GetAtomPosition(a.GetIdx()); st["atoms"][ids[a.GetIdx()]] = [a.GetSymbol(), q.x, q.y, q.z]
        if a.GetFormalCharge(): st["charges"][ids[a.GetIdx()]] = a.GetFormalCharge()
    for b in m.GetBonds():
        st["bonds"].append([ids[b.GetBeginAtomIdx()], ids[b.GetEndAtomIdx()], {1.0: 1, 2.0: 2, 3.0: 3, 1.5: 1.5}[b.GetBondTypeAsDouble()]])
    return st

def embed_from(smiles, start, hold=(), fixed=(), tol=0.25, cons=()):
    """Least-motion geometry for a new bonding pattern: every heavy atom starts exactly where `start`
    has it, RDKit adds the hydrogens from that geometry (AddHs addCoords), then MMFF94 (UFF when a
    metal is present) minimises with the `hold` atoms restrained within tol A and `fixed` held still.
    Atom ids as molecules.embed()."""
    m = Chem.MolFromSmiles(smiles)
    idx = {"m%d" % a.GetAtomMapNum(): a.GetIdx() for a in m.GetAtoms()}
    conf = Chem.Conformer(m.GetNumAtoms())
    for i, k in idx.items(): conf.SetAtomPosition(k, Point3D(*map(float, start[i])))
    m.AddConformer(conf, assignId=True)
    m = Chem.AddHs(m, addCoords=True)
    mmff = AllChem.MMFFHasAllMoleculeParams(m)
    ff = AllChem.MMFFGetMoleculeForceField(m, AllChem.MMFFGetMoleculeProperties(m)) if mmff else AllChem.UFFGetMoleculeForceField(m)
    for i in fixed: ff.AddFixedPoint(idx[i])
    for a_, b_, d_ in cons: (ff.MMFFAddDistanceConstraint if mmff else ff.UFFAddDistanceConstraint)(idx[a_], idx[b_], False, d_, d_, 5000.0)
    for i in hold:
        if i in idx: (ff.MMFFAddPositionConstraint if mmff else ff.UFFAddPositionConstraint)(idx[i], tol, 100.0)
    ff.Initialize(); ff.Minimize(maxIts=6000)
    conf = m.GetConformer(); ids, hcount = {k: i for i, k in idx.items()}, {}
    for a in m.GetAtoms():
        if a.GetIdx() in ids: continue
        pid = ids[a.GetNeighbors()[0].GetIdx()]; k = hcount.get(pid, 0); hcount[pid] = k + 1
        ids[a.GetIdx()] = "h%s-%d" % (pid, k)
    st = {"atoms": {}, "bonds": [], "radicals": [], "charges": {}}
    for a in m.GetAtoms():
        q = conf.GetAtomPosition(a.GetIdx()); st["atoms"][ids[a.GetIdx()]] = [a.GetSymbol(), q.x, q.y, q.z]
        if a.GetFormalCharge(): st["charges"][ids[a.GetIdx()]] = a.GetFormalCharge()
    for b in m.GetBonds():
        st["bonds"].append([ids[b.GetBeginAtomIdx()], ids[b.GetEndAtomIdx()], {1.0: 1, 2.0: 2, 3.0: 3, 1.5: 1.5}[b.GetBondTypeAsDouble()]])
    return st

def carbene_from(smi, start, up, hold, trail=None, tol=0.25, cons=()):
    """Ru=CHR built in place (embed_from): Ru fixed at the origin, the alkylidene carbon held on the
    apical axis, then Ru set on its sp2 bisector at the X-ray distance and Ru=C put back on the axis."""
    ca = "m%s" % smi.split("=[CH:")[1].split("]")[0]
    apex = np.array((0, 0, RUC if up else -RUC)); c0 = np.array(start.get(ca, apex), float)
    # the alkylidene carbon walks to the apex in steps (each minimised from the last), so its
    # neighbours follow instead of inverting
    n = max(1, int(np.ceil(D(c0, apex) / 0.4)))
    for k in range(1, n + 1):
        start = {**start, RU: (0., 0, 0), ca: c0 + (apex - c0) * k / n}
        st = embed_from(smi, start, hold=list(hold) + [ca], fixed=[RU], tol=tol, cons=cons)
        start = {i: pos(st, i) for i in st["atoms"] if i.startswith("m")}
        if trail is not None and k < n: trail.append(copy.deepcopy(st))
    subs = [x for x in nbrs(st, ca) if x != RU]
    setpos(st, RU, pos(st, ca) - RUC * U(sum(U(pos(st, x) - pos(st, ca)) for x in subs)))
    R = rot_between(pos(st, ca) - pos(st, RU), (0, 0, 1 if up else -1)); apply(st, R, -R @ pos(st, RU))
    return st

def waypoints(before, after, trail):
    """States between `before` and `after` along the relaxation walk `trail` (each a force-field
    geometry of the product bonding with the alkylidene carbon restrained part-way to the apex). Bond
    orders are blended linearly from before to after (valence stays exact: each carbon gains on one
    bond what it loses on another), so anim.py fades the changing bonds over the whole path."""
    ob = {tuple(sorted(x[:2])): x[2] for x in before["bonds"]}; oa = {tuple(sorted(x[:2])): x[2] for x in after["bonds"]}
    out = []
    for k, w in enumerate(trail):
        f = (k + 1) / (len(trail) + 1)
        st = copy.deepcopy(w)
        bl = lambda x, y: round((1 - f) * ob.get((x, y), 0) + f * oa.get((x, y), 0), 3)
        st["bonds"] = [[a_, b_, 1.49 if bl(a_, b_) == 1.5 and ob.get((a_, b_)) != 1.5 else bl(a_, b_)]   # 1.5 would read as aromatic
                       for a_, b_ in sorted(set(ob) | set(oa)) if bl(a_, b_) > 0]
        out.append(st)
    return out

RINGS_ = [["m%d" % k for k in range(50, 57)], ["m61", "m64", "m65", "m66", "m67", "m62", "m63"], ["m71", "m74", "m75", "m76", "m77", "m72", "m73"]]
def morph_states(smi, A, B, up, maxdeg=20.0):
    """Conformer A -> conformer B of the same carbene in INTERNAL coordinates: a Z-matrix on a spanning
    tree from Ru (two fixed dummy points give the turn about the Ru=C axis) holds every atom's bond
    length, bond angle and dihedral; lengths and angles go linearly between their force-field values
    at A and B, dihedrals the short way round (<= maxdeg per step). The path ends exactly on B, a C=C
    or a stereocentre cannot change on the way, and hydrogens ride on their carbons. Only ring-closure
    bonds are implicit; the audit checks them."""
    B = match_h(copy.deepcopy(B), A)
    DX, DY = np.array([3.0, 0, 0]), np.array([3.0, 3.0, 0])
    par = {RU: None}; order = [RU]
    for x in order:
        for y in sorted(nbrs(A, x)):
            if y not in par and y in B["atoms"]: par[y] = x; order.append(y)
    def refs(i):
        p_ = par[i]; g_ = par.get(p_) if p_ else None
        h_ = par.get(g_) if g_ else None
        return p_, g_ or "DX", h_ or ("DY" if g_ != "DX" and g_ is not None else "DY")
    def P(st, i): return DX if i == "DX" else DY if i == "DY" else pos(st, i)
    def zm(st):
        z = {}
        for i in order[1:]:
            p_, g_, h_ = refs(i)
            if g_ == "DX" and h_ == "DY" and par.get(p_) is not None: h_ = "DX"
            a_, b_, c_ = P(st, i), P(st, p_), P(st, g_)
            r = np.linalg.norm(a_ - b_); th = np.degrees(np.arccos(np.clip(U(a_ - b_) @ U(c_ - b_), -1, 1)))
            d_ = P(st, h_)
            b0, b1, b2 = d_ - c_, b_ - c_, a_ - b_
            b1n = U(b1); v = b0 - (b0 @ b1n) * b1n; w = b2 - (b2 @ b1n) * b1n
            ph = np.degrees(np.arctan2(np.cross(b1n, v) @ w, v @ w))
            z[i] = (r, th, ph, p_, g_, h_)
        return z
    zA, zB = zm(A), zm(B)
    def place(X, z):
        for i in order[1:]:
            r, th, ph, p_, g_, h_ = z[i]
            b_, c_, d_ = X[p_], X[g_], X[h_]
            bc = U(b_ - c_); n = U(np.cross(c_ - d_, bc)); m = np.cross(n, bc)
            t, f_ = np.radians(th), np.radians(ph)
            X[i] = b_ + r * (-np.cos(t) * bc + np.sin(t) * np.cos(f_) * m + np.sin(t) * np.sin(f_) * n)
        return X
    # geminal hydrogens (CH2, CH3) are interchangeable: take the permutation of B's that turns them least,
    # so two H on one carbon never pass through each other
    import itertools as it_
    wrap = lambda x: ((x + 180) % 360) - 180
    grp = {}
    for i in zA:
        if i.startswith("h"): grp.setdefault(zA[i][3], []).append(i)
    for hs in grp.values():
        if len(hs) < 2: continue
        best_p = min(it_.permutations(hs), key=lambda pm: sum(abs(wrap(zB[q][2] - zA[h][2])) for h, q in zip(hs, pm)))
        vals = {h: zB[q] for h, q in zip(hs, best_p)}; zB.update(vals)
    dph = {i: wrap(zB[i][2] - zA[i][2]) for i in zA}
    # polish: the implicit ring-closure bonds come out a few mA short mid-path; a force-field
    # minimisation with every atom restrained within 0.05 A (same atom names, nothing re-added) fixes them
    m0 = Chem.AddHs(Chem.MolFromSmiles(smi)); nm = {}; hc = {}
    for a_ in m0.GetAtoms():
        if a_.GetAtomMapNum(): nm[a_.GetIdx()] = "m%d" % a_.GetAtomMapNum()
    for a_ in m0.GetAtoms():
        if a_.GetIdx() in nm: continue
        pid = nm[a_.GetNeighbors()[0].GetIdx()]; k_ = hc.get(pid, 0); hc[pid] = k_ + 1; nm[a_.GetIdx()] = "h%s-%d" % (pid, k_)
    def polish(st):
        if any(i not in st["atoms"] for i in nm.values()): return st
        m = Chem.Mol(m0); c = Chem.Conformer(m.GetNumAtoms())
        for k_, i in nm.items(): c.SetAtomPosition(k_, Point3D(*map(float, pos(st, i))))
        m.AddConformer(c, assignId=True)
        ff = AllChem.UFFGetMoleculeForceField(m)
        for k_, i in nm.items():
            if i == RU: ff.AddFixedPoint(k_)
            else: ff.UFFAddPositionConstraint(k_, 0.05, 200.0)
        ff.Initialize(); ff.Minimize(maxIts=2000)
        out = copy.deepcopy(st); cc = m.GetConformer()
        for k_, i in nm.items(): setpos(out, i, np.array(cc.GetAtomPosition(k_)))
        return out
    def state(f):
        z = {i: ((1 - f) * zA[i][0] + f * zB[i][0], (1 - f) * zA[i][1] + f * zB[i][1], zA[i][2] + f * dph[i]) + zA[i][3:] for i in zA}
        X = place({RU: pos(A, RU), "DX": DX, "DY": DY}, z); st = copy.deepcopy(A)
        for i in order[1:]: setpos(st, i, X[i])
        if 0 < f < 1:   # polish only where a ring-closure C-C left the 1.40-1.60 A range
            if any(st["atoms"][a_][0] == st["atoms"][b_][0] == "C" and o == 1 and not 1.40 <= D(pos(st, a_), pos(st, b_)) <= 1.60
                   for a_, b_, o in st["bonds"]): return polish(st)
        return st
    chk = state(0.0); err = max(D(pos(chk, i), pos(A, i)) for i in order[1:])
    assert err < 1e-6, "Z-matrix rebuild of A is off by %.3g A" % err   # self-check of the placement convention
    heavy = [i for i in zA if not i.startswith("h")]
    n = max(1, int(np.ceil(max(abs(dph[i]) for i in heavy) / maxdeg)))
    fs = [k / n for k in range(n + 1)]; S = {0.0: A, 1.0: state(1.0)}   # = B, hydrogens in the permuted labelling
    for f in fs[1:-1]: S[f] = state(f)
    for _ in range(3):   # bisect any step the straight-line renderer would still distort
        new = []
        for f0, f1 in zip(fs, fs[1:]):
            if lerp_cost(S[f0], S[f1])[0] and f1 - f0 > 1 / (8 * n): fm = (f0 + f1) / 2; S[fm] = state(fm); new.append(fm)
        if not new: break
        fs = sorted(fs + new)
    return [S[f] for f in fs[1:]]

def h_keyframes(A, B, n, fs=None):
    """n interpolation keyframes between consecutive states A and B, for the renderer only: heavy atoms
    at exactly the straight-line positions anim.py would draw anyway, each hydrogen at its carbon's
    interpolated position plus its C-H vector turned (slerp) from A's to B's direction, so a
    re-hybridising C-H swings round its carbon instead of cutting through it. Bond orders blended."""
    B = match_h(copy.deepcopy(B), A)
    par = {}
    for a_, b_, _ in A["bonds"]:
        if a_.startswith("h"): par[a_] = b_
        if b_.startswith("h"): par[b_] = a_
    ob = {tuple(sorted(x[:2])): x[2] for x in A["bonds"]}; oa = {tuple(sorted(x[:2])): x[2] for x in B["bonds"]}
    out = []
    for k in range(1, n + 1):
        f = fs[k - 1] if fs else k / (n + 1); st = copy.deepcopy(A)
        for i in A["atoms"]:
            if i in B["atoms"]: setpos(st, i, (1 - f) * pos(A, i) + f * pos(B, i))
        grp_ = {}
        for h, c_ in par.items():
            if h in B["atoms"] and c_ in B["atoms"]: grp_.setdefault(c_, []).append(h)
        for c_, hs in grp_.items():
            U0 = [pos(A, h) - pos(A, c_) for h in hs]; U1 = [pos(B, h) - pos(B, c_) for h in hs]
            # the carbon's whole substituent set (H and the heavy neighbours it keeps) turns as one group, so its
            # hydrogens never pass through each other or through a neighbour moving on its straight line
            nb_ = [j for j in nbrs(A, c_) if j in B["atoms"] and j in nbrs(B, c_)]
            V0 = [pos(A, j) - pos(A, c_) for j in nb_]; V1 = [pos(B, j) - pos(B, c_) for j in nb_]
            if len(V0) == 1:
                R0 = rot_between(np.array([0., 0, 1]), U0[0]); R1 = rot_between(np.array([0., 0, 1]), U1[0]); Rg = R1 @ R0.T
            else:
                X0 = np.array(V0 + [np.cross(V0[0], V0[1])]); X1 = np.array(V1 + [np.cross(V1[0], V1[1])])
                Hm = X0.T @ X1; U_, _, Vt_ = np.linalg.svd(Hm); Rg = Vt_.T @ np.diag([1, 1, np.sign(np.linalg.det(Vt_.T @ U_.T))]) @ U_.T
            Rf = Slerp([0, 1], Rotation.from_matrix(np.stack([np.eye(3), Rg])))(f).as_matrix()
            for h, u0, u1 in zip(hs, U0, U1):
                L = (1 - f) * np.linalg.norm(u0) + f * np.linalg.norm(u1)
                setpos(st, h, pos(st, c_) + U(Rf @ u0) * L)
        # the phenyl (with its H) is carried rigidly: rotation slerped, centre moved as anim.py moves it, so a
        # turning ring keeps its bond lengths in the keyframe instead of shrinking along the chord
        ph_ = [i for i in ("m51", "m52", "m53", "m54", "m55", "m56", "hm52-0", "hm53-0", "hm54-0", "hm55-0", "hm56-0") if i in A["atoms"] and i in B["atoms"]]
        if len(ph_) == 11:
            P0_ = np.array([pos(A, i) for i in ph_]); P1_ = np.array([pos(B, i) for i in ph_])
            c0_, c1_ = P0_.mean(0), P1_.mean(0); Hm = (P0_ - c0_).T @ (P1_ - c1_); U_, _, Vt_ = np.linalg.svd(Hm)
            R_ = Vt_.T @ np.diag([1, 1, np.sign(np.linalg.det(Vt_.T @ U_.T))]) @ U_.T
            Rf_ = Slerp([0, 1], Rotation.from_matrix(np.stack([np.eye(3), R_])))(f).as_matrix()
            for n_, i in enumerate(ph_): setpos(st, i, (1 - f) * c0_ + f * c1_ + Rf_ @ (P0_[n_] - c0_))
        else: ph_ = []
        for (a_, b_), o in ob.items():   # a straight-line midpoint may shorten a retained bond by a few mA: keep it >= both ends
            if a_.startswith("h") or b_.startswith("h") or oa.get((a_, b_)) != o or b_ not in B["atoms"] or (a_ in ph_ and b_ in ph_): continue
            if (a_ in ph_) != (b_ in ph_):   # the link to the rigid phenyl: its outer atom is placed so that ALL its
                # retained heavy bonds keep their interpolated lengths (alternating projections), its H riding along
                if a_ in ph_: a_, b_ = b_, a_
                tg = [(j, (1 - f) * D(pos(A, a_), pos(A, j)) + f * D(pos(B, a_), pos(B, j))) for j in nbrs(A, a_)
                      if not j.startswith("h") and j in B["atoms"] and j in nbrs(B, a_) and ob.get(tuple(sorted((a_, j)))) == oa.get(tuple(sorted((a_, j))))]
                x0 = pos(st, a_); x = x0.copy()
                for _ in range(30):
                    for j, L in tg: x = pos(st, j) + U(x - pos(st, j)) * L
                for h in [a_] + [x_ for x_, c_ in par.items() if c_ == a_]: setpos(st, h, pos(st, h) + (x - x0))
                continue
            lmin = min(D(pos(A, a_), pos(A, b_)), D(pos(B, a_), pos(B, b_))); v = pos(st, b_) - pos(st, a_)
            if np.linalg.norm(v) < lmin:
                sh = U(v) * (lmin - np.linalg.norm(v))
                for h in [b_] + [x for x, c_ in par.items() if c_ == b_]: setpos(st, h, pos(st, h) + sh)
        # blended orders; a C=C half formed or half broken is drawn at 1.49, not 1.5 (which would read as aromatic)
        bl = lambda x, y: round((1 - f) * ob.get((x, y), 0) + f * oa.get((x, y), 0), 3)
        st["bonds"] = [[a_, b_, (lambda o: int(o) if o == int(o) else 1.49 if o == 1.5 and ob.get((a_, b_)) != 1.5 else o)(bl(a_, b_))]
                       for a_, b_ in sorted(set(ob) | set(oa)) if bl(a_, b_) > 0]
        out.append(st)
    return out

def far_from(st, react, k):
    """Heavy atoms at least k bonds from every atom in react (Ru left out of the graph)."""
    adj = {}
    for a_, b_, _ in st["bonds"]:
        if "m1" in (a_, b_): continue
        adj.setdefault(a_, set()).add(b_); adj.setdefault(b_, set()).add(a_)
    dist = {r_: 0 for r_ in react}; frontier = list(react)
    while frontier:
        nxt = []
        for i in frontier:
            for j in adj.get(i, ()):
                if j not in dist: dist[j] = dist[i] + 1; nxt.append(j)
        frontier = nxt
    return [i for i in st["atoms"] if i.startswith("m") and i != "m1" and dist.get(i, 99) >= k]

# Phenyl ortho/meta carbons are symmetry-equivalent: in an independently embedded state, which one is
# "52" and which "56" is arbitrary, and the wrong choice turns the ring inside-out mid-move. The
# relabelled state is the same force-field geometry with the equivalent atoms named the other way.
PH_SWAP = {"m52": "m56", "m56": "m52", "m53": "m55", "m55": "m53",
           "hm52-0": "hm56-0", "hm56-0": "hm52-0", "hm53-0": "hm55-0", "hm55-0": "hm53-0"}
def relabel_ph(st):
    st = copy.deepcopy(st)
    st["atoms"] = {PH_SWAP.get(i, i): v for i, v in st["atoms"].items()}
    st["bonds"] = [[PH_SWAP.get(a_, a_), PH_SWAP.get(b_, b_), o] for a_, b_, o in st["bonds"]]
    return st

def ease(t): return t * t * t * (t * (t * 6 - 15) + 10)
def lerp_cost(A, B, lo=0.88, contact=1.35, report=False):
    """What anim.py draws between A and B (straight-line, eased): count of retained bonds outside
    lo..1/lo of their length plus non-bonded heavy pairs closer than contact, at t = .25/.5/.75, with
    the worst ratio and closest contact. Tighter than the audit (85 %, 1.2 A), leaving room for the view turn."""
    B = match_h(copy.deepcopy(B), A)
    ids = [i for i in A["atoms"] if i in B["atoms"]]; ix = {i: n for n, i in enumerate(ids)}
    P = np.array([A["atoms"][i][1:4] for i in ids], float); Q = np.array([B["atoms"][i][1:4] for i in ids], float)
    ba = {tuple(sorted(x[:2])) for x in A["bonds"]}; bb = {tuple(sorted(x[:2])) for x in B["bonds"]}
    both = np.array([(ix[x], ix[y]) for x, y in ba & bb if x in ix and y in ix])
    hv = [n for n, i in enumerate(ids) if A["atoms"][i][0] != "H"]; hpos = {n: k_ for k_, n in enumerate(hv)}
    excl = np.eye(len(hv), dtype=bool)
    for x, y in ba | bb:
        if x in ix and y in ix and ix[x] in hpos and ix[y] in hpos: excl[hpos[ix[x]], hpos[ix[y]]] = excl[hpos[ix[y]], hpos[ix[x]]] = True
    nbad, worst, close = 0, 1.0, 9.0
    l0 = np.linalg.norm(P[both[:, 0]] - P[both[:, 1]], axis=1); l1 = np.linalg.norm(Q[both[:, 0]] - Q[both[:, 1]], axis=1)
    for t in (0.25, 0.5, 0.75):
        s = ease(t); X = P + (Q - P) * s
        r = np.linalg.norm(X[both[:, 0]] - X[both[:, 1]], axis=1) / ((1 - s) * l0 + s * l1)
        nbad += int(np.sum((r < lo) | (r > 1 / lo))); worst = min(worst, float(r.min()), float(2 - r.max()))
        H = X[hv]; d = np.linalg.norm(H[:, None] - H[None], axis=2); d[excl] = 9
        nbad += int(np.sum(d < contact) // 2); close = min(close, float(d.min()))
        if report and t == 0.5:
            bad_ = sorted([(float(r[k_]), ids[both[k_, 0]], ids[both[k_, 1]]) for k_ in np.where((r < lo) | (r > 1 / lo))[0]])[:8]
            cl_ = sorted([(float(d[x, y]), ids[hv[x]], ids[hv[y]]) for x, y in zip(*np.where(d < contact)) if x < y])[:8]
            print("    t=.5 bonds", [(round(a_, 2), b_, c_) for a_, b_, c_ in bad_], "contacts", [(round(a_, 2), b_, c_) for a_, b_, c_ in cl_])
            mv = np.linalg.norm(Q - P, axis=1); top = np.argsort(-mv)[:6]
            print("    largest travel", [(ids[k_], round(float(mv[k_]), 1)) for k_ in top])
    return nbad, worst, close

# ---- settling against the metal sphere ---------------------------------------------
# The cores above are minimised with Ru alone (the ligands are placed afterwards), so an organic H could
# end up on a Cl or a mesityl H. settle() re-minimises the movable atoms with UFF inside the WHOLE
# dressed complex: Ru (as a Si surrogate: UFF has no working Ru term; every Ru neighbour is held fixed,
# so only its non-bonded terms act), both Cl, and every ligand atom are present as fixed
# atoms, so their van der Waals repulsion acts on the movable atoms. Movable atoms are restrained to
# their start (flat bottom 0.1 A, weak spring) so only what touches the sphere moves.
import clip_check
LEN_OK = clip_check.LEN
BT_ = {1: Chem.BondType.SINGLE, 2: Chem.BondType.DOUBLE, 3: Chem.BondType.TRIPLE, 1.5: Chem.BondType.AROMATIC}
def settle(st, movable, k=3.0, its=4000):
    ids = list(st["atoms"]); ix = {i: n for n, i in enumerate(ids)}; m = Chem.RWMol()
    for i in ids:
        # Ru as Si (see above); Cl as Br: a larger, stiffer van der Waals sphere, so a strained H settles
        # beyond the 2.4-2.5 A H...Cl limit instead of stalling just inside it
        a = Chem.Atom({"Ru": "Si", "Cl": "Br"}.get(st["atoms"][i][0], st["atoms"][i][0])); a.SetNoImplicit(True); m.AddAtom(a)
    for a_, b_, o in st["bonds"]:
        if o not in BT_:   # a blended order (waypoint): the nearer integer bond, a fading one left out
            if o < 0.5: continue
            o = 1 if o < 1.5 else 2
        m.AddBond(ix[a_], ix[b_], BT_[o])
        if o == 1.5:
            for x in (a_, b_): m.GetAtomWithIdx(ix[x]).SetIsAromatic(True)
            m.GetBondBetweenAtoms(ix[a_], ix[b_]).SetIsAromatic(True)
    m = m.GetMol(); m.UpdatePropertyCache(strict=False)
    Chem.SanitizeMol(m, Chem.SanitizeFlags.SANITIZE_SETHYBRIDIZATION | Chem.SanitizeFlags.SANITIZE_SYMMRINGS, catchErrors=True)
    c = Chem.Conformer(len(ids))
    for i in ids: c.SetAtomPosition(ix[i], Point3D(*map(float, pos(st, i))))
    m.AddConformer(c, assignId=True)
    ff = AllChem.UFFGetMoleculeForceField(m, ignoreInterfragInteractions=False)
    mv = set(movable)
    for i in ids:
        if i in mv: ff.UFFAddPositionConstraint(ix[i], 0.1, k)
        else: ff.AddFixedPoint(ix[i])
    ff.Initialize(); ff.Minimize(maxIts=its)
    out = copy.deepcopy(st); cc = m.GetConformer()
    for i in mv: setpos(out, i, np.array(cc.GetAtomPosition(ix[i])))
    for i in mv:   # UFF's own C-H lengths run 0.01-0.02 A long: every moved H keeps its bond length from the start
        if i.startswith("h"):
            c_ = nbrs(st, i)[0]; setpos(out, i, pos(out, c_) + U(pos(out, i) - pos(out, c_)) * D(pos(st, i), pos(st, c_)))
    return out

def contacts(st, skip=()):
    """Non-1,3 contacts under the held-state limits of mech_romp_check.py (H...Cl 2.5, H...H 1.9,
    H...heavy 2.35, heavy...heavy 2.85: a little inside the audit's 2.4/1.8/2.3/2.8), as (excess, a, b)."""
    ids = [i for i in st["atoms"] if i not in skip]; ix = {i: n for n, i in enumerate(ids)}
    X = np.array([pos(st, i) for i in ids]); el = [st["atoms"][i][0] for i in ids]
    A = np.zeros((len(ids), len(ids)), int)
    for a_, b_, _ in st["bonds"]:
        if a_ in ix and b_ in ix: A[ix[a_], ix[b_]] = A[ix[b_], ix[a_]] = 1
    near = (A + A @ A) > 0; np.fill_diagonal(near, True)
    arom = {i for a_, b_, o in st["bonds"] if o == 1.5 for i in (a_, b_)}
    d = np.linalg.norm(X[:, None] - X[None], axis=2); out = []
    for p, q in zip(*np.where(~near & (d < 2.85))):
        if p > q: continue
        e = {el[p], el[q]}
        lim = 1.9 if e == {"H"} else 2.5 if e == {"H", "Cl"} else 2.35 if "H" in e else 0 if ids[p] in arom and ids[q] in arom else 2.85
        if d[p, q] < lim: out.append((lim - float(d[p, q]), ids[p], ids[q]))
    return sorted(out, reverse=True)

def settle_core(core, geom, phos=(PA,), extra=None, only=None):
    """Settle a core (and an `extra` fragment, e.g. an incoming olefin) inside dress(core, geom).
    Ru, the Ru-bound atoms and any atom bonded to two of them (the metallacycle C-beta) stay fixed, so
    the literature metal geometry and the flat ring are untouched. Returns (core, extra)."""
    d = dress(core, geom, phos)
    if extra is not None: d = merge(d, extra)
    rb = set(nbrs(core, RU)); fix = {RU} | rb | {i for i in core["atoms"] if len(rb & set(nbrs(core, i))) >= 2}
    allowed = {i for i in (only or list(core["atoms"]) + list((extra or {"atoms": {}})["atoms"])) if i not in fix}
    core = copy.deepcopy(core); extra = copy.deepcopy(extra)
    d = settle_local(d, allowed)
    for x in (core, extra):
        if x is not None:
            for i in x["atoms"]: setpos(x, i, pos(d, i))
    return core, extra

def settle_local(d, allowed, ns=(2, 4, 8, 99)):
    """Repeatedly settle the atoms within n bonds of a remaining contact (n = 2, 4, 8, all of `allowed`),
    taking the smallest region whose result is chemically safe and has no more contacts."""
    def safe(a, b, mov):   # every C=C keeps its configuration (within 25 deg), every CH stereocentre its handedness,
        # and every bond of a moved atom stays inside clip_check's length range (a squeezed C-H is no fix)
        if chirality(a) != chirality(b) or any(abs(((x - y + 180) % 360) - 180) >= 25 for x, y in zip(dbl(a), dbl(b))): return False
        for x, y, o in b["bonds"]:
            if (x in mov or y in mov) and RU not in (x, y):
                rng = LEN_OK.get(("-".join(sorted((b["atoms"][x][0], b["atoms"][y][0]))), o))
                if rng:
                    dev = lambda st_: max(0, rng[0] - D(pos(st_, x), pos(st_, y)), D(pos(st_, x), pos(st_, y)) - rng[1])
                    if dev(b) > dev(a) + 1e-4: return False
        for c_ in {j for i in mov for j in nbrs(b, i)} | set(mov):   # no bond angle at a moved atom closes by more than 10 %
            nb_ = nbrs(b, c_)
            for x_ in range(len(nb_)):
                for y_ in range(x_ + 1, len(nb_)):
                    if D(pos(b, nb_[x_]), pos(b, nb_[y_])) < 0.9 * D(pos(a, nb_[x_]), pos(a, nb_[y_])): return False
        return True
    for _ in range(4):   # only the atoms within n bonds of a contact move (n = 2, 4, 8, all): the rest of the chain stays put
        hit = {i for _, a_, b_ in contacts(d) for i in (a_, b_) if i in allowed}
        if not hit: break
        for n_ in ns:
            mov = set(hit)
            for _ in range(n_): mov |= {j for i in mov for j in nbrs(d, i)}
            mov &= allowed
            t_ = settle(d, sorted(mov))
            if safe(d, t_, mov) and len(contacts(t_)) <= len(contacts(d)): break
        else: break   # no safe settle: keep what we have
        d = t_
    return d

def dbl(st):
    """Dihedral across every C=C (heavy neighbours, lowest ids), Ru=C excluded."""
    out = []
    for a_, b_, o in st["bonds"]:
        if o == 2 and st["atoms"][a_][0] == st["atoms"][b_][0] == "C":
            x = sorted(j for j in nbrs(st, a_) if j != b_ and not j.startswith("h")); y = sorted(j for j in nbrs(st, b_) if j != a_ and not j.startswith("h"))
            if x and y: out.append(dihedral(st, x[0], a_, b_, y[0]))
    return out

# ---- ligand sphere ------------------------------------------------------------
def h2imes():
    """H2IMes (dft/h2imes.xyz) as a state; aromatic ring bonds 1.5, all others single (carbene C to Ru is dative)."""
    rows = [l.split() for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "dft", "h2imes.xyz")).read().splitlines()[2:]]
    at = {r_[4]: [r_[0], *map(float, r_[1:4])] for r_ in rows}; ids = list(at); X = np.array([at[i][1:] for i in ids])
    prs = [(ids[x], ids[y]) for x in range(len(ids)) for y in range(x + 1, len(ids)) if np.linalg.norm(X[x] - X[y]) < (1.2 if "H" in (at[ids[x]][0], at[ids[y]][0]) else 1.6)]
    sp2 = {i for i in ids if at[i][0] == "C" and i != PA and sum(i in q for q in prs) == 3}
    assert len(ids) == 49 and len(prs) == 51 and len(sp2) == 12
    return {"atoms": at, "bonds": [[x, y, 1.5 if x in sp2 and y in sp2 else 1] for x, y in prs], "radicals": [], "charges": {}}
def py(n): return embed("[n:%d]1[cH:%d][cH:%d][cH:%d][cH:%d][cH:%d]1" % tuple(range(n, n + 6)))
LIGS = {PA: h2imes(), PB: py(33), PC: py(40)}
FAR_IDS = [i for i in LIGS[PA]["atoms"] if i not in (PA, "m11", "m12")]   # drawn faded: the ligand beyond its N-C-N
def lone_pair(st, p): return -sum(U(pos(st, c) - pos(st, p)) for c in nbrs(st, p))

c = np.cos; s_ = np.sin; r = np.radians
GEOM = {  # direction of each donor from Ru
    "up":   {PA: (s_(r(99.5)), 0, c(r(99.5))), PB: (-s_(r(99.5)), 0, c(r(99.5))),
             CL1: (0, s_(r(96)), c(r(96))), CL2: (0, -s_(r(96)), c(r(96)))},
    "tbp":  {PA: (1, 0, 0), CL1: (0, 1, 0), CL2: (0, -1, 0)},
}
def xray(c1, c38, side):   # direction at the X-ray angles (deg) to the alkylidene C (+z) and to the carbene C of H2IMes (93.61 deg from it, in xz)
    z = c(r(c1)); x = (c(r(c38)) - c(r(93.61)) * z) / s_(r(93.61)); return (x, side * np.sqrt(1 - x * x - z * z), z)
GEOM["oct"] = {PA: (s_(r(93.61)), 0, c(r(93.61))), CL1: xray(100.57, 93.83, 1), CL2: xray(84.75, 84.39, -1), PB: xray(87.07, 176.40, 1), PC: xray(161.18, 102.85, -1)}
GEOM["up"][PC] = (0, 0, -1)
GEOM["down"] = {k: (v[0], v[1], -v[2]) for k, v in GEOM["up"].items()}
TWIST = {}   # per ligand, chosen once (choose_twists)

def lig_frame(p, direction, twist):
    """x_complex = R @ (x_local - P0) + t for ligand p placed along direction with the given twist."""
    st = LIGS[p]; P0 = pos(st, p)
    d = U(direction); base = U(GEOM["up"][p])
    R = rot_between(lone_pair(st, p), -base)
    R = axis_rot(base, twist) @ R
    R = rot_between(base, d) @ R
    return R, d * RUD[p], P0

def place_lig(p, direction, twist):
    st = copy.deepcopy(LIGS[p]); R, t, P0 = lig_frame(p, direction, twist)
    apply(st, R, t - R @ P0)
    return st

def settle_lig(envs):
    """Each ligand settled (UFF, donor atom and its neighbours fixed so the lone pair and the Ru-donor axis
    are unchanged) inside the dressed complex, alternating the SP and TBP frames, then stored back in
    its own local frame: one ligand geometry is used in every state, so the spectators never jump."""
    for core, geom, phos in envs:
        for p in phos:
            d = dress(core, geom, phos)
            mov = [i for i in LIGS[p]["atoms"] if i != p and p not in nbrs(LIGS[p], i)]
            s = settle(d, mov)
            R, t, P0 = lig_frame(p, GEOM[geom][p], TWIST.get(p, 0.0) + SPIN[0])
            loc = copy.deepcopy(LIGS[p])
            for i in mov: setpos(loc, i, R.T @ (pos(s, i) - t) + P0)
            LIGS[p] = loc

# Clip 4 is built in the Rx frame (180 deg about x) of clips 3 and 5. place_lig(up, t + pi) is exactly
# Rx @ place_lig(down, t), so spinning the ligand by pi there keeps the mesityls continuous
# across the clip boundaries.
SPIN = [0.0]

def dress(core, geom, ligands=(PA,)):
    """core: organic + Ru (at origin) in the frame. Adds Cl, Cl and the listed ligands."""
    st = copy.deepcopy(core)
    for cl in (CL1, CL2):
        st["atoms"][cl] = ["Cl", *(U(GEOM[geom][cl]) * RUCL)]; st["bonds"].append([RU, cl, 1])
    for p in ligands:
        st = merge(st, place_lig(p, GEOM[geom][p], TWIST.get(p, 0.0) + SPIN[0])); st["bonds"].append([RU, p, 1])
    return st

# ---- organic cores (embedded with Ru, then Ru set to literature distance) -----
def carbene_core(smi, seed, up, sign, near=None, rot=None):
    # with near: least-motion embedding, Ru held at the origin and C(alpha) started on the apical axis
    ca_id = "m%s" % smi.split("=[CH:")[1].split("]")[0]
    tgt = {RU: (0., 0, 0), ca_id: (0, 0, RUC if up else -RUC)}
    st = embed_near(smi, seed, {**near, **tgt}, fixed=[RU], hold=list(near)) if near is not None else embed(smi, seed=seed)
    ca = next(n for n in nbrs(st, RU))
    subs = [n for n in nbrs(st, ca) if n != RU]
    # UFF has no working Ru term here (Ru drifts off); the sp2 carbon itself fixes where Ru goes: in its
    # substituent plane, at the X-ray Ru=C-C(ipso) angle of 136.0 deg for the benzylidene (Schwab et al. 1996,
    # SI Table 4), on the sp2 bisector otherwise
    setpos(st, RU, pos(st, ca) - RUC * U(sum(U(pos(st, x) - pos(st, ca)) for x in subs)))
    n = np.cross(pos(st, subs[0]) - pos(st, ca), pos(st, subs[1]) - pos(st, ca))
    if ca == "m50":
        vC = U(pos(st, "m51") - pos(st, ca)); vH = U(pos(st, "hm50-0") - pos(st, ca))
        cands = [axis_rot(n, sg * np.radians(136.0)) @ vC for sg in (1, -1)]
        setpos(st, RU, pos(st, ca) + RUC * min(cands, key=lambda v: v @ vH))
    if rot == "keep":   # swing states: keep the embedded orientation, only put Ru=C back on the axis
        R = rot_between(pos(st, ca) - pos(st, RU), (0, 0, 1 if up else -1)); apply(st, R, -R @ pos(st, RU)); return st
    S = frame(pos(st, ca) - pos(st, RU), n)
    T = frame((0, 0, 1 if up else -1), (sign, 0, 0))
    apply(st, T @ S.T, -(T @ S.T) @ pos(st, RU))
    if rot is not None: apply(st, axis_rot((0, 0, 1), np.radians(rot)), np.zeros(3)); return st
    return rock(st, (0, 0, 1), "up" if up else "down")

def rock(st, axis, geom, lim=32):
    """Turn the core about its Ru axis by up to lim deg to clear the Cl/H2IMes sphere (the X-ray
    benzylidene sits ~30 deg off the Cl-Ru-Cl plane; ideal SP/TBP frames are only a starting point)."""
    best_ = None
    for ang in np.radians(np.arange(-lim, lim + 1, 4)):
        t = copy.deepcopy(st); apply(t, axis_rot(axis, ang), np.zeros(3))
        sc = -sphere_pen(t, geom) + 0.01 * spectator_clash(t, geom)
        if best_ is None or sc > best_[0] + 0.005: best_ = (sc, t)
    return best_[1]

SPAN, CACB = 2.70, 1.56   # constraint targets; the minimised ring comes out ~2.66 / 1.58 A, Ru...Cbeta ~2.3 A
def metallacycle_core(smi, seed, ca, cb, ca2, near=None, rot=None, start=None):
    # Force-field surrogate: embed the ring as a silacyclobutane (SiH2 in Ru's place; Si-C 1.89 A is
    # close to Ru-C 1.98 A) so the organic framework relaxes as a four-membered ring, then drop the
    # SiH2 and put Ru at the literature distance. UFF alone has no working Ru term. The Calpha...Calpha
    # span and both Calpha-Cbeta are held by RDKit distance constraints, so the ring is the flat,
    # wide-angled one of the X-ray/DFT structures (Ru...Cbeta ~2.3 A), not a puckered cyclobutane (2.6 A).
    # The ring starts in place (Calpha from the carbene up, the olefin carbon down, Cbeta toward -x) and,
    # with near, the rest of the chain where the previous state had it.
    h = SPAN / 2; xa = np.sqrt(1.89 ** 2 - h * h); xb = np.sqrt(CACB ** 2 - h * h)
    tgt = {RU: (0., 0, 0), ca: (-xa, 0, h), ca2: (-xa, 0, -h), cb: (-xa - xb, 0, 0)}
    # chain atoms that sit where the new ring forms are left free (pinning them would make the embedding impossible)
    near = {i: x for i, x in (near or {}).items() if min(D(x, v) for v in tgt.values()) >= 3.0}
    start = {i: x for i, x in (start or {}).items() if i not in near}   # coordMap start only, not held
    near = {i: x for i, x in near.items() if all(D(x, v) >= 3.0 for v in start.values())}
    st = embed_near(smi.replace("[Ru:1]", "[SiH2:1]"), seed, {**start, **near, **tgt},
                    cons=[(ca, ca2, SPAN), (ca, cb, CACB), (ca2, cb, CACB)], hold=list(near or {}))
    for h in [i for i in st["atoms"] if i.startswith("hm1-")]: del st["atoms"][h]
    st["bonds"] = [b for b in st["bonds"] if not (b[0].startswith("hm1-") or b[1].startswith("hm1-"))]
    st["atoms"][RU][0] = "Ru"
    A, B, A2 = pos(st, ca), pos(st, cb), pos(st, ca2)
    M = (A + A2) / 2; h = D(A, A2) / 2; u = M - B; u = U(u - U(A2 - A) * (U(A2 - A) @ u))
    setpos(st, RU, M + u * np.sqrt(RUCA ** 2 - h ** 2))
    S = frame(M - pos(st, RU), np.cross(A - pos(st, RU), A2 - pos(st, RU)))
    T = frame((-1, 0, 0), (0, -1, 0))
    apply(st, T @ S.T, -(T @ S.T) @ pos(st, RU))
    if rot is not None: apply(st, axis_rot((1, 0, 0), np.radians(rot)), np.zeros(3)); return st
    return rock(st, (1, 0, 0), "tbp")

def fv_dev(st, *cs):
    """Worst angle (deg) between Ru and the free tetrahedral valence the force field left on each Ru-bound C."""
    out = 0
    for c0 in cs:
        free = -sum(U(pos(st, x) - pos(st, c0)) for x in nbrs(st, c0) if x != RU)
        out = max(out, np.degrees(np.arccos(np.clip(U(free) @ U(pos(st, RU) - pos(st, c0)), -1, 1))))
    return out

def chirality(st):
    """Sign of the signed volume at every CH stereocentre (four neighbours, at most one H; in id order)."""
    out = {}
    for i in st["atoms"]:
        nb_ = sorted(nbrs(st, i))
        if st["atoms"][i][0] == "C" and len(nb_) == 4 and RU not in nb_ and sum(j.startswith("h") for j in nb_) <= 1:
            out[i] = np.sign(np.linalg.det(np.array([pos(st, j) - pos(st, i) for j in nb_[:3]])))
    return out

def stereo_smiles(smi, ref):
    """smi with tetrahedral stereo written in for every CH stereocentre of ref (same handedness as
    chirality(ref)), all other centres left open: a free embedding then reproduces the chain's ring units
    as they are, instead of as their mirror image one time in two."""
    want = chirality(ref)
    m = Chem.AddHs(Chem.MolFromSmiles(smi)); p_ = AllChem.ETKDGv3(); p_.randomSeed = 1
    if AllChem.EmbedMolecule(m, p_) != 0: raise RuntimeError("embedding failed")
    Chem.AssignStereochemistryFrom3D(m)
    conf = m.GetConformer(); name = {a.GetIdx(): "m%d" % a.GetAtomMapNum() for a in m.GetAtoms() if a.GetAtomMapNum()}
    for a in m.GetAtoms():
        if a.GetIdx() in name: continue
        name[a.GetIdx()] = "h%s-0" % name[a.GetNeighbors()[0].GetIdx()]   # only CH centres are compared (one H)
    for a in m.GetAtoms():
        i = name[a.GetIdx()]
        if i not in want: a.SetChiralTag(Chem.ChiralType.CHI_UNSPECIFIED); continue
        nb_ = sorted((name[n.GetIdx()], n.GetIdx()) for n in a.GetNeighbors())
        P = np.array(conf.GetAtomPosition(a.GetIdx()))
        sgn = np.sign(np.linalg.det(np.array([np.array(conf.GetAtomPosition(k)) - P for _, k in nb_[:3]])))
        if sgn != want[i]:
            a.SetChiralTag(Chem.ChiralType.CHI_TETRAHEDRAL_CW if a.GetChiralTag() == Chem.ChiralType.CHI_TETRAHEDRAL_CCW else Chem.ChiralType.CHI_TETRAHEDRAL_CCW)
    out = Chem.MolToSmiles(Chem.RemoveHs(m))
    chk = embed(out, seed=3); assert all(chirality(chk)[i] == want[i] for i in want if i in chirality(chk)), "stereo_smiles self-check"
    return out

def rmsd(a, b):
    ids = [i for i in a["atoms"] if i.startswith("m") and i != RU and i in b["atoms"]]
    return np.sqrt(np.mean([D(pos(a, i), pos(b, i)) ** 2 for i in ids])) if ids else 0.0

def side(p, plane_pts):   # signed side of point p of the plane through 3+ points
    P = np.array(plane_pts); c0 = P.mean(0); n = np.linalg.svd(P - c0)[2][-1]
    return np.sign((p - c0) @ n), n, c0

def dihedral(st, a, b, c_, d):
    p0, p1, p2, p3 = (pos(st, i) for i in (a, b, c_, d))
    b0, b1, b2 = p0 - p1, p2 - p1, p3 - p2
    b1 = U(b1); v = b0 - (b0 @ b1) * b1; w = b2 - (b2 @ b1) * b1
    return np.degrees(np.arctan2(np.cross(b1, v) @ w, v @ w))

def ok_stereo(st, trans=(), cis_rings=(), exo=()):
    """trans: (a,b,c,d) dihedrals that must be > 150; cis_rings: (ring atoms, s1, r1, s2, r2)
    substituent s on ring atom r both on one face; exo: (x, c2, [c1,c2,c3,c4], c7)."""
    if any(abs(dihedral(st, *q)) < 150 for q in trans): return False
    for ring, s1, r1, s2, r2 in cis_rings:
        P = [pos(st, i) for i in ring]
        a, n, c0 = side(pos(st, s1), P); b = side(pos(st, s2), P)[0]
        if a != b: return False
    for x, c2, quad, c7 in exo:
        P = [pos(st, i) for i in quad]
        if side(pos(st, x), P)[0] != side(pos(st, c7), P)[0]: return False
    return True

def sphere_pen(core, geom, phos=(PA,)):
    """Summed overlap (A) of core atoms with the Cl/H2IMes sphere beyond the element-pair contact limits of
    contacts() (H...Cl 2.5, H...H 1.9, H...X 2.35, X...X 2.85 A; hidden mesityl H included)."""
    d = dress(core, geom, phos)
    return sum(e for e, a_, b_ in contacts(d) if (a_ in core["atoms"]) != (b_ in core["atoms"]))

def spectator_clash(core, geom):
    """Closest approach of core atoms to the Cl/H2IMes sphere (A)."""
    d = dress(core, geom); spec = [i for i in d["atoms"] if i not in core["atoms"]]
    S = np.array([pos(d, i) for i in spec])
    return min(np.min(np.linalg.norm(S - pos(d, i), axis=1)) for i in core["atoms"] if i != RU)

def best(builder, seeds, score):
    out, why = [], {"embed": 0, "rejected": 0}
    for sd in seeds:
        for args in builder(sd):
            try: st = args()
            except Exception: why["embed"] += 1; continue
            sc = score(st)
            if sc is not None: out.append((sc, sd, st))
            else: why["rejected"] += 1
    out.sort(key=lambda x: x[0])
    if not out: raise RuntimeError("no valid conformer %s" % why)
    print("  best score %.2f seed %d" % (out[0][0], out[0][1]))
    return out[0][2]

def match_h(st, ref):
    """Rename unmapped hydrogens to the ref hydrogen of the same parent nearest them."""
    par = {}
    for i in st["atoms"]:
        if i.startswith("h"): par.setdefault(i.rsplit("-", 1)[0], []).append(i)
    ren = {}
    for p, hs in par.items():
        rh = [i for i in ref["atoms"] if i.startswith(p + "-")]
        if len(rh) != len(hs): continue
        cost = np.array([[D(pos(st, a), pos(ref, b)) for b in rh] for a in hs])
        for x, y in zip(*linear_sum_assignment(cost)): ren[hs[x]] = rh[y]
    st["atoms"] = {ren.get(i, i): v for i, v in st["atoms"].items()}
    st["bonds"] = [[ren.get(a, a), ren.get(b, b), o] for a, b, o in st["bonds"]]
    return st

def chain_states(states):
    for k in range(1, len(states)): match_h(states[k], states[k - 1])
    return states

def ru_charge(st):   # P->Ru is a dative bond (clip_check leaves it out of P's valence): no formal charges
    st["charges"].pop(RU, None)
    for p in (PA, PB, PC): st["charges"].pop(p, None)
    return st

# ---- SMILES ----------------------------------------------------------------------
PH = "[c:51]9[cH:52][cH:53][cH:54][cH:55][cH:56]9"
def nb(b): return "[CH:%d]12[CH:%d]=[CH:%d][CH:%d]([CH2:%d][CH2:%d]1)[CH2:%d]2" % tuple(range(b + 1, b + 8))
def mc_nb(ca, sub, b):   # Ru-Ca(sub)-C2(b)-C3(b)-Ru, norbornane fused
    return "[Ru:1]1[CH:%d](%s)[CH:%d]2[CH:%d]3[CH2:%d][CH2:%d][CH:%d]([CH2:%d]3)[CH:%d]21" % (
        ca, sub, b + 2, b + 1, b + 6, b + 5, b + 4, b + 7, b + 3)
def unit(b, tail):   # ring-opened unit from C3(b): -CH(C4)...C1-CH(C2)=tail ; returned as substituent on C3's partner
    return "[CH:%d]5[CH2:%d][CH2:%d][CH:%d]([CH2:%d]5)/[CH:%d]=%s" % (b + 4, b + 5, b + 6, b + 1, b + 7, b + 2, tail)
STYRYL = "[CH:50]/" + PH
U1 = unit(60, STYRYL)            # chain after the first insertion, from C64
def cis(b): return (["m%d" % (b + k) for k in (1, 7, 4, 5, 6)], "m%d" % (b + 2), "m%d" % (b + 1), "m%d" % (b + 3), "m%d" % (b + 4))
def exo(ca, b): return (ca, "m%d" % (b + 2), ["m%d" % (b + k) for k in (1, 2, 3, 4)], "m%d" % (b + 7))

def nb_like(b, mc):
    """Free norbornene aligned onto the cage of metallacycle mc. The atom-labelled skeleton is chiral
    (C2 next to C1, C3 next to C4), so an embedding can come out as the mirror image, which no rigid
    fit can match; seeds are tried until the labelled cage fits (heavy-atom RMS < 0.35 A)."""
    ids = ["m%d" % (b + k) for k in range(1, 8)]
    for sd in range(1, 40):
        o = align_to(embed(nb(b), seed=sd), mc)
        if np.sqrt(np.mean([D(pos(o, i), pos(mc, i)) ** 2 for i in ids])) < 0.35: return o
    raise RuntimeError("no norbornene matching the cage")

def mc_ok(st, ca, sub, b, extra):
    ring = [pos(st, i) for i in (RU, ca, "m%d" % (b + 2), "m%d" % (b + 3))]
    if side(pos(st, sub), ring)[0] == side(pos(st, "m%d" % (b + 1)), ring)[0]: return False
    return ok_stereo(st, exo=[exo(ca, b)], **extra)

SEEDS = range(1, 41)

def choose_twists(core, extra=()):
    """Turn of each ligand about its bond to Ru. H2IMes: N-C-N within 15 deg of the plane of Ru=C and Ru-C(NHC), as in the
    X-ray and the computed structures (mesityls over the alkylidene and over the site trans to it), clear of the
    alkylidene up, the alkylidene down and the metallacycles; the pyridines: clear of everything in the precatalyst."""
    flip = copy.deepcopy(core); apply(flip, np.diag([1., -1., -1.]), np.zeros(3))
    def pen(d, p):
        return sum(e for e, x, y in contacts(d) if (x in LIGS[p]["atoms"]) != (y in LIGS[p]["atoms"]))
    for p, geom, phos in ((PA, "up", (PA,)), (PB, "oct", (PA, PB)), (PC, "oct", (PA, PB, PC))):
        res = []
        for deg in range(0, 360, 5):
            TWIST[p] = np.radians(deg)
            if p == PA:
                st = place_lig(PA, GEOM["tbp"][PA], TWIST[p]); v = U(pos(st, "m12") - pos(st, "m11"))
                off = np.degrees(np.arccos(min(1, abs(v[2]))))
                if off > 15: continue
                envs = [dress(core, "up"), dress(flip, "down")] + [dress(c_, g_) for c_, g_ in extra]
                res.append((max(pen(d, p) for d in envs) + 0.01 * off, deg))
            else: res.append((pen(dress(core, geom, phos), p), deg))
        TWIST[p] = np.radians(min(res)[1]); print("  ligand", p, "twist", min(res)[1], "overlap %.2f A" % min(res)[0])

THROUGH = {}   # clip -> states passed through without a hold (mech_romp_render.py runs those moves as one eased motion)

def build():
    clips = {}
    # -- precatalyst / 14e species: choose the ligand twists and carbene side --
    print("precatalyst")
    choose_twists(carbene_core("[Ru:1]=[CH:50]" + PH, 3, True, 1))

    # -- clip 2/3 metallacycle 1 (the product-first pattern) --
    print("metallacycle 1")
    MC1 = mc_nb(50, PH, 60)
    mc1 = best(lambda sd: [lambda: metallacycle_core(MC1, sd, "m50", "m62", "m63")], SEEDS,
               lambda st: (50 * sphere_pen(st, "tbp") + fv_dev(st, "m50", "m63") / 10) if mc_ok(st, "m50", "m51", 60, {}) and fv_dev(st, "m50", "m63") < 40 else None)
    # Every later state is chosen by MOTION: lerp_cost() measures what anim.py's straight-line,
    # eased interpolation does to it (bonds kept within 88-114 %, no heavy atoms passing within 1.35 A).
    def gate(A, B):
        nbad, worst, close = lerp_cost(A, B)
        return 25 * nbad + 10 * max(0, 0.92 - worst) + 5 * max(0, 1.6 - close)
    # starting carbene: conformer, side, phenyl labelling and rock chosen for an intact phenyl and
    # cage through the [2+2] into mc1
    BZ = "[Ru:1]=[CH:50]" + PH
    car0 = best(lambda sd: [lambda s=s, f=f, r=r: (relabel_ph if f else (lambda x: x))(carbene_core(BZ, sd, True, s, rot=r))
                            for s in (1, -1) for f in (0, 1) for r in range(-48, 49, 8)], range(1, 9),
                lambda st: gate(dress(st, "up"), dress(mc1, "tbp")) + 0.3 * rmsd(st, mc1) + 200 * sphere_pen(st, "up", ()) + 20 * sphere_pen(st, "oct", (PA, PB, PC))
                           + 0.05 * np.degrees(np.arctan2(abs(pos(st, "m51")[0]), abs(pos(st, "m51")[1]))))   # X-ray: alkylidene in the Cl-Ru-Cl plane
    # final ligand twists against the real benzylidene, the metallacycle and the ring-opened frame;
    # H included, so no benzylidene H sits inside a mesityl H
    choose_twists(car0, extra=[(mc1, "tbp")])
    # then H2IMes is settled against Cl and the core (SP and TBP frames), and the
    # benzylidene and metallacycle against the whole sphere
    flip0 = copy.deepcopy(car0); apply(flip0, np.diag([1., -1., -1.]), np.zeros(3))   # alkylidene down (clips 3-5)
    settle_lig([(car0, "up", (PA,)), (mc1, "tbp", (PA,)), (flip0, "down", (PA,)), (car0, "up", (PA,)), (flip0, "down", (PA,))])
    car0 = settle_core(car0, "up")[0]; mc1 = settle_core(mc1, "tbp")[0]
    nb1 = nb_like(60, mc1)
    # every metallacycle ring is built on the same targets, so an exo cage from clip 2 (unrocked)
    # seeds the next norbornene's cage (labels +10); ETKDG alone mostly gives the endo cage there
    tpl = next(t for sd in SEEDS for t in [metallacycle_core(MC1, sd, "m50", "m62", "m63", rot=0)] if mc_ok(t, "m50", "m51", 60, {}))
    CAGE2 = {"m7%d" % k: pos(tpl, "m6%d" % k) for k in (1, 4, 5, 6, 7)}
    def shifted(olefin, ids, extra=0.0, others=None, d=(-1, 0, 0)):
        """Back the aligned olefin off along d until its nearest C is PI from Ru (pi contact), plus extra."""
        o = copy.deepcopy(olefin); d = U(d)
        while min(D(pos(o, i), (0, 0, 0)) for i in ids) < PI: apply(o, np.eye(3), d * 0.02)
        apply(o, np.eye(3), d * extra); return o
    def approach(olefin, ids, core, geom="up", quiet=False, mc=None):
        """Pick the backing-off direction (within ~35 deg of -x, the site trans to P) that keeps the
        incoming olefin clear of the chain and ligands in the pi and far states."""
        env = dress(core, geom); E = np.array([pos(env, i) for i in env["atoms"] if i != RU])
        # stand the C=C upright (parallel to Ru=C, side-on to Ru), turning it about the ring normal (y)
        olefin = copy.deepcopy(olefin); a_, b_ = pos(olefin, ids[0]), pos(olefin, ids[1]); v = b_ - a_
        apply(olefin, axis_rot((0, 1, 0), -np.arctan(v[0] / v[2])), np.zeros(3))
        mid = (pos(olefin, ids[0]) + pos(olefin, ids[1])) / 2; apply(olefin, np.eye(3), (a_ + b_) / 2 - mid)
        if mc is not None:   # twist about the C=C (<= 30 deg) toward the pose that re-hybridises most gently into mc
            def tw(psi):
                o = copy.deepcopy(olefin); c_ = (pos(o, ids[0]) + pos(o, ids[1])) / 2
                R = axis_rot(pos(o, ids[1]) - pos(o, ids[0]), np.radians(psi)); apply(o, R, c_ - R @ c_); return o
            def tcost(psi):
                nbad, worst, close = lerp_cost(shifted(tw(psi), ids), mc); return 25 * nbad + 10 * (1 - worst) + 0.01 * abs(psi)
            psi = min(range(-30, 31, 5), key=tcost); olefin = tw(psi); print("  olefin twist %d deg" % psi)
        res = None
        for a in np.linspace(-0.7, 0.7, 8):
            for b in np.linspace(-0.7, 0.7, 8):
                d = (-1, a, b); pi_ = shifted(olefin, ids, d=d); far_ = shifted(olefin, ids, 5.0, d=d)
                m = min(np.min(np.linalg.norm(np.array([pos(x, i) for i in x["atoms"]])[:, None] - E[None], axis=2)) for x in (pi_, far_))
                m = min(m, min(D(pos(pi_, i), (0, 0, 0)) for i in pi_["atoms"] if i.startswith("h")) - 0.5)  # no H poking Ru
                if res is None or m > res[0]: res = (m, pi_, far_)
        if quiet: return res
        print("  approach clearance %.2f" % res[0]); return res[1], res[2]
    pi1, far1 = approach(nb1, ["m62", "m63"], car0, mc=mc1)
    pi1 = settle_core(car0, "up", extra=pi1, only=list(pi1["atoms"]))[1]

    # clip 1: the six-coordinate precatalyst at its X-ray distances and angles; the pyridine trans to the alkylidene leaves first
    # (longer Ru-N), then the one trans to H2IMes. Both leaving paths are set once the view is known (sideways, at constant depth).
    ar0 = copy.deepcopy(car0); apply(ar0, np.eye(3), np.array([0, 0, RUC_OCT - RUC]), [i for i in ar0["atoms"] if i != RU])
    precat = ru_charge(dress(ar0, "oct", (PA, PB, PC)))
    def off(p, d=9.0): x = copy.deepcopy(LIGS[p]); apply(x, np.eye(3), U(GEOM["up"][p]) * d - pos(x, p)); x["charges"] = {}; return x   # parked out of the way until then
    mono = merge(ru_charge(dress(car0, "up", (PA, PB))), off(PC)); e14_free = merge(merge(ru_charge(dress(car0, "up")), off(PB)), off(PC))
    clips["romp-initiation-dissociation"] = (chain_states([precat, mono, e14_free]), [1.2, 0.3, 1.3], [1.2, 1.4],
        "Both pyridines leave RuCl2(H2IMes)(py)2(=CHPh), giving the 14-electron RuCl2(H2IMes)(=CHPh)")

    # -- clip 2 cycloaddition --
    s_far = ru_charge(merge(dress(car0, "up"), far1)); s_pi = ru_charge(merge(dress(car0, "up"), pi1))
    s_mc1 = ru_charge(dress(mc1, "tbp"))
    print("  [2+2] 1 lerp", lerp_cost(s_pi, s_mc1, report=True))
    clips["romp-cycloaddition"] = (chain_states([s_far, s_pi, s_mc1]), [1.0, 0.35, 1.5], [1.6, 1.3],
        "Norbornene (exo face) adds [2+2] across Ru=CHPh trans to H2IMes: ruthenacyclobutane")

    # -- clips 3-5: built product-first --------------------------------------------------------------
    # Each metallacycle is built first (exo cage, clear of the ligands); the carbene that starts its clip
    # is embedded from it (least motion), and the ring-opening clip before ends exactly on that carbene
    # (turned 180 deg about x, Rx: alkylidene apical-down there, up here). Between the least-motion
    # opened carbene and that start, the chain swings about the Ru=C axis, out of the site trans to H2IMes
    # where the next olefin binds: each swing step is its own restrained force-field conformer, <= 40 deg
    # from the last, so straight-line interpolation never collapses it.
    Rx = np.diag([1, -1, -1]).astype(float)
    P1 = "[Ru:1]=[CH:63]" + U1
    cis1 = [cis(60)]; tr1 = [("m51", "m50", "m62", "m61")]
    U2 = unit(70, "[CH:63]/" + U1)   # two-unit chain, from C74
    cis_2u = cis1 + [cis(70)]; tr_2u = tr1 + [("m64", "m63", "m72", "m71")]
    P2 = "[Ru:1]=[CH:73]" + U2

    def opened(smi, mc, react, cis_, tr_):
        """Ring-opened carbene built in place from the metallacycle: atoms 3+ (or 2+) bonds from the
        reacting carbons held, Ru fixed, the new alkylidene carbon walked to the apex in 0.4 A steps.
        Returns (carbene, walk states) -- the walk is used as through-waypoints of the ring opening."""
        ref = dress(mc, "tbp"); res = []
        for k in (3, 2):
            tr_l = []
            st = carbene_from(smi, {i: pos(mc, i) for i in mc["atoms"] if i.startswith("m") and i != RU}, False, far_from(mc, react, k), trail=tr_l)
            if not ok_stereo(st, trans=tr_, cis_rings=cis_): continue
            path = [ref] + [dress(x, "down") for x in tr_l] + [dress(st, "down")]
            sc = sum(gate(x, y) for x, y in zip(path, path[1:])) + 20 * sphere_pen(st, "down")
            res.append((sc, k, st, tr_l))
        res.sort(key=lambda x: x[0]); print("  opened: hold %d+ bonds out, path score %.2f, %d waypoints" % (res[0][1], res[0][0], len(res[0][3])))
        return res[0][2], res[0][3]

    def swing(seq, ca):
        """Path length (deg) of the chain's turn about the Ru=C axis (z): azimuth of the centroid of the
        chain's heavy atoms, summed over the steps."""
        ch = [i for i in seq[0]["atoms"] if i.startswith("m") and i not in (RU, ca)]
        az = [np.degrees(np.arctan2(*np.mean([pos(x, i) for i in ch], 0)[[1, 0]])) for x in seq]
        return float(sum(abs(((b_ - a_ + 180) % 360) - 180) for a_, b_ in zip(az, az[1:])))

    def pf_morph(mcsmi, ring, csmi, cis_, tr_, opa, ok, start=None, seeds=range(1, 9), spin_prev=0.0):
        """Product first, then the path to it. The metallacycle is embedded freely (exo cage, clear of
        Cl/H2IMes); the carbene that starts its clip is built in place from it (so that [2+2] moves only
        the reacting centre); and the previous clip ends with a morph from its opened carbene to that
        carbene (turned by Rx), rings carried rigidly, every step a restrained force-field state.
        Candidates are ranked on clearance and the [2+2], then the best few on the whole morph."""
        ca, cb, ca2 = ring; pre = []
        for sd in seeds:
            for r in range(-24, 25, 8):   # ring rock about the Ru-ring axis, as for the first metallacycle
                try:
                    mc = metallacycle_core(mcsmi, sd, ca, cb, ca2, rot=r, start=start)
                    if not ok(mc): continue
                    sts = [carbene_from(csmi, {i: pos(mc, i) for i in mc["atoms"] if i.startswith("m") and i != RU and i in opa["atoms"]}, True, far_from(mc, [ca], k_), tol=t_)
                           for k_ in (3, 2) for t_ in (0.25, 0.1)]
                    sts = [x for x in sts if ok_stereo(x, trans=tr_, cis_rings=cis_)]
                    if not sts: continue
                    mcd_ = dress(mc, "tbp"); st = min(sts, key=lambda x: gate(dress(x, "up"), mcd_))
                except Exception: continue
                if not ok_stereo(st, trans=tr_, cis_rings=cis_): continue
                mc = settle_core(mc, "tbp")[0]; st = settle_core(st, "up")[0]   # clear of the Cl/H2IMes sphere
                if not ok_stereo(st, trans=tr_, cis_rings=cis_): continue
                down = copy.deepcopy(st); apply(down, Rx, np.zeros(3))
                # the chain's ring units were embedded without absolute configuration: keep only candidates whose
                # every CH stereocentre has the handedness it has in the previous clip (a morph cannot invert one)
                cA, cB = chirality(opa), chirality(down)
                if any(cA[i] != cB[i] for i in cA if i in cB): continue
                # label the symmetry-equivalent ortho/meta pairs so the phenyl turns the short way about C50-C51
                tw_ = lambda x: abs(((dihedral(x, "m62", "m50", "m51", "m52") - dihedral(opa, "m62", "m50", "m51", "m52") + 180) % 360) - 180)
                if tw_(relabel_ph(down)) < tw_(down): mc, st, down = relabel_ph(mc), relabel_ph(st), relabel_ph(down)
                new = np.array([pos(mc, i) for i in mc["atoms"] if i not in st["atoms"]]); std = dress(st, "up")
                old = np.array([pos(std, i) for i in std["atoms"] if i != RU])
                room = min(float(np.min(np.linalg.norm((new + np.array([-dx, 0, 0]))[:, None] - old[None], axis=2))) for dx in (0.6, 2.5, 5.0))
                c0 = (100 * sphere_pen(mc, "tbp") + 100 * sphere_pen(st, "up") + 20 * max(0, 1.9 - room)
                      + gate(std, dress(mc, "tbp")) + 3 * rmsd(down, opa) + max(0, swing([opa, down], ca) - 75))
                pre.append((c0, sd, r, mc, st, down))
        pre.sort(key=lambda x: x[0]); best_ = None
        for c0, sd, r, mc, st, down in pre[:16]:
            try: path = morph_states(csmi, opa, down, False)
            except Exception as e_: print("    morph failed:", type(e_).__name__, str(e_)[:60]); continue
            # intermediate steps: still E (|dihedral| > 120) and every sp3 stereocentre keeps its handedness (a
            # face test on an envelope cyclopentane is noisy mid-path); the end state passed the full cis check
            ch0 = chirality(opa)
            bad_ = [k_ for k_, x in enumerate(path) if chirality(x) != ch0 or any(abs(dihedral(x, *q)) < 120 for q in tr_)]
            if bad_:
                x = path[bad_[0]]
                print("    morph stereo fails at steps %s of %d: trans %s cis %s" % (bad_, len(path), [round(dihedral(x, *q)) for q in tr_],
                      [ok_stereo(x, cis_rings=[c_]) for c_ in cis_])); continue
            spin_ = SPIN[0]; SPIN[0] = spin_prev   # the morph belongs to the previous clip and its ligand's spin
            d_ = [dress(x, "down") for x in [opa] + path]
            c1 = sum(gate(x, y) for x, y in zip(d_, d_[1:])) + 10 * sum(sphere_pen(x, "down") for x in path)
            sw = swing([opa] + path, ca); c1 += max(0, sw - 75)   # the chain should turn about Ru=C by 90 deg or less
            SPIN[0] = spin_
            if best_ is None or c0 + c1 < best_[0]: best_ = (c0 + c1, sd, r, mc, st, path, c0, c1, sw)
        print("  product-first: seed %d rock %d, score %.2f (metallacycle/start %.2f, morph %.2f, %d steps, swing %.0f deg; %d candidates)" % (
            best_[1], best_[2], best_[0], best_[6], best_[7], len(best_[5]), best_[8], len(pre)))
        return best_[3], best_[4], best_[5]

    # least-motion opened carbene 1 (clip 3)
    print("ring-opened carbene 1")
    opa1, walk1 = opened(P1, mc1, ["m50", "m62", "m63"], cis1, tr1)
    opa1 = settle_core(opa1, "down")[0]; walk1 = [settle_core(w_, "down")[0] for w_ in walk1]
    # clip 4's metallacycle and starting carbene; clip 3 ends with the morph onto that carbene
    print("metallacycle 2")
    SPIN[0] = np.pi
    MC2 = mc_nb(63, U1, 70)
    MC2 = stereo_smiles(MC2, opa1)
    mc2, start2, mo1 = pf_morph(MC2, ("m63", "m72", "m73"), P1, cis1, tr1, opa1,
                                lambda st: mc_ok(st, "m63", "m64", 70, dict(trans=tr1, cis_rings=cis1)) and fv_dev(st, "m63", "m73") < 40, start=CAGE2, spin_prev=0.0)
    start1 = start2
    SPIN[0] = 0.0
    mo1 = [settle_core(x_, "down")[0] for x_ in mo1[:-1]] + [mo1[-1]]
    m3d, o3d = ru_charge(dress(mc1, "tbp")), ru_charge(dress(opa1, "down"))
    wp3 = [ru_charge(w_) for w_ in waypoints(m3d, o3d, [dress(x_, "down") for x_ in walk1])]
    st3 = [m3d] + wp3 + [o3d] + [ru_charge(dress(o_, "down")) for o_ in mo1]
    end3 = st3[-1]; Q1 = np.eye(3)
    for k_ in range(len(st3) - 1): print("  clip 3 move %d lerp" % k_, lerp_cost(st3[k_], st3[k_ + 1], report=True))
    nm, nw = len(mo1), len(wp3)
    clips["romp-ring-opening"] = (chain_states(st3), [1.2] + [0.0] * nw + [0.35] + [0.0] * (nm - 1) + [1.3],
        [1.6 / (nw + 1)] * (nw + 1) + [2.6 / nm] * nm,
        "Productive retro-[2+2]: Ru=CH on the former norbornene C3, new CH=CHPh; the chain swings clear of the open site")
    THROUGH["romp-ring-opening"] = list(range(1, nw + 1)) + [nw + 1 + k_ for k_ in range(1, nm)]

    # -- clip 4 propagation (built in the Rx frame of clips 3 and 5) --
    SPIN[0] = np.pi
    nb2 = nb_like(70, mc2)
    pi2, far2 = approach(nb2, ["m72", "m73"], start2, mc=mc2)
    pi2 = settle_core(start2, "up", extra=pi2, only=list(pi2["atoms"]))[1]
    print("ring-opened carbene 2")
    opa2, walk2 = opened(P2, mc2, ["m63", "m72", "m73"], cis_2u, tr_2u)
    opa2 = settle_core(opa2, "down")[0]; walk2 = [settle_core(w_, "down")[0] for w_ in walk2]

    # clip 5's metallacycle and starting carbene; clip 4 ends with the morph onto that carbene
    print("EVE metallacycle")
    SPIN[0] = 0.0
    EVE = "[CH2:81]=[CH:82][O:83][CH2:84][CH3:85]"
    MC3 = "[Ru:1]1[CH:73](%s)[CH2:81][CH:82]1[O:83][CH2:84][CH3:85]" % U2
    MC3 = stereo_smiles(MC3, opa2)
    mc3, start3, mo2 = pf_morph(MC3, ("m73", "m81", "m82"), P2, cis_2u, tr_2u, opa2,
                                lambda st: ok_stereo(st, trans=tr_2u, cis_rings=cis_2u) and fv_dev(st, "m73", "m82") < 40, spin_prev=np.pi, seeds=range(1, 25))
    SPIN[0] = np.pi
    mo2 = [settle_core(x_, "down")[0] for x_ in mo2[:-1]] + [mo2[-1]]
    m4d, o4d = ru_charge(dress(mc2, "tbp")), ru_charge(dress(opa2, "down"))
    wp4 = [ru_charge(w_) for w_ in waypoints(m4d, o4d, [dress(x_, "down") for x_ in walk2])]
    st4 = [ru_charge(merge(dress(start2, "up"), far2)), ru_charge(merge(dress(start2, "up"), pi2)), m4d] + wp4 + [o4d] + [ru_charge(dress(o_, "down")) for o_ in mo2]
    Q2 = np.eye(3)
    for k_ in range(len(st4) - 1): print("  clip 4 move %d lerp" % k_, lerp_cost(st4[k_], st4[k_ + 1], report=True))
    SPIN[0] = 0.0
    nm, nw = len(mo2), len(wp4)
    clips["romp-propagation"] = (chain_states(st4), [0.7, 0.2, 0.4] + [0.0] * nw + [0.2] + [0.0] * (nm - 1) + [0.8],
        [1.1, 0.9] + [1.1 / (nw + 1)] * (nw + 1) + [2.5 / nm] * nm,
        "Second norbornene: [2+2] then retro-[2+2]; chain grows by one cyclopentylene-vinylene unit and swings clear")
    THROUGH["romp-propagation"] = [3 + k_ for k_ in range(nw)] + [3 + nw + k_ for k_ in range(1, nm)]

    # -- clip 5 termination with ethyl vinyl ether --
    # the ether's OEt starts in the conformer it has in the metallacycle (held), so it does not spin mid-move
    eve = embed_from(EVE, {i: pos(mc3, i) for i in ("m81", "m82", "m83", "m84", "m85")}, hold=["m83", "m84", "m85"])
    pi3, far3 = approach(eve, ["m81", "m82"], start3, mc=mc3)
    pi3 = settle_core(start3, "up", extra=pi3, only=list(pi3["atoms"]))[1]
    print("Fischer carbene")
    mc3d = dress(mc3, "tbp")
    # Fischer carbene: strong O-to-C pi donation shortens the carbene C-O to ~1.32 A (held by a distance constraint)
    fis = carbene_from("[Ru:1]=[CH:82][O:83][CH2:84][CH3:85]", {i: pos(mc3, i) for i in ("m83", "m84", "m85")}, False, ["m84", "m85"],
                       cons=[("m82", "m83", 1.32)])
    fis = settle_core(fis, "down", only=[i for i in fis["atoms"] if i != "m83"])[0]
    print("vinyl-ended chain")
    POLY2 = "[CH2:81]=[CH:73]" + U2
    nearp = {i: pos(mc3, i) for i in far_from(mc3, ["m73", "m81", "m82"], 2) if i not in ("m83", "m84", "m85")}
    fisd = dress(fis, "down")
    def leave(st, dd):
        # drifting clear along the broken C81...C82 bond and away from Ru: the polymer visibly leaves
        st = align_to(copy.deepcopy(st), mc3)
        away = U(U(pos(mc3, "m81") - pos(mc3, "m82")) + U(np.mean([pos(st, i) for i in st["atoms"]], 0) - pos(mc3, RU)))
        apply(st, np.eye(3), away * dd); return st
    poly0 = embed_from(POLY2, {i: pos(mc3, i) for i in mc3["atoms"] if i.startswith("m") and i not in (RU, "m82", "m83", "m84", "m85")}, hold=list(nearp))
    # the retro-[2+2] ends on a short separation: both broken bonds (Ru...C73, C81...C82) just past 2.9 A,
    # drawn at order 0; the 6.5 A drift is a separate move with no bond between the two fragments
    for dd in np.arange(0.1, 6.5, 0.05):
        sep = leave(poly0, dd)
        if min(D(pos(sep, "m73"), pos(fisd, RU)), D(pos(sep, "m81"), pos(fisd, "m82"))) >= 2.9: break
    print("  termination: separation %.2f A (Ru...C73 %.2f, C81...C82 %.2f)" % (dd, D(pos(sep, "m73"), pos(fisd, RU)), D(pos(sep, "m81"), pos(fisd, "m82"))))
    sep5 = ru_charge(merge(fisd, sep)); end5 = ru_charge(merge(fisd, leave(poly0, 6.5)))
    st5 = [ru_charge(merge(dress(start3, "up"), far3)), ru_charge(merge(dress(start3, "up"), pi3)),
           ru_charge(dress(mc3, "tbp")), sep5, end5]
    for k_ in range(len(st5) - 1): print("  clip 5 move %d lerp" % k_, lerp_cost(st5[k_], st5[k_ + 1], report=True))
    clips["romp-termination"] = (chain_states(st5), [0.8, 0.25, 0.5, 0.25, 1.3], [1.2, 1.0, 1.1, 1.4],
        "Ethyl vinyl ether metathesis: Ru=CHOEt (Fischer carbene) and a vinyl-ended chain")

    # -- clip 6 the polymer: Ph-CH=CH-[cp-CH=CH]2-cp-CH=CH2, three units --
    print("oligomer")
    OLI = "[CH2:90]=[CH:83]" + unit(80, "[CH:73]/" + unit(70, "[CH:63]/" + U1))
    cis3 = [cis(60), cis(70), cis(80)]
    tr3 = tr1 + [("m64", "m63", "m72", "m71"), ("m74", "m73", "m82", "m81")]
    def oli_score(st):
        if not ok_stereo(st, trans=tr3, cis_rings=cis3): return None
        P = np.array([v[1:4] for v in st["atoms"].values()]); ev = np.linalg.svd(P - P.mean(0), compute_uv=False)
        return -ev[0] / ev[2]    # most extended, flattest conformer reads best
    oli = best(lambda sd: [lambda: embed(OLI, seed=sd)], range(1, 61), oli_score)
    P = np.array([v[1:4] for v in oli["atoms"].values()]); c0 = P.mean(0); V = np.linalg.svd(P - c0)[2]
    # long axis along the screen's horizontal, flattest face toward anim.py's camera
    view = -U((0.32, -1.0, 0.18)); right = U(np.cross(view, (0, 0, 1))); up = np.cross(right, view)
    S = np.array([V[0], V[1], V[2]]); Tw = np.array([right, up, -view])
    if np.linalg.det(S) < 0: S[2] = -S[2]
    T = Tw.T @ S
    apply(oli, T, -T @ c0)
    clips["romp-end-group"] = ([oli], [6.5], [], "Ring-opened poly(norbornene) trimer: styryl alpha end, vinyl omega end")

    # ---- every state settled inside the whole complex (mesityls free too, donor atoms and their neighbours fixed) ----
    # The cores were settled against a fixed sphere above; here both sides of each remaining contact may
    # move. States shared across a clip boundary are settled once and copied (through Rx where clip 4's frame
    # differs), so no clip opens on a jump.
    CLTILT = []
    def tilt_cl(st, lim=8):
        """Each Cl may lean up to lim deg off its ideal axis (Ru-Cl kept at 2.39 A) when that clears a
        contact: a distorted square pyramid / trigonal bipyramid, not the idealised one."""
        st = copy.deepcopy(st)
        for cl in (CL1, CL2):
            u = U(pos(st, cl)); e1 = U(np.cross(u, (0.3, 0.5, 0.8))); e2 = np.cross(u, e1); best_ = None
            for a_ in range(0, lim + 1, 2):  # noqa
                for ph in (range(0, 360, 30) if a_ else [0]):
                    v = np.cos(np.radians(a_)) * u + np.sin(np.radians(a_)) * (np.cos(np.radians(ph)) * e1 + np.sin(np.radians(ph)) * e2)
                    setpos(st, cl, v * RUCL)
                    sc = sum(e for e, x, y in contacts(st) if cl in (x, y)) + 0.002 * a_
                    if best_ is None or sc < best_[0] - 1e-9: best_ = (sc, v, a_)
            setpos(st, cl, best_[1] * RUCL); CLTILT.append(best_[2])
        return st
    def settle_state(st, through=False):
        # a state passed through (waypoint, morph step) is settled only where an atom is badly inside
        # another, and only locally, so the path stays smooth; its Cl are interpolated afterwards
        if through and not any(e > 0.25 for e, _, _ in contacts(st)): return st
        if not through: st = tilt_cl(st)
        rb = set(nbrs(st, RU)); fix = {RU, PA, PB, PC} | rb | {i for i in st["atoms"] if len(rb & set(nbrs(st, i))) >= 2}
        fix |= {j for p_ in (PA, PB, PC) if p_ in st["atoms"] for j in nbrs(st, p_)}
        fix |= {j for c_ in rb for j in nbrs(st, c_) if st["atoms"][j][0] == "O"}   # Fischer carbene O: C-O kept at 1.32 A
        if through: fix |= {j for c_ in rb for j in nbrs(st, c_)}   # mid-path, the Ru-bound carbons keep their substituents
        return settle_local(st, {i for i in st["atoms"] if i not in fix}, (2, 4) if through else (2, 4, 8, 99))
    def carry(src, dst, R):   # dst atoms that sit (pre-settle) on an atom of R.src take that atom's settled position
        pre_s = {i: R @ pos(src[0], i) for i in src[0]["atoms"]}; out = copy.deepcopy(dst)
        for i in dst["atoms"]:
            j = min((k for k in pre_s if src[0]["atoms"][k][0] == dst["atoms"][i][0]), key=lambda k: D(pre_s[k], pos(dst, i)), default=None)
            if j is not None and D(pre_s[j], pos(dst, i)) < 1e-3: setpos(out, i, R @ pos(src[1], j))
        return out
    order_ = ["romp-initiation-dissociation", "romp-cycloaddition", "romp-ring-opening", "romp-propagation", "romp-termination"]
    frameR = {"romp-propagation": Rx, "romp-termination": Rx}   # clip n+1 frame relative to clip n
    prev_last = None
    for name in order_:
        states = clips[name][0]; new = []
        for k_, st in enumerate(states):
            if k_ == 0 and prev_last is not None:
                new.append(carry(prev_last, st, frameR.get(name, np.eye(3)))); continue
            new.append(st if k_ in THROUGH.get(name, ()) else settle_state(st))
        # a through state keeps its geometry (its Cl interpolated by move time between the held states either
        # side); only a bad remaining overlap is settled locally
        th_ = set(THROUGH.get(name, ())); mv_ = clips[name][2]; tm = np.concatenate([[0], np.cumsum(mv_)])
        held_ = [k_ for k_ in range(len(new)) if k_ not in th_]
        for k_ in sorted(th_):
            h0 = max(h for h in held_ if h < k_); h1 = min(h for h in held_ if h > k_); w = (tm[k_] - tm[h0]) / (tm[h1] - tm[h0])
            x = copy.deepcopy(states[k_])   # (blending the held states' shifts into a turning chain would bend its bonds)
            for cl in (CL1, CL2): setpos(x, cl, U((1 - w) * pos(new[h0], cl) + w * pos(new[h1], cl)) * RUCL)
            new[k_] = settle_state(x, True)
        print("  settled %s: held-state contacts %s; Cl tilt up to %d deg" % (name, [len(contacts(x)) for x in new], max(CLTILT or [0]))); CLTILT.clear()
        prev_last = (states[-1], new[-1])
        clips[name] = (chain_states(new),) + tuple(clips[name][1:])

    # renderer keyframes where a hydrogen would still cut through its carbon on a straight line
    for name in ("romp-cycloaddition", "romp-ring-opening", "romp-propagation", "romp-termination"):
        states, holds, moves, note = clips[name]; th = set(THROUGH.get(name, []))
        S2, H2, M2, T2 = [states[0]], [holds[0]], [], []
        for k_ in range(len(states) - 1):
            nb_, worst_, _ = lerp_cost(states[k_], states[k_ + 1])
            m_ = 0 if worst_ >= 0.9 else 1 if worst_ >= 0.6 else 2
            kf = h_keyframes(states[k_], states[k_ + 1], m_)
            for x_ in kf: M2.append(moves[k_] / (m_ + 1)); S2.append(x_); H2.append(0.0); T2.append(len(S2) - 1)
            M2.append(moves[k_] / (m_ + 1)); S2.append(states[k_ + 1]); H2.append(holds[k_ + 1])
            if k_ + 1 in th: T2.append(len(S2) - 1)
            if m_: print("  %s move %d: %d keyframe(s), worst bond %.2f before" % (name, k_, m_, worst_))
        clips[name] = (chain_states(S2), H2, M2, note); THROUGH[name] = T2

    return clips

# ---- passes on the finished states (after the views; geometry otherwise as built) ----------------
def bord(st, x, y): return next((o for a_, b_, o in st["bonds"] if {a_, b_} == {x, y}), 0)
def held_pairs(states, through):
    held = [k for k in range(len(states)) if k not in through]; return list(zip(held, held[1:]))
def changing(A, B): return {tuple(sorted(x[:2])) for x in A["bonds"] + B["bonds"] if bord(A, *x[:2]) != bord(B, *x[:2])}

def fix_ruc(states, moves, through):
    """[2+2] keyframes: a straight-line midpoint draws the turning Ru=C short (1.66-1.75 A, below both the
    1.84 A carbene and the 1.98 A metallacycle). In each through state, a Ru-C whose order goes 2 -> 1
    between the held states either side is set to the length interpolated (by move time) between them,
    by moving the alkylidene carbon with everything it carries (its component once Ru and the changing
    bonds are cut) along Ru->C, so no retained bond changes length."""
    tm = np.concatenate([[0], np.cumsum(moves)]); out = []
    for h0, h1 in held_pairs(states, through):
        A, B = states[h0], states[h1]; chg = changing(A, B)
        for c_ in [y if x == RU else x for x, y in chg if RU in (x, y) and bord(A, x, y) == 2 and bord(B, x, y) == 1]:
            for k in range(h0 + 1, h1):
                st = states[k]; w = (tm[k] - tm[h0]) / (tm[h1] - tm[h0])
                L = (1 - w) * D(pos(A, RU), pos(A, c_)) + w * D(pos(B, RU), pos(B, c_)); now = D(pos(st, RU), pos(st, c_))
                if now >= L - 0.01: continue
                grp, todo = {c_}, [c_]
                while todo:
                    x = todo.pop()
                    for y in nbrs(st, x):
                        if y != RU and tuple(sorted((x, y))) not in chg and y not in grp: grp.add(y); todo.append(y)
                sh = U(pos(st, c_) - pos(st, RU)) * (L - now)
                for i in grp: setpos(st, i, pos(st, i) + sh)
                out.append((k, c_, round(now, 2), round(L, 2), len(grp)))
    return out

FORM_CAP = True
def dist_orders(states, holds, moves, through, far=3.2):
    """Bond orders that follow distance. In each run between two held states, a bond that breaks (order 0
    at the run's end) is drawn at order <= 1 - s, s = (d - d_start) / (far - d_start): 0.33 at 2.8 A for a
    Ru-C from 1.98 A, 0 by 3.2 A. A bond that forms (order 0 at the start) is drawn at <= 1 - s with s
    measured from its final length. The run has ONE progress f (every changing bond is (1-f) start + f
    end, so valence stays exact): the largest the breaking bonds need, the smallest the forming bonds
    allow, never decreasing. Straight-line keyframes (exactly what anim.py draws between the two states)
    are added inside a move where f crosses 1/3, 2/3 or its end value, and the moves in which bonds change
    get at least half of the run's time. Returns the new (states, holds, moves, through)."""
    S, H, M, T = list(states), list(holds), list(moves), set(through); log = []
    for h0, h1 in reversed(held_pairs(S, T)):
        A, B = S[h0], S[h1]; chg = changing(A, B)
        brk = [b for b in chg if bord(B, *b) == 0]; frm = [b for b in chg if bord(A, *b) == 0]
        if not chg or not (brk or frm): continue
        d0 = {b: D(pos(A, b[0]), pos(A, b[1])) for b in brk}; d1 = {b: D(pos(B, b[0]), pos(B, b[1])) for b in frm}
        def need(P):   # (lowest f the breaking bonds need, highest f the forming bonds allow) at positions P
            lo_ = max([min(1.0, max(0.0, (D(P[x], P[y]) - d0[(x, y)]) / (far - d0[(x, y)]))) for x, y in brk] or [0.0])
            hi_ = min([1 - min(1.0, max(0.0, (D(P[x], P[y]) - d1[(x, y)]) / (far - d1[(x, y)]))) for x, y in frm] or [1.0]) if FORM_CAP else 1.0
            return lo_, hi_
        tm = np.concatenate([[0], np.cumsum(M)]); ks = list(range(h0, h1 + 1))
        f = {k: (tm[k] - tm[h0]) / (tm[h1] - tm[h0]) for k in ks}
        for k in ks[1:-1]:
            lo_, hi_ = need({i: pos(S[k], i) for i in S[k]["atoms"]}); f[k] = min(max(f[k], lo_), hi_)
        for k in ks[1:]: f[k] = max(f[k], f[k - 1]) if brk else f[k]
        for k in reversed(ks[:-1]): f[k] = min(f[k], f[k + 1])
        def blend(st, fv):
            ob = {tuple(sorted(x[:2])): x[2] for x in A["bonds"]}; oa = {tuple(sorted(x[:2])): x[2] for x in B["bonds"]}
            keep = [b for b in st["bonds"] if tuple(sorted(b[:2])) not in chg]
            for x, y in sorted(chg):
                o = round((1 - fv) * ob.get((x, y), 0) + fv * oa.get((x, y), 0), 3)
                o = int(o) if o == int(o) else 1.49 if o == 1.5 else o   # a half-formed C=C at 1.5 would read as aromatic
                if o > 0: keep.append([x, y, o])
            st["bonds"] = keep
        def ok_f(st, fv):
            """A through state is drawn fully converted (or not at all) only if every bond that stays (C=C -> C-C,
            Ru=C -> Ru-C) is within clip_check's range for that whole order; otherwise 0.95 (0.05): the
            interpolated C=C is still 1.39-1.45 A there, so it is not claimed fully double (or fully single)."""
            if fv not in (0.0, 1.0): return fv
            E = B if fv == 1.0 else A
            for x, y in chg:
                o = bord(E, x, y); rng = LEN_OK.get(("-".join(sorted((st["atoms"][x][0], st["atoms"][y][0]))), o))
                if o and rng and not rng[0] <= D(pos(st, x), pos(st, y)) <= rng[1]: return 0.95 if fv == 1.0 else 0.05
            return fv
        for k in ks[1:-1]: blend(S[k], ok_f(S[k], f[k]))
        # keyframes inside each move, back to front so the indices ahead stay valid
        for k in reversed(ks[:-1]):
            P0, P1 = S[k], S[k + 1]; fa, fb = f[k], f[k + 1]; us = np.linspace(0, 1, 81)[1:-1]; g = []
            for u in us:
                lo_, hi_ = need({i: (1 - u) * pos(P0, i) + u * pos(P1, i) for i in P0["atoms"] if i in P1["atoms"]})
                lin = fa + (fb - fa) * u; g.append(min(max(lin, lo_), hi_) if brk else min(lin, hi_))
            g = np.maximum.accumulate(g); cuts = []
            for L in (1 / 3, 2 / 3):
                hit = [u for u, gv in zip(us, g) if gv >= L - 1e-9]
                if hit and fa + 1e-6 < L and 0.03 < hit[0] < 0.97:
                    gv = float(g[list(us).index(hit[0])]); cuts.append((hit[0], fb if gv > fb - 2e-3 else gv))
            if frm:   # the last moment the forming bonds are still unformed
                z = [u for u, gv in zip(us, g) if gv <= fa + 1e-3]
                if z and 0.03 < z[-1] < 0.97 and fb > fa + 1e-3: cuts.append((z[-1], fa))
            cuts = sorted({round(u, 4): fv for u, fv in cuts}.items())
            if not cuts: continue
            mv = M[k]; new, prev = [], 0.0
            for (u, fv), st in zip(cuts, h_keyframes(P0, P1, len(cuts), fs=[u for u, _ in cuts])):
                blend(st, ok_f(st, fv)); new.append((st, mv * (u - prev))); prev = u
                log.append((k, round(u, 2), round(fv, 2)))
            S[k + 1:k + 1] = [x for x, _ in new]; H[k + 1:k + 1] = [0.0] * len(new)
            M[k:k + 1] = [m_ for _, m_ in new] + [mv * (1 - prev)]
            T = {t + len(new) if t > k else t for t in T} | set(range(k + 1, k + 1 + len(new)))
            h1 += len(new)
        # the moves in which bonds change get at least half of the run's time
        seg = list(range(h0, h1)); dchg = [k for k in seg if any(bord(S[k], *b) != bord(S[k + 1], *b) for b in chg)]
        tot = sum(M[k] for k in seg); tc = sum(M[k] for k in dchg)
        if dchg and len(dchg) < len(seg) and tc < 0.5 * tot:
            for k in seg: M[k] *= (0.5 * tot / tc) if k in dchg else (0.5 * tot / (tot - tc))
    return S, H, M, sorted(T), log

def finish(clips):
    """Colours, views and output: everything after the geometry (cacheable with ROMP_CACHE)."""
    Rx = np.diag([1, -1, -1]).astype(float); Q1 = Q2 = np.eye(3)
    # the propagation chain's last two swing moves 0.1 s longer each (it peaked at ~12 px/frame at the phenyl)
    mv_ = clips["romp-propagation"][2]; mv_[-2] += 0.1; mv_[-1] += 0.1
    # Clip 3 ends on the ring-opened carbene itself. In the swung conformer no direction shows Ru=CH and CH=CH as
    # two separate sticks (|offset . view| < 0.55) and off the line of sight (< 45 deg) with the new cyclopentylene
    # within 50 deg of face-on, and the closest views (52 deg) are >= 92 deg from the best view of the metallacycle
    # the clip opens on. Before the swing such views exist and include views that read the metallacycle. Clip 4
    # opens on the swung conformer (the same species, its chain turned out of the site trans to P).
    st_, ho_, mo_, no_ = clips["romp-ring-opening"]; th3 = set(THROUGH["romp-ring-opening"])
    cut = [k for k in range(len(st_)) if k not in th3][1]
    # (its reaction run is slowed from 1.6 to 2.4 s: the camera turns up to 40 deg during it)
    clips["romp-ring-opening"] = (st_[:cut + 1], ho_[:cut] + [1.4], [m_ * 1.5 for m_ in mo_[:cut]], "Productive retro-[2+2]: Ru=CH on the former norbornene C3, new CH=CHPh")
    THROUGH["romp-ring-opening"] = [k for k in sorted(th3) if k < cut]
    # one colour per molecule of origin across all six clips, so the benzylidene end, each norbornene
    # and the ethyl vinyl ether carbons can be followed into the polymer. Ether O keeps its element colour.
    HUE = {"Ph": "#4fb6ff", 6: "#ffc23d", 7: "#a08cff", 8: "#b6f05a", "eve": "#ff6fc0"}
    def hue(i, name):
        h = i[1:].split("-")[0] if i.startswith("h") else i
        n = int(h[1:]) if h.startswith("m") and h[1:].isdigit() else 0
        if 50 <= n <= 56: return HUE["Ph"]
        if 61 <= n <= 67: return HUE[6]
        if 71 <= n <= 77: return HUE[7]
        if name == "romp-end-group":
            if 81 <= n <= 87: return HUE[8]
            if n == 90: return HUE["eve"]
        elif 81 <= n <= 85 and h != "m83": return HUE["eve"]
        return None

    # ---- one shared view for clips 1-5 ------------------------------------------------------------
    # anim.py's camera looks along -CAM. Clips 1, 2, 3 and 5 are turned by one rotation V, clip 4
    # (built in the Rx frame) by V @ Rx, so each clip opens exactly as the previous one closed. V is
    # chosen over a sphere of directions and rolls to (a) keep Ru, both Cl, the P atoms and every
    # reacting atom unhidden by atoms nearer the lens, using the radii mech_romp_render.py draws
    # (mesityl H are not drawn), (b) show each ruthenacyclobutane face-on, (c) fill the 16:9 frame.
    CAM = U((0.32, -1.0, 0.18)); RIGHT = U(np.cross(-CAM, (0, 0, 1))); UPV = np.cross(RIGHT, -CAM)
    BSR = {"H": 0.20, "C": 0.30, "O": 0.30, "P": 0.36, "Cl": 0.40, "Ru": 0.52}
    RINGS = {"romp-cycloaddition": [RU, "m50", "m62", "m63"], "romp-ring-opening": [RU, "m50", "m62", "m63"],
             "romp-propagation": [RU, "m63", "m72", "m73"], "romp-termination": [RU, "m73", "m81", "m82"]}
    PRE = {n: np.eye(3) for n in clips}
    PRE["romp-propagation"] = Q1 @ Rx; PRE["romp-termination"] = Q1 @ Rx @ Q2 @ Rx
    def border(st, x, y): return next((o for a_, b_, o in st["bonds"] if {a_, b_} == {x, y}), 0)
    CPV = {"romp-ring-opening": [["m61", "m64", "m65", "m66", "m67"]],
           "romp-propagation": [["m71", "m74", "m75", "m76", "m77"], ["m61", "m64", "m65", "m66", "m67"]]}
    PH_VIEW = ("romp-initiation-dissociation", "romp-cycloaddition", "romp-ring-opening", "romp-propagation", "romp-termination")
    def samples(name, states):
        seq = []
        for k_, st in enumerate(states):
            seq.append(st)
            if k_ + 1 < len(states):
                nx = states[k_ + 1]
                for f_ in (ease(0.25), 0.5, ease(0.75)):
                    seq.append({"atoms": {i: [v[0], *(np.array(v[1:4]) * (1 - f_) + pos(nx, i) * f_)] for i, v in st["atoms"].items() if i in nx["atoms"]},
                                "bonds": [], "f": f_})
        react = {RU, *DONORS, "m50"}; kb = set(); forming = set()
        for s0, s1 in zip(states, states[1:]):
            for x, y, _ in s0["bonds"] + s1["bonds"]:
                if border(s0, x, y) != border(s1, x, y) and RU not in (x, y) or {x, y} in ({RU, PB}, {RU, PC}): react.update((x, y))
                if border(s0, x, y) != border(s1, x, y) and {x, y} not in ({RU, PB}, {RU, PC}): forming.update(i for i in (x, y) if i != RU)
                if border(s0, x, y) != border(s1, x, y) or RU in (x, y) and 2 in (border(s0, x, y), border(s1, x, y)):
                    kb.add(tuple(sorted((x, y))))
        if len(states) == 1: kb = {tuple(sorted((x, y))) for x, y, o in states[0]["bonds"] if RU in (x, y) and o == 2}
        kb |= {tuple(sorted((RU, x))) for x in DONORS if x in states[0]["atoms"]}   # metal frame side-on too
        # HARD occlusion keys (held states): every atom of a bond whose order changes in the clip, and the
        # midpoint of each such bond that exists in the state; each must clear every nearer non-bonded atom
        chg = {tuple(sorted((x, y))) for s0, s1 in zip(states, states[1:]) for x, y, _ in s0["bonds"] + s1["bonds"]
               if border(s0, x, y) != border(s1, x, y)}
        if name == "romp-initiation-dissociation": chg = {tuple(sorted((RU, PB))), tuple(sorted((RU, PC)))}
        show_x = {"romp-termination": [("m82", "m83")]}.get(name, [])   # Fischer carbene C-O: O must not hide behind C82
        hat = sorted({i for b_ in chg for i in b_} | {i for b_ in show_x for i in b_})
        out = []
        for st in seq:
            hard = None
            if "f" not in st:
                ids_ = [i for i in st["atoms"] if not (i in FAR_IDS and st["atoms"][i][0] == "H")]; ix_ = {i: n for n, i in enumerate(ids_)}
                bset = {tuple(sorted((x, y))) for x, y, _ in st["bonds"]}
                pts, rr, ex = [], [], []
                for i in hat:
                    if i in ix_:
                        pts.append(pos(st, i)); rr.append(BSR.get(st["atoms"][i][0], 0.3))
                        ex.append([ix_[i]] + [ix_[j] for j in nbrs(st, i) if j in ix_])
                for x, y in sorted(chg):
                    if (x, y) in bset and x in ix_ and y in ix_:
                        pts.append((pos(st, x) + pos(st, y)) / 2); rr.append(0.12); ex.append([ix_[x], ix_[y]])
                mask = np.zeros((len(pts), len(ids_)), bool)
                for r0, e_ in enumerate(ex): mask[r0, e_] = True
                shw = [(ix_[x], ix_[y]) for x, y in sorted(chg) + show_x if tuple(sorted((x, y))) in bset and x in ix_ and y in ix_]
                # each changing double bond: the in-plane offset of its two sticks (toward the neighbour anim.py
                # uses) must not point at the lens, or the two sticks overlap into one
                dbs = []
                for x, y in sorted(chg):
                    if border(st, x, y) == 2 and x in ix_ and y in ix_ and not (name == "romp-propagation" and {x, y} == {"m72", "m73"}):
                        ref = next((j for j in nbrs(st, x) if j != y and j in ix_), None) or next((j for j in nbrs(st, y) if j != x and j in ix_), None)
                        if ref: dbs.append((ix_[x], ix_[y], ix_[ref]))
                hard = (np.array(pts), np.array(rr), mask, shw, dbs)
            ids = [i for i in st["atoms"] if not (i in FAR_IDS and st["atoms"][i][0] == "H")]
            # (atom, atom, weight): the metal frame bonds count less than Ru=C and forming/breaking bonds
            bonds_ = [(ids.index(x), ids.index(y), 1.5 if {x, y} & set(DONORS) else 6.0) for x, y in kb if x in ids and y in ids]
            # key points: Ru, Cl, P, reacting atoms and the midpoints of forming/breaking/Ru=C bonds
            X = np.array([pos(st, i) for i in ids]); nat = len(ids)
            X = np.vstack([X] + [(X[[x]] + X[[y]]) / 2 for x, y, _ in bonds_])
            r_ = np.array([0.15 if i in FAR_IDS else BSR.get(st["atoms"][i][0], 0.3) for i in ids] + [0.12] * len(bonds_))
            K = [n for n, i in enumerate(ids) if i in react] + list(range(nat, len(X)))
            # forming/breaking-bond carbons weigh most: a Cl or P in front of one hides the key event
            w = np.array([3.0 if n < nat and ids[n] == RU else 6.0 if n < nat and ids[n] in forming else 2.0 for n in K])
            ph = [ids.index(i) for i in ("m51", "m52", "m53", "m54", "m55", "m56")] if name in PH_VIEW and all(i in ids for i in ("m51", "m54")) else None
            ring = RINGS.get(name)
            ring = [ids.index(i) for i in ring] if ring and all(any({RU, i} == {a_, b_} for a_, b_, _ in st["bonds"]) for i in ring[1::2]) else None
            # the poster state of clips 3 and 4: the ring-opened cyclopentylene(s) must read as rings, so no
            # Ru, Cl or donor sphere and no Ru-ligand stick may lie in front of their carbons
            cp = None
            if st is states[-1] and name in CPV and all(i in ids for r0 in CPV[name] for i in r0):
                cp = ([[ids.index(i) for i in r0] for r0 in CPV[name]], [ids.index(i) for i in (RU, *DONORS) if i in ids],
                      [(ids.index(RU), ids.index(x)) for x in DONORS if x in ids and x in nbrs(st, RU)])
            out.append((X, r_, nat, np.array(K), w, ring, bonds_, ph, hard, cp))
        return out
    SAMPLES = {n: samples(n, [v[0][0]] if n == "romp-initiation-dissociation" else v[0])
               for n, v in clips.items() if n != "romp-end-group"}
    STAGE = 15.0   # deg of rigid turn allowed per move (a rigid turn shortens bonds by 1 - cos(STAGE/2) < 1 % mid-move)
    def turn(A, B): return np.degrees(np.arccos(np.clip((np.trace(A @ B.T) - 1) / 2, -1, 1)))
    def maxturn(n):   # each move turns by at most STAGE deg; 40 deg per clip at most
        mv = clips[n][2]
        return 0.0 if n == "romp-initiation-dissociation" or not mv else min(40.0, STAGE * sum(mv) / max(mv))
    def view_seq(Va, Vb, n):
        """View for each state: Va on the first state, Vb on the last, turning rigidly in step with the
        clip's move time (holds are still), so a turn never exceeds STAGE deg in one move."""
        ns = len(SAMPLES[n]) // 4 + 1
        if ns == 1 or turn(Va, Vb) < 1e-6: return [Vb] * ns
        tm = np.concatenate([[0], np.cumsum(clips[n][2])])[:ns]; tm = tm / tm[-1]
        sl = Slerp([0, 1], Rotation.from_matrix([Va, Vb]))
        return [sl(f).as_matrix() for f in tm]
    TANH, TANV = 18 / 40, 18 / 40 * 720 / 1280   # mech_romp_render.fit_camera: 40 mm lens, 36 mm sensor, 16:9
    def orbit_cams(n, orbit=8.0):
        """Camera axes (view, right, up) at the last frame of each held state, as anim.py orbits (render_all: --orbit 8)."""
        holds, moves = clips[n][1], clips[n][2]; th = set(THROUGH.get(n, ())); f = 0; endf = {}
        for j in range(len(holds)):
            if j not in th: f += max(1, round(holds[j] * 30)); endf[j] = f - 1
            if j < len(moves): f += max(1, round(moves[j] * 30))
        out = {}
        for k, e in endf.items():
            c_ = axis_rot((0, 0, 1), np.radians(orbit * (e / max(1, f - 1) - 0.5))) @ CAM; r_ = U(np.cross(-c_, (0, 0, 1))); out[k] = (c_, r_, np.cross(r_, -c_))
        return out
    # clips 3 and 4 only (2 and 5 keep the views they were accepted with)
    ORBITCAM = {n: orbit_cams(n) for n in ("romp-ring-opening", "romp-propagation")}
    VDBG = []; CPW = 3.0   # the poster's cyclopentylene weighs 3x: it is the product the ring-opening and propagation clips are about
    def view_cost(Va, Vb, n, parts=False):
        occ = ring_ = hard = 0.0; nhard = 0; ext = []
        seq = view_seq(Va, Vb, n); th = set(THROUGH.get(n, ()))
        cams = ORBITCAM.get(n, {})
        # changing C=C / Ru=C sticks: clips 3 and 4 (whose posters must also show the cyclopentylene) held to
        # |offset . view| < 0.55, steeply penalised; clips 2 and 5 keep the rule they were accepted with
        dth, dsc = (0.55, 0.15) if n in ("romp-ring-opening", "romp-propagation") else (0.7, 0.3)
        Ys = []
        for j, smp in enumerate(SAMPLES[n]):
            k_, m_ = divmod(j, 4)   # per state: the state itself, then three samples of the move after it
            M = (seq[k_] if m_ == 0 else Slerp([0, 1], Rotation.from_matrix([seq[k_], seq[k_ + 1]]))([ease(0.25), 0.5, ease(0.75)][m_ - 1]).as_matrix()) @ PRE[n]
            Ys.append((smp[0] @ M.T, M))
        # perspective as the renderer's camera sees it: centred on the scene's box (pulled 15 % toward the
        # reacting atoms), distance fitted so every atom is in frame
        allY = np.vstack([Y[:smp[2]] for (Y, _), smp in zip(Ys, SAMPLES[n])])
        cen = (allY.min(0) + allY.max(0)) / 2
        rc = np.vstack([Y[smp[3][smp[3] < smp[2]]] for (Y, _), smp in zip(Ys, SAMPLES[n])]).mean(0); cen = 0.85 * cen + 0.15 * rc
        v_ = allY - cen; z_ = v_ @ CAM
        dist = max(np.max((np.abs(v_ @ RIGHT) + 0.45) * 1.03 / TANH + z_ + 0.45), np.max((np.abs(v_ @ UPV) + 0.45) * 1.03 / TANV + z_ + 0.45))
        for j, ((Y, M), (X, r_, nat, K, w, ring, bonds_, ph, hd, cp)) in enumerate(zip(Ys, SAMPLES[n])):
            k_, m_ = divmod(j, 4)
            dep = Y @ CAM; sx = Y @ RIGHT; sy = Y @ UPV
            lat = np.hypot(sx[None, :nat] - sx[K][:, None], sy[None, :nat] - sy[K][:, None])
            thr = r_[None, :nat] + r_[K][:, None] + 0.2   # want a visible gap, not just a visible edge
            ov = np.clip((thr - lat) / thr, 0, 1) * (dep[None, :nat] > dep[K][:, None] + 0.1)
            occ += float(w @ ov.sum(1))
            for x, y, wb in bonds_:   # a bond seen end-on cannot show its sticks
                occ += wb * float(U(Y[y] - Y[x]) @ CAM) ** 2
            if ring is not None:
                nrm = np.linalg.svd(Y[ring] - Y[ring].mean(0))[2][-1]
                ring_ += 12.0 * (1 - abs(nrm @ CAM))
            if ph is not None:   # the benzylidene phenyl must not be seen edge-on (it then reads as a column of atoms)
                nrm = np.linalg.svd(Y[ph] - Y[ph].mean(0))[2][-1]
                ring_ += 10.0 * max(0, 0.55 - abs(nrm @ CAM))
            ext.append(np.c_[sx[:nat], sy[:nat]])
            if hd is not None and m_ == 0 and k_ not in th:
                # HARD (held states, what the poster shows): each reacting atom and changing-bond midpoint, in
                # perspective, clears every nearer non-bonded atom by 1.2 x (its drawn radius + the atom's)
                P_, rr, mask, shw, dbs = hd
                cK, rK, uK = cams[k_] if k_ in cams else (CAM, RIGHT, UPV)
                pv = P_ @ M.T - cen; av = Y[:nat] - cen
                fp = dist / (dist - pv @ cK); fa = dist / (dist - av @ cK)
                px, py = (pv @ rK) * fp, (pv @ uK) * fp; ax_, ay_ = (av @ rK) * fa, (av @ uK) * fa
                lt = np.hypot(ax_[None] - px[:, None], ay_[None] - py[:, None])
                tr_ = 1.2 * (rr[:, None] * fp[:, None] + r_[None, :nat] * fa[None])
                ov_ = np.clip((tr_ - lt) / tr_, 0, 1) * ~mask; front = (av @ cK)[None] > (pv @ cK)[:, None] + 0.05
                vi = ov_ * front
                hard += float(vi.sum()) + 0.15 * float((ov_ * ~front).sum()); nhard += int((vi > 0).sum())   # (an atom just behind clutters it too)
                if parts and vi.sum() > 0: VDBG.append((k_, "key occluded", round(float(vi.sum()), 2)))
                for x, y, z in dbs:
                    dv = U(Y[y] - Y[x]); pp = U((Y[z] - Y[x]) - dv * ((Y[z] - Y[x]) @ dv)); cz = abs(float(pp @ cK))
                    if cz > dth: hard += (cz - dth) / dsc; nhard += 1; VDBG.append((k_, "C=C sticks overlap", round(cz, 2))) if parts else None
                if ph is not None:   # held: the benzylidene phenyl well open to the lens
                    nrm = np.linalg.svd(Y[ph] - Y[ph].mean(0))[2][-1]; cz = abs(float(nrm @ cK))
                    if cz < 0.5: hard += (0.5 - cz) / 0.5; nhard += 1; VDBG.append((k_, "phenyl edge-on", round(cz, 2))) if parts else None
                for x, y in shw:   # and no changing bond (or the Fischer C-O) within 45 deg of the line of sight
                    cz = abs(float(U(Y[y] - Y[x]) @ cK))
                    if cz > 0.7: hard += (cz - 0.7) / 0.3; nhard += 1; VDBG.append((k_, "bond end-on", round(cz, 2))) if parts else None
                if cp is not None:   # poster: cyclopentylene carbons clear of the metal sphere, ring within 50 deg of face-on
                    rings_, occ_, sticks_ = cp; av = Y[:nat] - cen
                    pts_ = [(av[o], r_[o]) for o in occ_] + [(av[a_] + t_ * (av[b_] - av[a_]), 0.10) for a_, b_ in sticks_ for t_ in np.linspace(0.2, 0.85, 8)]
                    def scr(v): f_ = dist / (dist - v @ cK); return np.array((v @ rK, v @ uK)) * f_, f_
                    for ri_, r0 in enumerate(rings_):
                        for a_ in r0:
                            pa_, fa_ = scr(av[a_])
                            for q_, rq in pts_:
                                if q_ @ cK <= av[a_] @ cK + 0.05: continue
                                pq, fq = scr(q_); thr = 1.1 * (0.30 * fa_ + rq * fq); lt = float(np.linalg.norm(pq - pa_))
                                if lt < thr: hard += CPW * (thr - lt) / thr; nhard += 1; VDBG.append((k_, "cp behind metal", round((thr - lt) / thr, 2))) if parts else None
                        # the newest unit's ring within ~50 deg of face-on (the older one need only be unhidden)
                        nrm = np.linalg.svd(Y[r0] - Y[r0].mean(0))[2][-1]; cz = abs(float(nrm @ cK))
                        if ri_ == 0 and cz < 0.64: hard += CPW * (0.64 - cz) / 0.64; nhard += 1; VDBG.append((k_, "cp ring tilted", round(cz, 2))) if parts else None
        E = np.vstack(ext); hw, hh = (E.max(0) - E.min(0)) / 2 + 0.5
        size = max(hw / (16 / 9), hh)
        if parts: return occ, ring_, size, nhard, hard
        return occ + ring_ + (1 if n == "romp-initiation-dissociation" else 4) * size + 400 * hard + 0.1 * turn(Va, Vb)
    gold = np.pi * (3 - np.sqrt(5)); dirs = []
    for k_ in range(240):
        zz = 1 - 2 * (k_ + 0.5) / 240; rr_ = np.sqrt(1 - zz * zz)
        dirs.append(np.array([rr_ * np.cos(gold * k_), rr_ * np.sin(gold * k_), zz]))
    # One view per clip, chosen on its own (each clip is a separate video): the best fixed view over a
    # sphere of directions and rolls, then (where the clip has moves) a rigid turn of up to 40 deg from
    # its first to its last state if that clears the held states better.
    def poster_views(n, cK, top=8, rolls=6):
        """Candidate final views for clips 3 and 4, from a fine scan of the poster state alone (orthographic):
        ranked on the changing C=C / Ru=C sticks separating (< 0.55), those bonds off the line of sight (< 0.7),
        the newest cyclopentylene within 50 deg of face-on and clear of Ru, Cl, donor atoms and the Ru-ligand sticks,
        and the phenyl open (>= 0.45)."""
        st = clips[n][0][-1]; X = {i: PRE[n] @ pos(st, i) for i in st["atoms"]}
        ring = CPV[n][0]; dbl_ = [(x, y) for x, y, o in st["bonds"] if o == 2 and RU in (x, y) or {x, y} in ({"m50", "m62"}, {"m63", "m72"})]
        Vs = []
        for k in range(3000):
            z = 1 - 2 * (k + 0.5) / 3000; r0 = np.sqrt(1 - z * z); Vs.append((r0 * np.cos(gold * k), r0 * np.sin(gold * k), z))
        Vs = np.array(Vs); Dm = np.zeros(len(Vs)); Lm = np.zeros(len(Vs))
        for x, y in dbl_:
            dv = U(X[y] - X[x]); ref = next(j for j in nbrs(st, x) if j != y); w_ = X[ref] - X[x]; pp = U(w_ - dv * (w_ @ dv))
            Dm = np.maximum(Dm, np.abs(Vs @ pp)); Lm = np.maximum(Lm, np.abs(Vs @ dv))
        nrm_ = lambda ids: np.linalg.svd(np.array([X[i] for i in ids]) - np.mean([X[i] for i in ids], 0))[2][-1]
        Cang = np.degrees(np.arccos(np.abs(Vs @ nrm_(ring)))); Fp = np.abs(Vs @ nrm_(["m5%d" % k for k in range(1, 7)]))
        occ_ = [X[i] for i in (RU, *DONORS) if i in X] + [X[RU] + t_ * (X[j] - X[RU]) for j in DONORS if j in nbrs(st, RU) for t_ in np.linspace(0.2, 0.85, 8)]
        Oc = np.zeros(len(Vs))
        for r_ in CPV[n]:
            for a_ in r_:
                for q_ in occ_:
                    d_ = q_ - X[a_]; dep = Vs @ d_; Oc += (dep > 0.05) & (np.sqrt(np.maximum(0, d_ @ d_ - dep ** 2)) < 0.9)
        sc = 3 * np.maximum(0, Dm - 0.55) + 2 * np.maximum(0, Lm - 0.7) + np.maximum(0, Cang - 50) / 20 + np.maximum(0, 0.45 - Fp) + 0.5 * Oc
        out = []
        for k in np.argsort(sc)[:top]:
            for roll in np.radians(np.arange(0, 360, 360 / rolls)): out.append(axis_rot(cK, roll) @ rot_between(Vs[k], cK))
        print("  %s poster scan: best %d of 3000 directions, score %.2f-%.2f (sticks %.2f, line of sight %.2f, ring %.0f deg, phenyl %.2f)" % (
            n, top, sc[np.argsort(sc)[0]], sc[np.argsort(sc)[top - 1]], Dm[np.argsort(sc)[0]], Lm[np.argsort(sc)[0]], Cang[np.argsort(sc)[0]], Fp[np.argsort(sc)[0]]))
        return out
    VIEWS = {}
    ONLY = os.environ.get("ROMP_ONLY")   # debugging: search (and write) one clip only
    for n in [x for x in SAMPLES if not ONLY or x == ONLY]:
        mt = maxturn(n)
        V = min((axis_rot(CAM, roll) @ rot_between(d_, CAM) for d_ in dirs for roll in np.radians(np.arange(0, 360, 20))),
                key=lambda V_: view_cost(V_, V_, n))
        for _ in range(3):   # local refinement
            V = min([V] + [axis_rot(ax, np.radians(sg * 4)) @ V for ax in np.eye(3) for sg in (-1, 1)], key=lambda V_: view_cost(V_, V_, n))
        best_ = (view_cost(V, V, n), V, V)
        if n in ORBITCAM:   # the views where the poster reads (both doubles as two sticks, new ring face-on and unhidden) are few: start there
            cK = ORBITCAM[n][max(ORBITCAM[n])][0]
            for Vb in poster_views(n, cK):
                # the start view: from the poster view toward the best fixed view V (good for the opening states), as far as the turn cap allows
                sl_ = Slerp([0, 1], Rotation.from_matrix([Vb, V])); cap_ = min(1.0, mt / max(1e-6, turn(Vb, V)))
                for Va in [sl_(cap_ * f_).as_matrix() for f_ in (0, 0.25, 0.5, 0.75, 1.0)] + [axis_rot(d_, np.radians(t)) @ Vb for d_ in dirs[::8] for t in np.arange(10, mt + 0.1, 10)]:
                    c0 = view_cost(Va, Vb, n)
                    if c0 < best_[0]: best_ = (c0, Va, Vb)
            V = best_[2]
        if mt > 0:
            for d_ in dirs[::4]:
                for t in np.arange(10, mt + 0.1, 10):
                    R_ = axis_rot(d_, np.radians(t))
                    for Va, Vb in ((R_ @ V, V), (V, R_ @ V)):
                        c0 = view_cost(Va, Vb, n)
                        if c0 < best_[0]: best_ = (c0, Va, Vb)
            for _ in range(2):
                for ax in np.eye(3):
                    for sg in (-1, 1):
                        R_ = axis_rot(ax, np.radians(sg * 4))
                        for Va, Vb in ((R_ @ best_[1], best_[2]), (best_[1], R_ @ best_[2])):
                            if turn(Va, Vb) <= mt:
                                c0 = view_cost(Va, Vb, n)
                                if c0 < best_[0]: best_ = (c0, Va, Vb)
        VIEWS[n] = (best_[1], best_[2])
        VDBG.clear(); view_cost(best_[1], best_[2], n, True); print("   hard-term hits (state, kind, size):", VDBG)
        print("  view %s: occlusion %.1f, ring tilt %.2f, size %.1f, hard-occlusion hits %d (%.2f), turn %.0f deg" % (
            (n,) + view_cost(best_[1], best_[2], n, True) + (turn(best_[1], best_[2]),)))

    def cam_fwd(holds, moves, through, k, orbit=8.0):
        """anim.py's view direction at the last frame of held state k (render_all: --orbit 8 for clips 1-5)."""
        th = set(through); f = 0; endf = {}
        for j in range(len(holds)):
            if j not in th: f += max(1, round(holds[j] * 30)); endf[j] = f - 1
            if j < len(moves): f += max(1, round(moves[j] * 30))
        t_ = np.radians(orbit * (endf[k] / max(1, f - 1) - 0.5)); c, s_ = np.cos(t_), np.sin(t_)
        return -np.array([CAM[0] * c - CAM[1] * s_, CAM[0] * s_ + CAM[1] * c, CAM[2]])
    def twist_olefin(states, holds, moves, through, a, b, tag):
        """The incoming olefin is a free molecule in the first two held states: turn it about its approach axis
        (Ru -> C=C midpoint, so the same face stays toward Ru) until its C=C's two sticks separate on screen
        (anim.py offsets them toward a's first other neighbour; |offset . view| < 0.5), the smallest turn that
        adds no contact; the [2+2] keyframes after it are rebuilt, so the turn unwinds as the ring closes."""
        mono = [i for i in states[0]["atoms"] if i.startswith(tag) or i.startswith("h" + tag)]
        hn = min(k for k in range(2, len(states)) if k not in through)
        def offset(st, fwd):
            ref = next(j for p_, q_, _ in st["bonds"] for j in ((q_,) if p_ == a else (p_,) if q_ == a else ()) if j != b)
            dv = U(pos(st, b) - pos(st, a)); w_ = pos(st, ref) - pos(st, a); return abs(float(U(w_ - dv * (w_ @ dv)) @ fwd))
        def rot(st, deg):
            o = copy.deepcopy(st); mid = (pos(st, a) + pos(st, b)) / 2; R = axis_rot(mid - pos(st, RU), np.radians(deg))
            for i in mono: setpos(o, i, mid + R @ (pos(st, i) - mid))
            return o
        def keyframes(o1, B, n):
            """h_keyframes, with the monomer carried as a rigid body (rotation slerped, centroid on its straight
            line) plus a straight-line share of its own deformation, so a cage turning ~45 deg keeps its bonds."""
            kf = h_keyframes(o1, B, n)
            P0 = np.array([pos(o1, i) for i in mono]); P1 = np.array([pos(B, i) for i in mono]); c0_, c1_ = P0.mean(0), P1.mean(0)
            Hm = (P0 - c0_).T @ (P1 - c1_); U_, _, Vt_ = np.linalg.svd(Hm)
            R_ = Vt_.T @ np.diag([1, 1, np.sign(np.linalg.det(Vt_.T @ U_.T))]) @ U_.T; res = P1 - (c1_ + (P0 - c0_) @ R_.T)
            for k, st in enumerate(kf):
                f = (k + 1) / (n + 1); Rf = Slerp([0, 1], Rotation.from_matrix(np.stack([np.eye(3), R_])))(f).as_matrix()
                for n_, i in enumerate(mono): setpos(st, i, (1 - f) * c0_ + f * c1_ + Rf @ (P0[n_] - c0_) + f * res[n_])
                for i in mono:   # each C-H at its interpolated length (the straight-line share of the residual shortens it)
                    if i.startswith("h"):
                        c_ = next(j for j in nbrs(st, i)); L = (1 - f) * D(pos(o1, i), pos(o1, c_)) + f * D(pos(B, i), pos(B, c_))
                        setpos(st, i, pos(st, c_) + U(pos(st, i) - pos(st, c_)) * L)
            return kf
        def clear(st, fwd):   # the C=C carbons: worst (screen gap) / (summed drawn radii) to a nearer, non-bonded drawn atom
            w_ = 9.0
            for k_ in (a, b):
                pk = pos(st, k_); ex = set(nbrs(st, k_)) | {k_}
                for j, v in st["atoms"].items():
                    if j in ex or (j in FAR_IDS and v[0] == "H"): continue
                    d_ = pos(st, j) - pk
                    if d_ @ fwd < -0.05: w_ = min(w_, np.linalg.norm(d_ - fwd * (d_ @ fwd)) / (0.30 + (0.15 if j in FAR_IDS else BSR.get(v[0], 0.3))))
            return w_
        f0, f1 = cam_fwd(holds, moves, through, 0), cam_fwd(holds, moves, through, 1)
        NK = 2   # [2+2] keyframes after the turn (the move is re-split evenly)
        def audit(st):   # contacts inside mech_romp_check's held-state limits (H...Cl 2.4, H...H 1.8, H...X 2.3, X...X 2.8 A)
            el = lambda i: st["atoms"][i][0]
            return len([e for e, x, y in contacts(st) if e > (0.1 if {el(x), el(y)} in ({"H", "Cl"}, {"H"}) else 0.05)])
        n0 = audit(states[0]); n1 = audit(states[1])
        degs = sorted(range(-90, 91, 5), key=abs); pick = None
        for lim_o, lim_c, d1 in [(*l_, d) for l_ in ((0.5, 1.2), (0.6, 1.0), (0.75, 0.7), (1.1, 0.0)) for d in degs]:   # how well the C=C reads may give way; contacts and bonds may not
            o1 = rot(states[1], d1)
            if offset(o1, f1) >= lim_o or audit(o1) > n1 or clear(o1, f1) < lim_c: continue
            kf = keyframes(o1, states[hn], NK); path = [o1] + kf + [states[hn]]
            if any(lerp_cost(x, y)[0] for x, y in zip(path, path[1:])): continue
            for d0 in sorted(range(-90, 91, 5), key=lambda d: abs(d - d1)):
                o0 = rot(states[0], d0)
                if offset(o0, f0) < lim_o and audit(o0) <= n0 and clear(o0, f0) >= lim_c and not lerp_cost(o0, o1)[0]: pick = (d0, d1, o0, o1, kf); break
            if pick: break
        if pick is None: raise RuntimeError("no turn of the incoming olefin clears its C=C sticks without a contact")
        d0, d1, o0, o1, kf = pick
        print("  olefin turned about its approach axis: state 0 %d deg (offset %.2f -> %.2f, C=C clear %.2f), state 1 %d deg (%.2f -> %.2f, clear %.2f); [2+2] lerp %s" % (
            d0, offset(states[0], f0), offset(o0, f0), clear(o0, f0), d1, offset(states[1], f1), offset(o1, f1), clear(o1, f1), [lerp_cost(x, y) for x, y in zip([o1] + kf, kf + [states[hn]])]))
        tot = sum(moves[1:hn]); dn = NK - (hn - 2)
        states[0], states[1] = o0, o1; states[2:hn] = kf; holds[2:hn] = [0.0] * NK; moves[1:hn] = [tot / (NK + 1)] * (NK + 1)
        through[:] = sorted({t + dn if t >= hn else t for t in through if not 2 <= t < hn} | set(range(2, 2 + NK)))

    # clip 1: each pyridine leaves across the screen or away from the lens, never toward it: the straight path from its settled
    # place that keeps furthest from every other atom, with a small preference for the shortest turn from straight sideways
    if "romp-initiation-dissociation" in VIEWS:
        V1 = VIEWS["romp-initiation-dissociation"][1]; S1 = clips["romp-initiation-dissociation"][0]; cm = V1.T @ CAM
        for p, first in ((PC, 1), (PB, 2)):
            P0 = {i: pos(S1[first - 1], i) for i in LIGS[p]["atoms"]}; Y = np.array(list(P0.values()))
            E = np.array([pos(S1[first], i) for i in S1[first]["atoms"] if i not in P0 and i != RU])
            g = U(GEOM["oct"][p]); dep_ = U(g - (g @ cm) * cm); best_ = None
            for az in range(-90, 91, 10):
                for back in (0, 15, 30, 45):
                    d_ = np.cos(np.radians(back)) * (axis_rot(cm, np.radians(az)) @ dep_) - np.sin(np.radians(back)) * cm
                    m = min(float(np.min(np.linalg.norm((Y + d_ * s)[:, None] - E[None], axis=2))) for s in (0.75, 1.5, 2.5, 3.5, 4.5, 6.0))
                    if best_ is None or m - 0.004 * (abs(az) + back) > best_[0]: best_ = (m - 0.004 * (abs(az) + back), d_, m, az, back)
            print("  pyridine %s leaves %d deg from sideways, %d deg back, closest approach %.2f A" % (p, best_[3], best_[4], best_[2]))
            for k_ in range(first, 3):
                for i in P0: setpos(S1[k_], i, P0[i] + best_[1] * (4.5 if k_ == first else 6.0))

    for name, (states, holds, moves, note) in clips.items():
        if ONLY and name != ONLY: continue   # (debugging only: views of the other clips were not searched)
        if name != "romp-end-group":
            va, vb = VIEWS[name]
            seq = view_seq(va, vb, name) if name != "romp-initiation-dissociation" else [vb] * len(states)
            for st, M_ in zip(states, seq): apply(st, M_ @ PRE[name], np.zeros(3))
            th_ = list(THROUGH.get(name, []))
            if name == "romp-propagation": twist_olefin(states, holds, moves, th_, "m72", "m73", "m7")
            if name != "romp-initiation-dissociation":
                fx = fix_ruc(states, moves, th_)
                if fx: print("  %s: Ru-C set in [2+2] keyframes (state, C, drawn, set, atoms moved) %s" % (name, fx))
                states, holds, moves, th_, lg = dist_orders(states, holds, moves, th_)
                print("  %s: distance-order keyframes (move, at, f) %s" % (name, lg))
            if th_: THROUGH[name] = th_
        c_ = clip(states, holds, moves, name=name, note=note)
        c_["faded"] = [i for i in FAR_IDS if i in c_["ids"]]
        if THROUGH.get(name): c_["through"] = THROUGH[name]
        c_["origin_colors"] = {i: hue(i, name) for i in c_["ids"] if hue(i, name)}
        # drifting background copies of a 120-atom catalyst (or a 67-atom oligomer) swamp the frame
        c_["background"] = False
        if name in ("romp-propagation", "romp-termination"): c_["exposure"] = 0.5   # longer chain, camera further back: lifted to match clips 1-3
        save(os.path.join(OUT, name + ".anim.json"), c_)

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    # ROMP_CACHE=<file>: geometry built once and reused, so view choices can be re-run alone
    import pickle
    cache = os.environ.get("ROMP_CACHE")
    if cache and os.path.exists(cache):
        clips_, th_ = pickle.load(open(cache, "rb")); THROUGH.update(th_)
    else:
        clips_ = build()
        if cache: pickle.dump((clips_, THROUGH), open(cache, "wb"))
    finish(clips_)
