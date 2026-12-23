# shared by the _v2 scenes: a strand whose repeat units are soft swellings of one continuous cord, so units can be counted without drawing balls
def rope(P, units, r, waist=.42, k=9, n=16):      # P: dense path; units: one material name per unit, equal lengths along P. Returns the unit centres
    P = np.asarray(P, float); s = np.concatenate([[0], np.linalg.norm(np.diff(P, axis=0), axis=1).cumsum()]); L = s[-1] / len(units); at = lambda q: np.stack([np.interp(q, s, P[:, j]) for j in range(3)], -1); i = 0
    while i < len(units):
        j = i
        while j < len(units) and units[j] == units[i]: j += 1
        u = np.linspace(i, j, (j - i) * k + 1); e = np.minimum(1, 2 * np.minimum(u, len(units) - u)); tube(units[i], at(u * L), r * (1 - waist + waist * np.abs(np.sin(np.pi * u)) ** .55) * np.sqrt(1 - (1 - e) ** 2 + 1e-4), n, False); i = j      # rounded at the two ends
    return at((np.arange(len(units)) + .5) * L)
def bean(m, p, u, r, long=1.25, n=18): t = np.sin(np.linspace(-1, 1, 15) * np.pi / 2)[:, None]; tube(m, p + u / np.linalg.norm(u) * r * long * t, r * np.sqrt(1 - t[:, 0] ** 2 + 1e-4), n, False)      # one loose unit
def view(at, to, lens=50, fstop=2.8, focus=None, aspect=None):      # a free camera; focus is a point in the scene
    global cam; w = V3(*to) - V3(*at); w /= np.linalg.norm(w); cam = dict(at=tuple(at), to=tuple(to), lens=lens, focus=float((V3(*(to if focus is None else focus)) - V3(*at)) @ w), fstop=fstop)
    if aspect: cam["aspect"] = aspect
def page(p):                               # the same sum as mark(), returned
    a, b = V3(*cam["at"]), V3(*cam["to"]); w = (b - a) / np.linalg.norm(b - a); x = np.cross(w, V3(0, 0, 1)); x /= np.linalg.norm(x); y = np.cross(x, w); d = V3(*p) - a; k = cam["lens"] / 36 * 680 / (d @ w); return 340 + k * (d @ x), 340 * cam.get("aspect", .5625) - k * (d @ y)
BLUE, GOLD, GREEN = (.06, .30, 1.0), (1.0, .50, .06), (.05, .75, .42)
def fit(x0, y0, x1, y1, skip=(), P=None):  # turn the camera and change its lens until everything drawn fills this box on the 680-wide page
    P = np.vstack([np.vstack(v[0])[::7] for k, v in parts.items() if k not in skip]) if P is None else np.asarray(P, float); A = cam.get("aspect", .5625); a = V3(*cam["at"])
    def seen(): w = V3(*cam["to"]) - a; w /= np.linalg.norm(w); x = np.cross(w, V3(0, 0, 1)); x /= np.linalg.norm(x); y = np.cross(x, w); d = P - a; k = cam["lens"] / 36 * 680 / (d @ w); return w, x, y, 340 + k * (d @ x), 340 * A - k * (d @ y)
    for _ in range(25):
        w, x, y, X, Y = seen(); cam["lens"] *= min((x1 - x0) / np.ptp(X), (y1 - y0) / np.ptp(Y)); w, x, y, X, Y = seen(); q = 36 / 680 / cam["lens"]
        f = V3(*cam["to"]) - a; cam["to"] = tuple(a + np.linalg.norm(f) * (lambda g: g / np.linalg.norm(g))(w + x * ((X.min() + X.max() - x0 - x1) / 2 * q) - y * ((Y.min() + Y.max() - y0 - y1) / 2 * q)))
    w, x, y, X, Y = seen(); print("FIT lens %.1f box %.0f %.0f %.0f %.0f" % (cam["lens"], X.min(), Y.min(), X.max(), Y.max()))
