# the same 20 blue and 20 gold units in four orders. Alternating and block are exact; random is a seeded shuffle; gradient is drawn from the terminal model for a living batch run to the end
NB, SP, RB, R1, R2 = 40, .86, .39, 5.0, .2; ROWS = (6.6, 2.2, -2.2, -6.6)
def runs(s): return 1 + sum(a != b for a, b in zip(s, s[1:]))
def shuffled():                            # a fair shuffle; the first seed that is typical of one: the expected 21 runs, no drift between the halves, no run over 5
    for k in range(999):
        s = np.array([1] * 20 + [0] * 20); np.random.default_rng(k).shuffle(s); s = s.tolist(); w = "".join(map(str, s))
        if runs(s) == 21 and sum(s[:20]) == 10 and "0" * 6 not in w and "1" * 6 not in w: print("SHUFFLE seed", k); return s
def graded():                              # chain grows as conversion p goes 0 to 1: feed from the Mayo-Lewis mass balance, each addition by the terminal model; a draw with exactly 20 of each
    n, F = 4000, []; a = b = .5
    for _ in range(n): f = a / (a + b); g = 1 - f; F1 = (R1 * f * f + f * g) / (R1 * f * f + 2 * f * g + R2 * g * g); F.append(f); a = max(a - F1 / n, 0); b = max(b - (1 - F1) / n, 1e-12)
    r = np.random.default_rng(3); fk = [F[int((k + .5) / NB * n)] for k in range(NB)]; mean, keep, pick = np.zeros(4), 0, None
    for _ in range(4000):
        s = []
        for f in fk: g = 1 - f; p = R1 * f / (R1 * f + g) if (not s and r.random() < .5) or (s and s[-1]) else f / (f + R2 * g); s.append(int(r.random() < p))
        if sum(s) == 20:
            q = np.reshape(s, (4, 10)).sum(1); keep += 1; mean += q
            if tuple(q) == (8, 7, 4, 1): pick = pick or s      # a typical chain, not a lucky one: its quarters match the average
    print("GRADIENT blue per ten units, mean of %d chains:" % keep, np.round(mean / keep, 1)); return pick
SEQ = dict(alternating=[1 - k % 2 for k in range(NB)], random=shuffled(), gradient=graded(), block=[1] * 20 + [0] * 20)
frame(50, 0, dx=-3.8); cam["fstop"] = 4
for row, (name, s) in enumerate(SEQ.items()):
    assert sum(s) == 20 and len(s) == NB; print("CHECK %-11s %s blue %d gold %d runs %d by tens %s" % (name, "".join("GB"[i] for i in s), sum(s), NB - sum(s), runs(s), np.reshape(s, (4, 10)).sum(1)))
    t = np.linspace(0, 1, 3000); ph = row * 1.9; X = t * 40; lo, hi = 0., 3.; at = np.arange(0, NB + .15, .1) * SP
    for _ in range(30):                    # wave height set so that all four chains, equally long, also span the same width
        A = (lo + hi) / 2; P = np.stack([X, A * 1.0 * np.sin(X * .52 + ph * 1.7), A * (.95 * np.sin(X * .62 + ph) + .32 * np.sin(X * 1.13 + 2 * ph))], -1); d = np.concatenate([[0], np.linalg.norm(np.diff(P, axis=0), axis=1).cumsum()]); lo, hi = (A, hi) if np.interp(at[-1], d, X) > 25.8 else (lo, A)
    along = lambda u: np.stack([np.interp(u, d, P[:, k]) for k in range(3)], -1); C = along((np.arange(NB) + .6) * SP); mid = V3((C[0, 0] + C[-1, 0]) / 2, 0, C[:, 2].mean()); C = C - mid + V3(0, 0, ROWS[row])
    tube("bond", along(at) - mid + V3(0, 0, ROWS[row]), .13, 14)
    for c, k in zip(C, s): sphere("blue" if k else "gold", c, RB, 26)
    mark(name + "_first", C[0]); mark(name + "_last", C[-1]); mark(name + "_top", V3(0, 0, C[:, 2].max() + RB)); mark(name + "_low", V3(0, 0, C[:, 2].min() - RB))
mat("blue", (.06, .30, 1.0), .28, 1, .1); mat("gold", (1.0, .50, .06), .3, 1, .08); mat("bond", (.55, .66, .82), .35, .8); STUDIO(.6)
