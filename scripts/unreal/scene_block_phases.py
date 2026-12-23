# block-phases: the four classical diblock morphologies as cubes with one corner of the matrix lifted out.
# Every cube has the same spacing D between its strongest reflecting planes, so the lattices are to one scale:
# bcc (110) a = D*sqrt2, hexagonal (10) a = 2D/sqrt3, Ia-3d (211) a = D*sqrt6, lamellae D.
import openvdb as vdb
L, D, h, e = 6.0, 1.75, .064, 1.15; H = L / 2; g = np.arange(-H - 5 * h, H + 5.5 * h, h); X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
f_ = dict(S=.17, C=.25, G=.34, L=.5);      # each inside its mean-field window at chi N = 30 (Matsen 2009, as plotted on the page)
xs = dict(S=-13.2, C=-4.4, G=4.4, L=13.2); up = 1.55; th = math.radians(38); Rz = np.array([[math.cos(th), -math.sin(th), 0], [math.sin(th), math.cos(th), 0], [0, 0, 1]])
def surf(m, field, at, keep=None):         # zero level of a field (negative inside) as a mesh, turned and moved into place
    gr = vdb.FloatGrid(float(h * 4)); gr.copyFromArray(np.clip(field, -4 * h, 4 * h).astype(np.float32)); v, t, q = gr.convertToPolygons(isovalue=0.0, adaptivity=0.0)
    v = np.asarray(v) * h + g[0]; q = np.asarray(q); f = np.vstack([np.asarray(t).reshape(-1, 3), q[:, [0, 1, 2]], q[:, [0, 2, 3]]])[:, ::-1]
    if keep is not None: f = f[keep(v[f].mean(1))]; u, i = np.unique(f, return_inverse=True); v, f = v[u], i.reshape(-1, 3)
    add(m, v @ Rz.T + V3(*at), f)
def smax(a, b): return (a + b + np.sqrt((a - b) ** 2 + .012)) / 2      # cut with a softened rim: a sharp one comes out ragged on the grid
def near(P, a): return P - a * np.round(P / a)
def field(k, X, Y, Z):                     # signed distance to the minority block, exact for all but the gyroid
    f = f_[k]
    if k == "S":
        a = D * 2 ** .5; r = (3 * f * a ** 3 / (8 * np.pi)) ** (1 / 3)      # two spheres in the cell
        P = X + H, Y + H, Z - H; cut = (P[0] < a / 2) | (P[1] < a / 2) | (P[2] > -a / 2); C_ = [a * np.round(p / a) for p in P]
        A = np.sqrt(sum((p - q) ** 2 for p, q in zip(P, C_))); A[cut & (C_[0] < e + H) & (C_[1] < e + H) & (C_[2] > -e - H)] = 9      # half spheres would hang in the opened corner: left out, so one whole bcc cell stands there
        return np.minimum(A, np.sqrt(sum(near(p - a / 2, a) ** 2 for p in P))) - r
    if k == "C":
        a = 2 * D / 3 ** .5; b = a * 3 ** .5; r = (f * a * b / (2 * np.pi)) ** .5      # two rods in the rectangular cell
        s = lambda o: np.sqrt(near(X + 2.12 - o * b, b) ** 2 + near(Z - H - o * a, a) ** 2); return np.minimum(s(0), s(.5)) - r
    if k == "G":
        w = 2 * np.pi / (D * 6 ** .5); c, s = np.cos, np.sin; F = lambda x, y, z: s(x) * c(y) + s(y) * c(z) + s(z) * c(x)
        u = np.linspace(0, 2 * np.pi, 96, endpoint=False); t = np.quantile(np.abs(F(*np.meshgrid(u, u, u))), 1 - f)      # the level that encloses exactly the fraction f, both networks together
        print("GYROID t %.3f" % t); return (t - np.abs(F(X * w + .6, Y * w + .6, Z * w + .6))) / (w * 1.25)
    return np.abs(near(X + D / 4, D)) - D * f / 2
box = np.maximum(np.maximum(abs(X), abs(Y)), abs(Z)) - H; notch = np.maximum(np.maximum(X - e, Y - e), -e - Z)      # the corner nearest the camera; <0 inside it
for k, x in xs.items():
    at = (x, 0, up); F = field(k, X, Y, Z); inn = box < 0; print("FRACTION %s %.3f wanted %.2f" % (k, (F[inn] < 0).mean(), f_[k]))
    seen = lambda c: (np.abs(c).max(1) > H - .1) | ((c[:, 0] < e + .1) & (c[:, 1] < e + .1) & (c[:, 2] > -e - .1))      # faces buried between the two blocks are left out
    surf("minor", smax(box, F), at, seen)
    bx = box + .06                        # matrix a hair smaller, so the domains stand proud of the cut faces
    surf("matrix", np.maximum(bx, -notch), at, seen)
frame(100, 0, 100); cam.update(at=(0, -92, 34), to=(0, 0, -.6), focus=94, fstop=2.8, lens=93, aspect=.48)
# the same molecule under each cube (one contour, so one length): only the share of the blue block changes
def chain(at, f, sx=1, sz=1, k=1, r=.15, m=("minor", "other"), B=np.eye(3)):
    t = np.linspace(0, 1, 260); env = np.sin(np.pi * t) ** .5; P = np.stack([sx * (6.6 * (t - .5) + .8 * env * np.sin(19 * t)), .8 * env * np.sin(23 * t + 1), sz * env * (.62 * np.sin(31 * t + .4) + .6 * np.sin(11 * t))], -1) * k
    s = np.concatenate([[0], np.linalg.norm(np.diff(P, axis=0), axis=1).cumsum()]); j = int(np.searchsorted(s, f * s[-1])); print("CHAIN length %.2f blue share %.3f" % (s[-1], s[j] / s[-1])); P = (P - (P[j] if k < 1 else 0)) @ B.T + V3(*at)
    tube(m[0], P[:j + 1], r, 14); tube(m[1], P[j:], r, 14); sphere("joint", P[j], r * 1.75, 24); return P[j]
for (k, x), (sx, sz) in zip(xs.items(), ((1, 1), (1, -1), (1, 1), (1, -1))): mark("joint_" + k, chain((x, -2, -5.0), f_[k], sx, sz))
for x, z in ((-D, -2.05), (0, -2.0), (D, .3)):      # and at home in the lamellae: each block in its own layer, the junction on the interface
    chain(Rz @ V3(x, -H - .15, z) + V3(xs["L"], 0, up), .5, 1, 1, .19, .08, ("inA", "inB"), Rz)
mat("minor", (.04, .22, .90), .32, .7, .04); mat("matrix", (.16, .22, .30), .55, .3); mat("other", (.55, .68, .82), .35, .8, .02); mat("inA", (.25, .70, 1.0), .3, .8, .25); mat("inB", (.90, .95, 1.0), .3, .8, .10); mat("joint", (1.0, .50, .06), .3, .8, .5)
light((-18, -30, 22), (0, 0, 0), 330, (1, .96, .9), 50); light((24, -14, 2), (0, 0, 0), 60, (.55, .75, 1), 90); light((4, 24, 20), (0, 0, 0), 330, (.45, .8, 1), 100)      # STUDIO with a smaller key and less fill: calmer, more shape
for k, x in xs.items(): mark("cube_" + k, (x, 0, up)); mark("top_" + k, (x, 0, up + H)); mark("foot_" + k, V3(x, 0, up - H) + Rz @ V3(-H, -H, 0))
