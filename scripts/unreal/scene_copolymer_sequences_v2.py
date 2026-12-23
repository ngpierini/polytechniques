# v2: the same four checked sequences as scene_copolymer_sequences.py, now as four cords on one shared curve that runs away from the viewer, so only the order differs
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rope.py"), encoding="utf-8").read())
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scene_copolymer_sequences.py"), encoding="utf-8").read(); exec(src[:src.index("frame(")])      # sequences, with their checks
view((-9, -34, 5), (-3.2, 0, 0), 46, 1.4, (-4, -2.5, 0))
t = np.linspace(0, 1, 900); PT = []
for row, (name, s) in enumerate(SEQ.items()):
    assert sum(s) == 20 and len(s) == NB and (runs(s), sum(s[:20])) == {"alternating": (40, 10), "random": (21, 10), "gradient": (runs(s), 15), "block": (2, 20)}[name]; print("CHECK", name, "".join("GB"[i] for i in s))
    z, y = (6.0, 2.0, -2.0, -6.0)[row], (0, 0, 0, 0)[row]
    P = np.stack([-10.6 + 27 * t, y + (-2 + 4.5 * t ** 1.3) + .9 * np.sin(9 * t + .3 * row), z + 1.3 * np.sin(8.6 * t + .25 * row) + .35 * np.sin(17 * t + row)], -1)
    C = rope(P, ["blue" if k else "gold" for k in s], .32); PT += [(name + "_first", C[0]), (name + "_last", C[-1])]
fit(146, 16, 668, 366); [mark(k, p) for k, p in PT]
mat("blue", BLUE, .3, 1, .1); mat("gold", GOLD, .3, 1, .08); STUDIO(.6)
