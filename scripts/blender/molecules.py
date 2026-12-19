# Atom-mapped 3D reaction states for the mechanism animations (runs under
# py -3 with RDKit, NOT inside Blender).
#
# A mechanism step is a sequence of STATES. Each state is a mapped SMILES in
# which every heavy atom carries an atom-map number that stays the same atom
# through the whole step - that is what lets the animation show atoms
# exchanging partners rather than molecules swapping out. Hydrogens may be
# mapped too ([H:57]) when one moves between atoms (disproportionation, H
# abstraction); unmapped hydrogens are matched state-to-state by position.
#
#   from molecules import embed, align_to, place, clip, save
#   s0 = embed("[CH3:1][C:2]([CH3:3])([C:4]#[N:5])...", seed=1)
#   s1 = align_to(embed(product_smiles), s0)          # same frame, minimal motion
#   save("frp-propagation.anim.json", clip([s0, s1], durations=[...]))
#
# Geometry: ETKDG v3 embedding, then MMFF94 (UFF fallback for radicals/metals
# MMFF cannot type), so bond lengths and angles are force-field optimised.
# Metal complexes: build the organic ligands here and place the metal and its
# donor atoms with literature coordination geometry in the step script; state
# the source there.

import json, math
import numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem
from scipy.optimize import linear_sum_assignment

ORDER = {Chem.BondType.SINGLE: 1, Chem.BondType.DOUBLE: 2, Chem.BondType.TRIPLE: 3, Chem.BondType.AROMATIC: 1.5}

def embed(smiles, seed=1, optimise=True):
    """Return a state: {atoms: {id: [el, x, y, z]}, bonds: [[id, id, order]], radicals: [id], charges: {id: q}}.
    Heavy atoms are identified by their map number ("m12"); hydrogens by their
    own map number if given, else "h<parent>-<k>"."""
    m = Chem.MolFromSmiles(smiles)
    if m is None: raise ValueError("bad SMILES: " + smiles)
    m = Chem.AddHs(m)
    p = AllChem.ETKDGv3(); p.randomSeed = seed; p.useRandomCoords = True
    if AllChem.EmbedMolecule(m, p) != 0:
        raise RuntimeError("embedding failed: " + smiles)
    if optimise:
        try:
            if AllChem.MMFFHasAllMoleculeParams(m): AllChem.MMFFOptimizeMolecule(m, maxIters=2000)
            else: AllChem.UFFOptimizeMolecule(m, maxIters=2000)
        except Exception:
            AllChem.UFFOptimizeMolecule(m, maxIters=2000)
    conf = m.GetConformer()
    ids, hcount = {}, {}
    for a in m.GetAtoms():
        if a.GetAtomMapNum():
            ids[a.GetIdx()] = "m%d" % a.GetAtomMapNum()
    for a in m.GetAtoms():
        if a.GetIdx() in ids: continue
        if a.GetSymbol() == "H":
            parent = a.GetNeighbors()[0]
            pid = ids.get(parent.GetIdx(), "x%d" % parent.GetIdx())
            k = hcount.get(pid, 0); hcount[pid] = k + 1
            ids[a.GetIdx()] = "h%s-%d" % (pid, k)
        else:
            raise ValueError("unmapped heavy atom %s in %s" % (a.GetSymbol(), smiles))
    st = {"atoms": {}, "bonds": [], "radicals": [], "charges": {}}
    for a in m.GetAtoms():
        q = conf.GetAtomPosition(a.GetIdx())
        st["atoms"][ids[a.GetIdx()]] = [a.GetSymbol(), q.x, q.y, q.z]
        if a.GetNumRadicalElectrons(): st["radicals"].append(ids[a.GetIdx()])
        if a.GetFormalCharge(): st["charges"][ids[a.GetIdx()]] = a.GetFormalCharge()
    for b in m.GetBonds():
        st["bonds"].append([ids[b.GetBeginAtomIdx()], ids[b.GetEndAtomIdx()], ORDER.get(b.GetBondType(), 1)])
    return st

def merge(*states):
    out = {"atoms": {}, "bonds": [], "radicals": [], "charges": {}}
    for s in states:
        clash = set(out["atoms"]) & set(s["atoms"])
        if clash: raise ValueError("atom ids used twice: %s" % sorted(clash)[:5])
        out["atoms"].update(s["atoms"]); out["bonds"] += s["bonds"]
        out["radicals"] += s["radicals"]; out["charges"].update(s["charges"])
    return out

def xyz(st, ids): return np.array([st["atoms"][i][1:4] for i in ids], float)

def kabsch(P, Q):
    """Rotation R and translation t minimising |R P + t - Q| (rows are points)."""
    pc, qc = P.mean(0), Q.mean(0)
    H = (P - pc).T @ (Q - qc)
    U, S, Vt = np.linalg.svd(H)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ np.diag([1, 1, d]) @ U.T
    return R, qc - R @ pc

def transform(st, ids, R, t):
    for i in ids:
        el, *p = st["atoms"][i]
        st["atoms"][i] = [el, *(R @ np.array(p) + t)]

def fragments(st):
    adj = {i: set() for i in st["atoms"]}
    for a, b, _ in st["bonds"]: adj[a].add(b); adj[b].add(a)
    seen, frags = set(), []
    for i in st["atoms"]:
        if i in seen: continue
        stack, comp = [i], []
        while stack:
            j = stack.pop()
            if j in seen: continue
            seen.add(j); comp.append(j); stack += adj[j] - seen
        frags.append(comp)
    return frags

def align_to(st, ref):
    """Move each fragment of st rigidly onto ref using the heavy atoms they
    share (Kabsch), then rename unmapped hydrogens to the ref hydrogen of the
    same parent they sit closest to - so an animation between ref and st moves
    only what the chemistry moves."""
    for frag in fragments(st):
        shared = [i for i in frag if i.startswith("m") and i in ref["atoms"]]
        if len(shared) >= 3:
            R, t = kabsch(xyz(st, shared), xyz(ref, shared)); transform(st, frag, R, t)
        elif shared:
            t = xyz(ref, shared).mean(0) - xyz(st, shared).mean(0); transform(st, frag, np.eye(3), t)
    # hydrogen identity: Hungarian match within each parent
    parents = {}
    for i in st["atoms"]:
        if i.startswith("h"): parents.setdefault(i.rsplit("-", 1)[0], []).append(i)
    rename = {}
    for par, hs in parents.items():
        rh = [i for i in ref["atoms"] if i.startswith(par + "-")]
        if not rh: continue
        n = min(len(hs), len(rh))
        cost = np.linalg.norm(xyz(st, hs)[:, None, :] - xyz(ref, rh)[None, :, :], axis=2)
        r, c = linear_sum_assignment(cost)
        for a, b in zip(r, c): rename[hs[a]] = rh[b]
        spare = [h for k, h in enumerate(hs) if k not in set(r)]
        for k, h in enumerate(spare): rename[h] = "%s-new%d" % (par, k)
    if rename:
        st["atoms"] = {rename.get(i, i): v for i, v in st["atoms"].items()}
        st["bonds"] = [[rename.get(a, a), rename.get(b, b), o] for a, b, o in st["bonds"]]
        st["radicals"] = [rename.get(i, i) for i in st["radicals"]]
        st["charges"] = {rename.get(i, i): q for i, q in st["charges"].items()}
    return st

def place(st, frag_ids, anchor, target, toward=None, distance=None):
    """Rigidly move the fragment containing frag_ids so atom `anchor` sits at
    `target` (or, with `toward` and `distance`, at `distance` A from atom
    `toward` along the line from toward's current position to anchor's)."""
    frag = next(f for f in fragments(st) if frag_ids[0] in f)
    p = np.array(st["atoms"][anchor][1:4])
    if toward is not None:
        q = np.array(st["atoms"][toward][1:4]); v = p - q; v /= np.linalg.norm(v)
        target = q + v * distance
    transform(st, frag, np.eye(3), np.array(target) - p)
    return st

def clip(states, holds, moves, name="", note=""):
    """Animation description consumed by anim.py. holds[k] = seconds to rest
    on state k, moves[k] = seconds to travel from state k to k+1."""
    ids = []
    for s in states:
        for i in s["atoms"]:
            if i not in ids: ids.append(i)
    return {"name": name, "note": note, "ids": ids,
            "elements": {i: next(s["atoms"][i][0] for s in states if i in s["atoms"]) for i in ids},
            "states": states, "holds": holds, "moves": moves}

def save(path, c):
    with open(path, "w") as f:
        json.dump(c, f, indent=0, default=float)
    print("CLIP", path, len(c["ids"]), "atoms", len(c["states"]), "states")
