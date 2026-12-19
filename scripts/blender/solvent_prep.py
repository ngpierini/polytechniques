# Solvent molecules for the mechanism films: one MMFF conformer per solvent SMILES.
#   py -3 scripts/blender/solvent_prep.py films/<mech>.json <out.solvent.json> [<clip of the step whose own solvent is wanted>]
# Reads the film spec's "solvent" block ({"smiles": [...], "fractions": [...]}) and writes
# {"name", "fractions", "molecules": [{"smiles", "atoms": [[el, x, y, z]], "bonds": [[i, j, order]], "radius"}]}
# with coordinates in angstroms about the molecule's centroid. "radius" is the hydrodynamic
# radius film_env uses for Stokes-Einstein-Debye scaling: the radius of a sphere of the
# molecule's van der Waals volume (RDKit grid estimate), not a fitted value.
import sys, json, math
from rdkit import Chem
from rdkit.Chem import AllChem

full = json.load(open(sys.argv[1], encoding="utf-8"))
spec = next(st for st in full["steps"] if st["clip"] == sys.argv[3])["solvent"] if len(sys.argv) > 3 else full["solvent"]
mols = []
for smi in spec["smiles"] + ([full["dyes"]["smiles"]] if full.get("dyes") else []):      # a film's dye follows its solvents
    m = Chem.AddHs(Chem.MolFromSmiles(smi))
    assert AllChem.EmbedMolecule(m, randomSeed=7) == 0, "no conformer for " + smi
    AllChem.MMFFOptimizeMolecule(m, maxIters=2000)
    xyz = m.GetConformer().GetPositions(); xyz = xyz - xyz.mean(0)
    vol = AllChem.ComputeMolVolume(m)                      # vdW volume, A^3
    mols.append({"smiles": smi,
                 "atoms": [[a.GetSymbol(), *map(float, p)] for a, p in zip(m.GetAtoms(), xyz)],
                 "bonds": [[b.GetBeginAtomIdx(), b.GetEndAtomIdx(), b.GetBondTypeAsDouble()] for b in m.GetBonds()],
                 "radius": (3 * vol / (4 * math.pi)) ** (1 / 3)})
fr = spec.get("fractions") or [1.0] * len(spec["smiles"])
assert len(fr) == len(spec["smiles"]) and abs(sum(fr) - 1) < 1e-6, "solvent fractions must match smiles and sum to 1"
json.dump({"name": spec.get("name", ""), "fractions": fr, "molecules": mols}, open(sys.argv[2], "w"))
print("solvent", spec.get("name"), [(m["smiles"], len(m["atoms"]), round(m["radius"], 2)) for m in mols])
