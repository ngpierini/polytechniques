# Proof clip: free-radical initiation, the 2-cyano-2-propyl radical (from AIBN)
# adding to the CH2 end of styrene to give the benzylic adduct radical.
# Regiochemistry: tail addition to CH2, giving the resonance-stabilised
# benzylic radical (Odian, Principles of Polymerization, 4th ed., sec. 3-2).
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from molecules import embed, merge, align_to, place, clip, save
import numpy as np

R_SMI = "[CH3:1][C:2]([CH3:3])[C:4]#[N:5]"                                   # radical on C2
STY = "[CH2:6]=[CH:7][c:8]1[cH:9][cH:10][cH:11][cH:12][cH:13]1"
PROD = "[CH3:1][C:2]([CH3:3])([C:4]#[N:5])[CH2:6][CH:7][c:8]1[cH:9][cH:10][cH:11][cH:12][cH:13]1"  # radical on C7

prod = embed(PROD, seed=3)
start = merge(align_to(embed(R_SMI, seed=3), prod), align_to(embed(STY, seed=3), prod))
far = merge(align_to(embed(R_SMI, seed=3), prod), align_to(embed(STY, seed=3), prod))
place(start, ["m2"], "m2", None, toward="m6", distance=3.2)   # van der Waals contact, about to bond
place(far, ["m2"], "m2", None, toward="m6", distance=7.0)     # approaching from afar
prod = align_to(prod, start)
out = sys.argv[1] if len(sys.argv) > 1 else "frp-initiation.anim.json"
save(out, clip([far, start, prod], holds=[0.6, 0.3, 1.4], moves=[1.4, 1.1],
               name="frp-initiation", note="2-cyano-2-propyl radical adds to the CH2 of styrene"))
