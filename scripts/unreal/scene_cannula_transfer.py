# cannula-transfer: liquid pushed from a closed Schlenk flask under inert gas, through a double-ended steel needle, into a septum-capped flask that breathes out through a needle and an oil bubbler.
# Arrangement after Borys, "An Illustrated Guide to Schlenk Line Techniques", and the Berry group sheet (receiver level with or below the source). 1 unit = 1.38 cm: 250 mL flask 83 mm across, 24/40 joint.
src_ = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scenes.py"), encoding="utf-8").read().split("\n"); at_ = lambda s: next(i for i, l in enumerate(src_) if l.startswith(s)); pick = lambda *s: "\n".join(next(l for l in src_ if l.startswith("    " + k)).strip() for k in s)
kit = [l for l in src_[at_('if N == "schlenk" or'):at_('if N == "schlenk":')] if "# hollow glass stopper" not in l]; exec("\n".join(["if True:"] + kit[1:]))      # the Schlenk line's own glassware helpers; septa take the place of the stoppers
i_ = next(i for i, l in enumerate(kit) if "def flask" in l); exec("\n".join(["if True:"] + kit[i_:i_ + 5]).replace("def flask(F, is_open)", "def plain(F)")); exec(pick("box = lambda", "def bottle"))
BZ = -9.4; A, C = V3(-7.6, 0, BZ + 4.11 + 3.3), V3(4.6, 0, BZ + 4.11); zt = R * math.cos(math.asin(.8 / R)); up = V3(0, 0, 1)
flask(A, True); plain(C)
def septum(F): lathe("septum", [(1e-3, zt + 4.10), (.52, zt + 4.10), (.58, zt + 4.17), (1.06, zt + 4.17), (1.21, zt + 4.08), (1.26, zt + 3.9), (1.24, zt + 3.55), (1.13, zt + 3.36), (1.10, zt + 2.75), (1.07, zt + 2.68), (.95, zt + 2.68), (.985, zt + 3.45), (1.11, zt + 3.55), (1.13, zt + 3.72), (1.04, zt + 3.83), (.87, zt + 3.83), (.835, zt + 3.5), (.775, zt + 2.45), (.74, zt + 2.38), (.60, zt + 2.38), (.64, zt + 3.45), (1e-3, zt + 3.5)], F)      # sleeve stopper: plug in the joint, skirt folded down over the rim
septum(A); septum(C); si = R - .17
def pool(F, lv, dimple=0):                # liquid resting in a flask up to height lv; rings spread where the stream lands
    s_ = math.sqrt(si * si - lv * lv); lathe("liquid", [(max(1e-3, si * math.sin(q)), si * math.cos(q)) for q in np.linspace(math.pi, math.acos(lv / si), 60)] + [(s_ * f, lv + dimple * math.cos(f * s_ * 7.5) * math.exp(-1.5 * f * s_)) for f in np.linspace(.985, 1e-3, 70)], F)
pool(A, -.25); pool(C, -1.35, .085)
# the cannula: vertical through both septa, one smooth bend between; deep in the source, high above the liquid in the receiver
a0, c0 = A + V3(.2, 0, zt + 4.2), C + V3(0, 0, zt + 4.2); tip = C + V3(0, 0, 1.9); path = np.vstack([ln(A + V3(.2, 0, -2.45), a0, 40)[:-1], bez(a0, a0 + up * 4.4, c0 + up * 7.0, c0, 120), ln(c0, tip, 30)[1:]]); tube("needle", path, .10, 20); print("CANNULA %.0f cm" % (np.linalg.norm(np.diff(path, axis=0), axis=1).sum() * 1.383))
tube("stream", ln(tip + up * .05, tip - up * 1.35, 40), np.linspace(.08, .045, 40) + .012 * np.sin(np.linspace(0, 1, 40) ** 2 * 22), 18)
for d_, r_ in ((1.62, .085), (2.05, .095), (2.6, .10)): lathe("stream", [(max(1e-3, r_ * math.sin(q) * (1 - .25 * math.cos(q))), r_ * 1.25 * math.cos(q)) for q in np.linspace(math.pi, 0, 24)], tip - up * d_, n=32)      # a thin jet that breaks into drops
# the way out for the gas: short needle, hub, hose, bubbler
v0 = C + V3(.52, 0, zt + 4.17); tube("needle", ln(v0 + up * .5, v0 - up * 2.6, 20), .06, 14); lathe("hub", [(1e-3, .15), (.13, .15), (.15, .55), (.21, .6), (.25, 1.35), (.31, 1.38), (.31, 1.52), (.2, 1.52), (.2, 2.0), (1e-3, 2.0)], v0)
k_ = 1.12; B = V3(14.6, -.3, C[2] + 1.0); was = {m: len(q[0]) for m, q in parts.items()}; g0 = src_[at_('if N == "schlenk":'):]; j_ = next(i for i, l in enumerate(g0) if "after the usual glassmaker" in l)
br = .50; bb = "\n".join(l.strip() for l in g0[j_ + 1:j_ + 5]); dip = "(.15, 3.40), (.15, -2.2), (.10, -2.2), (.10, 3.46)"; assert dip in bb; exec(bb.replace(dip, "(.15, 3.42), (.10, 3.42), (.10, 3.46)")); pipe("thin", ln(B + up * 3.41, B - up * 2.2), .15, .05, 32)      # the same bubbler as on the line: centre tube under the oil, short open side vent; the tube drawn with little refraction, or it goes black
for m, q in parts.items():
    for v_ in q[0][was.get(m, 0):]: v_[:] = B + (v_ - B) * k_
bt = B + up * 6 * k_; h0 = v0 + up * 1.5; tube("hose", bez(h0, h0 + up * 3.0, bt + up * 3.0, bt - up * .7, 90), .33, 26)
e_ = A + u * (R + 2.95); barb(A + u * (R + 2.2), u, 1.7); tube("hose", bez(e_, e_ + u * 3.4, (-15.6, .6, 4.0), (-16.6, 1.2, 15), 120), .46, 28)      # inert gas from the line enters above the liquid
# clamps on both necks and on the bubbler, held by the lattice at the back of the hood
rods = (A[0] + 5.6, C[0] + 5.6)
for F, x in ((A, rods[0]), (C, rods[1])): grip(F + up * (zt + 1.62), (0, 0, 1), (.75, .66, 0), .90, (x, 4.6, F[2] + zt + 1.62))
grip(B + up * 1.4, (0, 0, 1), (-.62, .78, 0), br * k_, (rods[1], 4.6, B[2] + 1.4))
for x in rods + (-17.6,): tube("steel", ln((x, 5.3, BZ), (x, 5.3, 24)), .30, 24)
for z in (-8.3, 10.6): tube("steel", ln((-32, 5.95, z), (32, 5.95, z)), .30, 24); [boss((x, 5.45, z)) for x in rods + (-17.6,)]
F = C; exec("\n".join(l.strip() for l in src_[at_("    cp = [(1.25, 0)"):][:3]))      # cork ring under the receiver
box("slot", (-60, 11.2, BZ), (60, 11.6, 40)); box("bench", (-60, -30, BZ - 2), (60, 11.2, BZ))
for x0, x1 in ((-60, -11.1), (-10.9, -.1), (.1, 60)): [box("liner", (x0, 10, z0), (x1, 10.4, z1)) for z0, z1 in ((BZ + 1.3, 4.2), (5.0, 40))]
bottle("amber", -15.2, 7.6, 2.5, 10.4, 1.05); lathe("cap", [(1e-3, 0), (1.3, 0), (1.35, 1.5), (1.2, 1.65), (1e-3, 1.65)], (-15.2, 7.6, BZ + 9.5))
mat("septum", (.72, .70, .64), .6, .2); mat("needle", (.74, .75, .77), .2, 0, metal=1); mat("stream", (.60, .43, .19), .10, 1, .04); mat("thin", (1, 1, 1), .02, glass=1, ior=1.15); mat("hub", (.03, .20, .55), .35, .6); mat("amber", (1, 1, 1), .03, glass=1, dye=(.55, .20, .03)); mat("cap", (.02, .02, .022), .4, .3)
cam = dict(at=(-.4, -62, 3.4), to=(-.4, 0, .15), lens=60, focus=62, fstop=1.8)
light((-4, -8, 24), (0, 2, -3), 700, (1, .965, .88), 130); light((-24, -30, 10), (0, 0, 0), 300, (.86, .93, 1), 95); light((26, -18, 8), (4, 0, 0), 160, (.80, .90, 1), 80)
for n_, p_ in (("source", A), ("source_low", A - up * 3), ("septumA", A + up * (zt + 4)), ("septumC", C + up * (zt + 4)), ("tap", A + u * (R + 1.75)), ("hose", e_ + u * 2), ("arch", path[np.argmax(path[:, 2])]), ("tip", tip), ("tipA", path[0]), ("recv", C), ("recv_low", C - up * 3), ("vent", v0 + up), ("bub", B), ("bub_low", B - up * 2.8 * k_), ("bub_top", bt)): mark(n_, p_)
