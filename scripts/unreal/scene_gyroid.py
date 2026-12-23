# gyroid: the double gyroid, sin x cos y + sin y cos z + sin z cos x = +t and -t; two networks of opposite hand that never touch.
# The matrix is left out. Each network is shown alone at one end, both together in the middle.
import openvdb as vdb
A, h = 6.6, .082; w = 2 * np.pi / A; W, Hz, Dp = 15.0, 7.4, 5.0; f = .34
c, s = np.cos, np.sin; G_ = lambda x, y, z: s(x) * c(y) + s(y) * c(z) + s(z) * c(x)
u = np.linspace(0, 2 * np.pi, 128, endpoint=False); t = np.quantile(np.abs(G_(*np.meshgrid(u, u, u))), 1 - f); print("GYROID t %.3f for a volume fraction %.2f, both networks together" % (t, f))
# crystal axes turned so that a threefold axis [111] looks at the viewer and [1-10] runs across
R_ = np.array([V3(1, -1, 0) / 2 ** .5, V3(1, 1, 1) / 3 ** .5, V3(1, 1, -2) / 6 ** .5])
gx, gy, gz = [np.arange(-q - 2.6, q + 2.6, h) for q in (W, Dp, Hz)]; X, Y, Z = np.meshgrid(gx, gy, gz, indexing="ij"); X, Y, Z = [q.astype(np.float32) for q in (X, Y, Z)]; C = [w * (R_[0, i] * X + R_[1, i] * Y + R_[2, i] * Z) for i in range(3)]; F = G_(*C)
def surf(m, field):
    gr = vdb.FloatGrid(float(h * 4)); gr.copyFromArray(np.clip(field, -4 * h, 4 * h).astype(np.float32)); v, t_, q = gr.convertToPolygons(isovalue=0.0, adaptivity=0.0)
    q = np.asarray(q); add(m, np.asarray(v) * h + V3(gx[0], gy[0], gz[0]), np.vstack([np.asarray(t_).reshape(-1, 3), q[:, [0, 1, 2]], q[:, [0, 2, 3]]])[:, ::-1])
Q = np.array(np.meshgrid(*[np.arange(-47, 48, 2)] * 3, indexing="ij")).reshape(3, -1).T * A / 8 + 0.; Q = Q[np.abs(Q @ R_.T).max(1) < W + 3]; val = G_(*(w * Q.T)); d0 = A / 8 ** .5      # nodes: where the level function peaks at +-3/2; neighbours a/sqrt8 apart
for m, sg, x0, x1 in (("left", 1, -W, 5.0), ("right", -1, -5.0, W)):
    q = Q[sg * val > 1.49]; p = q @ R_.T; nn = np.abs(np.linalg.norm(q[:, None] - q[None], axis=2) - d0) < 1e-6; ok = (p[:, 0] > x0) & (p[:, 0] < x1) & (np.abs(p[:, 1]) < Dp) & (np.abs(p[:, 2]) < Hz)
    assert set(nn[np.abs(p).max(1) < W].sum(1)) == {3}      # every node joins three struts
    for _ in range(9): ok &= (nn & ok).sum(1) > 1      # no dangling arms: only nodes that belong to a ring
    a_, b_ = [np.full(X.shape, 1e3, np.float32) for _ in "ab"]
    near_ = ok.copy()
    for _ in range(3): near_ |= (nn & near_).any(1)
    for c_, k in zip(p[near_], ok[near_]):      # squared distance to the nearest node kept (a_) and left out (b_)
        i = tuple(slice(*np.searchsorted(ax, (v - .45 * A, v + .45 * A))) for ax, v in zip((gx, gy, gz), c_)); o = a_ if k else b_; o[i] = np.minimum(o[i], (X[i] - c_[0]) ** 2 + (Y[i] - c_[1]) ** 2 + (Z[i] - c_[2]) ** 2)
    print(m, "nodes", ok.sum()); p_, q_ = np.where(a_ > 999, 9, (a_ - b_) / (2 * d0)), (t - sg * F) / (w * 1.25); surf(m, (p_ + q_ + np.sqrt((p_ - q_) ** 2 + .04)) / 2)      # outer struts are cut square, halfway to the next node, with a softened rim
mat("left", (.03, .20, .88), .34, .7, .03); mat("right", (.95, .36, .03), .36, .7, .02)
frame(60, 0); cam.update(at=(9, -58, 11), to=(0, 0, 0), focus=54, fstop=1.2, lens=58); light((-18, -30, 22), (0, 0, 0), 330, (1, .96, .9), 50); light((24, -14, 2), (0, 0, 0), 130, (.62, .75, 1), 90); light((4, 24, 20), (0, 0, 0), 420, (.45, .8, 1), 100)      # STUDIO with a smaller key and less fill: calmer, more shape
for n_, x in (("L", -10), ("M", 0), ("R", 10)): mark(n_ + "top", (x, -Dp, Hz)); mark(n_ + "low", (x, -Dp, -Hz))
